"""Repo-local harness for the manual climate override guard blueprint (T10, AD-45).

Pin: Home Assistant Core 2026.12.0.dev0 asserted at import/collection time.
Fixtures ``hass``/``freezer`` come from the pytest-homeassistant pytest11
entry point (shared repo venv per README). The blueprint is loaded through
Core's real automation blueprint schema (``models.Blueprint`` +
``AUTOMATION_BLUEPRINT_SCHEMA`` via a patch_blueprint-adapted loader), never
via a plain-YAML parse claim.
"""

from __future__ import annotations

import os
import time

# Deterministic UTC for naive-datetime timestamp conversion: HA's
# as_timestamp() calls naive .timestamp(), which uses the SYSTEM local TZ.
# On hosts west of UTC that shifts input_datetime deadline epochs by hours.
os.environ["TZ"] = "UTC"
if hasattr(time, "tzset"):
    time.tzset()

import contextlib
import json
import pathlib
import re
import types
from datetime import datetime, timedelta, timezone
from typing import Any
from unittest.mock import patch

import pytest
from pytest_homeassistant.common import (
    async_fire_time_changed,
    async_mock_service,
)

import homeassistant.const as ha_const

@pytest.hookimpl(tryfirst=True)
def pytest_configure(config) -> None:
    # pytest-homeassistant requires asyncio_mode=auto (its README); this repo
    # has no pyproject pytest config, so set it here before collection runs
    # async fixtures (T10 allowed writes are only conftest + the test file).
    try:
        config.inicfg["asyncio_mode"] = "auto"
        config.inicfg["asyncio_default_fixture_loop_scope"] = "function"
    except Exception:
        pass


PINNED_CORE_VERSION = "2026.12.0.dev0"
assert ha_const.__version__ == PINNED_CORE_VERSION, (
    f"Core pin mismatch: homeassistant.const.__version__={ha_const.__version__!r}, "
    f"required {PINNED_CORE_VERSION!r} (retest on the pinned venv; never run silently)"
)

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
BLUEPRINT_PATH = REPO_ROOT / "blueprints" / "automation" / "manual-climate-override-guard.yaml"
PROVISIONING_PATH = REPO_ROOT / "examples" / "provisioning.yaml"
BLUEPRINT_REL_PATH = "manual-climate-override-guard.yaml"

# Entity ids the test instance configures (provisioning names, AD-48).
CLIMATE = "climate.mco_climate"
RECALC = "script.mco_recalc"
REGISTER = "script.register"
HOLD_UNTIL = "input_datetime.hold_until"
LAST_EDIT = "input_datetime.last_edit"
ATTRIBUTION = "input_text.attribution"
GUARD_STATE = "input_text.guard_state"
GUARD_MIRROR = "input_text.guard_mirror"
SNAPSHOT = "input_text.commanded_snapshot"
HOLD_ACTIVE = "sensor.hold_active"
RELEASE_REQUEST = "input_boolean.release_request"
RECALC_RESULT = "input_text.recalc_result"
PROBE = "input_text.probe"
GENERATION_SEQ = "input_text.generation_seq"
GENERATION_HIGHWATER = "input_text.generation_highwater"
RECIRC_LAST = "input_text.recirc_last_request"
SLOTS = [f"input_text.intent_slot_{i}" for i in range(1, 9)]

# Scenario epoch (AC19 S1 fixture alignment): BOUNDARY is a minute boundary,
# T0 is 4s before it. The guard fixture freezes the clock at T0 BEFORE the
# automation instance is set up, so the blueprint's time_pattern tracker is
# scheduled from T0 (not the host wall clock, which is later than these dates).
BOUNDARY = datetime(2026, 1, 1, 12, 1, 0, tzinfo=timezone.utc)
T0 = BOUNDARY - timedelta(seconds=4)

# AD-48 helper/template input names (normalized: '-'/'_' collapsed to '_').
AD48_HELPER_INPUTS = [
    "hold_until", "last_edit", "attribution", "guard_state", "guard_mirror",
    "hold_active", "release_request", "recalc_result", "probe", "snapshot",
    "generation_seq", "generation_highwater", "recirc_last_request",
]
AD46_OBJECT_INPUTS = ["demand_entries", "safety_entries", "occupancy_entry", "recirc_targets"]


