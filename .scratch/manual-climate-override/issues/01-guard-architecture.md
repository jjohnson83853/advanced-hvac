# 01 — Entity-agnostic climate guard with integrated recirculation

**What to build:** A planner-authored architecture/design note, not implementation, for manual climate-override protection with integrated but separable recirculation. Owner approved this single planning-only ticket in conversation.

**Blocked by:** Repository PLAN.md is missing; installed planning procedure requires it before planner dispatch.

**Status:** blocked

## Owner-confirmed requirements

Use the original user specification and acceptance-test matrix, as amended by the completed grilling session:

- One climate entity per instance; generic inputs, no live inventory prerequisite.
- Temperature, target-range and HVAC-mode edits arm protection; fan-only changes do not.
- Immediate provisional protection followed by settled classification. Unattributed changes arm holds; recognized policy writes and reconnects do not.
- Default 120-minute hold extends from the latest qualifying edit; persistent deadline across restarts.
- Cooperating comfort and safety writers register intended writes. Nonparticipating writers cannot be blocked by this cooperative guard; attribution can remain ambiguous.
- Safety bypasses holds without cancelling deadlines. If release occurs during safety, defer ordinary recalculation until safety clears.
- Optional vacancy cancellation disabled by default. Explicit off cancels and prevents holds; unknown/unavailable does neither. Return does not reactivate a cancelled hold.
- Expiry, manual release and vacancy cancellation request fresh current-policy calculation, never cached temperature restoration. Schedule boundaries do not release holds. Startup reconciles expired holds; recalculation is safe to repeat, not exactly-once across crashes.
- Companion YAML helper package plus equivalent UI provisioning instructions, visible status and manual release. One authoritative deadline, no duplicate editable hold flag.
- Integrated recirculation with a separable boundary: generic action inputs, OR demand across fans/switches, reevaluate both edges, debounce confirmed all-off only.
- Recirculation pauses during holds by default; explicitly declared fan-only-safe actions may continue. Reconcile after protection ends.
- Unknown demand retains last requested setting; with no remembered request, issue no command. Known-on establishes demand.
- Requested runtime defaults are 60 minutes with demand and 0 when cleared, not an on/off duty-cycle interpretation.
- Support both Fahrenheit and Celsius. Document integration-dependent attribution and remaining unverified behaviors.

## Deliverable and exclusions

Deliver architecture rationale, helper and write-registration contracts, lifecycle/concurrency and safety/release ordering, integrated recirculation boundary, and test matrix mapped to the user's original acceptance tests. Planner owns formal contracts and ACs.

No implementation, deployment, live entity inventory, or claimed physical-device proof. Earlier research-note claims about reliable attribution, timer persistence and universal detection are unverified inputs, not established facts.

## Acceptance anchors
- AC-1: Generic single climate entity, no live inventory prerequisite.
- AC-2: Qualifying edits arm; fan-only and current-temp edits do not.
- AC-3: Provisional then settled; unattributed arms; policy/reconnect do not.
- AC-4: 120-min deadline from latest edit, persists across restart.
- AC-5: Intent registration contract; nonparticipants unblockable; honest labels.
- AC-6: Safety bypasses hold, defers recalc, no cached restore.
- AC-7: Vacancy optional off-by-default; explicit off only cancels.
- AC-8: Only expiry/manual/vacancy/startup release; fresh calc, repeat-safe.
- AC-9: YAML helpers plus UI equivalents; visible state; one deadline.
- AC-10: Recirculation OR demand, both edges, confirmed-all-off debounce.
- AC-11: Recirculation pauses in hold; fan-only-safe may continue; reconcile.
- AC-12: Unknown demand retains last request; no memory means no command.
- AC-13: 60 with demand, 0 cleared, request values not duty cycle.
- AC-14: Fahrenheit equals Celsius; attribution limits documented.
- AC-15: Design note complete: rationale, contracts, lifecycle, boundary, matrix.
- AC-16: No implementation, deployment, inventory, or proof claims.
- AC-17: Observability contract specified or exceptions justified.
