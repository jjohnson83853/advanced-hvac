## Code Review Summary

**Candidate:** manual-climate-override-repair-r9 (revision r9) — specification mode, repair pass. Inputs: spec sha256 `ff5106…` and ticket 01. Read-only.

### Dispositions
- **C1 CLOSED** (HIGH). L37 separates per-attribute `avail` from last-valid L and blocks settle only for diff-set None; L38–39 defines RECOVERY precedence over unseen/duplicate filtering, restarting settle once, preserving last-edit iff returned==L, and exiting the diff set iff returned==B. Oracles: OT11 L105 (dropped-return), AC2 L152, AC8 L158.
- **C2 CLOSED** (HIGH). L50–58 makes the register script sole slot mutator in queued serial runs and the guard sole ack requester with execution-time exact-payload generation recheck; both queue orders and four crash bounds are specified; OT1 L105 covers interleaving in both orders plus pre-ack/post-ack crash; AC5 L155.
- **C3 CLOSED** (HIGH). R3 L8 requires corroboration; rules 0/1 L41–42 gate stand-down on a confirm ingested pre-settle within the original TTL; L43 defines confirm/orphan semantics; uncorroborated matches fall to rule 4 unattributed (L46); AD-28 L204; AC3 L153, OT1/OT3 L105. The CR3-N5 exception is removed, not renamed.
- **CR8-N1 CLOSED.** AC8 Test L158 now cites OT11.
- **CR8-N2 CLOSED.** Status L142, evidence L197/204–206 and critic L229–238 describe r9; AD-26 explicitly marked superseded (L202); no stale unresolved claims remain (L238).
- **Lineage:** no regression found. CR7-N1 L38/85, N2 L55, N3 L96, N4 L154, N5 L53, N6 L162 present; CR3 set present (N1 L53/83, N2 L85, N3 L41–42, N4 L60–67, N6 L89); only the intended CR3-N5 remedy supersession.

### By Severity
CRITICAL 0 · HIGH 0 · MEDIUM 0 · LOW 2.

### Issues
[LOW][test-binding] Two C2 crash bounds lack oracles.
File: spec L58, L105. Confidence HIGH.
Issue: bounds (ii) mid-ack-run and (iv) mid-fill-run are specified at L58, but the OT1 rows at L105 cover only (i) pre-ack and (iii) post-ack. AC5 L155's "crash oracles" cannot exercise two stated safe-degradation paths.
Fix: add explicit OT1 rows for both.

[LOW][test-binding] Orphan/pre-episode confirm timing unexercised.
File: spec L43, L57, L105. Confidence MEDIUM.
Issue: C3 relies on pre-episode confirm and orphan buffering for corroboration, but OT1 lists only corroborated/uncorroborated variants; no row asserts orphan-then-intent application or discard at TTL.
Fix: add an orphan-confirm OT1 row asserting buffered apply within TTL and discard after.

### Open Questions
- [LOW] Vacancy/None return (L75) vs recovery rules (L37–38) vs "first valid observation after … unavailable period establishes baseline" (L49): an `L!=B`, `avail=false`, no-episode return==L matches no explicit transition case, so a stale baseline could later enter an episode. Pre-existing, not an r9 regression; confidence LOW.
- delta-r9 `priorRevision` points at `.omp/plans/manual-climate-override-spec-r1.md`, not the r8 candidate artifact; likely harness convention, not assessed (delta outside the reviewed read-set).

### Positive Observations
- Narrow, cross-section-consistent repair: each accepted finding gained a normative clause and a planned oracle.
- Corroboration closes the R3/R5 ambiguity without claiming identity proof; attempt semantics and the false-hold cost are named.
- The serialization argument addresses the original cross-actor ack race in both queue orders, with bounded fail-safe crash losses.

### Limits
Supplied digest not recomputed; no lint/tests/runtime or HA Core re-inspection; unchanged sections not re-derived; delta consulted only for cross-check.

### Recommendation
APPROVE