def _norm(name: Any) -> str:
    return re.sub(r"[-_]+", "_", str(name)).strip("_").lower()


def load_blueprint_dict() -> Any:
    """Load blueprint YAML through Core's YAML loader (not json/yaml claim)."""
    from homeassistant.util import yaml as yaml_util

    if not BLUEPRINT_PATH.exists():
        return None
    return yaml_util.load_yaml(str(BLUEPRINT_PATH))


def construct_blueprint(data: Any) -> Any:
    """Construct through Core blueprint models + automation schema."""
    from homeassistant.components.automation.config import AUTOMATION_BLUEPRINT_SCHEMA
    from homeassistant.components.blueprint import models

    return models.Blueprint(
        data, expected_domain="automation", schema=AUTOMATION_BLUEPRINT_SCHEMA
    )


def blueprint_inputs(data: Any) -> dict[str, Any]:
    if not isinstance(data, dict):
        return {}
    # Blueprint inputs live under blueprint: -> input: in the YAML file.
    meta = data.get("blueprint")
    raw = (meta.get("input") if isinstance(meta, dict) else None) or data.get("input") or {}
    return raw if isinstance(raw, dict) else {}


def input_by_norm(data: Any, normalized: str) -> tuple[str | None, Any]:
    for key, spec in blueprint_inputs(data).items():
        if _norm(key) == _norm(normalized):
            return key, spec
    return None, None


def selector_of(spec: Any) -> dict[str, Any]:
    if isinstance(spec, dict):
        sel = spec.get("selector")
        if isinstance(sel, dict):
            return sel
    return {}


def parse_dt(value: Any) -> datetime | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    try:
        dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


@contextlib.contextmanager
def patch_blueprint(data_path: pathlib.Path):
    """patch_blueprint-adapted loader (Core test_blueprint pattern)."""
    from homeassistant.components.automation.config import AUTOMATION_BLUEPRINT_SCHEMA
    from homeassistant.components.blueprint import models
    from homeassistant.core import callback
    from homeassistant.util import yaml as yaml_util

    @contextlib.contextmanager
    def _cm():
        yield

    orig_load = models.DomainBlueprints._load_blueprint

    @callback
    def mock_load_blueprint(self, path):  # noqa: ANN001
        if path != BLUEPRINT_REL_PATH:
            return orig_load(self, path)
        return models.Blueprint(
            yaml_util.load_yaml(str(data_path)),
            expected_domain=self.domain,
            path=path,
            schema=AUTOMATION_BLUEPRINT_SCHEMA,
        )

    with patch(
        "homeassistant.components.blueprint.models.DomainBlueprints._load_blueprint",
        mock_load_blueprint,
    ):
        yield


def build_instance_inputs(data: Any, extra: dict[str, Any] | None = None) -> dict[str, Any]:
    """Map AD-48 entity inputs (by normalized name) + slot inputs to entity ids."""
    wanted: dict[str, Any] = {
        "climate": CLIMATE,
        "recalc_action": RECALC,
        "register_script": REGISTER,
        "hold_until": HOLD_UNTIL,
        "last_edit": LAST_EDIT,
        "attribution": ATTRIBUTION,
        "guard_state": GUARD_STATE,
        "guard_mirror": GUARD_MIRROR,
        "hold_active": HOLD_ACTIVE,
        "release_request": RELEASE_REQUEST,
        "recalc_result": RECALC_RESULT,
        "probe": PROBE,
        "snapshot": SNAPSHOT,
        "generation_seq": GENERATION_SEQ,
        "generation_highwater": GENERATION_HIGHWATER,
        "recirc_last_request": RECIRC_LAST,
    }
    # Test config per AC19 unless overridden by fixture.
    config: dict[str, Any] = {
        "hold_minutes": 120,
        "settle_seconds": 5,
        "recirc_enabled": False,
        "debounce_seconds": 60,
    }
    if extra:
        config.update(extra)
    wanted.update({k: v for k, v in config.items() if v is not None})

    inputs: dict[str, Any] = {}
    present = {_norm(k): k for k in blueprint_inputs(data)}
    for norm_name, value in wanted.items():
        actual = present.get(_norm(norm_name))
        if actual is not None:
            inputs[actual] = value
    # Slot inputs: keys in index order whose normalized name mentions a slot.
    slot_keys = sorted(
        (k for k in blueprint_inputs(data) if "slot" in _norm(k)),
        key=lambda k: int(re.search(r"(\d+)$", _norm(k)).group(1)) if re.search(r"(\d+)$", _norm(k)) else 99,
    )
    for key, entity in zip(slot_keys, SLOTS, strict=False):
        inputs[key] = entity
    for key, value in (extra or {}).items():
        actual = present.get(_norm(key), key)
        inputs[actual] = value
    return inputs


