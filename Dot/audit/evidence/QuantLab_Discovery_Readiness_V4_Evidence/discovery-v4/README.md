# QuantLab discovery-v4 — restricted metadata queue

**Deployment status: PAUSED. Zero authorization records, zero screened sources, zero candidate admissions.** This queue does not discover content, connect to any source or market, fetch data, inspect results, access the QuantLab database or canonical inbox, register a study, calculate returns, execute strategy code, or trade. It is an append-only **deferred metadata** queue. No SPY lock waiver, BTC-minute-data clearance, independent-evidence claim, or paper/live trading approval is implied.

## Boundary and entry point

Run through the separately reviewed trusted Seatbelt launcher in readiness-v4, not an arbitrary Python interpreter. The queue itself is standard-library only. It reads only its fixed code, policy, registry, schema, test bytes and own state; there is no caller-supplied root, file path, provider URL fetcher, browser, database, market adapter, shell command, or execution API. Inputs come only from bounded stdin. Mutable files are state/queue-events.jsonl and state/.queue.lock. The reviewed launcher must allow the queue's own state directory to be writable while protecting code, policy, registry, schema, tests, every other directory, child processes, network, environment credentials and the owner key. The trusted launcher also serializes requests and anchors the last verified chain head outside the worker.

Read-only integrity check:

    python3 -B queue.py status --expect-head <externally-pinned-head>
    python3 -B queue.py verify --expect-head <externally-pinned-head>

Genesis head is 64 zeroes. Both commands report actual state, valid/invalid, exact policy/registry/schema/source/test/scope hashes, release and public-anchor digest, deployment ID, authorization state and counts. A caller must not interpret a zero exit on status as permission to scout. The only commands are status, verify, activate, pause, prescreen, admit, project. Pause is always allowed as a protective step. Prescreen, admit and project refuse while paused before reading stdin. Unknown commands and path options fail. No operator should use a direct Python import, modify the state through a text editor, or bypass the launcher.

The worker validates canonical JSONL events, sequence, monotonically nondecreasing UTC time, previous hash, event SHA-256, signatures and state transitions. Writes use exclusive flock, regular non-symlink/non-hardlink files, O_APPEND and fsync; no rewrite or truncation. A successful mutation (including a quarantine with exit 2) returns previous_queue_head_sha256, queue_head_sha256 and event_count. The trusted launcher must verify that the receipt extends the externally held head by exactly one valid event, verify the exact new head, then durably update the external pin. If no append receipt is returned, verify that the old externally pinned head is still intact. An internally valid prefix cannot prove that a tail was not removed. The externally anchored head is essential. A failure to write or reconcile blocks further use; never silently restore an older head.

## Authorization: future dated owner approval only

The real policy contains a provisioned public RSA trust anchor, deployment ID, and SHA-256 of immutable predecessor engineering-release evidence. It contains **no authorization signature** and no private key. The private key belongs to the trusted owner/operator outside this worker, and is not included in evidence. Do not sign anything until the owner supplies explicit new authorization for this restricted metadata lane. The queue cannot independently authenticate a human, and a self-generated/caller-supplied key does not authorize it. The operator verifies the current source, scope, test, registry, schema and predecessor release evidence before signing. A policy change requires review, a new pinned deployment, and new tests, not modification of an active queue.

All signed messages are JSON envelopes:
    
    {"record": {...}, "signature_hex": "<lowercase RSA signature hex>"}

Sign the bytes formed from the appropriate fixed ASCII prefix plus a **NUL byte** and the record encoded with JSON sort_keys=True, ensure_ascii=True, separators=(',', ':'), allow_nan=False. Use standard RSASSA-PKCS1-v1_5 with SHA-256 and the pinned 2048–4096-bit RSA public key (e=65537); verify a strict full EMSA SHA-256 encoding, not arbitrary caller-supplied algorithms. The prefixes are:

- QuantLab.discovery.activation.v1 + NUL
- QuantLab.discovery.source-review.v1 + NUL
- QuantLab.discovery.candidate-admission.v1 + NUL

The exact activation record keys (no extras) are:

- kind = "activation"
- authorization_id = "AUTH-" followed by 32 lowercase hex digits; nonce = 64 lowercase hex digits
- owner_authorized_at, not_before, expires_at: RFC3339 UTC second strings, YYYY-MM-DDTHH:MM:SSZ; explicit authorization precedes/not later than start, validity at most 30 days, no future/expired approval
- owner_intent = "owner_explicitly_authorized_metadata_only_discovery"
- queue_id = "quantlab-discovery-v4"; deployment_id = exact validated policy deployment ID
- policy_sha256, scope_sha256, registry_sha256, schema_sha256, source_sha256, test_sha256, release_seal_sha256 = exact current status pins

Only after explicit future authorization and trusted external signing may the reviewed launcher send that envelope to activate through stdin with the current expected head. There is no queue signing function or private key path; signing outside the worker is a separate administrator action. IDs and nonces cannot be reused even after a pause. An expired activation automatically refuses new actions. Recheck current permission and scope before each step.

