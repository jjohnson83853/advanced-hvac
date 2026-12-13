## Code Review Summary
Candidate manual-climate-override-repair-r4, revision r4. Specification mode, repair pass. Inputs: spec r4 (sha256 acf8fde3..., supplied, not recomputed) + ticket 01. Limits: no lint/runtime; r4 status says mechanical ADOPT-AC-2; HA Core checkout read only to verify helper feasibility; no edits. Anchors `s:N` = spec r4 line. New: 4 HIGH, 5 MEDIUM, 2 LOW.
Stage 1: R1-R16 -> AC1-AC17 correspondence is complete; closures below. Stage 2: feasibility/safety findings below.

### seq1 dispositions
C: H1 s49/51/54; H3 s51/66; H5 s89-93; H6 s113-125; M1 s74-87; M2 s95-97; M3 s56/72; M4 s41-43; M5 s105-111; L1 s91-97; L2 s164-183; L3 s103 (AD2/8-16, OT1b/5/7/8b/9/10/11).
H2: original immediate-commit path closed by s45/70 tentative-vs-committed; same invariant recurs via s49 ordering + s52 rule4 + s133c/OT8/AC6, so not fully closed (N3).
H4: observability fix closed s62/64/66/AD9; chosen medium is unusable at specified capacity (N1/N2).

### New findings
[HIGH] N1 s62/64/101/107: `input_text` max is 255 chars (Core `const.py:61`; `input_text/entity.py:95`), so an 8-entry JSON intent queue is infeasible; one intent is ~150-250B and the snapshot may also exceed. Fix: larger medium or per-intent slots; state capacity math. cH.
[HIGH] N2 s62/64/66/72: queue is script-only-write but the guard ingests; no dequeue, write-ownership, startup-ingestion or consume-once-across-restart protocol; conflicts with s56 "intents memory-only". Fix: explicit ack/dequeue, ownership, startup ingest, TTL from registration. cH.
[HIGH] N3 s49/52/93/133c/OT8/AC6: a registered safety write inside an open manual provisional episode is ingested after episode start, fails rule-1 ordering, joins the episode, and rule 4 commits last-edit+120, extending the hold. Fix: segment episodes at intent ingestion or give registered safety intents subset precedence; add in-window OT8. cH.
[HIGH] N4 s107: "test-writes every required helper, the intent queue, the register script" can overwrite hold-until/queue/last-request and append a bogus intent. Fix: non-destructive probe (same-value writeback, probe helper, script ping); forbid mutating probes. cM.
[MED] N5 s43/212/OT11: "episode cannot settle" while any qualifying attribute is None vs "freezes for that attribute"; heat-mode target_temp_low/high None could stall provisional/suppression forever; no-baseline return undefined. Fix: only diff-set None blocks; valid return establishes baseline; add OT11 variant. cM.
[MED] N6 s123/70/119/121/OT10: startup release is not hold-active true->false under s70; dedup suppresses an equal value but OT10 expects issue 60; a long hold may leave the fan off. Fix: define transition by guard event or drop startup; protection-ended reevaluation = renewal exempt from dedup. cH.
[MED] N7 s29/85/83/111: release "fresh calculation" is external policy; no service/event/correlation-id/timeout interface exists though the guard owns retry. Fix: define recalc script/event, result contract and retry owner; add OT9 step. cH.
[MED] N8 s111/AD14: HA queued scripts drop new runs at `max_runs` (Core `script.py:1966-1975`); a 50-event queue cannot guarantee safety/manual-release events are never dropped. Fix: trigger-level coalescing/priority or persistent pending flags; else weaken the claim. cH.
[MED] N9 s29/66/93: external policy suppression relies on the policy self-checking a hold, but no hold-observability interface or check-write race rule is defined. Fix: policy reads derived hold sensor or calls guard `should_write` before ordinary writes; document the race. cH.
[LOW] N10 s95-97: vacancy-suppressed edits update last-edit but not the baseline; a later episode diff may include them as outside-key changes. Fix: silently resync baseline during suppression. cM.
[LOW] N11 s70/101/103: `input_datetime` has_date/has_time is unspecified (Core `input_datetime/__init__.py:36-37`); a time-only helper cannot hold a deadline across midnight/restart. Fix: mandate date+time and sentinel representation. cM.

### Positive observations
Real H1/H3/H5/H6 closure; tentative/committed separation; AD-8..16 traceability; expanded OT1b/OT8b/OT10 oracles; complete observability section; no implementation/proof claims; fail-safe defaults.

### Recommendation
REQUEST CHANGES