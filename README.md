# Advanced HVAC — Home Assistant blueprints

Blueprint deliverables and their permanent tests live in this repository.
Home Assistant Core is a reference/test engine only; do not vendor it here.

## Shared Python environment (all blueprint repos)

One shared venv serves every blueprint repository, so a new repo needs no
new environment:

- Location: `~/.venvs/homeassistant-blueprints` (Python 3.14.7, via uv)
- This repo: `.venv` is a symlink to the shared venv.
- New blueprint repo: `ln -s ~/.venvs/homeassistant-blueprints <repo>/.venv`
- Core checkout (`~/projects/default/homeassistant-core`) also symlinks `.venv`
  to the same shared venv; the editable `homeassistant` install resolves there.

Contents: editable Core + `packages/pytest-homeassistant` +
`requirements_test.txt` from the Core checkout, plus the extra pinned deps in
`requirements-blueprint-extra.txt` (needed by Core's component test conftest
and the `mobile_app`/`stream`/`conversation` import chain).

Rebuild recipe (from any directory):

    uv venv --python 3.14 ~/.venvs/homeassistant-blueprints
    VIRTUAL_ENV=~/.venvs/homeassistant-blueprints uv pip install \
      -e ~/projects/default/homeassistant-core \
      -e ~/projects/default/homeassistant-core/packages/pytest-homeassistant \
      -r ~/projects/default/homeassistant-core/requirements_test.txt \
      -r requirements-blueprint-extra.txt
    cd ~/projects/default/homeassistant-core && \
      .venv/bin/python -m script.translations develop --all

Note: the full `requirements_all.txt` all-integrations set is intentionally
not installed; add pinned deps per exercised integration instead.

## Verify

    cd ~/projects/default/homeassistant-core
    .venv/bin/python -m pytest \
      tests/components/blueprint/test_default_blueprints.py \
      tests/components/automation/test_blueprint.py -q

Verified 2026-12-13: 3 passed. This proves validation + isolated runtime
execution only; frontend import UX and physical devices need a live smoke test.

Skill guidance: `homeassistant-blueprints` (in `~/.omp/agent/skills/`).

## Manual climate override guard

Blueprint: `blueprints/automation/manual-climate-override-guard.yaml`
Provisioning source: `examples/provisioning.yaml`
Design note: `docs/manual-climate-override-guard-design.md`

The guard is a cooperative bolt-on for exactly one climate entity. It arms
a hold on unattributed manual setpoint or HVAC-mode edits, stands down only
on corroborated registered policy/safety writes, defers discharge while a
configured safety entry is active or unknown, and requests a fresh policy
recalculation on release (expiry, manual release, vacancy, startup). It
never writes climate setpoints itself; the only climate-target writes it can
issue are the configured recirculation target calls (see Usage). The
blueprint creates no helpers: every helper and the register script must be
provisioned first, from `examples/provisioning.yaml`.

### Provisioning

Per instance, create one set of helpers with the exact names below. For a
second guarded climate entity, create a second, distinctly named set (same
types, initials and limits) and select that set in the second blueprint
instance; never share one set between instances.

YAML recipe: merge the top-level keys of `examples/provisioning.yaml` into
your configuration (or load its contents per domain), then restart Home
Assistant, or reload helpers/templates/scripts where a reload is offered.
UI equivalent: create each helper by hand with the same name, type and
initial value in the table below; create the template sensor from the
`template:` section and the register script from the `script:` section.
`hold_active` is a derived template sensor — it is not an `input_boolean`
and nothing writes it directly.

| Provisioned entity | Type | Initial / limits |
|---|---|---|
| `input_datetime.hold_until` | input_datetime, date+time | `1970-01-01T00:00:00` |
| `input_datetime.last_edit` | input_datetime, date+time | `1970-01-01T00:00:00` |
| `input_text.attribution` | input_text min 0 / max 255 | empty |
| `input_text.guard_state` | input_text min 0 / max 255 | empty |
| `input_text.guard_mirror` | input_text min 0 / max 255 | empty |
| `input_text.commanded_snapshot` | input_text min 0 / max 255 | empty |
| `input_text.intent_slot_1` … `input_text.intent_slot_8` | input_text min 0 / max 255, 8 slots | empty |
| `input_text.generation_seq` | input_text min 0 / max 255 | `0` |
| `input_text.generation_highwater` | input_text min 0 / max 255 | empty |
| `input_text.recalc_result` | input_text min 0 / max 255 | empty |
| `input_text.probe` | input_text min 0 / max 255 | empty |
| `input_text.recirc_last_request` | input_text min 0 / max 255 | empty |
| `input_boolean.release_request` | input_boolean | off (`false`) |
| `sensor.hold_active` | template sensor (unique_id `mco_hold_active`), derived from `guard_state`/`hold_until` | `off` at the initials above |
| `script.register` | script, mode `queued`, max 8, alias "Manual climate override register" | register/confirm/ack/probe modes |