class GuardHandle:
    """Fixture facade; ``assert_ready`` is called inside each test body so a
    missing/invalid placeholder blueprint yields named assertion FAILURES
    (RED), not fixture ERRORs."""

    def __init__(self, hass, error: str | None, mocks: dict[str, Any]):
        self.hass = hass
        self.error = error
        self.mocks = mocks
        # Blueprint alias "Manual climate override guard" -> entity id derives
        # from the alias, not automation.automation_0.
        self.automation_id = "automation.manual_climate_override_guard"

    @property
    def ready(self) -> bool:
        return self.error is None and self.hass is not None

    def assert_ready(self) -> None:
        assert self.ready, (
            f"blueprint absent/invalid (named RED class, AC18/AD-45): {self.error}"
        )

    # -- state helpers -------------------------------------------------
    def state(self, entity: str) -> str | None:
        st = self.hass.states.get(entity)
        return st.state if st else None

    def attrs(self, entity: str) -> dict[str, Any]:
        st = self.hass.states.get(entity)
        return dict(st.attributes) if st else {}

    def hold_until_dt(self) -> datetime | None:
        return parse_dt(self.state(HOLD_UNTIL))

    def last_edit_dt(self) -> datetime | None:
        return parse_dt(self.state(LAST_EDIT))

    def mirror(self) -> str:
        return str(self.state(GUARD_MIRROR) or "")

    def mirror_field(self, *names: str) -> str | None:
        """Best-effort mirror v3 field lookup by top-level pipe position name hints."""
        text = self.mirror()
        if not text:
            return None
        parts = text.split("|")
        for name in names:
            for part in parts:
                if part.startswith(f"{name}=") or part.startswith(f"{name}:"):
                    return part.split("=", 1)[-1].split(":", 1)[-1]
            # positional fallback handled by callers via substring checks
        return text if len(names) == 1 else None

    def mirror_contains(self, needle: str) -> bool:
        return needle in self.mirror()

    def guard_state(self) -> str:
        return str(self.state(GUARD_STATE) or "")

    def attribution(self) -> str:
        return str(self.state(ATTRIBUTION) or "")

    def automation_last_triggered(self) -> datetime | None:
        # Resolve the instance entity: configured id first, else scan
        # automation.* states whose alias matches the blueprint alias.
        candidates = [self.automation_id]
        for st in self.hass.states.async_all("automation"):
            alias = str(st.attributes.get("alias") or st.name or "")
            if "manual climate override" in alias.lower():
                candidates.append(st.entity_id)
        for ent in candidates:
            val = parse_dt(self.attrs(ent).get("last_triggered"))
            if val is not None:
                return val
        return parse_dt(self.state(self.automation_id))

    # -- mocks ---------------------------------------------------------
    def recalc_calls(self) -> list[Any]:
        primary = self.mocks.get("recalc_named", [])
        if primary:
            return list(primary)
        turn_on = [c for c in self.mocks.get("script_turn_on", []) if _call_entity(c) == RECALC]
        return turn_on if turn_on else list(primary)

    def forbidden_climate_calls(self) -> int:
        return int(self.mocks.get("forbidden_climate_count", 0))

    def target_calls(self, domain: str, service: str) -> list[Any]:
        return list(self.mocks.get(f"target:{domain}.{service}", []))


def _call_entity(call: Any) -> str | None:
    data = getattr(call, "data", None)
    if isinstance(data, dict):
        v = data.get("entity_id")
        return str(v) if v else None
    return None


def _call_kwargs(call: Any) -> dict[str, Any]:
    data = getattr(call, "data", None)
    return dict(data) if isinstance(data, dict) else {}


