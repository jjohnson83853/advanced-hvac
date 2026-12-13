### Verdict
REVISE

Spec ID: manual-climate-override-repair-r8
Revision: r8
Findings by ID: C1, C2, C3

References below use **S** = `.omp/artifacts/manual-climate-override-repair-r7-spec-r8.md`.

**C1 — MAJOR: None-return recovery contradicts unseen-only filtering.**  
S:37 requires a diff-set attribute returning from None to restart settling. S:81 says a value equal to last-observed “never” resets settling; None preserves that last-observed value. Schedule: baseline 20 → 21 → None → 21, with the return discovered periodically. The return requires restarting the blocked timer but fails the unseen-change predicate. Protection can remain provisional indefinitely. Confidence: high for the contract contradiction.  
**Amendment:** explicitly prioritize None→valid recovery over ordinary duplicate filtering; retain availability state separately from last-valid value. Add an OT11 dropped-return scenario asserting resumed settling without a new last-edit timestamp. This is an adjacent CR7-N1 repair consequence, not recurrence of its original repeated-tick loop.

**C2 — MAJOR: Slot ownership does not serialize replacement against acknowledgement.**  
S:52–54 permits the registration script to evict/replace an occupied comfort slot while the separate guard records and acknowledges it; S:95 serializes guard events only. With all slots full, guard reads comfort A, safety registration replaces A with B and successfully reads B back, then guard’s old acknowledgement clears B. B’s durable registration is lost; periodic scanning cannot recover an empty slot. Confidence: high that the contract lacks the required exclusion.  
**Amendment:** serialize the complete fill/eviction/ingest/ack transaction across both actors, or specify an equivalent generation-safe ownership handshake. Add this interleaving and crash-recovery oracle to AC5/OT1. New finding in the CR2-N2 ownership class; reason for earlier omission unknown.

**C3 — MAJOR: CR3-N5’s documented exception still violates R3/R5.**  
S:8/10 requires ambiguous attribution to remain unattributed and not be ignored. S:41/98/229 explicitly stands down for an indistinguishable user edit matching a pending intent. Renaming the attribution and documenting the risk does not preserve protection.  
**Amendment:** require corroboration for stand-down, otherwise retain unattributed protection; alternatively obtain explicit owner confirmation of the changed acceptance contract. Original **CR3-N5** remains unresolved against that invariant despite the accepted naming remedy. Confidence: high. Request coordinator escalation to configured non-OpenAI `spec_critic_escalated`.

**Verified coverage and limits:** CR7-N2–N6 repairs are present; CR7-N1’s ordinary unchanged-tick loop is repaired, subject to C1. Reviewed R→AC→T mapping, lifecycle, negative scenarios, proportional observability exceptions and documentation-only recovery. Compared both recorded CodeReviewer reports and candidate binding. No runtime checks, hash recomputation, mutations or new package imports. This verdict grants no execution approval; affected contracts and evidence require revision before reliance.