Verification after provisioning, before adding the blueprint instance:

1. All entities above exist (Developer tools → States) with the initial
   values shown; `sensor.hold_active` reads `off`.
2. `input_text.generation_seq` reads `0`; the other text helpers are empty.
3. `script.register` is listed and callable; calling it in `probe` mode
   returns a probe response rather than an error.

Then import the blueprint (Settings → Automations & scenes → Blueprints →
Import blueprint, using the repository blueprint path/URL) and create one
automation from it per climate entity. Frontend import UX is unverified on
a live instance; the blueprint validation evidence is the Core schema load
and the test suite below, not a frontend smoke test.

### Instance contract

One blueprint instance protects one climate entity. Every input:

| Blueprint input | Meaning | Default |
|---|---|---|
| `climate` | The single climate entity this instance protects (entity selector, climate domain) | none — required |
| `recalc_action` | Policy recalculation script called on each release discharge (entity selector, script domain) | none — required |
| `register_script` | Slot register script with register/confirm/ack/probe modes (entity selector, script domain) | none — required |
| `hold_until` | Committed hold deadline helper (`input_datetime.hold_until`) | none — select provisioned entity |
| `last_edit` | Last-edit stamp helper (`input_datetime.last_edit`) | none — select provisioned entity |
| `attribution` | Current attribution verdict helper (`input_text.attribution`) | none — select provisioned entity |
| `guard_state` | Guard state helper (`input_text.guard_state`) | none — select provisioned entity |
| `guard_mirror` | Guard mirror helper, the guard's cross-run state (`input_text.guard_mirror`) | none — select provisioned entity |
| `hold_active` | Derived hold-active template sensor (`sensor.hold_active`) | none — select provisioned entity |
| `release_request` | Manual release-request helper (`input_boolean.release_request`) | none — select provisioned entity |
| `recalc_result` | Recalc result helper (`input_text.recalc_result`); the guard's mirror `R` field is the sole correlation authority for matching results | none — select provisioned entity |
| `probe` | Probe helper (`input_text.probe`) | none — select provisioned entity |
| `snapshot` | Commanded-snapshot helper (`input_text.commanded_snapshot`) | none — select provisioned entity |
| `generation_seq` | Writer generation sequence helper (`input_text.generation_seq`) | none — select provisioned entity |
| `generation_highwater` | Generation high-water helper (`input_text.generation_highwater`) | none — select provisioned entity |
| `recirc_last_request` | Recirculation last-request helper (`input_text.recirc_last_request`) | none — select provisioned entity |
| `intent_slot_1` | Register slot 1 helper (`input_text.intent_slot_1`) | none — select provisioned entity |
| `intent_slot_2` | Register slot 2 helper (`input_text.intent_slot_2`) | none — select provisioned entity |
| `intent_slot_3` | Register slot 3 helper (`input_text.intent_slot_3`) | none — select provisioned entity |
| `intent_slot_4` | Register slot 4 helper (`input_text.intent_slot_4`) | none — select provisioned entity |
| `intent_slot_5` | Register slot 5 helper (`input_text.intent_slot_5`) | none — select provisioned entity |
| `intent_slot_6` | Register slot 6 helper (`input_text.intent_slot_6`) | none — select provisioned entity |
| `intent_slot_7` | Register slot 7 helper (`input_text.intent_slot_7`) | none — select provisioned entity |
| `intent_slot_8` | Register slot 8 helper (`input_text.intent_slot_8`) | none — select provisioned entity |
| `demand_entries` | List of `{entity, on_state?}` mappings; demand is the OR of entries. Split defaults (AD-46): `binary_sensor`/`switch`/`fan` → `on_state=on`; other domains (incl. `input_boolean`) have no demand default and are treated as unknown/probe-disabled until an explicit `on_state` is given | `[]` |
| `safety_entries` | List of `{entity, active_state?}` mappings in priority order; any active or unknown entry defers discharge. Split defaults (AD-46): `binary_sensor`/`switch` → `active_state=on` only; `fan` has no safety default — a fan entry without an explicit `active_state` is a probe config error treated as active | `[]` |
| `occupancy_entry` | Single `{entity, on_state?, off_state?}` mapping (object selector); empty means vacancy release is never configured. Explicit off (known inactive) can release a hold; unknown never does | `{}` |
| `recirc_targets` | List of `{entity, action, request_parameter, static_parameters?, fan_only_safe?}` mappings; each demand episode fans out one call per target with that entry's literals/static parameters merged in | `[]` |
| `hold_minutes` | Hold length after a committed unattributed edit (minutes, 1–10080) | `120` |
| `settle_seconds` | Classification settle window before an episode verdict commits (seconds, 5–120) | `10` |
| `recalc_timeout_seconds` | Recalc result timeout before retry (seconds, 10–300) | `30` |
| `recalc_retry_seconds` | Recalc retry interval while a release is pending (seconds, 10–3600) | `60` |
| `recirc_enabled` | Enables the optional recirculation module | `false` |
| `debounce_seconds` | Recirculation demand debounce (seconds, 0–3600) | `60` |
| `recirc_on_minutes` | Recirculation on-time per episode (minutes, 1–1440) | `60` |

