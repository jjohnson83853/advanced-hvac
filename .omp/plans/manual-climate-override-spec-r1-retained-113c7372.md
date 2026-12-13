<!-- specdd:requirements:start -->
## Requirements

Ticket 01, digest sha256:67c463cde1d310c40768249074e9441b6f796d3483eab0d6cf6b63f4e83027c7, file .scratch/manual-climate-override/issues/01-guard-architecture.md [INFERENCE: digest as supplied in assignment context, not recomputed by planner]. Confirmed owner requirements supersede the research note in docs/manual-override-research.md, which is unverified input only.

- R1: One climate entity per instance; generic configuration inputs; no live entity inventory prerequisite.
- R2: Temperature, target-range and HVAC-mode edits are qualifying edits that arm protection; fan-only edits do not.
- R3: Protection is immediate and provisional, then settled classification follows. Unattributed changes arm holds. Recognized policy writes and reconnects do not arm. Ambiguous must not be ignored.
- R4: Default hold is 120 minutes, extending from the latest qualifying edit, with a persistent deadline across restarts.
- R5: Cooperating comfort and safety writers register intended writes before writing. This cooperative guard cannot block nonparticipants. Attribution may remain ambiguous and must be labeled unattributed, never falsely physical.
- R6: Safety bypasses holds without cancelling deadlines. Release during safety defers ordinary recalculation until safety clears. A cached setpoint is never restored.
- R7: Vacancy cancellation is optional and disabled by default. Explicit off cancels and prevents holds; unknown or unavailable does neither; return does not reactivate a cancelled hold.
- R8: Expiry, manual release and vacancy cancellation each request one fresh current-policy calculation per release event, subject to safety deferral. Schedule boundaries do not release holds. Startup reconciles expired holds. Recalculation must be safe to repeat; no exactly-once claim across crashes.
- R9: A companion YAML helper package plus equivalent UI provisioning instructions provide visible hold state, deadline, last edit and manual release. There is one authoritative deadline and no duplicate editable hold flag.
- R10: Recirculation is integrated with a separable boundary: generic action inputs, OR demand across selected fan or switch entities, reevaluation on both edges, debounce of confirmed all-off only.
- R11: Recirculation pauses during holds by default. Explicitly fan-only-safe actions may continue. Current demand is reconciled after protection ends.
- R12: Unknown demand retains the last requested setting. With no remembered request, no command is issued. Known-on establishes demand.
- R13: Runtime defaults are 60 with demand and 0 when cleared. These are request values, not a 60-on/0-off duty cycle.
- R14: Fahrenheit and Celsius instances behave identically. Integration-dependent attribution and unverified behaviors are documented.
- R15: Ticket deliverable D: architecture rationale, helper and write-registration contracts, lifecycle and concurrency, safety and release ordering, recirculation boundary, and a test matrix.
- R16: Ticket exclusion X: no implementation, deployment, live inventory, or claimed physical-device proof. Research-note claims of reliable attribution, timer persistence and universal detection stay unverified.

Explicit non-goals: guard must not become a full setpoint controller that owns policy; must not invent a new logging or metrics stack; must not claim to block writers that never registered an intent.
<!-- specdd:requirements:end -->

<!-- specdd:design:start -->
## Design

### Selected approach

A cooperative, bolt-on guard blueprint for exactly one climate entity. The existing policy automation stays the owner of comfort setpoints. The guard adds three things only: classification of observed climate changes, suppression of ordinary (non-safety) policy writes while a hold stands, and a fresh-calculation request on each release event. This beats a full replacement controller because R1 and the ticket scope keep the policy external, and beats context-only detection because many integrations expose no usable writer context on physical edits. Temperate-style commanded-state plus settle is borrowed as fallback evidence, EN 16798 grace-plus-hold-until semantics as the shape, and francois09-style boot/reconnect suppression as a rule; none of the borrowed reliability claims are asserted here.

### Generic instance inputs

Required: one climate entity. Optional: one occupancy entity (vacancy feature disabled when unconfigured), an ordered list of safety condition entities with a configured priority order, a hold duration in minutes (default 120), a settle window in seconds (default 10, configurable 5 to 120; see evidence AD-1), recirculation inputs (section below), and writer registrations (below). No live inventory is consulted and no entity other than the configured climate entity is assumed to exist.

Qualifying attributes are the climate setpoint temperature, target_temp_low, target_temp_high, and hvac_mode. Explicitly non-qualifying: fan_mode alone, current_temperature, preset alone, and any availability transition. A simultaneous fan-plus-setpoint change qualifies on the setpoint part.

### Classification: provisional then settled

State machine per candidate change: observed valid qualifying change -> provisional hold armed immediately (deadline set from this edit, attribution pending) -> settled verdict after no further qualifying change for the settle window -> confirmed hold (label manual-evidence or unattributed) or stand-down. Policy writes are inhibited from the provisional moment, so protection latency is zero; the settle window only decides whether the provisional hold stands.

Settled verdict precedence, first match wins:

