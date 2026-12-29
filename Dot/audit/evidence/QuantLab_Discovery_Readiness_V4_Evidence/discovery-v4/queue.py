#!/usr/bin/env python3
"""QuantLab discovery-only metadata gate. No network, execution, or canonical import."""
from __future__ import annotations

import argparse
import contextlib
import datetime as dt
import fcntl
import hashlib
import hmac
import json
import os
import re
import stat
import sys
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).absolute().parent
UTC = dt.timezone.utc
ZERO = "0" * 64
MAX_INPUT = 64 * 1024
MAX_LOG = 16 * 1024 * 1024
MAX_RECORDS = 10000
SCHEMA_SHA256 = "af447c7241005d1cbde6ab71b361e16762bfebd5cd37be465d9614520e5b7732"
HEX = re.compile(r"[0-9a-f]{64}\Z")
IDENT = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}\Z")
CANDIDATE = re.compile(r"DOT-[A-Za-z0-9][A-Za-z0-9._-]{0,59}\Z")
NEW_CANDIDATE = re.compile(r"DOT-DV4-\d{6}\Z")
AUTH_ID = re.compile(r"AUTH-[0-9a-f]{32}\Z")
REVIEW_ID = re.compile(r"RV-[0-9a-f]{32}\Z")
TIMESTAMP = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z\Z")
DATE = re.compile(r"\d{4}-\d{2}-\d{2}\Z")
SCOPE = {
    "market_symbols": {"spot_crypto": ["BTCUSD", "ETHUSD", "LTCUSD"], "spot_fx": ["EURUSD", "GBPUSD", "USDJPY"]},
    "market_venues": {"spot_crypto": ["bitstamp", "coinbase", "kraken"], "spot_fx": ["oanda", "dukascopy"]},
    "bar_frequencies": ["daily", "weekly"],
    "input_fields": ["native_spot_close", "native_spot_volume", "utc_calendar"],
    "benchmark_kinds": ["same_instrument_hold", "zero_cash"],
    "family_rule": {"trend": "moving_average", "momentum": "lagged_direction", "mean_reversion": "lagged_reversal",
                    "volatility": "lagged_volatility", "seasonality": "utc_weekday", "other": "native_volume_availability"},
    "source_hosts": {"youtube": ["www.youtube.com"], "instagram": ["www.instagram.com"], "x": ["x.com"],
                     "reddit": ["www.reddit.com"], "linkedin": ["www.linkedin.com"],
                     "paper": ["arxiv.org", "doi.org", "academic.oup.com", "www.sciencedirect.com", "ssrn.com", "papers.ssrn.com"],
                     "github": ["github.com"]},
}
AUTH_FIELDS = {"kind", "authorization_id", "nonce", "owner_authorized_at", "not_before", "expires_at", "owner_intent",
               "queue_id", "deployment_id", "policy_sha256", "scope_sha256", "registry_sha256", "schema_sha256",
               "source_sha256", "test_sha256", "release_seal_sha256"}
SCREEN_FIELDS = {"kind", "authorization_id", "review_id", "candidate_id", "reviewed_at", "expires_at",
                 "source", "scope", "family", "rule_kind", "evidence", "activation_nonce", "policy_sha256"}
CAND_FIELDS = {"kind", "authorization_id", "candidate_id", "screen_token", "reviewed_at",
               "scope", "family", "rule", "evidence", "activation_nonce", "policy_sha256"}
SCREEN_EVIDENCE = {"metadata_prescreened": True, "all_dependencies_reviewed": True, "mixed_content_excluded": True,
                   "protected_outcomes_accessed": False, "unknown_scope": False, "source_body_opened": False,
                   "redirects_followed": False}
ADMIT_EVIDENCE = {"source_review_completed": True, "only_rule_metadata_transcribed": True,
                  "all_dependencies_reviewed": True, "mixed_content_excluded": True,
                  "protected_outcomes_accessed": False, "performance_inspected": False,
                  "market_data_accessed": False, "external_code_executed": False, "parameters_stated_by_source": True}
REASONS = {
    "malformed_json", "input_too_large", "invalid_shape", "invalid_signature", "authorization_mismatch",
    "stale_review", "invalid_source", "closed_scope", "unknown_or_indirect_scope", "unsupported_rule",
    "historical_duplicate", "historical_overlap", "queue_overlap", "duplicate_review", "screen_required",
    "screen_consumed", "screen_scope_mismatch", "evidence_not_closed", "historical_source_duplicate",
    "source_duplicate", "invalid_date", "invalid_id",
}
DOMAINS = {
    "activation": b"QuantLab.discovery.activation.v1\0",
    "source_review": b"QuantLab.discovery.source-review.v1\0",
    "candidate_admission": b"QuantLab.discovery.candidate-admission.v1\0",
}


