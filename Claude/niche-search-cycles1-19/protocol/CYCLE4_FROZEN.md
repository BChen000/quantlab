# Independent alpha search, cycle 4 frozen protocol
Written 2026-12-27 after cycles 1-3 were scored. Reason: single-company tests here can only detect a correlation of about 0.2 to 0.4. Cycle 4 repeats family B, unchanged, on a new and wider group so that an effect near 0.05 to 0.08 could be seen. These extra companies are a statistical sample, not trade candidates.

Group. Device makers in the price panel with a current SEC ticker entry, at least three years of prices before 2023 and median daily dollar volume of $40M or less, excluding the five of cycle 1. FDA search names in brackets:
ATEC alphatec; ANIK anika; INSP inspire medical; IRTC irhythm; SIBN si-bone; IRIX iridex; UTMD utah medical; OFIX orthofix; ICUI icu medical; MMSI merit medical; CNMD conmed; ANGO angiodynamics; AORT cryolife; ATRC atricure; AXGN axogen; GMED globus medical; HAE haemonetics; IART integra lifesciences; INGN inogen; KIDS orthopediatrics; LIVN livanova, cyberonics; MDXG mimedx; OSUR orasure; PEN penumbra; PODD insulet; SENS senseonics; TMDX transmedics; XTNT xtant, bacterin; ESTA establishment labs; SRTS sensus healthcare; STXS stereotaxis; STIM neuronetics; CTSO cytosorbents; DXCM dexcom; PLSE pulse biosciences; TCMD tactile systems; TELA tela bio; RCEL avita medical; NUWE sunshine heart, chf solutions, nuwellis; ECOR electrocore; APYX bovie, apyx; KRMD repro-med, koru; CLPT mri interventions, clearpoint; MYO myomo; DCTH delcath; ELMD electromed; LFWD rewalk; INFU infusystem.
Names that never meet the launch rule drop out by themselves.

Signal, launch rule, window and availability: exactly family B.
Direction: + (the sign of family B's revenue result).
Primary return test: each quarter with at least 8 names, Spearman correlation across names between s and the 30-day excess return; the mean over quarters is tested with a one-sided permutation of s within each quarter (10,000 draws).
Primary business test: pooled within-company Spearman with the change in revenue growth, one-sided, as in cycle 1.
Reported with it: top third minus bottom third per quarter, and top third net of 1% cost against holding every name in the group; both halves.