1. Registered-intent match: an unconsumed intent for this entity whose expected attribute values equal the settled values, within its TTL, classifies as policy (comfort) or safety by the intent class, consumes the intent once, and stands the provisional hold down. Partial matches never stand down.
2. Trigger context with a user identifier: confirmed manual edit when the integration actually supplies it. Absence of context is never treated as proof of a physical edit.
3. Positive commanded-echo evidence: settled values equal the persisted commanded snapshot recorded by a registered policy or safety write, with that write's intent consumed or expired only after the echo was observed. Echo evidence alone without any registration classifies as unattributed, not policy.
4. Everything else, including parent-context automation writes with no matching intent, no-context changes, and late echoes after intent expiry: unattributed. Unattributed stands the hold.

Stand-down requires positive evidence from rule 1. Net-zero return to baseline, availability flapping, or a quiet settle never stand a provisional hold down by itself. Stand-down clears the deadline only when no earlier settled hold stands; it never shortens a standing settled hold. Each new qualifying candidate resets the settle timer and tentatively extends the deadline from that edit, so back-to-back edits stay protected.

Reconnect and startup baseline: the first valid observation after startup, and the first valid observation after any unavailable or unknown period, establishes a baseline and classifies nothing. Changes are only diffed against a baseline established from a known-valid state in the current availability episode. This is the concrete form of reconnects do not arm.

### Write-registration contract

A cooperating writer registers an intent before its service call. Intent fields: writer identifier (stable string), instance entity, priority class (comfort or safety), expected attribute values for the attributes it will change, registration time, expiry (default TTL 60 seconds; see evidence AD-2), and an idempotency key. Consumption is atomic within one guard event: check entity, class, unexpired, expected values equal settled values, then consume exactly once. Overlapping intents resolve by exact value match first, then latest registration. Expired unconsumed intents are discarded and logged at warning. The same-automation policy path registers in automation variables immediately before calling the climate service (strongest, no helper round-trip). External automations register through the companion helper contract (a per-instance input_text holding a serialized intent) or a companion script, under the same fields and TTL. Registration is advisory: a nonparticipant write still lands, then classifies under the rules above, normally unattributed and arming. The guard suppresses only writes it controls: while a hold stands, the cooperating policy path skips its ordinary writes; safety-class writes proceed.

### Hold lifecycle and persistence

The single authoritative deadline is the per-instance input_datetime hold-until helper. Hold active is derived, never stored in a second editable flag: derived active means the deadline is in the future and the guard state is provisional or held. Arm and extend always write deadline equals latest qualifying edit time plus hold minutes. Release consumes the deadline by setting it to a cleared past value defined in the helper contract (the exact cleared value is an unverified helper behavior to spike, see limitations). Persisted across restart via the helpers: deadline, last qualifying edit time, last attribution label, guard state text (idle, provisional, held, recalc pending), and the commanded snapshot. Intents are in-memory only; a provisional hold interrupted by restart resumes after baseline as held with attribution pending, then settles as unattributed unless positive echo evidence arrives, which is impossible without the lost intent, so restart-interrupted provisionals settle unattributed by construction.

Startup reconciliation: after baseline, if the deadline is in the past and guard state was held or provisional, startup emits one release event (subject to safety deferral and entity availability) and clears the deadline. A future deadline simply resumes. Clock jumps: a backward jump extends protection (fail-safe toward the manual edit), a forward jump expires and reconciles at the next check; both are documented behaviors, not hidden.

Release events are exactly: deadline expiry detected by the guard timer or a periodic check, manual release consumption, vacancy cancellation of a standing hold, and startup reconciliation of an expired hold. The policy's own schedule boundaries are never release events. Manual release is edge-triggered on the release-request helper turning on; the guard consumes it, clears the deadline, and resets the helper off. A press during provisional settles the provisional immediately as released. Release while the climate entity is unavailable consumes the deadline but defers the calculation request until a valid baseline exists.

### Safety and release ordering

Safety conditions are evaluated above the hold, in the instance's configured priority order. A safety activation never cancels or extends the deadline and never arms a hold when its write is registered as safety class; an unregistered safety automation write classifies unattributed and may arm, a documented limitation. On any release event: if any safety condition is active, the fresh calculation is deferred and guard state becomes recalc pending (persisted); when the last safety condition clears, exactly one deferred calculation is requested for that release event. Ordinary recalculation therefore never races safety. The fresh calculation contract: the policy path re-reads current inputs (schedule, occupancy, temperatures, safety state), computes a new target, registers a comfort intent, and writes only if the computed target differs from the entity's current reported target, which makes repetition a no-op when nothing changed. No pre-hold setpoint is ever stored for restoration, so stale restore is impossible by construction. Crash between calculation and write may repeat the calculation after restart; that repetition is safe because it is a pure function of current inputs plus the no-op-if-equal write rule.

### Vacancy

Disabled when no occupancy entity is configured. When enabled: explicit state off cancels a standing hold (deadline consumed, release event emitted subject to safety deferral) and suppresses arming while off; unknown or unavailable neither cancels nor suppresses; a later return to on or unknown never resurrects a consumed deadline. Vacancy off with no standing hold suppresses arming but emits no release event and no calculation.

### Helper package and UI provisioning

The YAML helper package defines, per instance prefix: hold-until input_datetime (the authoritative deadline), last-edit input_datetime, attribution input_text, guard-state input_text, commanded-snapshot input_text, safety-pending derived via the configured safety entities (no helper), release-request input_boolean, and a derived binary sensor for hold active plus derived sensors exposing deadline, last edit, and last attribution for dashboards and the logbook. The UI instructions provision the identical helpers through Settings helpers with the same names, types and defaults; the package and the UI path are equivalent by a name-and-default table in the design note. No input_boolean hold flag is created; the derived sensor is computed from deadline plus guard state. Occupancy and safety entities are referenced, not owned.

