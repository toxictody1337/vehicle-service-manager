"""End-to-end tests: setup wizard, entities, card API, services, options."""
from datetime import date

import pytest
from homeassistant import config_entries, data_entry_flow
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.vehicle_service.const import DOMAIN

VEHICLE_FORM = {
    "make": "Volkswagen",
    "model": "Golf",
    "fuel_type": "petrol",
    "ez_month": "3",
    "ez_year": "2020",
    "km": 50000,
    "details": {"plate": "MK-AB 123"},
    "last_inspection": {"hu_known": True, "hu_month": "5", "hu_year": "2024", "hu_km": 40000},
}


async def _create_vehicle(hass: HomeAssistant, customize: bool = False) -> config_entries.ConfigEntry:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    assert result["type"] is data_entry_flow.FlowResultType.FORM
    assert result["step_id"] == "user"

    result = await hass.config_entries.flow.async_configure(result["flow_id"], VEHICLE_FORM)
    assert result["type"] is data_entry_flow.FlowResultType.FORM
    assert result["step_id"] == "services"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"services": ["oil", "hu", "brake_fluid"], "customize_intervals": customize}
    )
    if customize:
        assert result["step_id"] == "intervals"
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"oil": {"km": 15000, "months": 12}, "hu": {"months": 24}, "brake_fluid": {"months": 24}}
        )
    assert result["type"] is data_entry_flow.FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    return result["result"]


