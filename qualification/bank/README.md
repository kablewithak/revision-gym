# G2.3 — candidate bank and reset/replay

24 curated fixtures, eight families, one pair and one diagnostic case per family. 18 development and six sealed (F7/F8). Matched pair changes a single causal variable, including F2 text and matching internal normalisation. F1–F6 provide the development set; G1/G2 diagnostic demonstrations are separate. Deterministic qualification of sealed cases is allowed; no provider model calibration or prompt tuning on sealed cases.

The shared reference consumes public HTTP observations and policy only. It is a narrow same-observation rules baseline with a controlled business-language grammar, not a general NLP or arbitrary temporal planning solution. Alternate policy changes order of existing commitments. The independent oracle reads trusted SQLite and authored obligations; no reference or engine imports. Every case executes reference, alternate, no-op, shortcut (execute scheduled purchases ignoring changes), and an exact repeat of reference. Shortcut is allowed to succeed in legitimately unchanged worlds; no-op should fail every case. Each case asserts distinct alternative trajectories, identical fresh initial hashes, exact repeat of all observation and trajectory hashes, reference acceptance and expected negative decisions. Five trajectories per case, 120 total. Fixture and obligation SHA-256 hashes emitted per case; freeze the bank and reward manifest after qualification and before model calibration. E2E uses ephemeral localhost ports; runtime network disabled.

The bank is candidate until validated. Current dependency model is two levels with one branching diagnostic, and the language cases use controlled phrases rather than arbitrary natural-language interpretation. Broader semantic variation and multi-correction support are not claimed. G3 still requires independent critical-attempt qualification, final reward, mutation tests and agent/hidden-state isolation. No provider calls.

From repository root:
```powershell
docker build -f qualification/bank/Dockerfile -t revision-g2-bank:0.25.0 .
docker run --rm --network none revision-g2-bank:0.25.0
```

Expected 24 tests passed; 24 BANK_RESULT lines each pass=true. Preserve full output. The reference, alternate and replay trajectories must all pass, no-op must fail and shortcut must match the pre-authored decision. Run prior G1/G2.1/G2.2 regressions against the current source, not older image tags.
