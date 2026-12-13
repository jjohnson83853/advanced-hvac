# Manual climate-override protection — public source research

Date: 2026-12-13. Sources fetched and read (copies inspected in /tmp during
research): panhans Advanced Heating Control V5, francois09 HA_BP_heating
(successor suite), xman2000 Temperate changeover blueprint, EN 16798-1 Smart
Setpoint Blueprint v5.2.0 (forum + linked gist). Entity-agnostic: nothing here
depends on any specific installed configuration.

Spec criteria: genuine-edit detection, ≥2h re-armable hold, restart
persistence, own-write discrimination, vacancy/unknown handling, °F support,
safety priority, bolt-on (guard) vs full controller.

## Advanced Heating Control V5 (panhans) — full TRV room controller

- **Detection: yes, context-based.** State trigger on TRV `temperature`
  attribute (5s for:). `is_ui_change` = trigger context `user_id` present;
  `is_physical_change` = no user_id and no parent_id, both states valid.
  These feed `is_reset`, which syncs/reset adjustments.
- **Hold: no timed guard.** "Adjustments & Overrides" are scheduled
  temperature entries (timestamp + days), not a detected-edit hold-until.
  No persistent hold deadline helper found.
- **°F: nominal.** `input_fahrenheit` toggle exists, self-described untested.
- **Shape: full controller** for thermostatic radiator valves (eco/comfort
  temps it owns), plus frost/window/liming protections. Not a bolt-on guard
  for central climate entities.
- **Borrow:** context classification — user_id present ⇒ UI/app edit;
  no user/parent but valid from/to ⇒ physical edit; parent_id ⇒ automation.

## francois09 successor (HA_BP_heating, 7-blueprint suite) — TRV-centric

- **Detection: hardware-coupled.** `heater_switch_mode` reacts when the TRV
  preset_mode flips to `manual` and temperature differs from selected_temp,
  after a selector `timer` debounce (room_link uses 3 min). Depends on TRVs
  exposing preset manual/auto — not portable to generic climate entities.
- **Hold: yes, timer helper.** `override_timer` (timer entity) started at
  6:00:00 on manual detection — exceeds 2h, but duration is a helper
  property, not a blueprint input; re-arm on repeated edits not evident.
- **Persistence:** timer + manual_boolean helpers survive restart; boot
  management blueprint adds post-boot debounce so reconnects aren't read
  as manual edits.
- **Own-write discrimination:** via preset_mode=auto debounce boolean, not
  context. **Vacancy:** occupancy_boolean input exists; unknown handling
  not explicit. **°F:** none found in YAML.
- **Borrow:** timer-helper persistence, boot/reconnect debounce, visible
  manual boolean. **Reject:** preset_mode detection mechanism.

## Temperate (xman2000) — mode changeover controller

- **Detection: commanded-state + settle.** Remembers last commanded hvac
  mode in `input_text`; a differing mode must persist `settle_time`
  (default 20s, 5–120) before counting as manual. Catches physical,
  dashboard, app, and other-automation changes uniformly.
- **Hold: indefinite.** `input_boolean` manual_override until "Back to
  auto"; no timed release, no deadline persistence. `mode: queued`.
- **Restart:** deliberately does not end a hand change on HA restart.
- **Limits:** mode-only (not setpoint), full heat/cool controller, no °F
  handling found, no vacancy/safety priority layer.
- **Borrow:** settle + commanded-state fallback for integrations whose
  context doesn't identify the writer.

## EN 16798-1 Smart Setpoint (Ecronika, v5.2.0) — closest guard semantics

- **Detection: context-based, two sensitivities.** Strict = user_id context
  (dashboard/app only); Lenient (default) = best-effort physical detection.
  Echo filter ignores its own write-backs; reconnects excluded.
- **Hold: yes, configurable.** Optional persistent hold: manual change arms
  `input_datetime` hold-until for `manual_hold_minutes` (default 75 — below
  our 120 floor but configurable); immediate grace period always applies.
- **Safety priority: yes.** Window-open is absolute priority above manual
  handling; frost/mold/dewpoint floors in core calc.
- **Hard limit: °C-only** — automation stops with critical log if the
  thermostat reports °F. Also a full policy: computes and enforces a
  setpoint every 15 minutes; adopting it replaces existing policy.
- **Borrow (patterns, not code):** grace + hold-until helper contract,
  strict/lenient detection modes, safety-above-manual ordering.

## Verdict

No public source satisfies the spec as-is. EN 16798 has the right guard
semantics but is °C-only and owns policy; francois09 times manual holds but
only via TRV preset_mode hardware; Temperate's settle/commanded-state is
the portable detection fallback but has no timed hold; AHC V5 classifies
writers by context but is a full TRV controller with schedule adjustments.

**Original guard blueprint (architecture A)** borrowing:
1. Context classification first (user_id ⇒ manual UI/app edit; parent_id ⇒
   automation/policy write; neither + valid states ⇒ physical edit),
   Temperate-style commanded-state + settle as fallback where context is
   absent.
2. EN 16798 grace period + persistent `input_datetime` hold-until
   (default 120 min, re-armed from latest genuine edit).
3. francois09 boot/reconnect debounce so unavailable→available never arms.
4. Visible state: hold boolean, hold-until datetime, last-edit timestamp,
   manual release input_boolean/input_datetime reset.
5. Safety inputs evaluated above hold by configured priority; vacancy-off
   bypass only when occupancy is explicitly off (unknown never bypasses).
6. Unit-agnostic: compare deltas/attributes without assuming °C; read
   `temperature_unit` from the climate entity, never hard-stop on °F.

Unverified: whether any given integration exposes usable context on
physical edits (per-integration; must be spiked generically with a test
climate, e.g. HA `generic_thermostat`/`demo` climate in the test harness).

## Optional #8 module: portable-filter recirculation demand

Separately enable-able module in the same blueprint. Entity-agnostic
inputs: `fan_demand_entities` (list), `manual_request_switch`,
`thermostat_targets` (list), on/off runtime minutes, unknown-state policy,
off-debounce. Demand = manual switch on OR any fan_demand entity on.
Reference instance values (owner-supplied 2026-12-13):

- Fan demand triggers (state → `on`):
  `fan.dining_room_air_filter`, `fan.winix_dining_room`
- Manual request switch trigger (state → `on` or `off`, i.e. re-evaluate
  demand on either edge): `switch.recirculate_air_switch`

Behavior preserved from the live controller: 60 min on / 0 min off per
hour cycle unless instance config proves otherwise; explicit all-off
yields zero demand; unknown purifier/thermostat states follow configured
policy; startup reconciliation without output flapping; physical
temperature holds preserved; recirculation demand must respect an active
#7 manual hold on its thermostat targets. Parity tests against captured
live behavior required before replacing the existing controller.