async def test_full_setup(hass: HomeAssistant, hass_ws_client) -> None:
    from homeassistant.setup import async_setup_component
    assert await async_setup_component(hass, "http", {})
    entry = await _create_vehicle(hass)
    assert entry.title == "Volkswagen Golf (MK-AB 123)"
    assert entry.data["intervals"]["oil"] == {"km": 30000, "months": 24}
    assert entry.state is config_entries.ConfigEntryState.LOADED

    # Entities exist and are named by translation (not hard-coded German)
    ent_reg = er.async_get(hass)
    entities = er.async_entries_for_config_entry(ent_reg, entry.entry_id)
    uids = {e.unique_id for e in entities}
    vid = entry.data["vehicle_id"]
    assert f"{vid}_oil_status" in uids
    assert f"{vid}_next_service" in uids
    assert f"{vid}_total_cost" in uids
    assert f"{vid}_any_due" in uids

    state = hass.states.get("sensor.volkswagen_golf_oil_change")
    assert state is not None, [e.entity_id for e in entities]
    assert state.state in ("ok", "watch", "soon", "due", "overdue")

    # HU entry was created automatically
    client = await hass_ws_client(hass)
    await client.send_json({"id": 1, "type": f"{DOMAIN}/vehicles"})
    msg = await client.receive_json()
    assert msg["success"], msg
    vehicle = msg["result"]["vehicles"][vid]
    assert vehicle["entry_id"] == entry.entry_id
    assert vehicle["history"][0]["services"] == ["hu"]
    assert vehicle["status"]["costs"]["total"] == 0

    # Card adds a service entry with cost
    await client.send_json({
        "id": 2, "type": f"{DOMAIN}/add_service_entry", "vehicle_id": vid,
        "entry_date": date.today().isoformat(), "km": 51000, "services": ["oil"], "cost": 120.5,
    })
    msg = await client.receive_json()
    assert msg["success"], msg
    assert msg["result"]["vehicle"]["km"] == 51000
    assert msg["result"]["vehicle"]["status"]["services"]["oil"]["status"] == "ok"

    # Tire add + update
    await client.send_json({
        "id": 3, "type": f"{DOMAIN}/add_tire", "vehicle_id": vid, "entry_date": "2025-04-01",
        "km": 45000, "tire_type": "summer", "axle": "all", "vl": 8, "vr": 8, "hl": 8, "hr": 8, "cost": 400,
    })
    msg = await client.receive_json()
    assert msg["success"], msg
    tire = msg["result"]["vehicle"]["tires"][0]
    await client.send_json({
        "id": 4, "type": f"{DOMAIN}/update_tire", "vehicle_id": vid, "tire_id": tire["id"],
        "entry_date": "2025-04-01", "km": 45000, "tire_type": "winter", "axle": "all",
        "vl": 7, "vr": 7, "hl": 7, "hr": 7, "cost": 420,
    })
    msg = await client.receive_json()
    assert msg["success"], msg
    v = msg["result"]["vehicle"]
    assert v["tires"][0]["type"] == "winter"
    assert v["status"]["tires"]["vl"]["depth_mm"] == pytest.approx(7 - 6000 * 1.5 / 10000)
    assert v["status"]["costs"]["total"] == pytest.approx(540.5)
    await hass.async_block_till_done()
    cost = hass.states.get("sensor.volkswagen_golf_total_cost")
    assert float(cost.state) == pytest.approx(540.5)

    # HA service by device
    device = dr.async_get(hass).async_get_device(identifiers={(DOMAIN, vid)})
    await hass.services.async_call(DOMAIN, "update_km", {"device_id": device.id, "km": 60000}, blocking=True)
    await hass.async_block_till_done()
    assert hass.states.get("sensor.volkswagen_golf_odometer").state == "60000"

    await hass.services.async_call(
        DOMAIN, "add_repair",
        {"vehicle_id": vid, "entry_date": "2025-06-01", "km": 60000, "category": "battery", "cost": 150},
        blocking=True,
    )
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(DOMAIN, "update_km", {"vehicle_id": "nope", "km": 1}, blocking=True)

    # Options: deselect a service point → its entities are removed
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is data_entry_flow.FlowResultType.MENU
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": "services"})
    assert result["step_id"] == "services"
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"services": ["oil", "hu"]})
    assert result["step_id"] == "intervals"
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"oil": {"km": 20000, "months": 12}, "hu": {"months": 24}}
    )
    assert result["type"] is data_entry_flow.FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.data["intervals"]["oil"] == {"km": 20000, "months": 12}
    uids = {e.unique_id for e in er.async_entries_for_config_entry(ent_reg, entry.entry_id)}
    assert f"{vid}_brake_fluid_status" not in uids
    assert f"{vid}_brake_fluid_due" not in uids

    # Options: thresholds
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": "settings"})
    assert result["step_id"] == "settings"
    result = await hass.config_entries.options.async_configure(result["flow_id"], {
        "due_thresholds": {"soon_km": 5000, "soon_months": 2, "due_km": 1500, "due_months": 1},
        "tires": {"tire_wear_mm_per_10000km": 2.0, "tire_warn_summer_mm": 3.0,
                  "tire_warn_winter_mm": 4.0, "tire_legal_min_mm": 1.6},
    })
    assert result["type"] is data_entry_flow.FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.options["soon_km"] == 5000
    await client.send_json({"id": 5, "type": f"{DOMAIN}/vehicles"})
    msg = await client.receive_json()
    v = msg["result"]["vehicles"][vid]
    assert v["settings"]["tire_wear_mm_per_10000km"] == 2.0
    assert v["history"], "history must survive options changes"
    assert v["repairs"][0]["cat"] == "battery"

    # Options: vehicle data
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": "vehicle"})
    assert result["step_id"] == "vehicle"
    form = {k: v for k, v in VEHICLE_FORM.items() if k != "last_inspection"}
    form["model"] = "Golf GTI"
    form["km"] = 50000
    result = await hass.config_entries.options.async_configure(result["flow_id"], form)
    assert result["type"] is data_entry_flow.FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.title == "Volkswagen Golf GTI (MK-AB 123)"

    # Removing the entry removes the stored vehicle
    assert await hass.config_entries.async_remove(entry.entry_id)
    await client.send_json({"id": 6, "type": f"{DOMAIN}/vehicles"})
    msg = await client.receive_json()
    assert msg["result"]["vehicles"] == {}


async def test_custom_intervals_and_validation(hass: HomeAssistant) -> None:
    from homeassistant.setup import async_setup_component
    assert await async_setup_component(hass, "http", {})
    entry = await _create_vehicle(hass, customize=True)
    assert entry.data["intervals"]["oil"] == {"km": 15000, "months": 12}

    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    bad = dict(VEHICLE_FORM, details={"vin": "TOO-SHORT"})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], bad)
    assert result["type"] is data_entry_flow.FlowResultType.FORM
    assert result["errors"] == {"base": "vin_length"}

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], dict(VEHICLE_FORM, details={}, last_inspection={"hu_known": False})
    )
    assert result["step_id"] == "services"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"services": [], "customize_intervals": False})
    assert result["errors"] == {"base": "no_service_selected"}


