# BTC intraday passive replay v2 — synthetic-only, inactive

This independent isolated successor copies the reviewed v1 replay source byte for
byte. It neither changes v1/QuantLab/V4 nor supplies a market adapter or access
authorization. No market observations, orders, forecasts, profitability or
holdout returns are present. The 25 prior historical quarantines remain intact.

## Frozen synthetic assumptions and bounds

- One active **long-only buy parent** at a time. Post-only entry is at the best
  bid observed at decision, and must still be arrival best bid and not marketable
  after positive entry latency. Any other order form/side (including direct IOC,
  sell, passive exit, concurrent own orders) fails closed. This is an entry
  execution fixture, not a complete round-trip strategy or OMS. The separate
  v1 replay kernel supports standalone market sell, but integration of its sell
  path with v2 and a common event clock/ledger is **not** claimed.
- Arrival-visible displayed native bid depth forms full pessimistic queue ahead.
  Unknown cancellations remove nothing from ahead; all observed positive
  displayed depth changes go ahead. Only a unique, validated, strictly
  post-arrival (exchange lower bound) aggressive sell at the order price
  decreases ahead. Same-receipt and cancellation ties are conservative:
  cancellation at or before receipt wins. Prints before confirmed arrival,
  wrong aggressor/price, duplicates, touch-only and quote-price movement do not
  fill. No use of hidden liquidity or price-through fills. A disappearing level,
  reset snapshot, stale resting book, integrity fault or gap stops pending
  exposure conservatively. A snapshot during cancel-to-cross cancels as well.
- Timeout begins at arrival, cancellation is effective after positive
  cancellation latency, and crossing is delayed by cancel-response and fresh
  entry latency. Only residual parent quantity may cross; it uses original
  decision ask price band and v1 shared displayed-liquidity per-level cap.
  A manual cancellation may win if its effective arrival is no later than entry
  or crossing. A manual cancellation while resting disables fallback when it
  arrives. A manual cancellation while cross-pending that arrives after cross
  cannot prevent that fill. No fill on stale or unupdated native executable
  quotes. Timeout/cancellation decisions and outcomes are synthetic assumptions;
  there is no real OMS acknowledgment integration.
- Synthetic maker and taker fees are separate fixed ppm input assumptions,
  rounded up independently each execution, not historical/venue rates.
  Worst-case rounded fee cash reserve at entry, no leverage/borrowing; cross
  still obeys residual cash affordability. Native book scale inherits v1.
  Single active parent means no overlapping own passive orders or duplicated
  trade allocation; shared v1 IOC displayed-depth overlay persists across
  sequential timeout crosses. Trade flow and telemetry remain separate from
  available book. Partial fills, cancelled/unfilled residuals, terminal balance
  and indicative mark (not executable liquidation) reconcile with each parent.
  No strategy-facing account view while active or before final response.
- Synthetic sequence and hash validate only supplied fixture payloads. Actual
  native raw frames, checksum verification, loss detection, clock calibration,
  publication/receipt authenticity, latency distributions, size/fee/filter
  rules, amendments and queue positions need venue-specific independent proof.
  Cancellation model is pessimistic about priority and optimistic about no
  hidden ahead volume; a genuine conservative production lower bound cannot
  be claimed without order-level data or a justified uncertainty bound. A
  historical aggressive trade's available quantity does not prove our order
  would have participated. No queue/market-impact calibration, actual
  opportunity cost, sweep routing, marketable limits, passive exits, simultaneous
  own orders, position risk limits, shorting, perp or mixed-venue model exists.
  A delta following a trade clears v1 executable-quote quarantine; venue-specific
  consistency between prints and depth must be validated before real admission.
  In-memory journal and mask are test harness controls, not durable/tamper-proof
  evidence or a sandbox for untrusted strategy code.

## Reproduce on M3

From this directory, the focused tests and independent fixture run with
an empty environment and read-only Seatbelt profile denying network, process
fork/exec beyond Python, and arbitrary project/home reads and writes:

```sh
env -i HOME="$PWD" TMPDIR="$PWD" PATH=/usr/bin:/bin LANG=C /usr/bin/sandbox-exec -f fence.sb /opt/anaconda3/bin/python3.14 -B test_passive.py
env -i HOME="$PWD" TMPDIR="$PWD" PATH=/usr/bin:/bin LANG=C /usr/bin/sandbox-exec -f fence.sb /opt/anaconda3/bin/python3.14 -B independent_reference.py
/opt/anaconda3/bin/python3.14 -B mutations.py
```

Mutation orchestrator launches each deliberately defective source copy as a
fenced child in memory. Original source is never edited by the mutations.

17 focused adversarial tests passed; independent Fraction oracle matched
three fills / five lots, exact queue, maker/taker fees, cash, inventory, terminal
aggregate; 17/17 planted defects caught. No empirical grade, activation or
profitability inference is possible. Full independent production admission
and research protocol gates remain pending.