### Recirculation boundary (separable module)

The recirculation module shares only two signals with the guard: hold-active (provisional or held) and protection-ended. Its inputs are generic: a list of demand entities (fans or switches, expected on-state is the literal state on), a list of action targets, per-action fan-only-safe declarations, on request minutes (default 60), off request minutes (default 0), and an all-off debounce in seconds (default 60, configurable; see evidence AD-3). Demand is the OR of known-on demand entities. The module reevaluates on both edges of every demand entity, on startup, on hold transitions, and when its current request episode expires.

Request semantics: confirmed demand issues a request carrying the on-minutes value; confirmed all-off (every demand entity known off, sustained through the debounce) issues a request carrying the off-minutes value; an episode expiry while demand persists renews the on-minutes request. This is a request-value interface to downstream actions; the module itself never duty-cycles 60 on and 0 off on a wall-clock cycle absent demand changes. Unknown handling: an unknown or unavailable demand entity neither establishes demand nor confirms all-off, and the module retains the last requested setting with no new command; at startup with no remembered request and no known-on entity, it issues nothing; any known-on entity establishes demand and issues the on-request. Startup therefore flaps nothing: at most one request, and only on positive known-on evidence.

Hold interaction: while a hold stands, actions not declared fan-only-safe are paused (no requests issued, last requested setting retained); declared fan-only-safe actions, which by contract touch fan_mode only, may continue. When protection ends, the module reevaluates current demand from live states and reconciles exactly once under the unknown-retention rule. A fan-only-safe declaration is a producer obligation: the guard cannot inspect an external action, so a misdeclared action that also writes setpoints is an unverified-behavior risk carried in the limitations register.

### Units

All comparisons are equality of reported numeric values and modes; the guard never converts, rounds, or clamps temperatures and never assumes a unit. Hold minutes, timers and debounce are unit-independent. Echo and intent matching use exact reported equality; coarse reporting granularity in Fahrenheit integrations can cause late-echo mismatches that settle unattributed and arm, which is fail-safe and documented. The Celsius and Fahrenheit scenarios in the test matrix differ only in configured values, never in outcomes.

### Lifecycle, concurrency and failure transitions

All guard events (climate change, occupancy change, safety change, timer expiry, manual release, startup, reconnect) are processed serially in arrival order by the single instance state machine; intent check-match-consume happens inside one event, so two writers cannot both consume one intent. Competing schedule considered: policy intent registered, user edits the same attribute before the policy service call lands, echo arrives matching neither intent nor commanded snapshot, settle unattributed, hold stands, policy's next ordinary write is suppressed. That outcome is intended. Failure transitions: climate unavailable freezes classification (deadline keeps passing in wall time and reconciles on reconnect), helper write failure logs at error and leaves the prior deadline standing, calculation exception logs at error, keeps recalc pending, and retries only on the next release event or safety clear, never in a tight loop.

### Limitations and unverified register

Documented, never claimed as proven: whether a given integration exposes writer context on dashboard, app, or physical edits is per-integration and must be spiked with a generic or demo climate in an implementation ticket; exact-equality echo behavior under Fahrenheit step reporting; the cleared-value behavior of input_datetime helpers; downstream timer interpretation of recirculation request values; fan-only-safe action internals; behavior across deep clock changes. Each item states its consequence for attribution honesty: the design degrades to unattributed-armed, never to falsely-physical or falsely-policy.

### Test matrix (original acceptance tests)

Rows use OT numbers in assignment order, with the original T labels retained. All rows are future implementation-ticket scenarios; none is executed or claimed here.

| Original test | Scenario | Expected outcome |
| --- | --- | --- |
| OT1 (T1) | Registered policy write lands during no hold | No arm, no extension; intent consumed once |
| OT2 (T2) | Dashboard or app setpoint edit, context present or absent | Provisional immediately, settled held, deadline edit plus 120 minutes |
| OT3 (T3) | Physical wall edit | Hold arms; label is manual-evidence only with positive evidence, else unattributed |
| OT4 (T4) | Second qualifying edit 30 minutes later | Deadline extends to second edit plus 120 minutes |
| OT5 (T5) | Restart inside hold; restart after deadline | Future deadline resumes; past deadline reconciles once, never resurrects |
| OT6 (T6) | Entity unavailable then available with changed values | Baseline resync only, no arm, no extension |
| OT7 (T7) | Vacancy off configured; vacancy unknown | Explicit off cancels and suppresses; unknown does neither; unconfigured vacancy does nothing |
| OT8 (T8) | Safety condition active during hold, then safety write | Safety acts in configured priority, deadline untouched, hold survives safety clear |
| OT9 (T9) | Entry that caused a manual edit is gone by release time; also release during safety | Fresh calculation from current policy only; during safety, deferred until clear; never a cached setpoint |
| OT10 (T10) | Recirculation unknown entities, both-edge demand changes, hold active, startup | Unknown retains last request, no command with no memory, known-on establishes demand, 60-with-demand and 0-when-cleared requests with confirmed-all-off debounce, non-safe actions paused in hold, single startup reconciliation |
| OT11 (T11) | Fan-mode-only change | No provisional, no arm, no extension |
| OT12 (T12) | Whole OT2 and OT4 sequence on Fahrenheit instance | Identical hold, release and recalculation outcomes as Celsius |

