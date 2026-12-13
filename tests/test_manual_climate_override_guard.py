"""Permanent tests for the manual climate override guard blueprint (T10).

RED phase: authored against r20 spec AC18/AC19(S1-S8)/AC22 before T9 lands;
executed against the placeholder blueprint they must FAIL with named
absent-blueprint schema/assertion classes (collection still succeeds on the
Core pin). GREEN phase (post-T9) is the only completion evidence.

Test config (AC19): settle_seconds=5, hold_minutes=120 (default unless stated).
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timedelta, timezone

import pytest

from conftest import (
    AD46_OBJECT_INPUTS,
    AD48_HELPER_INPUTS,
    CLIMATE,
    GUARD_MIRROR,
    HOLD_ACTIVE,
    HOLD_UNTIL,
    LAST_EDIT,
    RECIRC_LAST,
    RECALC,
    BOUNDARY,
    SLOTS,
    T0,
    advance,
    build_instance_inputs,
    call_correlation,
    call_kwargs,
    call_register,
    construct_blueprint,
    input_by_norm,
    load_blueprint_dict,
    blueprint_inputs,
    _norm,
    parse_corr_pair,
    parse_dt,
    read_slot_json,
    selector_of,
    synthetic_climate,
)

EPOCH_SENTINEL = datetime(1970, 1, 1, tzinfo=timezone.utc)
# T0/BOUNDARY live in conftest (guard fixture freezes there at attach).
# _setup_at advances the freezer +1s before scenario edits, so the first
# edit is stamped T0+1s and its committed deadline is (T0+1s)+120min.


def _entity_selector(spec):
    sel = selector_of(spec)
    return sel.get("entity") if isinstance(sel, dict) else None


def _provisioning_entity_ids() -> set[str]:
    from conftest import PROVISIONING_PATH
    from homeassistant.util import yaml as yaml_util

    try:
        prov = yaml_util.load_yaml(str(PROVISIONING_PATH))
    except Exception:
        return set()
    ids: set[str] = set()
    if isinstance(prov, dict):
        for section in prov.values():
            if isinstance(section, dict):
                for name in section:
                    base = re.sub(r"[^a-z0-9]+", "_", str(name).lower()).strip("_")
                    ids.add(base)
                    ids.add(str(name))
    return ids


def _assert_no_live_defaults(spec, prov_ids, where):
    default = spec.get("default") if isinstance(spec, dict) else None
    sel = selector_of(spec)
    if "entity" not in sel:
        # Numeric/boolean/object tuning inputs carry mandated defaults
        # (AD-48: hold_minutes=120, settle_seconds=10, ...); only
        # entity-selector inputs must default to empty (no live defaults).
        if isinstance(default, str) and default in prov_ids:
            raise AssertionError(f"default equals provisioned entity id on {where}: {default!r}")
        return
    assert default in (None, "", [], {}), f"live default on {where}: {default!r}"
    if isinstance(default, str) and default in prov_ids:
        raise AssertionError(f"default equals provisioned entity id on {where}: {default!r}")


# ---------------------------------------------------------------- AC18 ----

def test_ac18_blueprint_constructs_through_core_schema():
    data = load_blueprint_dict()
    assert isinstance(data, dict), "blueprint YAML loaded to None/absent (placeholder) — AC18 RED"
    bp = construct_blueprint(data)  # must not raise on pinned Core
    assert bp is not None
    meta = data.get("blueprint") or {}
    assert meta.get("domain") == "automation"


def test_ac18_climate_and_script_inputs_by_name():
    data = load_blueprint_dict()
    assert isinstance(data, dict), "blueprint absent (placeholder) — AC18 RED"
    construct_blueprint(data)
    inputs = blueprint_inputs(data)
    by_norm = {_norm(k): (k, v) for k, v in inputs.items()}
    # exactly one climate entity input named climate, domain-filtered to climate
    assert "climate" in by_norm, f"no input named climate; have {sorted(by_norm)}"
    ent = _entity_selector(by_norm["climate"][1]) or {}
    assert isinstance(ent, dict)
    filt = ent.get("filter") or {}
    assert filt.get("domain") == "climate", f"climate selector filter != climate domain: {ent!r}"
    # recalc_action / register_script: entity selectors filtered {domain: script}
    for name in ("recalc_action", "register_script"):
        assert name in by_norm, f"missing script input {name}; have {sorted(by_norm)}"
        ent = _entity_selector(by_norm[name][1]) or {}
        assert isinstance(ent, dict), f"{name} selector is not an entity selector: {ent!r}"
        filt = ent.get("filter") or {}
        assert filt.get("domain") == "script", f"{name} filter != {{domain: script}}: {ent!r}"


def test_ac18_ad48_helper_inputs_present_no_live_defaults():
    data = load_blueprint_dict()
    assert isinstance(data, dict), "blueprint absent (placeholder) — AC18 RED"
    construct_blueprint(data)
    by_norm = {_norm(k): (k, v) for k, v in blueprint_inputs(data).items()}
    for name in AD48_HELPER_INPUTS:
        assert name in by_norm, f"AD-48 helper input {name} missing; have {sorted(by_norm)}"
        ent = _entity_selector(by_norm[name][1])
        assert isinstance(ent, dict), f"{name} must be an entity-selector input: {ent!r}"
    slot_inputs = [k for k in by_norm if "slot" in k]
    slot_nums = sorted(int(re.search(r"(\d+)$", k).group(1)) for k in slot_inputs if re.search(r"(\d+)$", k))
    assert slot_nums == list(range(1, 9)), f"expected 8 slot inputs 1..8, got {slot_inputs}"
    prov_ids = _provisioning_entity_ids()
    for name, (_k, spec) in by_norm.items():
        _assert_no_live_defaults(spec, prov_ids, name)


def test_ac18_object_selector_inputs_accepted_on_pin():
    data = load_blueprint_dict()
    assert isinstance(data, dict), "blueprint absent (placeholder) — AC18 RED"
    construct_blueprint(data)  # schema rejection here = blocker to planner (AD-46 gate)
    by_norm = {_norm(k): (k, v) for k, v in blueprint_inputs(data).items()}
    for name in AD46_OBJECT_INPUTS:
        assert name in by_norm, f"AD-46 object input {name} missing; have {sorted(by_norm)}"
        sel = selector_of(by_norm[name][1])
        assert "object" in sel, f"{name} selector is not object type: {sel!r}"


# -------------------------------------------------------------- helpers ----

async def _setup_at(guard, freezer, when=T0, **climate_kw):
    guard.assert_ready()
    hass = guard.hass
    freezer.move_to(when)
    synthetic_climate(hass, **climate_kw)
    await hass.async_block_till_done()
    # startup/baseline run at a tick before the scenario edit
    await advance(hass, freezer, when + timedelta(seconds=1))
    return hass


def _hold_until(guard):
    return guard.hold_until_dt()


def _is_sentinel(dt):
    return dt is None or dt == EPOCH_SENTINEL or str(dt).startswith("1970-01-01")


async def _tick_to(guard, freezer, when):
    await advance(guard.hass, freezer, when)


# ------------------------------------------------------------------ S1 ----

@pytest.mark.asyncio
async def test_s1_manual_edit_arms_provisional_then_commits(guard, freezer):
    hass = await _setup_at(guard, freezer, T0)
    assert _is_sentinel(_hold_until(guard))
    # Qualifying edit at t0 (minute-boundary -4s).
    synthetic_climate(hass, temperature=23)
    await hass.async_block_till_done()
    assert guard.state(HOLD_ACTIVE) == "on", "provisional hold-active must be on same event"
    assert _is_sentinel(_hold_until(guard)), "committed hold-until must stay sentinel pre-settle"
    assert guard.last_edit_dt() == T0 or (guard.last_edit_dt() and abs((guard.last_edit_dt() - T0).total_seconds()) <= 1)
    last_trig_0 = guard.automation_last_triggered()
    # Real minute-boundary trigger fires (not synthetic t0+4 tick): no verdict yet
    # (boundary is only 4s after edit < 5s settle), hold-until still sentinel.
    await advance(hass, freezer, BOUNDARY)
    last_trig_1 = guard.automation_last_triggered()
    assert last_trig_1 is not None and (last_trig_0 is None or last_trig_1 > last_trig_0), \
        "real time_pattern minute-boundary run did not occur (last_triggered must advance)"
    assert _is_sentinel(_hold_until(guard)), "verdict before settle-not-before (boundary < settle)"
    assert "provisional" in guard.guard_state()
    # By settle+one tick: committed == edit + 120min exactly, unattributed.
    await _tick_to(guard, freezer, BOUNDARY + timedelta(seconds=60))
    # Edit stamped T0+1s (_setup_at +1s advance); deadline = edit + 120min.
    assert _hold_until(guard) == (T0 + timedelta(seconds=1)) + timedelta(minutes=120)
    assert guard.last_edit_dt() == T0 + timedelta(seconds=1)
    assert "policy-intent" not in guard.attribution()
    assert "unattributed" in guard.attribution() or "none" not in guard.attribution()
    assert guard.state(HOLD_ACTIVE) == "on"


@pytest.mark.asyncio
async def test_s2_registered_policy_write_does_not_hold_and_echo_without_confirm_commits(guard, freezer):
    hass = await _setup_at(guard, freezer, T0)
    assert _is_sentinel(_hold_until(guard))
    # Register (real script) then write expected, confirm pre-settle.
    await call_register(hass, mode="register", writer="policy1", k="s2key",
                        expected={"temperature": 24})
    await hass.async_block_till_done()
    records = read_slot_json(hass)
    rec = next((r for r in records if r.get("k") == "s2key"), None)
    assert rec is not None and "g" in rec and "r" in rec, f"slot JSON missing g/r_reg: {records}"
    synth_t = T0 + timedelta(seconds=2)
    freezer.move_to(synth_t)
    synthetic_climate(hass, temperature=24)
    await hass.async_block_till_done()
    await call_register(hass, mode="confirm", writer="policy1", k="s2key",
                        g=rec["g"], r_reg=rec["r"])
    await _tick_to(guard, freezer, BOUNDARY + timedelta(seconds=60))
    assert _is_sentinel(_hold_until(guard)), "corroborated policy write must not commit"
    assert guard.attribution() == "policy-intent-matched-corroborated"
    assert guard.state(HOLD_ACTIVE) == "off"
    # Negative arm: identical echo without confirm commits unattributed.
    t1 = BOUNDARY + timedelta(seconds=120)
    freezer.move_to(t1)
    await call_register(hass, mode="register", writer="policy1", k="s2key2",
                        expected={"temperature": 25})
    await hass.async_block_till_done()
    freezer.move_to(t1 + timedelta(seconds=1))
    synthetic_climate(hass, temperature=25)
    await hass.async_block_till_done()
    await _tick_to(guard, freezer, t1 + timedelta(seconds=70))
    assert _hold_until(guard) == (t1 + timedelta(seconds=1)) + timedelta(minutes=120)
    assert "unattributed" in guard.attribution()


@pytest.mark.asyncio
async def test_s3_second_edit_extends_hold(guard, freezer):
    hass = await _setup_at(guard, freezer, T0)
    synthetic_climate(hass, temperature=23)
    await hass.async_block_till_done()
    assert guard.state(HOLD_ACTIVE) == "on"
    t2 = T0 + timedelta(minutes=30)
    freezer.move_to(t2)
    synthetic_climate(hass, temperature=26)
    await hass.async_block_till_done()
    assert guard.last_edit_dt() == t2 or abs((guard.last_edit_dt() - t2).total_seconds()) <= 1
    assert _is_sentinel(_hold_until(guard)), "committed unchanged until second settle"
    await _tick_to(guard, freezer, t2 + timedelta(seconds=70))
    assert _hold_until(guard) == t2 + timedelta(minutes=120)


@pytest.mark.asyncio
async def test_s4_reconnect_does_not_arm(guard, freezer):
    hass = await _setup_at(guard, freezer, T0)
    before_until, before_edit = _hold_until(guard), guard.last_edit_dt()
    hass.states.async_set(CLIMATE, "unavailable", {})
    await hass.async_block_till_done()
    t1 = T0 + timedelta(seconds=30)
    freezer.move_to(t1)
    synthetic_climate(hass, temperature=27)
    await hass.async_block_till_done()
    await _tick_to(guard, freezer, t1 + timedelta(seconds=65))
    assert guard.state(HOLD_ACTIVE) == "off"
    assert _hold_until(guard) == before_until
    assert guard.last_edit_dt() == before_edit


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "guard",
    [{"occupancy_entry": {"entity": "binary_sensor.mco_occupancy"}}],
    indirect=True,
)
async def test_s5_vacancy_cancels_exactly_one_correlated_recalc(guard, freezer):
    guard.assert_ready()
    hass = guard.hass
    freezer.move_to(T0)
    synthetic_climate(hass, temperature=21)  # baseline first
    await hass.async_block_till_done()
    await advance(hass, freezer, T0 + timedelta(seconds=1))
    synthetic_climate(hass, temperature=23)  # qualifying edit -> provisional
    await hass.async_block_till_done()
    # Fixture: occupancy entity explicitly off while provisional.
    hass.states.async_set("binary_sensor.mco_occupancy", "off", {})
    await hass.async_block_till_done()
    # First tick after the edit is the vacancy-cancel tick (discharge there);
    # supply the ok result before any further tick so no timeout retry fires.
    await advance(hass, freezer, BOUNDARY)
    assert guard.state(HOLD_ACTIVE) == "off"
    assert _is_sentinel(_hold_until(guard)), "vacancy cancel: no commit by settle+tick"
    calls = guard.recalc_calls()
    assert len(calls) == 1, f"vacancy discharge at cancel tick expected 1, got {len(calls)}"
    pair0 = parse_corr_pair(call_correlation(calls[0]))
    assert pair0 is not None, f"recalc call lacks correlation_id: {call_kwargs(calls[0])}"
    assert pair0[0] in guard.mirror(), "mirror R correlation must be rendered while in-flight"
    # Policy ok result consumed (AC19 S5): no timeout retries afterwards.
    corr0 = call_correlation(calls[0])
    assert corr0, f"discharge call lacks correlation_id: {call_kwargs(calls[0])}"
    hass.states.async_set("input_text.recalc_result", f"{corr0}:ok", {})
    await hass.async_block_till_done()
    await advance(hass, freezer, BOUNDARY + timedelta(seconds=180))
    calls = guard.recalc_calls()
    assert len(calls) == 1, f"expected exactly one discharge recalc, got {len(calls)}"
    assert guard.guard_state(), "guard_state must be rendered after consumption"
    # ok result consumed: no further calls on redelivery / ticks.
    leaked = call_correlation(calls[0])
    if leaked:
        hass.states.async_set("input_text.recalc_result", "off", {})
        hass.states.async_set("input_text.recalc_result", f"{leaked}:ok", {})
        await hass.async_block_till_done()
    await advance(hass, freezer, BOUNDARY + timedelta(seconds=300))
    assert len(guard.recalc_calls()) == 1
    assert guard.forbidden_climate_calls() == 0


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "guard",
    [{"occupancy_entry": {"entity": "binary_sensor.mco_occupancy"}}],
    indirect=True,
)
async def test_s5b_unknown_occupancy_settles_normally(guard, freezer):
    hass = await _setup_at(guard, freezer, T0)
    hass.states.async_set("binary_sensor.mco_occupancy", "unknown", {})
    synthetic_climate(hass, temperature=23)
    await hass.async_block_till_done()
    await _tick_to(guard, freezer, BOUNDARY + timedelta(seconds=60))
    edit = guard.last_edit_dt()
    assert edit is not None and _hold_until(guard) == edit + timedelta(minutes=120)


@pytest.mark.asyncio
async def test_s6_expiry_recalc_once_then_error_retries_with_fresh_correlation(guard, freezer):
    hass = await _setup_at(guard, freezer, T0)
    synthetic_climate(hass, temperature=23)
    await hass.async_block_till_done()
    await _tick_to(guard, freezer, BOUNDARY + timedelta(seconds=60))
    # Edit stamped T0+1s (_setup_at +1s advance); deadline = edit + 120min.
    assert _hold_until(guard) == (T0 + timedelta(seconds=1)) + timedelta(minutes=120)
    deadline = _hold_until(guard)
    # Tick only to the first minute boundary at/after the deadline (the
    # expiry tick), so the error result below arrives before the 30s
    # timeout would otherwise fire a retry on the next tick.
    expiry_tick = deadline.replace(second=0, microsecond=0) + timedelta(minutes=1)
    await _tick_to(guard, freezer, expiry_tick)
    calls = guard.recalc_calls()
    assert len(calls) == 1, f"expiry must call recalc exactly once, got {len(calls)}"
    assert guard.forbidden_climate_calls() == 0, "guard must never climate.set_* (no stale restore)"
    pair1 = parse_corr_pair(call_correlation(calls[0]))
    assert pair1 is not None and pair1[0] in guard.mirror()
    # error result: pending retained, retry >=60s tick with fresh correlation, calls==2 only after.
    if call_correlation(calls[0]):
        hass.states.async_set("input_text.recalc_result", f"{call_correlation(calls[0])}:error", {})
        await hass.async_block_till_done()
    n = len(guard.recalc_calls())
    assert n == 1, "error must not re-call within same tick/attempt"
    # First tick at/after retry_after (error tick + 60s); stop there so the
    # assert below observes exactly the one retry, not a further retry tick.
    retry_tick = expiry_tick + timedelta(seconds=60)
    await _tick_to(guard, freezer, retry_tick)
    calls2 = guard.recalc_calls()
    assert len(calls2) == 2, f"retry at next tick expected, got {len(calls2)} calls"
    pair2 = parse_corr_pair(call_correlation(calls2[-1]))
    assert pair2 is None or pair1 is None or pair2 != pair1, "retry must use fresh correlation"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "guard",
    [{"safety_entries": [{"entity": "binary_sensor.mco_safety"}]}],
    indirect=True,
)
async def test_s7_safety_unknown_defers_then_inactive_discharges_once(guard, freezer):
    hass = await _setup_at(guard, freezer, T0)
    synthetic_climate(hass, temperature=23)
    await hass.async_block_till_done()
    await _tick_to(guard, freezer, BOUNDARY + timedelta(seconds=60))
    deadline = _hold_until(guard)
    # Edit stamped T0+1s (_setup_at +1s advance); deadline = edit + 120min.
    assert deadline == (T0 + timedelta(seconds=1)) + timedelta(minutes=120)
    hass.states.async_set("binary_sensor.mco_safety", "unknown", {})
    await hass.async_block_till_done()
    await _tick_to(guard, freezer, deadline + timedelta(seconds=130))
    assert len(guard.recalc_calls()) == 0, "safety unknown must defer discharge (fail-safe)"
    assert _is_sentinel(_hold_until(guard))
    assert "pending" in guard.guard_state() or "recalc-pending" in guard.guard_state()
    # known-inactive: exactly one coalesced discharge.
    hass.states.async_set("binary_sensor.mco_safety", "off", {})
    await hass.async_block_till_done()
    await _tick_to(guard, freezer, deadline + timedelta(seconds=195))
    assert len(guard.recalc_calls()) == 1


@pytest.mark.asyncio
async def test_s8_consumed_marker_ack_window_no_stand_down(guard, freezer):
    hass = await _setup_at(guard, freezer, T0)
    # Episode 1: corroborated policy stand-down consumed at settle.
    await call_register(hass, mode="register", writer="policy1", k="s8key", expected={"temperature": 24})
    await hass.async_block_till_done()
    rec = next((r for r in read_slot_json(hass) if r.get("k") == "s8key"), None)
    assert rec is not None and "g" in rec and "r" in rec
    synthetic_climate(hass, temperature=24)
    await hass.async_block_till_done()
    await call_register(hass, mode="confirm", writer="policy1", k="s8key", g=rec["g"], r_reg=rec["r"])
    # Dropped-ack fixture (AC19 S8): remove the register service so the
    # blueprint's consumption ack run never executes; slot payloads stand
    # inside the ack window while the K marker protects the next episode.
    hass.services.async_remove("script", "register")
    await _tick_to(guard, freezer, BOUNDARY + timedelta(seconds=60))
    assert guard.attribution() == "policy-intent-matched-corroborated"
    mirror = guard.mirror()
    assert "K" in mirror, f"mirror must render consumed K marker after consumption: {mirror!r}"
    # Ack window: slot payload still stands (ack held/dropped fixture); a fresh
    # user episode settling to the consumed expected value must NOT stand down.
    assert any(r.get("k") == "s8key" for r in read_slot_json(hass)) or "consumed-slot-standing" in mirror, \
        "fixture requires consumed slot still standing inside ack window"
    t2 = BOUNDARY + timedelta(seconds=120)
    freezer.move_to(t2)
    synthetic_climate(hass, temperature=21)  # move away (new episode baseline move)
    await hass.async_block_till_done()
    freezer.move_to(t2 + timedelta(seconds=2))
    synthetic_climate(hass, temperature=24)  # user edit settles to consumed expected
    await hass.async_block_till_done()
    await _tick_to(guard, freezer, t2 + timedelta(seconds=75))
    assert "unattributed" in guard.attribution(), "K check must fire before corroboration (no stand-down)"
    assert _hold_until(guard) == (t2 + timedelta(seconds=2)) + timedelta(minutes=120)


# ---------------------------------------------------------------- AC22 ----

async def _recirc_guard(guard, freezer, extra):
    guard.assert_ready()
    return guard.hass


@pytest.mark.asyncio
async def test_ac22_disabled_recirculation_zero_target_calls(guard, freezer):
    hass = await _setup_at(guard, freezer, T0)
    for ent, st in (("person.mco_person", "home"), ("binary_sensor.mco_demand", "on"),
                    ("switch.mco_demand", "off")):
        hass.states.async_set(ent, st, {})
        await hass.async_block_till_done()
    await _tick_to(guard, freezer, BOUNDARY + timedelta(seconds=60))
    total = sum(len(v) for k, v in guard.mocks.items() if k.startswith("target:"))
    assert total == 0, f"recirc disabled must issue zero target calls, got {total}"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "guard",
    [{
        "recirc_enabled": True,
        "demand_entries": [
            {"entity": "person.mco_person", "on_state": "home"},
            {"entity": "binary_sensor.mco_demand"},
            {"entity": "switch.mco_demand"},
        ],
        "recirc_targets": [
            {"entity": "fan.mco_fan", "action": "fan.set_percentage",
             "request_parameter": 60, "static_parameters": {"mode": "heat"}},
            {"entity": "switch.mco_target", "action": "switch.turn_on",
             "request_parameter": 60},
        ],
    }],
    indirect=True,
)
async def test_ac22_heterogeneous_demand_multi_target_and_static_merge(guard, freezer):
    guard.assert_ready()
    hass = guard.hass
    # Enabled heterogeneous fixture per AC22/AD-46: instance configured via
    # indirect guard param with demand_entries + two recirc_targets above.
    freezer.move_to(T0)
    hass.states.async_set("person.mco_person", "not_home", {})
    hass.states.async_set("binary_sensor.mco_demand", "off", {})
    hass.states.async_set("switch.mco_demand", "on", {})
    synthetic_climate(hass)
    await hass.async_block_till_done()
    await advance(hass, freezer, BOUNDARY + timedelta(seconds=60))
    calls = sum(len(v) for k, v in guard.mocks.items() if k.startswith("target:"))
    assert calls == 2, f"two-target fixture: exactly one call per target, got {calls}"
    assert guard.state(RECIRC_LAST) == "on"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "guard",
    [{"safety_entries": [{"entity": "fan.mco_safety"}]}],
    indirect=True,
)
async def test_ac22_split_defaults_fan_safety_without_literal_treated_active(guard, freezer):
    hass = await _setup_at(guard, freezer, T0)
    # Same fan entity: safety entry WITHOUT active_state literal must be a
    # probe config error treated active (fan has no safety default) —
    # discharge deferred even while the fan is off.
    hass.states.async_set("fan.mco_safety", "off", {})
    synthetic_climate(hass, temperature=23)
    await hass.async_block_till_done()
    await _tick_to(guard, freezer, BOUNDARY + timedelta(seconds=60))
    deadline = _hold_until(guard)
    # Edit stamped T0+1s (_setup_at +1s advance); deadline = edit + 120min.
    assert deadline == (T0 + timedelta(seconds=1)) + timedelta(minutes=120)
    await _tick_to(guard, freezer, deadline + timedelta(seconds=130))
    assert len(guard.recalc_calls()) == 0, \
        "fan safety entry without literal is treated active: discharge must defer"
    # input_boolean demand entry without on_state = probe-disabled/unknown:
    # it must never confirm demand-on nor cancel all-off incorrectly (asserted
    # via recirc-last-request remaining unchanged while only it flips).
    before = guard.state(RECIRC_LAST)
    hass.states.async_set("input_boolean.mco_demand", "on", {})
    await hass.async_block_till_done()
    await advance(hass, freezer, deadline + timedelta(seconds=190))
    assert guard.state(RECIRC_LAST) == before


def test_ac18_no_plain_yaml_schema_claim_and_pin():
    from conftest import PINNED_CORE_VERSION
    import homeassistant.const as c

    assert c.__version__ == PINNED_CORE_VERSION
    data = load_blueprint_dict()
    assert isinstance(data, dict)
    construct_blueprint(data)
