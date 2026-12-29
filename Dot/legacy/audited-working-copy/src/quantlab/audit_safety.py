from __future__ import annotations

import hashlib
import json
import re
from typing import Any

from .paths import Paths
from .instruments import market_of


class AuditSealError(RuntimeError):
    pass


def sealed(paths: Paths) -> bool:
    return (paths.root / ".quantlab-audit-sealed").is_file()


def check_asset_window(paths: Paths, dataset: dict[str, Any]) -> None:
    if sealed(paths) and market_of(dataset["symbol"]) == "us_equities" and dataset["last_date"] > "2021-03-31":
        raise AuditSealError("Sealed audit: US equity price/return snapshot overlaps quarantined dates after March 2021.")


def check_snapshot_access(paths: Paths, digest: str, role: str) -> None:
    """Fail closed before decoding any snapshot in a sealed audit workspace."""
    if not sealed(paths):
        return
    try:
        manifest = json.loads((paths.root / ".quantlab-audit-sealed").read_text())
        pins = manifest["snapshot_file_sha256"]
        asset = set(manifest["allowed_asset_snapshot_sha256"])
        cash = set(manifest["cash_only_snapshot_sha256"])
        if (asset & cash or set(pins) != asset | cash or
            any(not re.fullmatch(r"[0-9a-f]{64}",k) or not re.fullmatch(r"[0-9a-f]{64}",v)
                for k,v in pins.items())):
            raise ValueError("roles must partition exact valid byte pins")
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise AuditSealError("Sealed audit: malformed or incomplete snapshot role manifest.") from error
    if role not in ("asset", "cash"):
        raise AuditSealError("Sealed audit: unrecognized snapshot access role.")
    if digest not in (asset if role == "asset" else cash):
        raise AuditSealError(f"Sealed audit: {digest[:12]} is not permitted for {role} decoding.")
    target = paths.snapshots / f"{digest}.parquet"
    if not target.is_file() or target.is_symlink():
        raise AuditSealError(f"Sealed audit: snapshot {digest[:12]} missing or not a regular file.")
    h = hashlib.sha256()
    with target.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    if h.hexdigest() != pins[digest]:
        raise AuditSealError(f"Sealed audit: snapshot {digest[:12]} differs from its pinned bytes.")