Negative additions: policy schedule boundary during hold releases nothing; late echo after intent expiry settles unattributed and arms; manual release during provisional releases without a settled label; declared fan-only-safe recirculation action continues during hold while an undeclared action pauses.
<!-- specdd:design:end -->

<!-- specdd:tasks:start -->
## Task ledger

Eight design-authoring tasks produce the fragments of the design-note deliverable, one integration task assembles it, and two read-only research tasks carry the staged reviews. No task in this ledger implements, deploys, inventories live entities, or claims physical-device proof.

```json
{
  "projectionVersion": 1,
  "requirements": [
    {"id": "R1"}, {"id": "R2"}, {"id": "R3"}, {"id": "R4"},
    {"id": "R5"}, {"id": "R6"}, {"id": "R7"}, {"id": "R8"},
    {"id": "R9"}, {"id": "R10"}, {"id": "R11"}, {"id": "R12"},
    {"id": "R13"}, {"id": "R14"}, {"id": "R15"}, {"id": "R16"}
  ],
  "acceptance": [
    {"id": "AC1", "requirementIds": ["R1"], "ownerTaskIds": ["T1"], "method": "inspection must assert generic single-entity inputs"},
    {"id": "AC2", "requirementIds": ["R2"], "ownerTaskIds": ["T1"], "method": "scenario must assert qualifying versus fan-only rules"},
    {"id": "AC3", "requirementIds": ["R3"], "ownerTaskIds": ["T1"], "method": "scenario must assert provisional and settled outcomes"},
    {"id": "AC4", "requirementIds": ["R4"], "ownerTaskIds": ["T2"], "method": "scenario must assert deadline arithmetic and restart"},
    {"id": "AC5", "requirementIds": ["R5"], "ownerTaskIds": ["T1"], "method": "inspection must assert registration contract and labeling"},
    {"id": "AC6", "requirementIds": ["R6"], "ownerTaskIds": ["T2"], "method": "scenario must assert safety bypass and deferral"},
    {"id": "AC7", "requirementIds": ["R7"], "ownerTaskIds": ["T3"], "method": "scenario must assert vacancy states"},
    {"id": "AC8", "requirementIds": ["R8"], "ownerTaskIds": ["T2"], "method": "scenario must assert release events and repeat safety"},
    {"id": "AC9", "requirementIds": ["R9"], "ownerTaskIds": ["T3"], "method": "inspection must assert helper and UI equivalence"},
    {"id": "AC10", "requirementIds": ["R10"], "ownerTaskIds": ["T4"], "method": "scenario must assert demand and debounce rules"},
    {"id": "AC11", "requirementIds": ["R11"], "ownerTaskIds": ["T4"], "method": "scenario must assert hold pause and reconciliation"},
    {"id": "AC12", "requirementIds": ["R12"], "ownerTaskIds": ["T4"], "method": "scenario must assert unknown-demand retention"},
    {"id": "AC13", "requirementIds": ["R13"], "ownerTaskIds": ["T4"], "method": "scenario must assert request values not duty cycle"},
    {"id": "AC14", "requirementIds": ["R14"], "ownerTaskIds": ["T5"], "method": "scenario must assert unit parity and documented limits"},
    {"id": "AC15", "requirementIds": ["R15"], "ownerTaskIds": ["T6", "T8"], "method": "inspection must assert deliverable completeness"},
    {"id": "AC16", "requirementIds": ["R16"], "ownerTaskIds": ["T8"], "method": "inspection must assert exclusions honored"},
    {"id": "AC17", "requirementIds": ["R9"], "ownerTaskIds": ["T7"], "method": "inspection must assert observability contract or exceptions"}
  ],
  "tasks": [
    {"id": "T1", "stage": "design", "status": "pending", "blockedBy": [], "effects": {"kind": "write", "paths": ["docs/manual-climate-override-design/sections/classification-and-registration.md", ".omp/artifacts/receipt_T1.json"]}, "acceptanceIds": ["AC1", "AC2", "AC3", "AC5"], "evidenceIds": [], "agentRoles": ["engineer"]},
    {"id": "T2", "stage": "design", "status": "pending", "blockedBy": ["T1"], "effects": {"kind": "write", "paths": ["docs/manual-climate-override-design/sections/lifecycle-release-safety.md", ".omp/artifacts/receipt_T2.json"]}, "acceptanceIds": ["AC4", "AC6", "AC8"], "evidenceIds": [], "agentRoles": ["engineer"]},
    {"id": "T3", "stage": "design", "status": "pending", "blockedBy": ["T1", "T2"], "effects": {"kind": "write", "paths": ["docs/manual-climate-override-design/sections/vacancy-helpers-ui.md", ".omp/artifacts/receipt_T3.json"]}, "acceptanceIds": ["AC7", "AC9"], "evidenceIds": [], "agentRoles": ["engineer"]},
    {"id": "T4", "stage": "design", "status": "pending", "blockedBy": ["T1", "T2"], "effects": {"kind": "write", "paths": ["docs/manual-climate-override-design/sections/recirculation.md", ".omp/artifacts/receipt_T4.json"]}, "acceptanceIds": ["AC10", "AC11", "AC12", "AC13"], "evidenceIds": [], "agentRoles": ["engineer"]},
    {"id": "T5", "stage": "design", "status": "pending", "blockedBy": ["T1"], "effects": {"kind": "write", "paths": ["docs/manual-climate-override-design/sections/units-and-limitations.md", ".omp/artifacts/receipt_T5.json"]}, "acceptanceIds": ["AC14"], "evidenceIds": [], "agentRoles": ["engineer"]},
    {"id": "T6", "stage": "design", "status": "pending", "blockedBy": ["T1", "T2", "T3", "T4", "T5", "T7"], "effects": {"kind": "write", "paths": ["docs/manual-climate-override-design/sections/test-matrix.md", ".omp/artifacts/receipt_T6.json"]}, "acceptanceIds": ["AC15"], "evidenceIds": [], "agentRoles": ["engineer"]},
    {"id": "T7", "stage": "design", "status": "pending", "blockedBy": ["T1", "T2"], "effects": {"kind": "write", "paths": ["docs/manual-climate-override-design/sections/observability.md", ".omp/artifacts/receipt_T7.json"]}, "acceptanceIds": ["AC17"], "evidenceIds": [], "agentRoles": ["engineer"]},
    {"id": "T8", "stage": "design", "status": "pending", "blockedBy": ["T1", "T2", "T3", "T4", "T5", "T6", "T7"], "effects": {"kind": "write", "paths": ["docs/manual-climate-override-guard-design.md", ".omp/artifacts/receipt_T8.json"]}, "acceptanceIds": ["AC15", "AC16"], "evidenceIds": [], "agentRoles": ["engineer"]},
    {"id": "TR1", "stage": "research", "status": "pending", "blockedBy": [], "effects": {"kind": "read", "paths": []}, "acceptanceIds": [], "evidenceIds": [], "agentRoles": ["code-reviewer"]},
    {"id": "TR2", "stage": "research", "status": "pending", "blockedBy": ["TR1"], "effects": {"kind": "read", "paths": []}, "acceptanceIds": [], "evidenceIds": [], "agentRoles": ["critic"]}
  ]
}
```