def call_kwargs(call: Any) -> dict[str, Any]:
    return _call_kwargs(call)


def call_correlation(call: Any) -> Any:
    data = _call_kwargs(call)
    for key in ("correlation_id", "correlation", "corr"):
        if key in data:
            return data[key]
    return None


def parse_corr_pair(value: Any) -> tuple[str, str] | None:
    """Parse 'r<corr>-<attempt>' / '<corr>-<attempt>' style correlation ids."""
    if value is None:
        return None
    m = re.search(r"(\d{10,})[-_](\d+)", str(value))
    return (m.group(1), m.group(2)) if m else None


def synthetic_climate(hass, *, temperature=21, hvac_mode="heat", low=None, high=None,
                      fan_mode="auto", current=20.0) -> None:
    attrs: dict[str, Any] = {
        "temperature": temperature,
        "hvac_mode": hvac_mode,
        "current_temperature": current,
        "fan_mode": fan_mode,
        "friendly_name": "Guard Climate",
        "min_temp": 7,
        "max_temp": 35,
    }
    if low is not None:
        attrs["target_temp_low"] = low
    if high is not None:
        attrs["target_temp_high"] = high
    hass.states.async_set(CLIMATE, hvac_mode, attrs)


async def advance(hass, freezer, when: datetime) -> None:
    """Move clock and fire real time_pattern ticks (freezer alone won't).

    async_fire_time_changed only fires handles in its entry snapshot, so a
    long jump would skip intermediate minute ticks (handles rescheduled
    during a fire are not in the snapshot). Step minute-by-minute so every
    periodic tick the blueprint would see in real time actually runs.
    """
    from homeassistant.util import dt as dt_util

    while True:
        cur = dt_util.utcnow()
        nxt = cur.replace(second=0, microsecond=0) + timedelta(minutes=1)
        if nxt > when:
            break
        freezer.move_to(nxt)
        async_fire_time_changed(hass, nxt)
        await hass.async_block_till_done()
    freezer.move_to(when)
    async_fire_time_changed(hass, when)
    await hass.async_block_till_done()


async def advance_by(hass, freezer, delta: timedelta, base: datetime) -> datetime:
    target = base + delta
    await advance(hass, freezer, target)
    return target


def next_minute_boundary(dt: datetime) -> datetime:
    return (dt.replace(second=0, microsecond=0) + timedelta(minutes=1))


