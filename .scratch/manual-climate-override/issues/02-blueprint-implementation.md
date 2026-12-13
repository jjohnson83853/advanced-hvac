# 02 — Blueprint YAML implementation

Implements the approved r14 design (`docs/manual-climate-override-guard-design.md`,
canonical spec `.omp/plans/manual-climate-override-spec-r1.md` r14) as a working
Home Assistant automation blueprint in this repo. Owner authorisation:
2026-12-13 chat instruction "implement the blueprint YAML in this repo".

## Acceptance anchors

- AC-impl-1: `blueprints/automation/manual-climate-override-guard.yaml` exists,
  validates through Home Assistant Core's blueprint schema (real YAML loader,
  not plain YAML parse), domain `automation`, generic inputs only (one climate
  entity, recalc script; no live entity names).
- AC-impl-2: Guard behaviour per design where the blueprint medium permits:
  qualifying-attribute diff vs baseline + settle window, provisional vs committed
  (`input_datetime` hold-until helper), policy self-write discrimination via the
  registration contract, unavailable→available never arms, explicit-off vacancy
  cancels (unknown never), safety entries act above hold per configured
  priority, release fires the recalc interface once (no stale setpoint restore),
  hold re-arms from latest genuine edit.
- AC-impl-3: Helper/script provisioning is explicit: `examples/provisioning.yaml`
  (helpers + register script implementing slot fill/ack/confirm per design
  contract) plus README section; blueprint creates no helpers magically.
- AC-impl-4: Permanent tests in this repo execute the actual blueprint YAML
  under pytest-homeassistant (synthetic climate, mocked actions, controlled
  time): manual edit arms hold; registered policy write does not; second edit
  extends; reconnect does not arm; vacancy semantics; expiry→recalc; safety
  priority. Uncovered design corners are listed as limitations, never claimed.
- AC-impl-5: Optional recirculation module behind enable input, per design
  recirculation section (OR demand, debounce, disabled=unknown, hold pause).

## Non-goals

No live HA instance changes, no deployment, no physical-device claims.
Frontend import UX unverified without a safe instance (report as such).

## Acceptance anchors
- AC-18: Blueprint YAML exists at blueprints/automation/manual-climate-override-guard.yaml and validates through Core blueprint schema.
- AC-19: Guard behaviour in blueprint medium (diff/settle, provisional/committed, registration, vacancy, safety, release/recalc, rearm) per r15 oracles S1-S7.
- AC-20: Provisioning explicit in examples/provisioning.yaml; blueprint creates no helpers.
- AC-21: Permanent repo tests execute actual blueprint YAML (seven named scenarios).
- AC-22: Optional recirculation module behind enable input (default off), disabled=unknown subset per r15 AD-46.