- T1 Classification and registration fragment. Deps: none. Inputs: ticket text, this specification design section. Allowed: write only its fragment path plus its receipt. Prohibited: implementation files, live probes. RED: a text check for the provisional and settled rules fails on the absent fragment before writing. Deliverable: fragment covering generic inputs, qualifying attributes, classification precedence, baseline rule, intent fields and consumption. Validation (planned, not yet run): fragment term checks exit 0, then assembled-spec lint after T8. Report blocked if ticket text is unavailable; never invent context availability.
- T2 Lifecycle, persistence, safety and release fragment. Deps: T1. Inputs: T1 fragment. RED: deadline-arithmetic and deferral term checks fail before writing. Deliverable: authoritative deadline rules, 120-minute default and extension, restart reconciliation, release-event list, safety ordering, fresh-calculation and repeat-safety contract. Validation (planned): term checks exit 0. Report blocked if T1 fragment missing.
- T3 Vacancy, helpers and UI fragment. Deps: T1, T2. RED: helper-name table check fails before writing. Deliverable: vacancy state rules, per-instance helper list, derived sensors, manual-release consumption, package-to-UI equivalence table, single-deadline statement. Validation (planned): term checks exit 0. Report blocked if T2 missing.
- T4 Recirculation fragment. Deps: T1, T2. RED: demand-semantics term checks fail before writing. Deliverable: separable boundary, OR demand, both-edge reevaluation, confirmed-all-off debounce, unknown retention, 60 and 0 request semantics, hold pause, fan-only-safe rule, startup and post-hold reconciliation. Validation (planned): term checks exit 0. Report blocked if T1 or T2 missing; never reuse the superseded live-controller entity names or duty-cycle reading.
- T5 Units and limitations fragment. Deps: T1. RED: limitations-register check fails before writing. Deliverable: unit-agnostic equality rules and the unverified register with consequences. Validation (planned): term checks exit 0. Report blocked if T1 missing.
- T6 Test-matrix fragment. Deps: T1, T2, T3, T4, T5, T7. RED: matrix-completeness check over the twelve original tests fails before writing. Deliverable: OT1 to OT12 rows plus negative additions, each bound to acceptance IDs, marked as future implementation scenarios. Validation (planned): completeness check exit 0. Report blocked if any dependency fragment missing; never mark a scenario executed.
- T7 Observability fragment. Deps: T1, T2. RED: event-schema check fails before writing. Deliverable: the observability section content specified in this specification, including justified exceptions. Validation (planned): term checks exit 0. Report blocked if T1 or T2 missing.
- T8 Assemble final design note and exclusion audit. Deps: T1, T2, T3, T4, T5, T6, T7. RED: final-note completeness and exclusion checks fail before assembly. Deliverable: docs/manual-climate-override-guard-design.md assembled from fragments, with an audit statement that no implementation, deployment, inventory or proof claim is present. Validation (planned): node workflow-policy/spec-lint.mjs --spec <assembled-spec> --tickets <tickets-dir> --root <repo-root> --strict exits 0 at coordinator stage, plus final-note term checks. Report blocked listing the missing fragment; success requires every listed check passing, never a conversational checkpoint.
- TR1 Code-reviewer research task. Deps: none. Read-only review of code-level contracts, seams, concurrency and lifecycle in the candidate specification and design note. No writes.
- TR2 Critic research task. Deps: TR1. Read-only assessment after the recorded code review, covering requirement fidelity, risk counterexamples and missing coverage. No writes.
<!-- specdd:tasks:end -->