class Refused(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def need(condition, code="invalid_shape"):
    if not condition:
        raise Refused(code)


def canonical(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("ascii")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def is_hex(value):
    return type(value) is str and HEX.fullmatch(value) is not None


def is_id(value, pattern=IDENT):
    return type(value) is str and pattern.fullmatch(value) is not None and ".." not in value and not value.endswith(".")


def exact(obj, keys, code="invalid_shape"):
    need(type(obj) is dict and set(obj) == set(keys), code)


def exact_value(obj, expected, code="invalid_shape"):
    need(canonical(obj) == canonical(expected), code)


def stamp(value):
    need(type(value) is str and TIMESTAMP.fullmatch(value) is not None, "invalid_date")
    try:
        return dt.datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)
    except ValueError:
        raise Refused("invalid_date") from None


def day(value):
    need(type(value) is str and DATE.fullmatch(value) is not None, "invalid_date")
    try:
        return dt.date.fromisoformat(value)
    except ValueError:
        raise Refused("invalid_date") from None


def now_utc():
    return dt.datetime.now(UTC).replace(microsecond=0)


def iso(now):
    return now.strftime("%Y-%m-%dT%H:%M:%SZ")


def no_dups(pairs):
    obj = {}
    for key, value in pairs:
        need(key not in obj, "malformed_json")
        obj[key] = value
    return obj


def bounded_tree(value, depth=0):
    need(depth <= 12, "malformed_json")
    if type(value) is dict:
        need(len(value) <= 64, "malformed_json")
        for k, v in value.items():
            need(type(k) is str and len(k) <= 64 and k.isascii(), "malformed_json")
            bounded_tree(v, depth + 1)
    elif type(value) is list:
        need(len(value) <= 128, "malformed_json")
        for v in value:
            bounded_tree(v, depth + 1)
    elif type(value) is str:
        need(len(value) <= 4096 and value.isascii() and all(32 <= ord(c) < 127 for c in value), "malformed_json")
    elif type(value) is int:
        need(abs(value) <= (1 << 31), "malformed_json")
    elif type(value) is float:
        raise Refused("malformed_json")
    else:
        need(value is None or type(value) is bool, "malformed_json")


def parse(raw, limit=MAX_INPUT, bounded=True):
    need(len(raw) <= limit, "input_too_large")
    try:
        obj = json.loads(raw.decode("utf-8"), object_pairs_hook=no_dups,
                         parse_constant=lambda _: (_ for _ in ()).throw(Refused("malformed_json")))
        if bounded:
            bounded_tree(obj)
        return obj
    except (ValueError, RecursionError, UnicodeError):
        raise Refused("malformed_json") from None


def regular(path, write=False):
    flags = ((os.O_WRONLY | os.O_APPEND) if write else os.O_RDONLY) | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(path, flags)
    try:
        info = os.fstat(fd)
        need(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_uid == os.getuid(), "unsafe_filesystem")
        need(not (info.st_mode & 0o022), "unsafe_filesystem")
        return fd
    except BaseException:
        os.close(fd)
        raise


def read_file(path, limit=MAX_LOG):
    fd = regular(path)
    with os.fdopen(fd, "rb") as fh:
        data = fh.read(limit + 1)
    need(len(data) <= limit, "unsafe_filesystem")
    return data


def key_valid(key):
    exact(key, {"algorithm", "n_hex", "e"})
    need(key["algorithm"] == "RSASSA-PKCS1-v1_5-SHA256" and type(key["e"]) is int and key["e"] == 65537)
    n = key["n_hex"]
    need(type(n) is str and re.fullmatch(r"[1-9a-f][0-9a-f]{511,1023}", n) is not None)
    number = int(n, 16)
    need(2048 <= number.bit_length() <= 4096 and number % 2 == 1)


def signing_bytes(record):
    kind = record.get("kind") if type(record) is dict else None
    need(type(kind) is str and kind in DOMAINS)
    return DOMAINS[kind] + canonical(record)


def signed(key, record, signature):
    if key is None:
        return False
    try:
        key_valid(key)
        n = int(key["n_hex"], 16)
        size = (n.bit_length() + 7) // 8
        if type(signature) is not str or not re.fullmatch(r"[0-9a-f]+", signature) or len(signature) != 2 * size:
            return False
        sig = int(signature, 16)
        if not 0 < sig < n:
            return False
        encoded = pow(sig, key["e"], n).to_bytes(size, "big")
        tail = bytes.fromhex("3031300d060960864801650304020105000420") + hashlib.sha256(signing_bytes(record)).digest()
        expected = b"\x00\x01" + b"\xff" * (size - len(tail) - 3) + b"\x00" + tail
        return hmac.compare_digest(encoded, expected)
    except (Refused, ValueError, OverflowError):
        return False


def url_ok(url, kind):
    need(type(url) is str and len(url) <= 300 and url.isascii() and kind in SCOPE["source_hosts"], "invalid_source")
    need(not any(c in url for c in ("%", "\\", "\x00", "@", "#")), "invalid_source")
    try:
        p = urlsplit(url)
        need(p.scheme == "https" and p.netloc in SCOPE["source_hosts"][kind] and p.hostname == p.netloc
             and p.username is None and p.password is None and p.port is None and not p.fragment, "invalid_source")
    except ValueError:
        raise Refused("invalid_source") from None
    if kind == "youtube":
        need(p.path == "/watch" and re.fullmatch(r"v=[A-Za-z0-9_-]{11}", p.query) is not None, "invalid_source")
    else:
        need(not p.query and re.fullmatch(r"/[A-Za-z0-9._~=/\-]{1,250}", p.path) is not None
             and "//" not in p.path and all(x not in (".", "..") for x in p.path.split("/")), "invalid_source")
        # Prevent URL paths which encode local files, navigation, or executable script paths.
        need(not any(x.lower().endswith((".py", ".sh", ".js", ".zip", ".html", ".exe", ".dmg", ".parquet", ".csv", ".json"))
                     for x in p.path.split("/")), "invalid_source")
        if kind == "github":
            parts = p.path.strip("/").split("/")
            need(len(parts) == 2, "invalid_source")
        if kind == "instagram":
            need(re.fullmatch(r"/(?:reel|p)/[A-Za-z0-9_-]+/?", p.path) is not None, "invalid_source")
        if kind == "x":
            need(re.fullmatch(r"/[A-Za-z0-9_]+/status/\d+/?", p.path) is not None, "invalid_source")
        if kind == "reddit":
            need(re.fullmatch(r"/r/[A-Za-z0-9_]+/comments/[A-Za-z0-9_]+(?:/[A-Za-z0-9_-]+)?/?", p.path) is not None, "invalid_source")
    # Reject descriptive URL slugs that may themselves reveal protected markets/outcomes.
    # Opaque platform content IDs are not interpreted as words.
    segments = p.path.strip("/").split("/")
    descriptive = []
    if kind == "x":
        descriptive = segments[:1]
    elif kind == "reddit":
        descriptive = segments[1:2] + segments[4:]
    elif kind == "linkedin":
        descriptive = [re.sub(r"activity[-:]\d+", "", x) for x in segments[1:]]
    elif kind == "github":
        descriptive = segments
    elif kind == "paper" and not (p.netloc == "arxiv.org" and segments[0] in ("abs", "pdf")):
        descriptive = segments
    for value in descriptive:
        compact = re.sub(r"[^a-z0-9]", "", value.lower())
        need(not re.search(r"sp500|sandp500|snp500|spx|spy|qqq|equity|equities|index|"
                           r"stock|nasdaq|backtest|returns?|pnl|profit|sharpe|drawdown|cagr|"
                           r"winrate|outperform|percent|pct|loss|\d+x", compact), "invalid_source")
    return url



def source_identity(url):
    p = urlsplit(url)
    host, parts = p.netloc.lower(), p.path.strip("/").split("/")
    if host == "www.youtube.com":
        return "youtube:" + p.query.removeprefix("v=")
    if host == "www.instagram.com" and len(parts) >= 2:
        return "instagram:" + parts[1]
    if host == "x.com" and "status" in parts:
        return "x:" + parts[parts.index("status") + 1]
    if host == "www.reddit.com" and "comments" in parts:
        return "reddit:" + parts[parts.index("comments") + 1]
    if host == "www.linkedin.com":
        m = re.search(r"activity[-:]([0-9]+)", p.path)
        if m:
            return "linkedin:" + m[1]
    if host == "arxiv.org" and len(parts) >= 2 and parts[0] in ("abs", "pdf"):
        return "arxiv:" + re.sub(r"v\d+$", "", "/".join(parts[1:]))
    return host + p.path.rstrip("/") + ("?" + p.query if p.query else "")


def scope_valid(obj):
    exact(obj, {"market", "symbol", "venue", "bar_frequency", "inputs", "benchmark", "additional_markets",
                "proxy_inputs", "external_dependencies", "mixed_scope", "unknown_scope"}, "closed_scope")
    market, symbol, freq = obj["market"], obj["symbol"], obj["bar_frequency"]
    venue = obj["venue"]
    need(type(market) is str and market in SCOPE["market_symbols"] and type(symbol) is str
         and symbol in SCOPE["market_symbols"][market] and freq in SCOPE["bar_frequencies"]
         and type(venue) is str and venue in SCOPE["market_venues"][market], "closed_scope")
    inputs = obj["inputs"]
    need(type(inputs) is list and all(type(v) is str and v in SCOPE["input_fields"] for v in inputs)
         and len(inputs) == len(set(inputs)) and "native_spot_close" in inputs, "closed_scope")
    need(obj["additional_markets"] == [] and obj["proxy_inputs"] == [] and obj["external_dependencies"] == []
         and obj["mixed_scope"] is False and obj["unknown_scope"] is False, "unknown_or_indirect_scope")
    benchmark = obj["benchmark"]
    exact(benchmark, {"kind", "symbol", "venue"}, "closed_scope")
    b = benchmark["kind"]
    need((b == "same_instrument_hold" and benchmark["symbol"] == symbol and benchmark["venue"] == venue)
         or (b == "zero_cash" and benchmark["symbol"] == "USD_ZERO_CASH" and benchmark["venue"] == "none"), "unknown_or_indirect_scope")


def family_ok(family, kind, scope):
    need(type(family) is str and family in SCOPE["family_rule"] and SCOPE["family_rule"][family] == kind, "unsupported_rule")
    if family == "seasonality":
        need(scope["bar_frequency"] == "daily" and "utc_calendar" in scope["inputs"], "unsupported_rule")
    if family == "other":
        need(scope["market"] == "spot_crypto" and scope["bar_frequency"] == "daily"
             and "native_spot_volume" in scope["inputs"], "unsupported_rule")


def rule_valid(rule, family, scope):
    need(type(rule) is dict and "kind" in rule, "unsupported_rule")
    family_ok(family, rule["kind"], scope)
    if family == "seasonality":
        exact(rule, {"kind", "weekday"}, "unsupported_rule")
        need(type(rule["weekday"]) is int and 0 <= rule["weekday"] <= 6, "unsupported_rule")
    elif family == "other":
        exact(rule, {"kind", "lookback_bars", "minimum_ratio_bps"}, "unsupported_rule")
        need(type(rule["lookback_bars"]) is int and 2 <= rule["lookback_bars"] <= 260 and
             type(rule["minimum_ratio_bps"]) is int and 1 <= rule["minimum_ratio_bps"] <= 100000, "unsupported_rule")
    elif family == "volatility":
        exact(rule, {"kind", "lookback_bars", "threshold_bps"}, "unsupported_rule")
        need(type(rule["lookback_bars"]) is int and 2 <= rule["lookback_bars"] <= 260 and
             type(rule["threshold_bps"]) is int and 1 <= rule["threshold_bps"] <= 10000, "unsupported_rule")
    else:
        exact(rule, {"kind", "lookback_bars"}, "unsupported_rule")
        need(type(rule["lookback_bars"]) is int and 2 <= rule["lookback_bars"] <= 260, "unsupported_rule")


def projection(record, screen):
    scope, family, rule, source = record["scope"], record["family"], record["rule"], screen["source"]
    symbol = scope["symbol"]
    venue = scope["venue"]
    benchmark = f"Hold {symbol} at {venue}" if scope["benchmark"]["kind"] == "same_instrument_hold" else "Zero-yield USD cash"
    name = {"trend": "moving-average timing", "momentum": "lagged-direction timing",
            "mean_reversion": "lagged-reversal timing", "volatility": "lagged-volatility filter",
            "seasonality": "UTC weekday timing", "other": "native-volume availability filter"}[family]
    descriptions = {
        "trend": "Hold when the last completed close is above its trailing arithmetic mean; otherwise cash.",
        "momentum": "Hold when the trailing completed-bar price change is positive; otherwise cash.",
        "mean_reversion": "Hold when the trailing completed-bar price change is negative; otherwise cash.",
        "volatility": "Hold when trailing completed-bar log-return volatility is below the declared threshold; otherwise cash.",
        "seasonality": "Hold for the declared UTC weekday; otherwise cash.",
        "other": "Hold only when the last completed native venue volume meets the declared ratio to its trailing median. Otherwise cash. This is a non-capacity liquidity proxy, not an order-book fill model.",
    }
    params = [{"name": k, "value": v, "stated_by_source": True} for k, v in sorted(rule.items()) if k != "kind"]
    return {
        "external_id": record["candidate_id"], "title": f"{symbol} {name} at {venue}",
        "claim": f"A native spot {name} rule on {symbol} at {venue} may improve net performance against {benchmark}; untested.",
        "family": family, "asset_class": "crypto" if scope["market"] == "spot_crypto" else "fx",
        "universe": {"kind": "single_instrument", "symbols": [symbol]}, "bar_frequency": scope["bar_frequency"],
        "signal": {"definition": descriptions[family], "parameters": params},
        "position_rule": "Long or cash; use completed UTC bars and the following eligible opening price, no execution authorized.",
        "benchmark": benchmark,
        "data_needed": ["daily_prices"],
        "sources": [{"url": source["canonical_url"], "kind": source["kind"], "title": "Metadata-reviewed source",
                     "published_at": source["published_at"], "accessed_at": screen["reviewed_at"][:10],
                     "summary": "Rule metadata only; no source performance inspected."}],
        "concerns": ["Deferred; no data access, execution, registration or canonical import authorized.",
                     "Source independence and actual performance require separate research gates."],
    }


def registry_valid(obj):
    exact(obj, {"schema_version", "origin", "origin_sha256", "historical_ideas_count", "dot_ids_count", "records"})
    need(obj["schema_version"] == "1.0" and is_hex(obj["origin_sha256"]) and
         obj["historical_ideas_count"] == 39 and obj["dot_ids_count"] == 38 and type(obj["records"]) is list
         and len(obj["records"]) == 39, "registry_invalid")
    ids, hs = set(), set()
    for row in obj["records"]:
        exact(row, {"external_id", "hypothesis_id", "family", "markets", "strategy_keys", "source_url_sha256", "source_identity_sha256", "source_ids"})
        eid, hid = row["external_id"], row["hypothesis_id"]
        need((is_id(eid, CANDIDATE) or eid == "QL-0001-ma12-timing") and is_id(hid) and eid not in ids and hid not in hs,
             "registry_invalid")
        need(type(row["family"]) is str and is_id(row["family"]) and type(row["markets"]) is list and row["markets"] and
             all(is_id(v) for v in row["markets"]) and type(row["strategy_keys"]) is list and all(is_id(v) for v in row["strategy_keys"]),
             "registry_invalid")
        need(type(row["source_url_sha256"]) is list and all(is_hex(v) for v in row["source_url_sha256"])
             and type(row["source_identity_sha256"]) is list and all(is_hex(v) for v in row["source_identity_sha256"])
             and type(row["source_ids"]) is list and all(type(v) is int and v > 0 for v in row["source_ids"]), "registry_invalid")
        ids.add(eid)
        hs.add(hid)
    need("H-0001" in hs and sum(e.startswith("DOT-") for e in ids) == 38, "registry_invalid")


class Queue:
    def __init__(self, root=ROOT):
        self.root = Path(root).absolute()
        self.state_dir = self.root / "state"
        need(self.root.is_dir() and self.root.resolve() == self.root and self.state_dir.is_dir()
             and self.state_dir.resolve() == self.state_dir, "unsafe_filesystem")
        need({p.name for p in self.state_dir.iterdir()} == {"queue-events.jsonl", ".queue.lock"}, "unexpected_state_file")
        self.path = self.state_dir / "queue-events.jsonl"
        self.lock = self.state_dir / ".queue.lock"
        self.hashes = {}
        raw = read_file(self.root / "policy.json")
        self.hashes["policy_sha256"] = sha(raw)
        self.policy = parse(raw, bounded=False)
        exact(self.policy, {"schema_version", "queue_id", "deployment_id", "mode", "default_paused", "owner_trust_anchor",
                            "release_seal_sha256", "authorization_max_days", "review_max_hours", "data_access",
                            "network_access", "execution_access", "canonical_import", "scope"})
        p = self.policy
        need(p["schema_version"] == "1.0" and is_hex(p["deployment_id"]) and p["queue_id"] == "quantlab-discovery-v4" and p["mode"] == "metadata_only"
             and p["default_paused"] is True and type(p["authorization_max_days"]) is int and p["authorization_max_days"] == 30
             and type(p["review_max_hours"]) is int and p["review_max_hours"] == 24 and
             all(p[k] is False for k in ("data_access", "network_access", "execution_access", "canonical_import")), "policy_invalid")
        exact_value(p["scope"], SCOPE, "policy_invalid")
        if p["owner_trust_anchor"] is None:
            need(p["release_seal_sha256"] is None, "policy_invalid")
        else:
            key_valid(p["owner_trust_anchor"])
            need(is_hex(p["release_seal_sha256"]), "policy_invalid")
        self.hashes["scope_sha256"] = sha(canonical(SCOPE))
        raw = read_file(self.root / "registry.json")
        self.hashes["registry_sha256"] = sha(raw)
        self.registry = parse(raw, bounded=False)
        registry_valid(self.registry)
        for name, relative in (("schema_sha256", "hypothesis_batch.schema.json"), ("source_sha256", "queue.py"),
                               ("test_sha256", "tests/test_queue.py")):
            self.hashes[name] = sha(read_file(self.root / relative))
        need(self.hashes["schema_sha256"] == SCHEMA_SHA256, "schema_changed")
        self.key = p["owner_trust_anchor"]

    @contextlib.contextmanager
    def locked(self, exclusive=False):
        fd = regular(self.lock)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH)
            yield
        finally:
            os.close(fd)

    def active(self, st, now):
        auth = st["authorization"]
        return auth is not None and not st["paused"] and stamp(auth["not_before"]) <= now < stamp(auth["expires_at"])

    def envelope(self, obj):
        exact(obj, {"record", "signature_hex"})
        need(type(obj["record"]) is dict and signed(self.key, obj["record"], obj["signature_hex"]), "invalid_signature")
        return obj["record"]

    def check_activation(self, st, obj, now):
        r = self.envelope(obj)
        exact(r, AUTH_FIELDS)
        need(r["kind"] == "activation" and is_id(r["authorization_id"], AUTH_ID) and is_hex(r["nonce"])
             and r["owner_intent"] == "owner_explicitly_authorized_metadata_only_discovery"
             and r["queue_id"] == self.policy["queue_id"] and r["deployment_id"] == self.policy["deployment_id"] and
             r["release_seal_sha256"] == self.policy["release_seal_sha256"], "authorization_mismatch")
        for key, value in self.hashes.items():
            need(r[key] == value, "authorization_mismatch")
        signed_at, start, stop = (stamp(r[k]) for k in ("owner_authorized_at", "not_before", "expires_at"))
        need(signed_at <= start <= now < stop and stop - signed_at <= dt.timedelta(days=30), "stale_review")
        need(r["authorization_id"] not in st["auth_ids"] and r["nonce"] not in st["auth_nonces"]
             and not self.active(st, now), "authorization_replay")
        return r

    def overlap(self, st, r, source_url, own_candidate=None):
        pair = r["scope"]["market"]
        alias = {"spot_crypto": {"crypto", "spot_crypto"}, "spot_fx": {"fx", "spot_fx"}}[pair]
        urlhash = sha(source_url.encode("ascii"))
        identity = sha(source_identity(source_url).encode("ascii"))
        candidate = r["candidate_id"]
        for row in self.registry["records"]:
            if candidate == row["external_id"]:
                raise Refused("historical_duplicate")
            if urlhash in row["source_url_sha256"] or identity in row["source_identity_sha256"]:
                raise Refused("historical_source_duplicate")
            if row["family"] == r["family"] and (set(row["markets"]) & (alias | {"unknown", r["scope"]["symbol"]})):
                raise Refused("historical_overlap")
        for token, rec in st["screens"].items():
            if token == own_candidate:
                continue
            if rec["candidate_id"] == candidate:
                raise Refused("queue_overlap")
            if source_identity(rec["source"]["canonical_url"]) == source_identity(source_url):
                raise Refused("source_duplicate")
            # Conservative family/alias rule: variants across ticker/window are not novel.
            if rec["family"] == r["family"]:
                raise Refused("queue_overlap")

    def check_screen(self, st, obj, now):
        r = self.envelope(obj)
        exact(r, SCREEN_FIELDS)
        need(r["kind"] == "source_review" and self.active(st, now) and
             r["authorization_id"] == st["authorization"]["authorization_id"] and
             r["activation_nonce"] == st["authorization"]["nonce"] and r["policy_sha256"] == self.hashes["policy_sha256"], "authorization_mismatch")
        need(is_id(r["review_id"], REVIEW_ID) and is_id(r["candidate_id"], CANDIDATE), "invalid_id")
        need(r["candidate_id"] not in {x["external_id"] for x in self.registry["records"]}, "historical_duplicate")
        need(is_id(r["candidate_id"], NEW_CANDIDATE), "invalid_id")
        need(r["review_id"] not in st["review_ids"], "duplicate_review")
        a, b = stamp(r["reviewed_at"]), stamp(r["expires_at"])
        need(stamp(st["authorization"]["not_before"]) <= a <= now < b and b - a <= dt.timedelta(hours=24)
             and b <= stamp(st["authorization"]["expires_at"]), "stale_review")
        scope_valid(r["scope"])
        family_ok(r["family"], r["rule_kind"], r["scope"])
        exact_value(r["evidence"], SCREEN_EVIDENCE, "evidence_not_closed")
        s = r["source"]
        exact(s, {"kind", "canonical_url", "published_at", "metadata_basis", "redirect_status"}, "invalid_source")
        need(type(s["kind"]) is str and s["kind"] in SCOPE["source_hosts"], "invalid_source")
        url_ok(s["canonical_url"], s["kind"])
        need(day(s["published_at"]) <= a.date() and s["metadata_basis"] in ("publisher_catalogue", "approved_index_metadata")
             and s["redirect_status"] == "canonical_metadata_no_redirect", "invalid_source")
        self.overlap(st, r, s["canonical_url"])
        return r

    def check_admit(self, st, obj, now):
        r = self.envelope(obj)
        exact(r, CAND_FIELDS)
        need(r["kind"] == "candidate_admission" and self.active(st, now) and
             r["authorization_id"] == st["authorization"]["authorization_id"] and
             r["activation_nonce"] == st["authorization"]["nonce"] and r["policy_sha256"] == self.hashes["policy_sha256"], "authorization_mismatch")
        need(is_id(r["candidate_id"], NEW_CANDIDATE) and is_hex(r["screen_token"]), "invalid_id")
        token = r["screen_token"]
        need(token in st["screens"], "screen_required")
        need(token not in st["consumed"], "screen_consumed")
        screen = st["screens"][token]
        need(screen["authorization_id"] == r["authorization_id"], "authorization_mismatch")
        reviewed = stamp(r["reviewed_at"])
        need(stamp(screen["reviewed_at"]) <= reviewed <= now < stamp(screen["expires_at"]), "stale_review")
        scope_valid(r["scope"])
        need(canonical(r["scope"]) == canonical(screen["scope"]) and
             r["candidate_id"] == screen["candidate_id"] and r["family"] == screen["family"], "screen_scope_mismatch")
        rule_valid(r["rule"], r["family"], r["scope"])
        need(r["rule"]["kind"] == screen["rule_kind"], "screen_scope_mismatch")
        exact_value(r["evidence"], ADMIT_EVIDENCE, "evidence_not_closed")
        self.overlap(st, r, screen["source"]["canonical_url"], own_candidate=token)
        return r, screen, projection(r, screen)

    def empty(self):
        return {"seq": 0, "head": ZERO, "last": None, "authorization": None, "paused": True,
                "auth_ids": set(), "auth_nonces": set(), "screens": {}, "review_ids": set(),
                "consumed": set(), "admitted": {}, "quarantine": 0}

    def apply(self, st, event):
        exact(event, {"seq", "at", "kind", "payload", "prev_sha256", "sha256"}, "chain_invalid")
        content = {k: v for k, v in event.items() if k != "sha256"}
        need(type(event["seq"]) is int and event["seq"] == st["seq"] + 1 and event["prev_sha256"] == st["head"] and
             event["sha256"] == sha(canonical(content)), "chain_invalid")
        now = stamp(event["at"])
        need(st["last"] is None or now >= st["last"], "chain_invalid")
        kind, payload = event["kind"], event["payload"]
        if kind == "activation":
            r = self.check_activation(st, payload, now)
            st["authorization"], st["paused"] = r, False
            st["auth_ids"].add(r["authorization_id"])
            st["auth_nonces"].add(r["nonce"])
        elif kind == "pause":
            exact_value(payload, {"reason": "local_safe_pause"}, "chain_invalid")
            need(self.active(st, now), "chain_invalid")
            st["paused"] = True
        elif kind == "screen":
            r = self.check_screen(st, payload, now)
            st["screens"][event["sha256"]] = r
            st["review_ids"].add(r["review_id"])
        elif kind == "admission":
            exact(payload, {"envelope", "projection"}, "chain_invalid")
            r, _, expected = self.check_admit(st, payload["envelope"], now)
            exact_value(payload["projection"], expected, "chain_invalid")
            st["consumed"].add(r["screen_token"])
            st["admitted"][r["candidate_id"]] = expected
        elif kind == "quarantine":
            exact(payload, {"stage", "reason", "input_sha256", "digest_basis"}, "chain_invalid")
            need(self.active(st, now) and payload["stage"] in ("prescreen", "admit") and payload["reason"] in REASONS
                 and is_hex(payload["input_sha256"]) and payload["digest_basis"] in ("complete_input", "bounded_prefix"),
                 "chain_invalid")
            st["quarantine"] += 1
        else:
            raise Refused("chain_invalid")
        st["seq"], st["head"], st["last"] = event["seq"], event["sha256"], now

    def load(self):
        data = read_file(self.path)
        st = self.empty()
        need(not data or data.endswith(b"\n"), "chain_invalid")
        rows = data.splitlines()
        need(len(rows) <= MAX_RECORDS, "chain_invalid")
        for raw in rows:
            row = parse(raw)
            need(raw == canonical(row), "chain_invalid")
            self.apply(st, row)
        return st

    def append(self, st, kind, payload, now):
        need(st["seq"] < MAX_RECORDS, "queue_full")
        event = {"seq": st["seq"] + 1, "at": iso(now), "kind": kind, "payload": payload, "prev_sha256": st["head"]}
        event["sha256"] = sha(canonical(event))
        line = canonical(event) + b"\n"
        need(len(line) <= MAX_INPUT and self.path.stat().st_size + len(line) <= MAX_LOG, "queue_full")
        self.apply(st, event)
        fd = regular(self.path, write=True)
        try:
            # Exclusive lock covers verification and the single append; never truncate.
            need(os.write(fd, line) == len(line), "append_incomplete")
            os.fsync(fd)
        finally:
            os.close(fd)
        return event["sha256"]

    def status(self, st, now):
        auth = st["authorization"]
        return {"valid": True, "queue_id": self.policy["queue_id"], "deployment_id": self.policy["deployment_id"], "mode": "metadata_only",
                "authorization": "active" if self.active(st, now) else "paused",
                "authorization_record_present": auth is not None,
                "authorization_id": auth["authorization_id"] if auth else None,
                "authorization_expires_at": auth["expires_at"] if auth else None,
                "trust_anchor_provisioned": self.key is not None,
                "trust_anchor_sha256": sha(canonical(self.key)) if self.key else None,
                "release_seal_sha256": self.policy["release_seal_sha256"], **self.hashes,
                "queue_head_sha256": st["head"], "event_count": st["seq"],
                "screened_count": len(st["screens"]), "admitted_count": len(st["admitted"]),
                "quarantine_count": st["quarantine"], "historical_ideas_count": 39, "historical_dot_ids_count": 38,
                "real_data_access": False, "network_access": False, "execution_access": False, "canonical_import": False,
                "scouting_performed_by_queue": False}

    def command(self, action, reader=None, now=None, expected_head=None):
        now = now or now_utc()
        mutating = action in ("activate", "pause", "prescreen", "admit")
        with self.locked(mutating):
            st = self.load()
            if expected_head is not None:
                need(is_hex(expected_head) and expected_head == st["head"], "head_mismatch")
            if action in ("status", "verify"):
                return self.status(st, now)
            previous_head = st["head"]
            def result_receipt(result):
                return {**result, "previous_queue_head_sha256": previous_head, "queue_head_sha256": st["head"],
                        "event_count": st["seq"]}
            if action == "activate":
                need(self.key is not None and not self.active(st, now), "activation_not_available")
                obj = parse(reader())
                self.check_activation(st, obj, now)
                self.append(st, "activation", obj, now)
                return result_receipt(self.status(st, now))
            if action == "pause":
                if self.active(st, now):
                    self.append(st, "pause", {"reason": "local_safe_pause"}, now)
                return result_receipt(self.status(st, now))
            need(self.active(st, now), "paused")
            if action == "project":
                need(st["admitted"], "queue_empty")
                return {"schema_version": "1.1", "submitted_by": "openai-dot",
                        "batch_id": "discovery-v4-" + st["head"][:24],
                        # Every successfully pre-screened candidate is counted conservatively,
                        # even if deferred before admission. No old registry rows are rewritten.
                        "total_collected": 38 + len({r["candidate_id"] for r in st["screens"].values()}),
                        "hypotheses": list(st["admitted"].values())}
            need(action in ("prescreen", "admit"), "unknown_command")
            raw = reader()
            try:
                obj = parse(raw)
                if action == "prescreen":
                    self.check_screen(st, obj, now)
                    token = self.append(st, "screen", obj, now)
                    return result_receipt({"valid": True, "status": "metadata_prescreened", "screen_token": token,
                                    "no_content_viewed_by_queue": True})
                _, _, output = self.check_admit(st, obj, now)
                receipt = self.append(st, "admission", {"envelope": obj, "projection": output}, now)
                return result_receipt({"valid": True, "status": "deferred_candidate", "receipt_sha256": receipt,
                                       "canonical_import": False, "execution_access": False})
            except Refused as exc:
                if exc.code not in REASONS:
                    raise
                self.append(st, "quarantine", {"stage": action, "reason": exc.code, "input_sha256": sha(raw),
                                              "digest_basis": "bounded_prefix" if len(raw) > MAX_INPUT else "complete_input"}, now)
                return result_receipt({"valid": False, "status": "quarantined", "reason": exc.code})


def read_stdin():
    return sys.stdin.buffer.read(MAX_INPUT + 1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("status", "verify", "activate", "pause", "prescreen", "admit", "project"))
    parser.add_argument("--expect-head", help="Externally anchored SHA-256 of the required chain head.")
    args = parser.parse_args()
    try:
        result = Queue().command(args.action, reader=read_stdin, expected_head=args.expect_head)
        print(canonical(result).decode("ascii"))
        return 0 if result.get("valid", True) else 2
    except Refused as exc:
        print(canonical({"valid": False, "status": "refused", "reason": exc.code}).decode("ascii"))
        return 2
    except (OSError, ValueError, TypeError, KeyError, RecursionError):
        # Never echo untrusted input, an arbitrary path, stack or source text.
        print('{"valid":false,"status":"refused","reason":"integrity_or_io_failure"}')
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

