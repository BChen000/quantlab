"""Run a frozen QuantLab test suite in a code-only, network-fenced checkout.

No datasets, ledger, reports, credentials, or archived Git objects are copied.
Each shard has a durable event journal. Native termination can retry only pending
test IDs, once; a completed failure is never rerun to manufacture a pass.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import io
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tarfile
import time


ARCHIVE_ROOTS = ("src", "tests", "tools", "docs", "pyproject.toml", "README.md", "requirements.lock")
ALLOW_HISTORICAL_SKIP = frozenset({
    "tests/test_codex_audit.py::test_f0006_old_results_replay_with_their_original_code[R-0001]",
    "tests/test_codex_audit.py::test_f0006_old_results_replay_with_their_original_code[R-0004]",
    "tests/test_codex_audit.py::test_f0006_old_results_replay_with_their_original_code[R-0005]",
    "tests/test_codex_audit.py::test_f0006_original_code_replay_notices_a_wrong_result",
    "tests/test_codex_audit.py::test_f0014_matches_the_figure_in_the_audit",
    "tests/test_codex_audit.py::test_the_real_audit_is_in_the_history_and_every_finding_is_answered",
})
_NATIVE_SIGNALS = {int(signal.SIGSEGV), int(signal.SIGBUS), int(signal.SIGABRT), int(signal.SIGILL)}
NETWORK_GUARD = '''import socket
import ipaddress
QUANTLAB_OFFLINE_GUARD_ACTIVE = True

def _local(host):
    if host is None or host in ("localhost", b"localhost", ""):
        return True
    if isinstance(host, bytes):
        host = host.decode("ascii")
    try:
        return ipaddress.ip_address(host.split("%", 1)[0]).is_loopback
    except (TypeError, ValueError):
        return False

def _allowed(sock, address):
    if sock.family in (socket.AF_INET, socket.AF_INET6):
        if not isinstance(address, tuple) or not _local(address[0]):
            raise PermissionError("QuantLab offline test fence: external connection refused")

_connect = socket.socket.connect
_connect_ex = socket.socket.connect_ex
_sendto = socket.socket.sendto
_bind = socket.socket.bind
_gethostbyaddr = socket.gethostbyaddr
_getaddr = socket.getaddrinfo
_gethost = socket.gethostbyname
_gethost_ex = socket.gethostbyname_ex

def connect(self, address):
    _allowed(self, address)
    return _connect(self, address)
def connect_ex(self, address):
    _allowed(self, address)
    return _connect_ex(self, address)
def sendto(self, data, *args):
    if args:
        _allowed(self, args[-1])
    return _sendto(self, data, *args)
def bind(self, address):
    _allowed(self, address)
    return _bind(self, address)
def gethostbyaddr(host):
    if not _local(host):
        raise PermissionError("QuantLab offline test fence: external reverse DNS refused")
    return _gethostbyaddr(host)
def getaddrinfo(host, *args, **kwargs):
    if not _local(host):
        raise PermissionError("QuantLab offline test fence: external DNS refused")
    return _getaddr(host, *args, **kwargs)
def gethostbyname(host):
    if not _local(host):
        raise PermissionError("QuantLab offline test fence: external DNS refused")
    return _gethost(host)
def gethostbyname_ex(host):
    if not _local(host):
        raise PermissionError("QuantLab offline test fence: external DNS refused")
    return _gethost_ex(host)
socket.socket.connect = connect
socket.socket.connect_ex = connect_ex
socket.socket.sendto = sendto
socket.socket.bind = bind
socket.gethostbyaddr = gethostbyaddr
socket.getaddrinfo = getaddrinfo
socket.gethostbyname = gethostbyname
socket.gethostbyname_ex = gethostbyname_ex
'''


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _git(repo: Path, *args: str) -> bytes:
    return subprocess.check_output(["git", "-C", str(repo), *args], stderr=subprocess.STDOUT)


def frozen_checkout(repo: Path, dest: Path) -> tuple[str, str]:
    commit = _git(repo, "rev-parse", "HEAD").decode().strip()
    dirty = _git(repo, "status", "--porcelain", "--", *ARCHIVE_ROOTS)
    if dirty.strip():
        raise ValueError("Commit the reviewed code before validation; tracked/untracked code is dirty.")
    raw = _git(repo, "archive", "--format=tar", commit, "--", *ARCHIVE_ROOTS)
    dest.mkdir()
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:") as archive:
        for member in archive.getmembers():
            parts = Path(member.name).parts
            if not parts or parts[0] not in ARCHIVE_ROOTS or ".." in parts or Path(member.name).is_absolute():
                raise ValueError(f"Non-code archive entry: {member.name}")
            if not (member.isfile() or member.isdir()):
                raise ValueError(f"Non-regular archive entry: {member.name}")
        archive.extractall(dest, filter="data")
    for forbidden in ("data", "reports", "ledger", "quantlab.db", ".git", ".quantlab-audit-sealed"):
        if (dest / forbidden).exists():
            raise ValueError(f"Unexpected project data in test checkout: {forbidden}")
    return commit, digest(raw)


def checkout_digest(checkout: Path) -> dict[str,str]:
    return {str(p.relative_to(checkout)): digest(p.read_bytes()) for name in ARCHIVE_ROOTS
            for p in ([checkout/name] if (checkout/name).is_file() else (checkout/name).rglob('*'))
            if p.is_file() and '__pycache__' not in p.parts and not p.name.endswith('.pyc')}


def read_events(path: Path) -> list[dict]:
    if not path.exists():
        return []
    lines = path.read_text(encoding="utf-8").splitlines()
    events = []
    for i, line in enumerate(lines):
        try:
            events.append(json.loads(line))
        except json.JSONDecodeError:
            if i != len(lines) - 1:
                raise ValueError("Corrupt nonterminal audit event")
            # A kernel/native crash may leave a final partial line.
    return events


def collection(events: list[dict]) -> list[str]:
    found = [event["ids"] for event in events if event.get("type") == "collection"]
    if len(found) != 1 or not found[0] or len(found[0]) != len(set(found[0])):
        raise ValueError("Missing, empty, or duplicate collected test IDs")
    return found[0]


def classifications(events: list[dict], requested: list[str]) -> dict[str, dict]:
    groups = collections.defaultdict(dict)
    selected = set(requested)
    for e in events:
        if e.get("type") != "phase":
            continue
        node, phase = e["id"], e["phase"]
        if node not in selected or phase not in ("setup", "call", "teardown") or phase in groups[node]:
            raise ValueError(f"Unexpected or duplicate test phase: {node} {phase}")
        if e["outcome"] not in ("passed", "failed", "skipped"):
            raise ValueError("Invalid pytest outcome")
        groups[node][phase] = e
    result = {}
    for node, phases in groups.items():
        # A recorded assertion, setup, or teardown failure is terminal even if
        # the process subsequently crashes. Never retry it into a pass.
        failed = [r for r in phases.values() if r["outcome"] == "failed"]
        if failed:
            result[node] = {"outcome": "failed", "phases": phases}
            continue
        if "setup" not in phases or "teardown" not in phases:
            continue
        setup, teardown = phases["setup"], phases["teardown"]
        if teardown["outcome"] != "passed":
            result[node] = {"outcome": "skipped", "phases": phases}
        elif setup["outcome"] == "skipped":
            result[node] = {"outcome": "skipped", "phases": phases}
        elif "call" in phases:
            call = phases["call"]
            result[node] = {"outcome": call["outcome"], "phases": phases}
    return result


def retryable_exit(code: int | None, timeout: bool = False) -> bool:
    return timeout or code in {-s for s in _NATIVE_SIGNALS} | {128+s for s in _NATIVE_SIGNALS}


def pending(requested: list[str], outcomes: dict[str, dict]) -> list[str]:
    return [node for node in requested if node not in outcomes]


def summarize(ids: list[str], outcomes: dict[str, dict], attempts: list[dict]) -> dict:
    if len(ids) != len(set(ids)) or not set(outcomes) <= set(ids):
        raise ValueError("Inventory mismatch")
    counts = dict(collections.Counter(row["outcome"] for row in outcomes.values()))
    unknown = pending(ids, outcomes)
    unexpected = sorted(node for node, row in outcomes.items()
                        if row["outcome"] == "skipped" and node not in ALLOW_HISTORICAL_SKIP)
    abnormal = [a for a in attempts if (a["exit"] not in (0, 1) and not a.get("recovered", False))
                or (a["exit"] in (0, 1) and not a.get("journal_finish_matches", False))]
    gate = (not unknown and counts.get("failed", 0) == 0 and not unexpected and not abnormal
            and all(a.get("inventory_matches", False) for a in attempts))
    return {"collected": len(ids), "counts": counts, "pending": unknown,
            "unexpected_skips": unexpected, "unrecovered_attempts": abnormal,
            "all_collected_accounted": not unknown, "test_gate_passed": gate}


def run(repo: Path, output: Path, timeout: float = 900) -> dict:
    repo, output = repo.resolve(), output.resolve()
    if output == repo or repo in output.parents:
        raise ValueError("Evidence directory must be outside the source repository.")
    output.mkdir(parents=True, exist_ok=False)
    start = time.monotonic()
    checkout = output / "checkout"
    commit, archive_hash = frozen_checkout(repo, checkout)
    source_manifest = checkout_digest(checkout)
    (output / 'source-manifest.json').write_text(json.dumps(source_manifest,indent=2) + '\n')
    guard = output / "offline_guard"
    guard.mkdir()
    (guard / "sitecustomize.py").write_text(NETWORK_GUARD, encoding="utf-8")
    env = dict(os.environ)
    # Do not inherit a real-lab root, pytest addopts, external Python paths, or Python startup.
    for key in ("QUANTLAB_ROOT", "PYTEST_ADDOPTS", "PYTHONSTARTUP", "PYTHONHOME", "PYTHONPATH", "PYTEST_PLUGINS"):
        env.pop(key, None)
    env.update(PYTHONPATH=os.pathsep.join(str(p) for p in (guard, checkout/"src", checkout/"tools")),
               PYTHONDONTWRITEBYTECODE="1", PYTHON_JIT="0", PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",
               OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", VECLIB_MAXIMUM_THREADS="1",
               NUMEXPR_NUM_THREADS="1", TZ="UTC")

    preflight = subprocess.run([sys.executable, "-c",
        "import sitecustomize; assert sitecustomize.QUANTLAB_OFFLINE_GUARD_ACTIVE; "
        "from pathlib import Path; assert Path(sitecustomize.__file__).parent == Path(__import__('os').environ['QUANTLAB_GUARD_PATH'])"],
        cwd=checkout, env={**env, "QUANTLAB_GUARD_PATH": str(guard)}, capture_output=True, text=True, timeout=20)
    if preflight.returncode:
        raise RuntimeError("Offline Python network fence did not load: " + preflight.stderr[-1000:])

    def invoke(label, options):
        path = output / f"{label}.events.jsonl"
        env["QUANTLAB_PYTEST_EVENTS"] = str(path)
        command = [sys.executable, "-m", "pytest", "-o", "addopts=", "-p", "pytest_audit_plugin", *options]
        timed = False
        with (output / f"{label}.log").open("w", encoding="utf-8") as log:
            try:
                rc = subprocess.run(command, cwd=checkout, env=env, stdout=log, stderr=subprocess.STDOUT,
                                    timeout=timeout).returncode
            except subprocess.TimeoutExpired:
                timed, rc = True, None
        events = read_events(path)
        return rc, timed, events

    rc, timed, events = invoke("collection", ["--collect-only", "-q", "tests"])
    if rc != 0 or timed or [e["exit"] for e in events if e.get("type")=="finish"] != [0]:
        raise RuntimeError("Collection or audit journal failed; see collection.log")
    ids = collection(events)
    (output / "inventory.json").write_text(json.dumps(ids, indent=2) + "\n")
    modules = collections.defaultdict(list)
    for node in ids:
        modules[node.split("::", 1)[0]].append(node)
    all_outcomes, attempts = {}, []
    for i, (module, nodes) in enumerate(modules.items(), 1):
        work = nodes
        first_attempt = None
        for attempt in range(2):
            if not work:
                break
            label = f"shard-{i:02d}-{attempt+1}"
            rc, timed, events = invoke(label, ["-vv", *work])
            classified = classifications(events, work)
            if set(all_outcomes) & set(classified):
                raise ValueError("Attempt replayed a completed test")
            all_outcomes.update(classified)
            rest = pending(work, classified)
            try:
                collected = collection(events)
                agree = len(collected) == len(work) and set(collected) == set(work)
            except ValueError:
                agree = False
            finish_matches = [e["exit"] for e in events if e.get("type")=="finish"] == [rc]
            record = {"module": module, "attempt": attempt+1, "label": label, "exit": rc,
                      "journal_finish_matches": finish_matches,
                      "timeout": timed, "requested": len(work), "finished": len(classified),
                      "remaining": rest, "inventory_matches": agree, "recovered": False}
            attempts.append(record)
            if attempt == 1 and first_attempt is not None:
                first_attempt["recovered"] = rc == 0 and not rest and agree and finish_matches
            if not rest or not retryable_exit(rc, timed) or attempt == 1 or not agree:
                break
            first_attempt = record
            work = rest
        (output / "partial-result.json").write_text(json.dumps(
            {"commit": commit, "outcomes": all_outcomes, "attempts": attempts}, indent=2) + "\n")
        print(f"{i}/{len(modules)} {module}: {len(all_outcomes)}/{len(ids)} accounted", flush=True)
    report = {"commit": commit, "code_archive_sha256": archive_hash, "python": sys.version,
              "environment": {k: env[k] for k in ("PYTHON_JIT","PYTEST_DISABLE_PLUGIN_AUTOLOAD","OPENBLAS_NUM_THREADS",
                  "OMP_NUM_THREADS","VECLIB_MAXIMUM_THREADS","NUMEXPR_NUM_THREADS","TZ")},
              "elapsed_seconds": round(time.monotonic()-start, 2),
              "data_scope": "git-tracked code and synthetic fixtures only; no real project data",
              "attempts": attempts, "outcomes": all_outcomes,
              **summarize(ids, all_outcomes, attempts)}
    report["source_unchanged_before_after"] = checkout_digest(checkout) == source_manifest
    report["test_gate_passed"] = report["test_gate_passed"] and report["source_unchanged_before_after"]
    (output / "result.json").write_text(json.dumps(report, indent=2) + "\n")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    report = run(args.repo, args.output)
    print(json.dumps({k: report[k] for k in ("commit","collected","counts","pending","unexpected_skips","test_gate_passed")}))
    return 0 if report["test_gate_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