<!-- specdd:envelope:start -->
## Envelope

Feature slug: manual-climate-override. Ticket: 01-guard-architecture, digest sha256:67c463cde1d310c40768249074e9441b6f796d3483eab0d6cf6b63f4e83027c7.

Allowed writes for design tasks: docs/manual-climate-override-design/sections/ fragments, docs/manual-climate-override-guard-design.md, and .omp/artifacts/receipt_T1.json through .omp/artifacts/receipt_T8.json. Reviewer tasks write nothing.

Prohibited writes: any blueprint YAML or Python implementation, tests claiming runtime execution, deployment configuration, helper entities on a live instance, and edits to Home Assistant Core. No network access and no live entity inventory are required or permitted for these tasks. Read inputs: the ticket file, docs/manual-override-research.md as unverified input, PLAN.md, README.md, and the upstream specification sections.
<!-- specdd:envelope:end -->

<!-- specdd:status:start -->
## Status

- Spec id: manual-climate-override-guard-architecture
- revision **r1**
- State: DRAFT, independent review pending. This specification authorizes nothing by itself; execution still requires the workflow checkpoints and the staged reviews.
- Objective: specify a cooperative, entity-agnostic manual-override guard with an integrated but separable recirculation module, bound to every confirmed ticket requirement, without implementing it.
<!-- specdd:status:end -->

<!-- specdd:acceptance:start -->
## Acceptance criteria

Coverage R1→AC1; R2→AC2; R3→AC3; R4→AC4; R5→AC5; R6→AC6; R7→AC7; R8→AC8; R9→AC9, AC17; R10→AC10; R11→AC11; R12→AC12; R13→AC13; R14→AC14; R15→AC15; R16→AC16;

- AC1 [R1] The design must specify generic instance inputs with exactly one climate entity, optional occupancy and safety lists, and no live-inventory prerequisite or hard-coded entity. Owner T1, verified by document inspection.
- AC2 [R2] The design must state that temperature, target-range and HVAC-mode changes qualify, fan-only and current-temperature changes do not, and simultaneous changes qualify on their qualifying part. Owner T1, verified against OT2 and OT11 in the matrix.
- AC3 [R3] The design must specify immediate provisional protection, settled classification by positive-evidence precedence, unattributed arming, stand-down only on registered-intent evidence, and reconnect or startup baseline resync that never arms. Owner T1, verified against OT1, OT2, OT3 and OT6.
- AC4 [R4] The design must specify a 120-minute default deadline extending from the latest qualifying edit in the single authoritative deadline helper, persisting across restart, resuming when future and reconciling when past. Owner T2, verified against OT4 and OT5.
- AC5 [R5] The design must specify the intent registration contract (fields, TTL, consume-once, overlap resolution), state that nonparticipants cannot be blocked, and require ambiguous results to be labeled unattributed and never falsely physical. Owner T1, verified against OT1 and OT3.
- AC6 [R6] The design must specify safety evaluation above the hold in configured priority order, bypass without deadline cancellation, deferral of release recalculation while safety is active, and no cached-setpoint restoration path. Owner T2, verified against OT8 and OT9.
- AC7 [R7] The design must specify vacancy cancellation disabled by default when unconfigured, explicit-off-only cancellation and arming suppression, unknown-neutral behavior, and no reactivation on return. Owner T3, verified against OT7.
- AC8 [R8] The design must enumerate expiry, manual release, vacancy cancellation and startup reconciliation as the only release events, with schedule boundaries excluded, one fresh current-policy calculation per release event, and repeat-safe idempotent recalculation with no exactly-once claim. Owner T2, verified against OT5, OT6 and OT9.
- AC9 [R9] The design must specify the companion YAML helper package and equivalent UI provisioning with the same names and defaults, visible derived hold state, deadline, last edit, attribution and manual release, and exactly one authoritative deadline with no duplicate editable hold flag. Owner T3, verified by document inspection.
- AC10 [R10] The design must specify recirculation as a separable module with generic demand and action inputs, OR demand, reevaluation on both edges plus startup, hold transitions and episode expiry, and debounce applied to confirmed all-off only. Owner T4, verified against OT10.
- AC11 [R11] The design must specify default pause of non-safe recirculation actions during provisional and held states, continuation only for explicitly declared fan-only-safe actions, and exactly-one current-demand reconciliation when protection ends. Owner T4, verified against OT10.
- AC12 [R12] The design must specify unknown-demand retention of the last requested setting, no command when no request is remembered, and demand establishment on any known-on entity including at startup. Owner T4, verified against OT10.
- AC13 [R13] The design must specify defaults of 60 with demand and 0 when cleared as request values with renewal on episode expiry while demand persists, and must forbid interpreting them as an hourly duty cycle. Owner T4, verified against OT10.
- AC14 [R14] The design must specify unit-agnostic equality with no conversion or assumption, identical Fahrenheit and Celsius outcomes, and a limitations register naming integration-dependent attribution and each unverified behavior with its consequence. Owner T5, verified against OT12 and register inspection.
- AC15 [R15] The assembled design note must contain architecture rationale, helper and write-registration contracts, lifecycle and concurrency, safety and release ordering, the recirculation boundary, and the full OT1-to-OT12 test matrix. Owners T6 and T8, verified by completeness inspection.
- AC16 [R16] The design note and tasks must contain no implementation, deployment, live-inventory step, or physical-device proof claim, and no upgraded research claim. Owner T8, verified by exclusion inspection.
- AC17 [R9] The design must specify the observability contract of section 7, including the event schema, severities and failure visibility, or a justified exception with reason and consequence for each omitted surface. Owner T7, verified by document inspection.

