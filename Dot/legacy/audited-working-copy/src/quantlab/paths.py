from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Paths:
    root: Path

    @property
    def db(self) -> Path:
        return self.root / "quantlab.db"

    @property
    def raw(self) -> Path:
        return self.root / "data" / "raw"

    @property
    def snapshots(self) -> Path:
        return self.root / "data" / "snapshots"

    @property
    def inbox(self) -> Path:
        return self.root / "inbox"

    @property
    def outbox(self) -> Path:
        return self.root / "outbox"

    @property
    def audits(self) -> Path:
        return self.root / "audits"

    @property
    def lock(self) -> Path:
        return self.root / ".quantlab.lock"

    @property
    def reviews(self) -> Path:
        return self.root / "reviews"

    @property
    def reports(self) -> Path:
        return self.root / "reports"

    @property
    def ledger(self) -> Path:
        return self.root / "ledger"

    def ensure(self) -> "Paths":
        for folder in (
            self.raw,
            self.snapshots,
            self.inbox / "accepted",
            self.inbox / "rejected",
            self.reviews / "accepted",
            self.reviews / "rejected",
            self.outbox,
            self.audits,
            self.reports,
            self.ledger,
        ):
            folder.mkdir(parents=True, exist_ok=True)
        return self


def find_root(start: Path | None = None) -> Path:
    override = os.environ.get("QUANTLAB_ROOT")
    if override:
        return Path(override).resolve()
    here = (start or Path.cwd()).resolve()
    for candidate in (here, *here.parents):
        marker = candidate / "pyproject.toml"
        if marker.exists() and 'name = "quantlab"' in marker.read_text(encoding="utf-8"):
            return candidate
    raise SystemExit("Run this inside the QuantLab folder, or set QUANTLAB_ROOT.")