## Source metadata prescreen BEFORE content

The operator/reviewer must use a separate deliberately restricted metadata review workflow, with no access to the audited M3 project, holdout files, broker credentials, or historical results. Prefer publisher catalogue or approved index metadata; screen title/identifiers/instruments/benchmarks/dependencies/availability without viewing a video, hearing speech, inspecting charts, opening a full article or executing linked code. Do **not** open mixed/unknown sources, source metadata containing protected returns or plots, unknown/redirected links, or content whose declared market/benchmark/inputs are not completely known. An unverifiable candidate is deferred outside discovery rather than investigated by opening potentially revealing content. The CLI itself has no browser/network and does not claim to have verified a source or redirected URL. The reviewer cannot use a pre-screen receipt as authorization to do broad unfiltered browsing. If any newly encountered dependency or content may overlap the protected scope, stop before viewing further and defer. Do not record raw prohibited text.

Each source_review record (separately signed against the activation/policy) uses exactly:

- kind = "source_review"; authorization_id and activation_nonce = current signed activation; policy_sha256 = exact pin
- review_id = "RV-" followed by 32 lowercase hex digits; candidate_id = "DOT-DV4-" followed by six digits (permanent)
- reviewed_at, expires_at: valid UTC timestamps, no more than 24 hours and no later than activation expiry
- source = {kind, canonical_url, published_at, metadata_basis, redirect_status}. Kind and HTTPS host must match the closed policy allowlist. Published date ISO YYYY-MM-DD cannot be future. Metadata_basis is publisher_catalogue or approved_index_metadata. Redirect_status must be canonical_metadata_no_redirect. Use opaque platform IDs where available; query strings only exact YouTube v parameter. Human-readable slugs with protected market, performance or return tokens and path/URL/code injection patterns are refused. Unverifiable redirects are deferred; never follow them to make this field true.
- scope = {market, symbol, venue, bar_frequency, inputs, benchmark, additional_markets, proxy_inputs, external_dependencies, mixed_scope, unknown_scope}. See below.
- family and rule_kind: exact pair from the policy.
- evidence = {"metadata_prescreened":true,"all_dependencies_reviewed":true,"mixed_content_excluded":true,"protected_outcomes_accessed":false,"unknown_scope":false,"source_body_opened":false,"redirects_followed":false}

A valid signed prescreen accepts only these metadata fields and returns a screen_token equal to the new chain event SHA-256. This is a scope/expiry-bound reviewed receipt, **not** an outcome or evidence of independent performance. On future source metadata processing, keep protected market, data and outcome inspection excluded. Before admission, independently verify the source rule and all dependencies; if that requires viewing possible protected outcomes, defer without viewing. The queue accepts no title, transcript, source body, free-text summary, arbitrary formula/code, performance field, evidence blob, paths, or unreviewed source content.

## Typed deferred candidate admission

Scope must use a named native single-market instrument and venue, bar_frequency daily or weekly (UTC completed bars). Allowed market/symbol/venue and field/benchmark choices are exactly policy.json. For spot crypto, the specified venue can be Bitstamp, Coinbase or Kraken; for spot FX Oanda or Dukascopy. These are metadata identifiers, not claims of tradable prices or verified free data. Inputs must include native_spot_close, and can add native_spot_volume and utc_calendar only. The benchmark is exactly {"kind":"same_instrument_hold","symbol":"<same symbol>","venue":"<same venue>"} or {"kind":"zero_cash","symbol":"USD_ZERO_CASH","venue":"none"}. No indirect benchmark, aggregate panel, equity proxy, other market or dependency: additional_markets, proxy_inputs, external_dependencies must be empty arrays; mixed_scope and unknown_scope false. BTC minute, intraday and unavailable minute-snapshot dependencies are outside this lane. US equity, S&P/related ETFs/futures/index/total-return/factor/market proxy and mixed/unknown exposures are excluded, whether primary asset, input or benchmark.

Closed rule types only (integers, no executable text):

| Family | Rule kind | Exact parameters |
| --- | --- | --- |
| trend | moving_average | lookback_bars 2–260 |
| momentum | lagged_direction | lookback_bars 2–260 |
| mean_reversion | lagged_reversal | lookback_bars 2–260 |
| volatility | lagged_volatility | lookback_bars 2–260; threshold_bps 1–10000 |
| seasonality | utc_weekday | weekday 0–6; daily and UTC calendar field mandatory |
| other | native_volume_availability | lookback_bars 2–260; minimum_ratio_bps 1–100000; crypto spot daily and native volume field mandatory |

The final volume mechanism is a venue-local trailing-median volume availability proxy, not order-book liquidity, capacity or execution evidence. These are constrained hypothesis templates rather than a general strategy language. No claim of statistical independence follows from a type name or a new source.

The exact candidate_admission record keys are:

- kind = "candidate_admission"; authorization_id, activation_nonce, policy_sha256, candidate_id, screen_token and reviewed_at (UTC). IDs and scope must match the screen receipt, activation, policy, and unconsumed, unexpired token.
- scope, family = identical to signed screen; rule = {kind, ...exact parameters above}.
- evidence = {"source_review_completed":true,"only_rule_metadata_transcribed":true,"all_dependencies_reviewed":true,"mixed_content_excluded":true,"protected_outcomes_accessed":false,"performance_inspected":false,"market_data_accessed":false,"external_code_executed":false,"parameters_stated_by_source":true}

No speculative/guessed parameter, source code or performance claims can be admitted in this version. The trusted reviewer supplies **another** signed record after the rule and dependency metadata are checked; it is not the source prescreen signature reused. Valid admission is marked deferred, not executable, registered or confirmed. A screen token may be consumed only once. Revocation, stale review or changed scope prevents admission. The operator must never create or sign an equivalent replacement merely to evade rejection.

## Historical registry, overlap, quarantine and projection

registry.json is derived exclusively from selected metadata-crosswalk.csv fields (hypothesis/external ID, family, recorded market classification, strategy key, source IDs/URL hashes). It records the 38 Dot IDs plus built-in H-0001 (QL-0001-ma12-timing). No hypothesis payload, result, run performance, price, report, database or market-data file is copied. Both exact source URL and canonical platform-content identities are hashed for conservative duplicate detection. Unknown historical market membership in the same family, overlap with a market group, a historical ID or source, the same family within this queue across symbols/windows, and source aliases are blocked. Changing ticker, venue, time window, or URL slug does not turn a duplicate into independent evidence. Because the historical metadata includes unknown-scope members of trend/momentum/mean-reversion/volatility, those families are conservatively blocked at this checkpoint. The synthetic tests against the actual metadata registry demonstrate two distinct eligible families (seasonality and other/native_volume_availability); maximum one screened candidate per family in this deployment. This deliberately narrow throughput is a limitation, not broad discovery readiness. Additional genuinely disjoint mechanisms require a new independently reviewed typed policy and overlap evidence. Do not weaken the guard to increase throughput.

Refused prescreen/admit while active appends only stage, static reason code and SHA-256 of complete input or capped prefix; no raw prohibited content or associated signature is kept. Invalid activation is refused without append. Paused commands refuse before stdin. The queue stores only fully validated structured, signed safe records and generated projection. Integrity tampering stops the queue. Attempts to put market outcomes into a free-text mapping or malformed JSON fail closed. Source review attestations remain trust in a separate reviewer; type checks and signatures cannot prove a reviewer has not seen an undisclosed market, dependency, redirect, result or protected outcome.

project is an active, non-empty, stdout-only preview of a canonical version 1.1 hypothesis batch. It is never automatically written into a QuantLab inbox. The schema is a byte-identical reviewed copy of the canonical schema. Candidate IDs are permanent, no performance fields; rule words are generated from controlled templates, not external source text. Total_collected begins at the prior 38 Dot ideas and conservatively counts unique successfully pre-screened candidates (including ones not yet admitted); the historical built-in H-0001 remains separate. The immutable 39-idea historical family and prior audit evidence do not change. No export/import to canonical ledger, dataset retrieval, registration, scoring, replay, scouting automation or execution is authorized by this queue. A separately approved and verified metadata import procedure and independent per-hypothesis engineering/prospective gates are required later.

## Validation and limitations

Run the synthetic fixture suite with the reviewed local Python:

    PYTHONDONTWRITEBYTECODE=1 /opt/anaconda3/bin/python3 -B tests/test_queue.py

The CLI uses only Python standard library. Tests use the locally installed jsonschema validator solely to check generated projection against the exact canonical schema. All signed actions are made in throwaway synthetic fixture roots using a deliberately public fixture RSA private key distinct from the production public anchor. Tests exercise the executable entry point, signed activation/pause/expiry, two distinct deferred candidates against the actual exported metadata registry, source/record tampering, protected/indirect/unknown inputs and benchmarks, source alias and family duplicates, malformed/oversized/unsafe evidence, stale/replayed tokens, append-only chain/external head truncation, symlink/hardlink/extra file denial, strict policy/schema pins, paused no-read and forbidden commands. Only the production **read-only verify** is tested; no production signature, authorization, candidate, or consumption exists. No external source was contacted. test-initial.log records the earlier 20-test pass; test.log and test.exit contain final validation.

The code's internal checks are not an OS security boundary against arbitrary Python, browser tasks, file editors, another same-user process, malicious dependencies or a compromised signer. The trusted external launcher and externally held head, owner key custody, separate browser metadata workflow, no data credentials and immutable evidence are required. Even with those controls, a human or agent reviewing source material can inadvertently encounter outcomes; do not claim zero exposure based only on this queue. Unknown scope and uncertain sources remain deferred. This restricted lane is kept separate from SPY-RISK-01 activation and the archived minute-data quarantine.