<!-- specdd:ticket-correspondence:start -->
AC1 => 01-guard-architecture.md#AC-1 [R1]
AC2 => 01-guard-architecture.md#AC-2 [R2]
AC3 => 01-guard-architecture.md#AC-3 [R3]
AC4 => 01-guard-architecture.md#AC-4 [R4]
AC5 => 01-guard-architecture.md#AC-5 [R5]
AC6 => 01-guard-architecture.md#AC-6 [R6]
AC7 => 01-guard-architecture.md#AC-7 [R7]
AC8 => 01-guard-architecture.md#AC-8 [R8]
AC9 => 01-guard-architecture.md#AC-9 [R9]
AC10 => 01-guard-architecture.md#AC-10 [R10]
AC11 => 01-guard-architecture.md#AC-11 [R11]
AC12 => 01-guard-architecture.md#AC-12 [R12]
AC13 => 01-guard-architecture.md#AC-13 [R13]
AC14 => 01-guard-architecture.md#AC-14 [R14]
AC15 => 01-guard-architecture.md#AC-15 [R15]
AC16 => 01-guard-architecture.md#AC-16 [R16]
AC17 => 01-guard-architecture.md#AC-17 [R9]
<!-- specdd:ticket-correspondence:end -->
<!-- specdd:acceptance:end -->

<!-- specdd:evidence:start -->
## Evidence and uncertainty

Verified facts: the ticket text was read in this session and contains the confirmed requirement list, the deliverable list, and the exclusions; its digest is the supplied assignment digest named in status, not recomputed here. PLAN.md exists in the repository root and prescribes this planner step, the ticket-correspondence block, and lint before presentation; the ticket note saying PLAN.md is missing and status blocked is therefore stale for dispatch purposes [INFERENCE: the ticket file was not edited by the planner]. README.md establishes this repository as Home Assistant blueprint deliverables with a shared test environment pointing at a Home Assistant Core checkout. docs/manual-override-research.md was read and is treated as unverified, subordinate input per the ticket; its borrowed patterns informed alternatives, and its live-controller entity names, 60-on/0-off hourly reading, and thermostat-target claims are superseded where they conflict with confirmed requirements.

[AUTO-DECISION] AD-1: settle window default 10 seconds, configurable 5 to 120 seconds. Why: provisional protection already applies during the window, so a short settle only delays stand-down of policy echoes while filtering attribute flapping; the configurable range borrows the published Temperate bounds as a sanity envelope, not as proven behavior. Consequence: a stand-down can lag a policy echo by up to the configured window; holds are never shortened by lag.

[AUTO-DECISION] AD-2: intent TTL default 60 seconds. Why: same-automation registration precedes the service call by milliseconds, while slow integrations may echo late; 60 seconds covers slow echoes without letting stale intents suppress genuine edits for long. Consequence: an echo after expiry settles unattributed and arms, which is fail-safe but can starve policy if an integration echoes slower than the TTL.

[AUTO-DECISION] AD-3: recirculation all-off debounce default 60 seconds, configurable. Why: confirmed-all-off must survive contact bounce and brief unknown flaps; 60 seconds is conservative against flap and short against comfort impact. Consequence: recirculation may run up to one debounce interval after real demand ends.

[AUTO-DECISION] AD-4: requirements R15 and R16 encode ticket items D and X so the correspondence grammar, which admits numbered requirements only, can bind them distinctly. Consequence: ticket text remains normative; the encoding is a naming bridge, not a scope change.

[AUTO-DECISION] AD-5: recirculation episode semantics renew the on-request at episode expiry while demand persists (design section), rather than issuing once or duty-cycling. Why: it is the only reading under which 60-with-demand holds continuously and 0-when-cleared holds immediately. Consequence: downstream actions receive periodic renewals; an action that counts renewals as cycles would misbehave and must be caught in the implementation ticket.

[AUTO-DECISION] AD-6: original acceptance tests are labeled OT1 to OT12 in this specification, with original T labels retained in parentheses, to avoid colliding with task-ledger T identifiers. Consequence: none.

[AUTO-DECISION] AD-7: design-note fragments live under docs/manual-climate-override-design/sections/ and assemble into docs/manual-climate-override-guard-design.md. Why: parallelizable fragments with a single integration task avoid concurrent writes to one file. Consequence: fragment paths are part of task effects.