async def test_v1_store_migration_and_legacy_entry(hass: HomeAssistant, hass_storage) -> None:
    """Data written by 1.x/2.0 keeps working."""
    from homeassistant.setup import async_setup_component
    hass_storage["vehicle_service"] = {
        "version": 1, "minor_version": 1, "key": "vehicle_service",
        "data": {"vehicles": {"abc": {
            "make": "Skoda", "model": "Octavia", "ezDate": "2019-01-01", "km": 90000,
            "services": ["oil"], "intervals": {"oil": {"km": 15000, "months": 12}},
            "lastService": {"oil": {"km": 80000, "date": "2025-01-01"}},
            "history": [{"date": "2025-01-01", "km": 80000, "services": ["oil"], "notes": "x"}],
            "repairs": [], "tires": [{"entry_date": "2024-04-01", "km": 70000, "type": "summer", "axle": "all", "vl": 8, "vehicle_id": "abc"}],
        }}},
    }
    entry = MockConfigEntry(domain=DOMAIN, title="Skoda Octavia", data={
        "vehicle_id": "abc", "make": "Skoda", "model": "Octavia", "ez_date": "2019-01-01", "km": 85000,
        "services": ["oil"], "intervals": {"oil": {"km": 15000, "months": 12}},
    })
    entry.add_to_hass(hass)
    assert await async_setup_component(hass, "http", {})
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is config_entries.ConfigEntryState.LOADED
    state = hass.states.get("sensor.skoda_octavia_oil_change")
    assert state is not None
    assert state.attributes["last_service_km"] == 80000


async def test_diagnostics_redacts(hass: HomeAssistant) -> None:
    from homeassistant.setup import async_setup_component

    from custom_components.vehicle_service.diagnostics import async_get_config_entry_diagnostics
    assert await async_setup_component(hass, "http", {})
    entry = await _create_vehicle(hass)
    hass.config_entries.async_update_entry(entry, data={**entry.data, "vin": "WVWZZZ1KZAW000001"})
    await hass.async_block_till_done()
    diag = await async_get_config_entry_diagnostics(hass, entry)
    assert diag["entry"]["data"]["vin"] == "**REDACTED**"
    assert diag["entry"]["data"]["plate"] == "**REDACTED**"
    assert diag["vehicle"]["plate"] == "**REDACTED**"
    assert diag["vehicle"]["make"] == "Volkswagen"


def test_versions_match() -> None:
    import json
    import re
    from pathlib import Path
    base = Path(__file__).parent.parent / "custom_components" / "vehicle_service"
    manifest = json.loads((base / "manifest.json").read_text())["version"]
    card = re.search(r'CARD_VERSION = "([^"]+)"', (base / "www" / "vehicle-service-card.js").read_text()).group(1)
    assert manifest == card


def test_translation_keys_identical() -> None:
    import json
    from pathlib import Path
    base = Path(__file__).parent.parent / "custom_components" / "vehicle_service"

    def keys(obj, prefix=""):
        if isinstance(obj, dict):
            out = set()
            for k, v in obj.items():
                out |= keys(v, f"{prefix}.{k}")
            return out
        return {prefix}

    ref = keys(json.loads((base / "strings.json").read_text()))
    for lang in ("en", "de", "fr"):
        assert keys(json.loads((base / "translations" / f"{lang}.json").read_text())) == ref, lang


