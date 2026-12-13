## Code Review Summary

Candidate manual-climate-override-repair-r8, revision r8; specification mode, repair pass. Inputs: `.omp/artifacts/...spec-r8.md` (sha supplied, not recomputed), ticket 01, delta-r8. Read-only; no lint/runtime.

### Dispositions
- CR7-N1 CLOSED — S:37 per-attribute last-observed; S:81 unseen-only re-diff, already-represented diffs never reset settle/last-edit, survives settle>periodic; S:76; S:95(g); AC8 S:154; OT11 S:101 oracle.
- CR7-N2 CLOSED — S:53 step (4) reads hold-active before any comfort climate write; safety never reads; S:55 agrees.
- CR7-N3 CLOSED — S:92 parity limited to exact-representable values plus coarse-rounding exception; S:98; AC14 S:160; OT12 S:101 covers both branches; no universal claim remains.
- CR7-N4 CLOSED — AC4 S:150 now "configured hold minutes (default 120m)" for committed and tentative.
- CR7-N5 CLOSED — S:52 pass iff exact payload or empty slot + same (k,r) snapshot, mismatch mirror/retry; OT1 S:101 ack-race and snapshot-mismatch rows; AC5 S:151.
- CR7-N6 CLOSED — AC16 S:162 now "Inspection:", matching its inspection method.

seq1-3 lineage: no regression found — H1 S:41/95(b), H3 S:54, H5 S:67, H6 S:83-89, H4-med S:50-52; CR2-N2 S:54, N3 S:40, N4 S:78, N5 S:37, N6 S:88, N7 S:64, N8 S:81, N9 S:55, N10 S:71, N11 S:75; CR3-N1 S:51-52/78, N2 S:81, N3 S:40-41/50, N4 S:58/61/63, N5 S:41/98, N6 S:84/101.

### By Severity
LOW: 2; CRITICAL/HIGH/MEDIUM: 0.

### Issues
[LOW][test-binding] AC8 evidence omits the CR7-N1 oracle
File: spec S:154; oracle S:101; AC2 S:148. Confidence HIGH.
Issue: AC8's Test line (OT5/7/8b/9 + OT4/OT9 variants + dispatcher negative) omits OT11, where the unseen-only no-reset oracle lives; OT11 is bound only to AC2. AC8's declared evidence cannot demonstrate the repaired invariant.
Fix: cite OT11 (CR7-N1 oracle) in AC8's Test line.

[LOW][traceability] Critic handoff/evidence are r5/r6-era
File: S:223-233, S:191-200; delta-r8 lists both "unchanged". Confidence HIGH.
Issue: S:223-233 says CR3-N1..N6 await review on r6 bytes, while S:138 records CR7-N1..N6 accepted and seq3 closed. Downstream Critic may treat closed items as open. Not an r8 regression; non-blocking.
Fix: refresh handoff/evidence next revision.

### Open Questions
- S:37 "valid return ... restarts settle timer" vs S:81 equal-last-observed "never resets settle": precedence for a periodically observed None-return is unstated.
- Carried R5: S:41/98 policy-intent-matched for indistinguishable coincidence remains a named R5 ambiguity (prior accepted remedy; not reopened).
- Inherited stale sections above; no behavioral consequence.

### Positive Observations
- Narrow, cross-section-consistent repair (design/status/AC/OT); each accepted finding gained a concrete clause or oracle.
- CR7-N1 closes the reset loop without blocking recovery of genuinely unseen changes.
- Coarse-rounding fail-safe explicitly bounded; no implementation, deployment, or proof claims.

### Limits
Supplied digest not recomputed; delta section hashes trusted; unchanged sections not re-derived; no lint/tests; HA Core not re-inspected this pass.

### Recommendation
APPROVE