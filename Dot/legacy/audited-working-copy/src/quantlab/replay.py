from __future__ import annotations

import json
import os
import platform
import shutil
import sqlite3
import subprocess
import sys
import tarfile
import tempfile
from io import BytesIO
from pathlib import Path
from typing import Any

from .canon import tree_sha256
from .paths import Paths

DRIVER = """
import json, sys
from pathlib import Path
import quantlab
from quantlab.analysis import analyse
from quantlab.canon import round_significant, sha256_json, to_plain
from quantlab.data.store import build_market
from quantlab.db import connect
from quantlab.paths import Paths
root = Path(sys.argv[1])
assert Path(quantlab.__file__).is_relative_to(root), quantlab.__file__
job = json.loads((root / 'job.json').read_text())
paths = Paths(root / 'lab').ensure()
con = connect(paths.db)
for row in job['datasets']:
    names = ', '.join(row)
    marks = ', '.join('?' for _ in row)
    con.execute(f'INSERT INTO datasets ({names}) VALUES ({marks})', tuple(row.values()))
con.commit()
market, _ = build_market(con, paths, job['asset'], job['cash'])
extra = ()
if job.get('minutes'):
    from quantlab.data.store import load_minutes
    extra = (load_minutes(paths, job['minutes']),)
result = analyse(job['spec'], market, *extra)
print(sha256_json(round_significant(to_plain(result.payload))))
"""


def git_program() -> str | None:
    found = shutil.which("git")
    if found == "/usr/bin/git" and platform.system() == "Darwin":
        tools = subprocess.run(("/usr/bin/xcode-select", "-p"), capture_output=True)
        return found if tools.returncode == 0 else None
    return found


def git(root: Path, *args: str) -> bytes | None:
    program = git_program()
    if program is None:
        return None
    try:
        return subprocess.run(
            (program, *args), cwd=root, capture_output=True, timeout=30, check=True
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return None


def changed_files(paths: Paths, commit: str | None) -> list[str] | None:
    if not commit:
        return None
    out = git(paths.root, "diff", "--name-only", commit, "--", "src/quantlab")
    if out is None:
        return None
    return [line.removeprefix("src/quantlab/") for line in out.decode().splitlines()]


def replay_original(
    con: sqlite3.Connection,
    paths: Paths,
    run: sqlite3.Row,
    spec: dict[str, Any],
    digests: dict[str, str],
) -> dict[str, Any]:
    env = json.loads(run["environment_json"])
    commit = env.get("git_commit")
    archive = git(paths.root, "archive", commit, "src/quantlab") if commit else None
    if archive is None:
        return {"done": False, "reason": "the original code is not available from Git here"}
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder).resolve()
        with tarfile.open(fileobj=BytesIO(archive)) as tar:
            tar.extractall(root, filter="data")
        if tree_sha256(root / "src" / "quantlab") != env["code_sha256"]:
            return {"done": False, "reason": "the run used code that was never committed"}
        snapshots = root / "lab" / "data" / "snapshots"
        snapshots.mkdir(parents=True)
        rows = []
        for digest in sorted(set(digests.values())):
            shutil.copy2(paths.snapshots / f"{digest}.parquet", snapshots)
            rows.append(dict(con.execute("SELECT * FROM datasets WHERE sha256 = ?", (digest,)).fetchone()))
        bare = {k: v for k, v in spec.items() if k != "frozen"}
        job = {"datasets": rows, "asset": digests["asset_sha256"], "cash": digests["cash_sha256"], "minutes": digests.get("minutes_sha256"), "spec": bare}
        (root / "job.json").write_text(json.dumps(job), encoding="utf-8")
        (root / "driver.py").write_text(DRIVER, encoding="utf-8")
        done = subprocess.run(
            (sys.executable, str(root / "driver.py"), str(root)),
            capture_output=True,
            text=True,
            timeout=3600,
            cwd=root,
            env={**os.environ, "PYTHONPATH": str(root / "src"), "PYTHONDONTWRITEBYTECODE": "1"},
        )
    if done.returncode:
        return {"done": False, "reason": f"the original code failed: {done.stderr.strip()[-200:]}"}
    return {
        "done": True,
        "commit": commit,
        "identical": done.stdout.split()[-1] == run["result_sha256"],
    }