async def test_tire_swap(hass: HomeAssistant, hass_ws_client) -> None:
    """Summer → winter → summer: sets are reused and wear continues."""
    from homeassistant.setup import async_setup_component
    assert await async_setup_component(hass, "http", {})
    entry = await _create_vehicle(hass)
    vid = entry.data["vehicle_id"]
    client = await hass_ws_client(hass)

    async def ws(msg):
        ws.n += 1
        await client.send_json({"id": ws.n, **msg})
        return await client.receive_json()
    ws.n = 0

    base = {"vehicle_id": vid, "axle": "all", "width": 205, "ratio": 55, "rim": 16}
    # Summer set fitted at 50,000 km with 8 mm
    r = await ws({"type": f"{DOMAIN}/add_tire", **base, "entry_date": "2025-04-01", "km": 50000,
                  "tire_type": "summer", "brand": "Conti", "dot": "1124", "vl": 8, "vr": 8, "hl": 8, "hr": 8})
    assert r["success"], r
    # Winter set fitted at 60,000 km with 7 mm
    r = await ws({"type": f"{DOMAIN}/add_tire", **base, "entry_date": "2025-10-20", "km": 60000,
                  "tire_type": "winter", "brand": "Nokian", "dot": "3024", "vl": 7, "vr": 7, "hl": 7, "hr": 7})
    sets = r["result"]["vehicle"]["status"]["tire_sets"]
    summer = next(s for s in sets if s["tire_type"] == "summer")
    winter = next(s for s in sets if s["tire_type"] == "winter")
    assert winter["mounted"] and not summer["mounted"]
    # summer ran 10,000 km → 8 - 1.5 = 6.5 mm when stored
    assert summer["depths"]["vl"] == pytest.approx(6.5)
    assert summer["driven_km"] == 10000

    # Swap back to the stored summer set at 66,000 km via the card
    r = await ws({"type": f"{DOMAIN}/swap_tires", "vehicle_id": vid, "set_id": summer["set_id"],
                  "entry_date": "2026-04-10", "km": 66000, "cost": 30})
    assert r["success"], r
    v = r["result"]["vehicle"]
    assert v["km"] == 66000
    assert v["tires"][-1]["swap"] is True
    assert v["tires"][-1]["brand"] == "Conti" and v["tires"][-1]["dot"] == "1124"
    assert v["status"]["tires"]["vl"]["depth_mm"] == pytest.approx(6.5)
    assert v["status"]["tires"]["vl"]["tire_type"] == "summer"
    sets = {s["tire_type"]: s for s in v["status"]["tire_sets"]}
    assert len(v["status"]["tire_sets"]) == 2
    assert sets["summer"]["mounted"] and sets["summer"]["mountings"] == 2
    assert sets["winter"]["depths"]["vl"] == pytest.approx(7 - 0.9)  # 6,000 km
    assert v["status"]["costs"]["tires"] == 30

    # Mounted set cannot be swapped onto itself
    r = await ws({"type": f"{DOMAIN}/swap_tires", "vehicle_id": vid, "set_id": summer["set_id"],
                  "entry_date": "2026-04-11", "km": 66000})
    assert not r["success"] and r["error"]["code"] == "tire_set_mounted"

    # Automation: "fit winter tyres" by device, type only, date/km default
    await hass.services.async_call(DOMAIN, "update_km", {"vehicle_id": vid, "km": 70000}, blocking=True)
    device = dr.async_get(hass).async_get_device(identifiers={(DOMAIN, vid)})
    await hass.services.async_call(DOMAIN, "swap_tires", {"device_id": device.id, "tire_type": "winter"}, blocking=True)
    r = await ws({"type": f"{DOMAIN}/vehicles"})
    v = r["result"]["vehicles"][vid]
    last = v["tires"][-1]
    assert last["type"] == "winter" and last["km"] == 70000 and last["date"] == date.today().isoformat()
    assert v["status"]["tires"]["hr"]["depth_mm"] == pytest.approx(6.1)
    sets = {s["tire_type"]: s for s in v["status"]["tire_sets"]}
    assert sets["summer"]["driven_km"] == 10000 + 4000
    assert sets["summer"]["depths"]["vl"] == pytest.approx(6.5 - 0.6)
    await hass.async_block_till_done()
    assert float(hass.states.get("sensor.volkswagen_golf_tyre_front_left").state) == pytest.approx(6.1)

    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(DOMAIN, "swap_tires", {"vehicle_id": vid, "tire_type": "allseason"}, blocking=True)


