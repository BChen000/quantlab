from datetime import date
import pytest
from quantlab.audit_safety import check_asset_window
from quantlab.data.providers import DataError
from quantlab.data.store import fetch, restore
from quantlab.risk_study import risk_verdict
from quantlab.experiment import execution_track


def test_seal_blocks_missing_download_and_quarantined_asset(lab):
    paths, con = lab["paths"], lab["con"]
    (paths.root / ".quantlab-audit-sealed").touch()
    with pytest.raises(DataError, match="external data fetch is disabled"):
        fetch(con, paths, "lean", "SYN")
    with pytest.raises(DataError, match="automatic download is disabled"):
        restore(con, paths, "a"*64)
    check_asset_window(paths, {"symbol":"SPY","last_date":"2021-03-31"})
    with pytest.raises(RuntimeError, match="quarantined dates"):
        check_asset_window(paths, {"symbol":"SPY","last_date":"2021-04-01"})
    with pytest.raises(RuntimeError, match="quarantined dates"):
        check_asset_window(paths, {"symbol":"US","last_date":"2026-10-31"})


def test_risk_protocol_invalid_before_estimates_and_strict_bounds():
    assert risk_verdict(None,None,None,None,False,"late decision") == {"verdict":"ungradable","reason":"late decision"}
    assert risk_verdict(None,.01,.06,.01,True)["verdict"] == "ungradable"
    assert risk_verdict(.049,-.01,.06,.01,True)["verdict"] == "miss"
    assert risk_verdict(.06,-.01,.05,.001,True)["verdict"] == "inconclusive"
    assert risk_verdict(.06,-.01,.050001,-.014999,True)["verdict"] == "supports the risk objective"


def test_unverifiable_daily_bitstamp_is_reference_only():
    spec = {"data":{"asset":{"provider":"bitstamp_pinned","symbol":"BTCUSD"}},"execution":{"fill":"next_open"}}
    track, why = execution_track(spec, {})
    assert track == "reference" and "freshness" in why
    spec["data"]["minutes"]={"provider":"bitstamp_minutes_pinned","symbol":"BTCUSD"}
    assert execution_track(spec,{})[0] == "executable"


def test_sealed_market_replay_reads_cash_columns_only(lab, monkeypatch):
    import hashlib, json
    import pandas as pd
    from quantlab.data.store import build_market
    con, paths = lab["con"], lab["paths"]
    asset = fetch(con, paths, "lean", "SYN")
    cash = fetch(con, paths, "french_pinned", "US")
    target = paths.snapshots / f"{cash}.parquet"
    pin = hashlib.sha256(target.read_bytes()).hexdigest()
    asset_pin = hashlib.sha256((paths.snapshots/f"{asset}.parquet").read_bytes()).hexdigest()
    (paths.root / ".quantlab-audit-sealed").write_text(json.dumps({
        "snapshot_file_sha256":{cash:pin,asset:asset_pin},
        "allowed_asset_snapshot_sha256":[asset],"cash_only_snapshot_sha256":[cash]}))
    original = pd.read_parquet
    observed = []
    def read(path, *args, **kwargs):
        if path == target:
            observed.append(kwargs.get("columns"))
        return original(path, *args, **kwargs)
    monkeypatch.setattr(pd, "read_parquet", read)
    result, _ = build_market(con, paths, asset, cash)
    assert result.rows > 0
    assert observed == [["date", "bill"]]


def test_sealed_snapshot_roles_and_tamper_rejected_before_parquet_decode(lab, monkeypatch):
    import hashlib, json
    import pandas as pd
    from quantlab.audit_safety import AuditSealError
    from quantlab.data.store import load
    from quantlab.experiment import register, ExperimentError
    con, paths = lab["con"], lab["paths"]
    price = fetch(con, paths, "lean", "SYN")
    cash = fetch(con, paths, "french_pinned", "US")
    def sha(d):
        return hashlib.sha256((paths.snapshots/f"{d}.parquet").read_bytes()).hexdigest()
    marker = paths.root / ".quantlab-audit-sealed"
    marker.write_text(json.dumps({"snapshot_file_sha256":{cash:sha(cash),price:sha(price)},
                                  "allowed_asset_snapshot_sha256":[price],"cash_only_snapshot_sha256":[cash]}))
    called=[]
    def unexpected(*a,**kw): called.append(a); raise AssertionError("protected decode")
    monkeypatch.setattr(pd, "read_parquet", unexpected)
    with pytest.raises(AuditSealError,match="not permitted for asset"):
        load(paths,cash)
    with pytest.raises(AuditSealError,match="not permitted for asset"):
        load(paths,"0"*64)
    target=paths.snapshots/f"{price}.parquet"
    with target.open("ab") as f:f.write(b"tamper")
    with pytest.raises(AuditSealError,match="differs from its pinned bytes"):
        load(paths,price)
    with pytest.raises(ExperimentError,match="registration is disabled"):
        register(con,paths,{})
    assert not called