@pytest.fixture
async def guard(hass, freezer, request):
    """Set up helpers + blueprint instance; inert (RED) when blueprint invalid."""
    data = load_blueprint_dict()
    error: str | None = None
    try:
        if data is None:
            raise AssertionError(f"blueprint file missing/empty: {BLUEPRINT_PATH}")
        construct_blueprint(data)
    except Exception as exc:  # named RED class, surfaced inside test bodies
        error = f"{type(exc).__name__}: {exc}"
        yield GuardHandle(None, error, {})
        return

    # Pin default TZ to UTC: input_datetime helpers store naive local strings;
    # the blueprint's as_timestamp() interprets them in the default TZ, so a
    # non-UTC harness TZ would shift deadline epochs and expiry would never
    # become due at the UTC fixture times.
    from zoneinfo import ZoneInfo

    from homeassistant.util import dt as dt_util

    dt_util.set_default_time_zone(ZoneInfo("UTC"))

    # Provision helpers/scripts/template from examples/provisioning.yaml.
    from homeassistant.setup import async_setup_component
    from homeassistant.util import yaml as yaml_util

    prov = yaml_util.load_yaml(str(PROVISIONING_PATH)) if PROVISIONING_PATH.exists() else None
    prov = prov if isinstance(prov, dict) else {}

    mocks: dict[str, Any] = {}
    mocks["recalc_named"] = async_mock_service(hass, "script", "mco_recalc")
    mocks["script_turn_on"] = async_mock_service(hass, "script", "turn_on")
    forbidden = 0
    for svc in ("set_temperature", "set_hvac_mode", "set_fan_mode", "set_preset_mode", "set_target_temp"):
        lst = async_mock_service(hass, "climate", svc)
        mocks[f"climate:{svc}"] = lst

    def _forbidden_count() -> int:
        return sum(len(mocks.get(f"climate:{s}", [])) for s in
                   ("set_temperature", "set_hvac_mode", "set_fan_mode", "set_preset_mode", "set_target_temp"))

    mocks["forbidden_climate_count"] = 0  # recomputed dynamically below via handle patch

    for domain in ("input_datetime", "input_text", "input_boolean", "script", "template"):
        cfg = prov.get(domain)
        if isinstance(cfg, dict):
            assert await async_setup_component(hass, domain, {domain: cfg})
        elif isinstance(cfg, list):
            # Core template: section is list-form ([{sensor: [...]}] entries).
            assert await async_setup_component(hass, domain, {domain: cfg})
        else:
            # still load component so services exist
            await async_setup_component(hass, domain, {})

    # Target fan-out service mocks (registered before instance use).
    for domain, svc in (("fan", "set_percentage"), ("switch", "turn_on"), ("switch", "turn_off"),
                        ("fan", "mco_recirculate"), ("climate", "mco_recirculate"),
                        ("script", "mco_recirculate")):
        key = f"target:{domain}.{svc}"
        if key not in mocks:
            try:
                mocks[key] = async_mock_service(hass, domain, svc)
            except Exception:
                mocks[key] = []

    # Synthetic recalc script state so entity-based probes see it.
    hass.states.async_set(RECALC, "off", {"friendly_name": "mco_recalc"})

    handle = GuardHandle(hass, None, mocks)
    orig_forbidden = GuardHandle.forbidden_climate_calls

    def _dyn(self):
        return _forbidden_count()

    GuardHandle.forbidden_climate_calls = _dyn  # type: ignore[method-assign]
    try:
        # Freeze at T0 before instance setup so the time_pattern tracker is
        # scheduled from T0 (fixture dates precede the host wall clock).
        freezer.move_to(T0)
        extra_inputs = getattr(request, "param", None) or {}
        inputs = build_instance_inputs(data, extra_inputs or None)
        with patch_blueprint(BLUEPRINT_PATH):
            ok = await async_setup_component(
                hass, "automation",
                {"automation": {"use_blueprint": {"path": BLUEPRINT_REL_PATH, "input": inputs}}},
            )
        if not ok:
            yield types.SimpleNamespace(handle=handle, error="automation blueprint setup returned False")
            return
        # Expose common aliases used by tests.
        handle.inputs = inputs  # type: ignore[attr-defined]
        handle.freezer = freezer  # type: ignore[attr-defined]
        yield handle
    finally:
        GuardHandle.forbidden_climate_calls = orig_forbidden  # type: ignore[method-assign]
        # Remove automation/template entities before hass teardown so their
        # time_pattern/template trackers unsubscribe (no lingering timers).
        try:
            from homeassistant.helpers.entity_platform import async_get_platforms

            for comp_domain in ("automation", "template"):
                for platform in async_get_platforms(hass, comp_domain):
                    for ent in list(platform.entities.values()):
                        try:
                            await ent.async_remove()
                        except Exception:
                            pass
        except Exception:
            pass


@pytest.fixture
def slot_records():
    pass


def read_slot_json(hass, slots=SLOTS) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for ent in slots:
        st = hass.states.get(ent)
        raw = (st.state if st else "") or ""
        if raw and raw != "unknown":
            try:
                out.append(json.loads(raw))
            except (ValueError, TypeError):
                pass
    return out


async def call_register(hass, *, mode: str, writer="policy1", k="key1", expected=None,
                        g=None, r_reg=None, cls="c", extra=None) -> Any:
    """Real register-script service call (script.register from provisioning)."""
    payload: dict[str, Any] = {
        "mode": mode,
        "writer": writer, "w": writer,
        "class": cls, "intent_class": cls, "c": cls,
        "idempotency_key": k, "k": k,
    }
    for key, val in (expected or {}).items():
        payload[key] = val
        payload[f"expected_{key}"] = val
    if expected:
        payload["expected"] = expected
        payload["e"] = expected
    if g is not None:
        payload["g"] = g
    if r_reg is not None:
        payload["r_reg"] = r_reg
        payload["rr"] = r_reg
    if extra:
        payload.update(extra)
    return await hass.services.async_call(
        "script", "register", payload, blocking=True, return_response=True
    )
