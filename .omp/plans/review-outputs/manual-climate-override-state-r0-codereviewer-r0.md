## Code Review Summary
Candidate manual-climate-override-r1, state revision r0 (internal r1). Specification mode, initial pass. Reviewed spec (sha256 as supplied) + ticket; read-only, no edits. Limits: no lint/HA runtime; digest not recomputed; ticket lacks the original T-matrix, so OT fidelity is unverifiable. PLAN.md exists, so the ticket's blocker is stale as the spec states.

Stage 1: R1-R16 -> AC1-AC17 complete; R1,R2,R9,R14,R16,AC17 met; R3-R8,R10,R12,R13 undermined below. Positives: honest unverified register, logged AD consequences, one authoritative deadline, no implementation/proof claims. CRITICAL 0, HIGH 6, MEDIUM 6, LOW 3. Anchors are spec lines.

### Issues
[HIGH][correctness] Intent match lacks ordering (s:45,50,56,92,96; conf HIGH). An in-flight policy write landing after a user edit echoes the intent exactly; rule 1 consumes it and stands the provisional down, dropping manual protection; s:96's "never falsely-policy" claim is false. Fix: consume only a change seen with no intervening qualifying change; else unattributed.
[HIGH][lifecycle] Safety write extends a hold (s:50,68,111; conf HIGH). Provisional arming writes edit+120 immediately, and stand-down never shortens a standing settled hold, so a registered safety write's extension survives, contradicting s:68 and OT8 "deadline untouched". Fix: keep committed vs tentative deadlines; commit only on settled manual confirmation.
[HIGH][contract] Echo rule has no outcome and contradicts TTL (s:47,50,56,206,250; conf HIGH). Rule 3 yields policy evidence, but stand-down requires rule-1 evidence only (also AC3); "intent ... expired only after the echo" contradicts AD-2 and s:56. Fix: admit rule-3 stand-down or delete it; make expiry independent of echo.
[HIGH][contract] Strongest registration medium unobservable (s:47,56,60; conf HIGH). A separate guard cannot read another automation's variables, yet policy stays external; the snapshot writer/timing is unstated. Policy writes then settle unattributed and arm (starvation risk 1). Fix: require one observable medium; name the snapshot writer.
[HIGH][safety] Safety predicate/unknown undefined (s:34,68,76; conf HIGH). "Active" state mapping is unspecified; unknown/unavailable safety is unhandled, so release during unknown safety either recalculates or defers forever; priority order has no stated effect. Fix: define active set, treat unknown as active, define priority, add OT row.
[HIGH][contract] Recirculation request surface undefined (s:80-84,113,256; conf HIGH). No action/channel/parameter definition, episode timer, last-request persistence, 0-minute semantics, or stand-down "protection-ended" definition; OT10 has no oracle. AD-5 covers renewal only. Fix: define the request interface and ended signal.

### Medium
MEDIUM: release accounting (s:60,64,68,92; HIGH) deferred releases collapse into one recalc-pending flag despite "one per event", no "released" state, failed calculation retries only on another event; fix: enumerate/coalesce/state. Vacancy during provisional (s:12,41,72; HIGH) "standing hold" may exclude provisional, so it can settle held while off; fix: state and cancel provisional. Restart provisional (s:47,60,76; MED) "attribution pending" is unrepresentable in state/label vocabulary, no startup settle timer, and "echo impossible" conflicts with the persisted snapshot; fix: add label/timer. Granularity/None (s:37-45; MED) verdict unit (attribute/event/state) and None-attribute rules undefined; fix: diff set, full qualifying-set match. Helper failure on arm (s:60,92; MED) the past/none deadline leaves the edit unguarded, only logged; fix: in-memory deadline, fail closed. Serialization mode unstated (s:92; MED): "serially in arrival order" and consume-once need `queued`; `single` drops, `restart` aborts; fix: require a bounded queued dispatcher.

### Low
LOW: occupancy/safety domain-state mapping unstated, so person/device_tracker never yields "off" (s:34,72); AC15 architecture rationale has no authoring task and T1-T3 contract fragments are assigned to engineer although the ticket reserves formal contracts to the planner (s:150-161); "last edit" helper semantics unstated (s:60,76).

### Open Questions (low-confidence)
input_text/input_datetime restore across restart assumed beyond the flagged cleared value; exact-equality echo beyond the documented Fahrenheit rounding unverified; whether a single automation can bound all listed event sources and timer callbacks safely.

### Recommendation
REQUEST CHANGES