async def test_country_and_miles(hass: HomeAssistant) -> None:
    """Austrian car in miles: inspection follows the country, odometer in miles."""
    from homeassistant.setup import async_setup_component
    assert await async_setup_component(hass, "http", {})
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    form = dict(VEHICLE_FORM, country="at", distance_unit="mi", km=10000,
                last_inspection={"hu_known": False}, details={})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], form)
    assert result["step_id"] == "services"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"services": ["oil", "hu"], "customize_intervals": True}
    )
    assert result["step_id"] == "intervals"
    fields = {str(k) for k in result["data_schema"].schema}
    assert "hu" not in fields and "oil" in fields, fields  # inspection follows Austria's rules
    # 9,321 mi ≈ 15,000 km
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"oil": {"km": 9321, "months": 12}})
    assert result["type"] is data_entry_flow.FlowResultType.CREATE_ENTRY
    entry = result["result"]
    await hass.async_block_till_done()
    assert entry.data["km"] == 16093 and entry.data["intervals"]["oil"]["km"] == 15001

    odo = hass.states.get("sensor.volkswagen_golf_odometer")
    assert odo.attributes["unit_of_measurement"] == "mi"
    assert float(odo.state) == pytest.approx(10000, abs=1)
    hus = [s for s in hass.states.async_all("sensor") if s.attributes.get("service_id") == "hu"]
    assert len(hus) == 1, [s.entity_id for s in hass.states.async_all("sensor")]
    hu = hus[0]
    assert "Pickerl §57a" in hu.attributes["friendly_name"], hu.attributes["friendly_name"]
    assert hu.attributes["inspection_country"] == "AT"
    assert hu.attributes["due_date"]  # computed from first registration (2020-03) → 3/2/1 rule

    vid = entry.data["vehicle_id"]
    await hass.services.async_call(DOMAIN, "update_km", {"vehicle_id": vid, "km": 12000}, blocking=True)
    await hass.async_block_till_done()
    assert float(hass.states.get("sensor.volkswagen_golf_odometer").state) == pytest.approx(12000, abs=1)

    # Switching the vehicle to km in the options updates the odometer entity
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": "vehicle"})
    schema = {str(k): k for k in result["data_schema"].schema}
    assert schema["km"].default() == 10000  # value from setup, shown in miles
    form2 = {k: v for k, v in form.items() if k != "last_inspection"}
    form2.update(distance_unit="km", km=10000)  # unit switched, number untouched
    result = await hass.config_entries.options.async_configure(result["flow_id"], form2)
    await hass.async_block_till_done()
    odo = hass.states.get("sensor.volkswagen_golf_odometer")
    assert odo.attributes["unit_of_measurement"] == "km" and float(odo.state) == pytest.approx(19312, abs=1)
    assert entry.data["km"] == 16093  # not reinterpreted as 10,000 km
    form2.update(distance_unit="mi", km=16093)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": "vehicle"})
    result = await hass.config_entries.options.async_configure(result["flow_id"], form2)
    await hass.async_block_till_done()

    # Options: thresholds are shown in miles and stored in km
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": "settings"})
    due_section = next(v for k, v in result["data_schema"].schema.items() if str(k) == "due_thresholds")
    inner = {str(k): k for k in due_section.schema.schema}
    assert inner["soon_km"].default() == 1864  # 3,000 km
    result = await hass.config_entries.options.async_configure(result["flow_id"], {
        "due_thresholds": {"soon_km": 2000, "soon_months": 3, "due_km": 600, "due_months": 1},
        "tires": {"tire_wear_mm_per_10000km": 1.5, "tire_warn_summer_mm": 3.0,
                  "tire_warn_winter_mm": 4.0, "tire_legal_min_mm": 1.6},
    })
    await hass.async_block_till_done()
    assert entry.options["soon_km"] == 3219 and entry.options["due_km"] == 966


async def test_old_entry_gets_country_from_ha(hass: HomeAssistant) -> None:
    from homeassistant.setup import async_setup_component
    hass.config.country = "DE"
    entry = MockConfigEntry(domain=DOMAIN, title="Skoda", data={
        "vehicle_id": "x1", "make": "Skoda", "model": "Fabia", "ez_date": "2024-03-01", "km": 1000,
        "services": ["hu"], "intervals": {"hu": {"months": 24}},
    })
    entry.add_to_hass(hass)
    assert await async_setup_component(hass, "http", {})
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.data["country"] == "DE" and entry.data["distance_unit"] == "km"
    hu = hass.states.get("sensor.skoda_fabia_roadworthiness_test_hu_au")
    assert hu is not None, [s.entity_id for s in hass.states.async_all("sensor")]
    assert hu.attributes["due_date"] == "2027-03-01"  # first HU after 36 months
