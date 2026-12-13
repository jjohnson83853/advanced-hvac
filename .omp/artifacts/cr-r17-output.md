**Verdict: REQUEST CHANGES**
Mode: specification, repair-round-2 (r16→r17). Reviewed: r17 candidate (changed regions + anchors), ticket 02 AC-impl-1..5, r16 round-2 findings, r17 delta, pinned Core source.

**Closure evidence:** F1 CLOSED — AD-46 per-entry object-selector semantics restored, no owner-accepted narrowing claimed, reject=blocker/fallback-prohibited gate, AC13:249/AC22:258 heterogeneous+multi-target oracles. F2 CLOSED — K field 14, budget re-derived 253≤255, prune-before-evaluate (AD-41:170), bits only at consumption, X monotonic; AD-47:176 names the closure; S8 (255) asserts no stand-down inside the ack window plus prune/refill. F3 PARTIAL — by-name double-count fix correct; selector type infeasible (finding 1). F4 CLOSED — mirror write+read-back first, zero side effects on failure, per-point losses, overflow fail-safe. F5 CLOSED — S1 real minute-boundary trigger, last_triggered advance, explicit no-verdict observation. F6 CLOSED — T9 RED limited to T9 evidence; AC19 oracles T10-owned. F7 CLOSED — AD-44 R sole match authority; AC9:245 refreshed copy; S5 correlation vs rendered R.

**Findings**
1. [HIGH][infeasible-oracle] AC18 requires a nonexistent "script" selector. File: spec:254 (also AD-48:177). Confidence HIGH. AC18 demands "script for recalc_action/register_script" / "(script selector)" while also requiring AUTOMATION_BLUEPRINT_SCHEMA construction to pass. Pinned Core 2026.12.0.dev0 registers selectors only in helpers/selector.py; there is no "script" (entity, object, action); `_get_selector_type_and_class` raises Invalid("Unknown selector type script found"); blueprint/schemas.py runs `selector.validate_selector` on each input at load. So AC18 as written is unsatisfiable. Fix: specify `selector: entity` with `filter: {domain: script}` for recalc_action/register_script, assert both inputs by name plus that domain filter in AC18/T10, and drop the "script selector" type wording.
2. [LOW][contract] AD-46:175 adds input_boolean to demand/safety default-on sets, contradicting preserved r14 defaults (binary_sensor/switch; binary_sensor/switch/fan; other domains require explicit literal). Consequence: input_boolean demand r14 treats as probe-disabled/unknown becomes known-on; safety loses probe-error visibility. Fix: drop input_boolean from demand/safety defaults or record explicit named deviation. Confidence HIGH.

**Open Questions (low confidence):** (a) AD-41 X uses consumed intent r_reg while prune compares standing r — clarify wording. (b) AC21 imports Core's tests.components.blueprint.conftest while repo tests/ dir may shadow it; feasible only with Core root on sys.path — not executed.

**Positives:** mirror budget verified field by field (253); fail-safe overflow; S8 assertions; S2/S5 exact-count oracles; symmetric T9/T10 ownership; AC9 refresh on RESET.
**Limits:** specification mode; no shell/pytest/Git/LSP; digests not recomputed; schema conclusion derived from pinned Core source, not executed.

### Recommendation
REQUEST CHANGES
