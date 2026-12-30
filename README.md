# QuantLab — collaborative research repository

**[Open the AI trader website](https://bchen000.github.io/quantlab/)**: daily results, growth, strategies and trades. Fake money.

> **Newest first:** [Claude/LATEST.md](Claude/LATEST.md) for current results, [paper/](paper/) for the running paper-money test. The text below is the original snapshot README. Its "no paper orders" and "keep private" lines were changed by the owner on 2026-12-28. Real orders are still not allowed. Research, not financial advice.


**Snapshot: December 28, 2026 (ET). Research only. No candidate has qualified for Alpaca paper trading.**

This export combines the existing audited QuantLab 1.5 source, its original-code reference, Bitcoin intraday research through Stage 1 Cycle 6, the niche-equity research checkpoint through Cycle 19, prototype engines, test fixtures, independently supplied Claude audit material, provenance and approved protocol documents. Newer equity cycles are preserved as Page-derived research notes and tables; their local implementation artifacts have not been verified. The original project and all working evidence are still on the owner’s computer.

## Read first

1. [Current niche equity research, Cycles 1–19](Dot/context/niche_equities_cycles1_19.md) — hypothesis definitions, outcomes, timing, source links, exclusions and continuation.
2. [Canonical project checkpoint](Dot/context/canonical_checkpoint.md) — original audit, design decisions and active constraints; the niche report is newer.
3. [Research database](Dot/context/research_database.md) and [BTC Cycles 3–6](Dot/context/btc_stage1_cycles3_6.md).
4. [Audited source](Dot/legacy/audited-working-copy/README.md) — baseline engine (legacy audit commit bce2d126c09856c502ead7632ca033ee556d83e5).
5. [Historical independent reviews](Claude/) — unmerged comparative implementations and synthetic audit fixtures; not approved trading rules.

## Repository map

- Dot/legacy/audited-working-copy: source, tests, experiments, docs and tools from the audited staging snapshot; new research is not silently merged.
- Dot/legacy/original-1.5: reference source, tests, docs and prior configurations.
- Dot/audit: audit patches, evidence from prior user-visible review packages, release and data qualification metadata, SPY protocol and independent discovery checks.
- Dot/research: BTC prototype and exploratory research code, protocols, aggregate evidence and provenance.
- Dot/research/niche-equity: original local study source and selected verified business input tables, results and source hashes through Cycle 9. Later work is recorded in the Cycle 19 research checkpoint.
- Dot/context: full exported research Pages, including all documented failures and safeguards.
- Claude: independent code and research protocols, CALM verification and previous audit kit. Do not treat its published simulations as validation. Some inputs are intentionally omitted.

## How to use

Use a **private GitHub repository** and invite only your co-owner. Unzip this archive, upload the contents of the included folder, and commit this README and included .gitignore. Preserve this snapshot as a baseline. The repository is a research evidence export, not an installable full trading system. There are intentionally absent datasets, caches, ledgers and source archives. Tests or replay scripts depending on those inputs cannot be expected to pass unchanged. Historical audit manifests refer to the complete original authorized local evidence; SHA256SUMS.txt instead verifies this distribution. The original source may contain machine-specific paths.

For code review, begin with the audited engine and isolated synthetic fixtures; inspect scripts before executing them. Use an offline development environment. Do not run broad data-fetch scripts, access production secrets, use a broker, or run experiments against protected data. The earlier engineering test gate passed 454/460 with six intentional archive-dependent skips; this export is not a rerun or release certification.

## Non-negotiable research safeguards

- All 25 historical BTC runs affected by the missing exact minute snapshot remain quarantined. Neither a substitute dataset nor a re-registration is allowed.
- Standalone SPY study remains inactive; the holdout must not be decoded or used indirectly.
- Niche equity evidence through 2022 only. Preserve 2023–2026 holdout; documented incidental exposures require separate treatment. Keep CALM's previously scored rule frozen. Do not use post-hoc filtering to manufacture profitability.
- New exploratory BTC work requires separate data identities, legal acquisition/retention, realistic costs, chronological causal timing, and unseen confirmation. Legacy metadata-only discovery approval is not unrestricted execution permission.
- No brokerage account, connection, paper orders, live orders, purchases or external communications. A later paper trial requires a validated candidate and separate owner approval.
- Do not interpret any historical gross/net comparison as expected profit. Selection, missing outcomes, cost uncertainty, multiple testing and dependence remain material.

## Data and distribution

This is a filtered, collaborator-ready source/evidence export, not a full raw-data backup. Raw securities prices, quote/trade data, market-provider archives, government bulk downloads, database state, protected returns, private signing keys and credentials are deliberately excluded. Some acquisition metadata and historical manifests list those absent files so the work remains traceable. Raw source reports can be re-obtained only after verifying source and retention rights and using approved historical cutoffs. Claude's separate edge-search archive, raw/row-level result data and downloader scripts are not included wholesale; their relevant research and unresolved issues are documented in the checkpoint. EXPORT_EXCLUSIONS.txt documents filtered files from the staged evidence inventory.

No open-source license has been assigned here. Keep the repository private unless both owners separately review intellectual property and data/source rights. Do not upload the original quantlab-1.5.zip or the original local audit tree wholesale.