Object-entry defaults are split by predicate (AD-46): demand defaults are
`binary_sensor`/`switch`/`fan` → on; safety defaults are
`binary_sensor`/`switch` → on only. Entries with a missing required field
or a domain with no default are probe-disabled and fail safe (treated as
unknown/active for their predicate), never as a false off. The per-entry
object editor UX in the frontend is unverified.

### Usage

Registering a policy write (writer sequence). A policy automation that
writes the climate entity must register its intent before the write and
confirm after it, so the guard can corroborate the write instead of arming
a hold:

1. Call `script.register` with `mode: register`, a writer id, the expected
   setpoint/mode values, and an idempotency key. Capture
   `response_variable` (`g`, `r_reg`).
2. Check `sensor.hold_active` is explicitly `off` before writing (never
   write into an active or unknown hold state on assumption).
3. Perform the climate write.
4. Call `script.register` with `mode: confirm` and the captured `g`/`r_reg`
   so the guard can match the observed change to this registration.

On release, the guard records its correlation in the mirror `R` field
before calling `recalc_action`; a recalc result matches only when its
correlation exactly equals the mirror's current pair, so a policy
recalculation must treat the mirror `R` as the sole correlation authority.
An unmatched or timed-out result leaves the release pending for retry
(`recalc_timeout_seconds`, then `recalc_retry_seconds`).

Release control: turn `input_boolean.release_request` on to request a
manual release; the guard clears it after acting.

Hold visibility: `sensor.hold_active` shows whether a hold is in effect;
`input_datetime.hold_until` shows the committed deadline;
`input_text.guard_mirror` carries the guard's episode, attribution and
correlation fields for debugging.

Recirculation: set `recirc_enabled: true`, list demand sensors in
`demand_entries`, and list one entry per target in `recirc_targets`.
Demand is active when any entry matches its `on_state`; after
`debounce_seconds` the guard calls each target's action once per episode
for `recirc_on_minutes`, pausing while a hold is active. With
`recirc_enabled: false` (default), demand produces no target calls.

### Testing

    .venv/bin/python -m pytest tests/test_manual_climate_override_guard.py -q

This runs on the pinned `homeassistant 2026.12.0.dev0`. Recorded evidence:
RED baseline 17 failed / 0 errors against the placeholder blueprint, then
GREEN 17/17 passed (exit 0, verified twice). Tests are synthetic and
in-process: mocked recalc/register scripts and synthetic climate entities,
no live instance or network.

Environment recipe: use the shared venv above — either
`source .venv/bin/activate` or the direct path `.venv/bin/python`. The
editable Core checkout is read-only in this environment (at
`/home/opencode/projects/default/homeassistant-core` per spec W05; that
path is environment-specific, not a repo requirement — run the doctor/T0
check for your checkout location before rebuilding the venv).

### Limitations

- Attribution limits (AD-47): Home Assistant state triggers do not expose
  who made a climate change, so rule-2 "manual evidence" labelling is out.
  An unattributed change arms a hold; only a corroborated registered
  policy/safety write stands it down. By owner decision, ambiguous changes
  arm the hold rather than being let through.
- Trajectory invisibility: changes inside a single climate state write, or
  fully reverted between guard runs, are not observable and cannot affect
  classification; a failed mirror write delays arming to the next
  successful run.
- No live-instance verification of owner integrations: wall-thermostat and
  UI/dashboard write paths are untested on real hardware — evidence is
  generic synthetic climate entities only. Frontend blueprint import and
  object-editor UX are likewise unverified.
- Persistence: the guard writes its mirror first, and a committed hold
  survives restart until its `hold_until` deadline; provisional holds are
  re-derived after restart. Periodic sweeps run at 60 s granularity.
- Units: the guard is setpoint-agnostic and never writes climate setpoints
  (except configured recirculation target calls), so °F and °C instances
  behave identically; expected values in registrations use the climate
  entity's own units.