Unknowns and resolution steps, none blocking the design deliverable: per-integration writer-context availability, resolvable only by spikes against a generic or demo climate in a later implementation ticket, with the design degrading to unattributed-armed meanwhile; input_datetime cleared-value behavior, resolvable by the same spike before implementation; downstream timer interpretation of recirculation requests, resolvable against the selected action type in that ticket; Fahrenheit echo precision, resolvable with a Fahrenheit-configured test climate. Decisive-fact rule applied: no correctness claim in this specification depends on these unknowns, because every dependent outcome degrades to the safe unattributed-armed label.
<!-- specdd:evidence:end -->

<!-- specdd:observability:start -->
## Observability

Scale: blueprint-only design for a future Home Assistant automation. No new log, metric, tracing or dashboard stack is introduced.

Logging: guard and recirculation events go through the Home Assistant logger into the existing home-assistant log shipping path; schema fields per entry are UTC timestamp, level, service (climate guard instance), environment (home-assistant), version of the blueprint, event name, message, instance identifier, guard state before and after, attribution label where applicable, deadline and last-edit timestamps where applicable, duration in milliseconds for calculation and service-call events, and structured error detail on failures. Never logged: credentials, tokens, and setpoint values (attribute names only). Events: provisional armed, settled confirmed, provisional stood down, deadline extended, intent consumed, intent expired, baseline established, release requested, recalculation issued, recalculation deferred for safety, recalculation pending retained, vacancy cancelled, safety bypass recorded, demand changed, recirculation request issued, recirculation paused, recirculation reconciled. Severities: info for ordinary transitions, warning for unattributed arming, stand-down, intent expiry and late echo, error for helper-write, calculation and service-call failures. Owner task T7; measurable criterion AC17 at design level.

Loki: labels stay bounded to service and level; instance identifiers, entity identifiers and writer identifiers are fields, never labels. Retention and ingestion are whatever the existing homelab pipeline already provides, unchanged by this work. Ingestion failure consequence: events may be lost while guard behavior continues fail-safe from helper state; the derived sensors remain the local source of truth. Exception: no pipeline change is specified, because the ticket excludes deployment and infrastructure work.

Prometheus: justified exception, no new metrics or scraping. Reason: a blueprint automation has no scrape surface of its own and Home Assistant recorder state history already provides the operational record for the derived sensors. Consequence: no Prometheus alerting on guard events until a later implementation ticket chooses to expose counters; failure visibility rests on logbook and log events, bound to AC17.

Tracing and health: justified exception, no distributed tracing. Reason: single-process automations have no cross-service spans; correlation is by instance identifier plus event name in every entry. Readiness is the guard baseline state itself, visible in the derived sensors. Consequence: cross-automation causality is reconstructed from intent and writer fields, not from trace identifiers.

Operations and verification: no dashboard or alert is added by this design ticket. Exception reason: X excludes deployment, so runtime delivery, scraping and alert behavior cannot be produced or verified here; consequence: T7 specifies the full contract now, and the implementation ticket must verify valid JSON-structured log capture, delivery to the existing store, and failure visibility in the Home Assistant test harness before any live use. This deferral is recorded, not silently waived, and AC17 binds the design-level obligation.
<!-- specdd:observability:end -->

<!-- specdd:release:start -->
## Release and recovery

Not applicable to any runtime system: this ticket delivers a design specification only, with no deployment, migration, or irreversible step. The design tasks create new documentation files only; recovery from a defective fragment is correction or deletion of that owned file before assembly, and recovery from a defective assembled note is revision of the note. No rollback of live configuration exists because nothing live is touched.
<!-- specdd:release:end -->

<!-- specdd:critic:start -->
## Critic handoff

Shared risk review (W09E surfaces), with a concrete counterexample per surface:

- Lifecycle: reachable producers include climate edits, occupancy, safety, timers, manual release, startup and reconnect; the restart-during-provisional counterexample settles unattributed after baseline because intents are memory-only. Review whether that is acceptable or whether provisional state should persist further.
- Shared state: writers are the guard deadline, the policy path, safety writers, vacancy evaluation and recirculation pause; the competing schedule in the design (intent registered, user edit interleaved, echo matches neither) must end held, not policy. Review consume-once atomicity wording.
- Contract: R to AC to T coverage is total by construction (see the Coverage line); the Achilles heel is AD-5 episode renewal and the cleared-deadline sentinel, both flagged unverified rather than proven.
- Authority: scope stays inside ticket 01; turning any design default (settle, TTL, debounce, 120 minutes) into a different owner rule would need renewed owner authority, not a silent edit.
- Observability: emission-to-collection rests on the existing log path; the Prometheus and tracing exceptions and the deferred runtime verification are the review targets, not rubber stamps.
- Repair closure: not applicable to a first revision; no prior findings exist to close.

Highest-risk assumptions for reviewers: (1) unattributed-armed starvation when a slow-echoing integration repeatedly arms holds against its own policy; (2) AD-5 renewal semantics versus downstream request counting; (3) cleared past value behavior of the deadline helper; (4) fan-only-safe misdeclaration going undetected by the guard. Specific review targets: classification precedence table, stand-down positivity rule, release-event exhaustiveness, vacancy unknown-neutrality, startup no-flap rule, and AC17 exception adequacy.
<!-- specdd:critic:end -->

<!-- specdd:ledger:start -->
- History ledger: .omp/plans/spec-history/manual-climate-override.jsonl
<!-- specdd:ledger:end -->
