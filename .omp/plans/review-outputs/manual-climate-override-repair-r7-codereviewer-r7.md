## Code Review Summary
Candidate manual-climate-override-repair-r6, rev r7; specification mode, repair pass. Inputs: spec-r7 (sha supplied, not recomputed), ticket 01, delta-r7. Read-only.

### Dispositions
CR3-N1 CLOSED — S:50/52/73/79/101/111/113: min/max config (YAML+UI+table), script-fill and snapshot read-back incl ack-race, >100 probe nonce, writer-detectable; AD-23.
CR3-N2 CLOSED — S:81 baseline re-diff + un-acked slot scan; S:98 ordering; AC8/T2/T6. Consequence defect CR7-N1.
CR3-N3 CLOSED — S:40/41 declared-at-baseline tolerance; S:50/53/92/95; AD-24; OT1/OT8.
CR3-N4 CLOSED — S:59 orthogonal tokens; S:61/63 expiry targets; S:64 result-ok-open; S:95(e)(f); AD-25.
CR3-N5 CLOSED (accepted remedy) — S:41 qualified consistency label; S:98 coincidence named; AD-26; R5 residual Open Question.
CR3-N6 CLOSED — S:84 disabled=unknown/never all-off; S:101 OT10; AD-27.
seq1/seq2 no regression — delta marks requirements/design/tasks/evidence/observability unchanged; CR2-N2/N4-N11 and seq1 H1/H3/H5/H6 mechanisms present. r7 AC changes confined to AC4/6/10-14/16.

### Issues
[HIGH][correctness] Periodic re-diff resets settle without new change — S:81 (S:31 settle 5-120; S:36 diff/baseline). ID CR7-N1. Confidence HIGH.
Clause re-diffs "vs current known-valid baseline ... updates last-edit, resets settle" even with an episode open. Current still differs from episode-start baseline, so every periodic re-joins the same diff and resets settle. With settle > periodic (settle up to 120s, periodic 60s default) settle never completes: suppression persists, no committed deadline. Fix: compare to per-attribute last-observed (unseen changes only) or skip attributes already in the episode diff set; never reset settle/last-edit for represented diffs.

[MEDIUM][contract] Writer order bypasses hold check — S:53 vs S:55. ID CR7-N2. Confidence HIGH. Step (4) "calls climate service and, comfort, reads hold-active" contradicts S:55 "read hold-active, write only if off". Fix: read first; comfort writes only if off; safety never reads.

[MEDIUM][spec] AC14 parity overclaims — S:160 vs S:92/98. ID CR7-N3. Confidence HIGH. AC14 demands identical C/F outcomes; S:92/98 admit coarse-intermediate rounding -> unattributed fail-safe. OT12 (OT2/OT4 only) cannot prove parity. Fix: qualify to exact-representable scenarios; add exception/oracle.

[LOW][test-adequacy] CR3-N1 ack-race untested — S:52/101/225. ID CR7-N5. Confidence HIGH. Matrix has exact-fill/max100 rows only; empty-slot+snapshot(k,r) pass and snapshot-mismatch retry lack oracles. Fix: add OT1 rows.

[LOW][wording] AC4 +120m not default-qualified (S:150 vs S:31); AC16 says "Test:" for inspection (S:162). IDs CR7-N4/N6. Confidence HIGH.

### Open Questions
[R5, LOW] CR3-N5 coincidence stands down and persists "policy-intent-matched" (S:41/98), though ticket R5 requires ambiguous => unattributed, never policy. Accepted remedy; consider "intent-matched-unverified".

### Positive Observations
CR3-N1 is end-to-end (config, two read-backs, probe, oracle); CR3-N4 token orthogonality defines expiry/result targets; r7 stayed within declared AC scope; observability covers new paths.

### Limits
No lint/test/runtime; supplied sha not recomputed; delta hashes trusted; HA Core behavior from prior reviewer evidence only.

### Recommendation
REQUEST CHANGES