"""Vehicle Service Manager integration."""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import voluptuous as vol
from homeassistant.components import frontend, websocket_api
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, ServiceCall, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.helpers.start import async_at_started
from homeassistant.helpers.typing import ConfigType
from homeassistant.util import dt as dt_util
from homeassistant.loader import IntegrationNotFound, async_get_integration

from .calc import TireSwapError, build_swap_entry, find_swap_set, vehicle_payload
from .const import (
    ALL_SERVICE_IDS,
    CARD_FILENAME,
    CARD_URL,
    CONF_ENTITY_KM,
    CONF_EZ_DATE,
    CONF_COUNTRY,
    CONF_FUEL,
    CONF_HSN,
    CONF_INITIAL_HU_DATE,
    CONF_INITIAL_HU_KM,
    CONF_INTERVALS,
    CONF_KM,
    CONF_MAKE,
    CONF_MODEL,
    CONF_PLATE,
    CONF_SERVICES,
    CONF_UNIT,
    CONF_VEHICLE_ID,
    CONF_VIN,
    DOMAIN,
    EVENT_DATA_CHANGED,
    HA_SERVICE_ADD_ENTRY,
    HA_SERVICE_ADD_REPAIR,
    HA_SERVICE_ADD_TIRE,
    HA_SERVICE_SWAP_TIRES,
    HA_SERVICE_UPDATE_KM,
    PLATFORMS,
    REPAIR_CATEGORIES,
    SERVICE_HU,
    TIRE_AXLES,
    TIRE_TYPES,
    UNIT_KM,
    default_country,
    settings_from_options,
    to_km,
)
from .store import VehicleServiceStore, get_store

_LOGGER = logging.getLogger(__name__)

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


# ── Setup ─────────────────────────────────────────────────────────────────────

async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register everything that exists once per HA instance.

    WebSocket commands, HA services and the bundled card are registered here,
    not per config entry, so they are available before (and independent of)
    any vehicle being set up.
    """
    hass.data.setdefault(DOMAIN, {})
    await _async_register_card_path(hass)
    async_at_started(hass, _async_register_frontend_module)
    _register_websocket(hass)
    _register_services(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up one vehicle from a config entry."""
    hass.data.setdefault(DOMAIN, {})

    # All config entries share ONE store instance.
    store = get_store(hass)
    await store.async_load()

    vehicle_id: str = entry.data[CONF_VEHICLE_ID]

    # Entries created before 2.1 have no country / unit: use the HA country
    # (inspection rules) and kilometres, so nothing changes for the user except
    # that the first inspection is now counted correctly.
    if CONF_COUNTRY not in entry.data or CONF_UNIT not in entry.data:
        hass.config_entries.async_update_entry(entry, data={
            **entry.data,
            CONF_COUNTRY: entry.data.get(CONF_COUNTRY) or default_country(hass.config.country),
            CONF_UNIT: entry.data.get(CONF_UNIT) or UNIT_KM,
        })

    if store.get_vehicle(vehicle_id) is None:
        _LOGGER.info("Creating new vehicle %s in store", vehicle_id)
        await store.async_add_vehicle(vehicle_id, _build_initial_vehicle(entry.data))

        hu_date = entry.data.get(CONF_INITIAL_HU_DATE)
        if hu_date and SERVICE_HU in entry.data.get(CONF_SERVICES, []):
            await store.async_add_service_entry(
                vehicle_id=vehicle_id,
                entry_date=hu_date,
                km=entry.data.get(CONF_INITIAL_HU_KM, 0),
                services=[SERVICE_HU],
                notes="",
                auto=True,
            )
    else:
        # Apply anything the user changed in the options flow. Recorded data
        # (history, repairs, tires) is never touched here.
        await store.async_update_vehicle(
            vehicle_id, _config_updates(entry.data, store, vehicle_id)
        )

    await store.async_set_settings(vehicle_id, settings_from_options(entry.options))

    hass.data[DOMAIN][entry.entry_id] = {CONF_VEHICLE_ID: vehicle_id}

    _remove_orphaned_entities(hass, entry, vehicle_id)
    _sync_odometer_unit(hass, vehicle_id, entry.data.get(CONF_UNIT) or UNIT_KM)

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    entity_km: str = (entry.data.get(CONF_ENTITY_KM) or "").strip()
    if entity_km:
        _setup_km_tracking(hass, entry, store, vehicle_id, entity_km)

    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    return True


async def _async_update_listener(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload the entry when its data or options change."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        hass.data[DOMAIN].pop(entry.entry_id, None)
    return unload_ok


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Clean up store data when a config entry (vehicle) is deleted."""
    vehicle_id: str = entry.data.get(CONF_VEHICLE_ID, "")
    if not vehicle_id:
        return
    store = get_store(hass)
    await store.async_load()
    if store.get_vehicle(vehicle_id) is not None:
        await store.async_remove_vehicle(vehicle_id)
        _LOGGER.info("Vehicle %s removed from store after entry deletion", vehicle_id)


def _remove_orphaned_entities(hass: HomeAssistant, entry: ConfigEntry, vehicle_id: str) -> None:
    """Drop entities of service points the user has deselected.

    Without this, deselected service points stay behind as "unavailable"
    entities that can only be removed by hand.
    """
    selected = set(entry.data.get(CONF_SERVICES, []))
    stale = {
        f"{vehicle_id}_{sid}_{suffix}"
        for sid in ALL_SERVICE_IDS if sid not in selected
        for suffix in ("status", "due")
    }
    registry = er.async_get(hass)
    for reg_entry in er.async_entries_for_config_entry(registry, entry.entry_id):
        if reg_entry.unique_id in stale:
            _LOGGER.debug("Removing entity %s of a deselected service point", reg_entry.entity_id)
            registry.async_remove(reg_entry.entity_id)


def _sync_odometer_unit(hass: HomeAssistant, vehicle_id: str, unit: str) -> None:
    """Show the odometer entity in the vehicle's unit (km or mi).

    The value is stored in km; Home Assistant converts it for display based on
    the entity's unit option, which is set here whenever the vehicle's unit is
    changed in the options flow.
    """
    registry = er.async_get(hass)
    entity_id = registry.async_get_entity_id("sensor", DOMAIN, f"{vehicle_id}_km")
    if entity_id is None:
        return  # new entity: suggested unit handles it on creation
    reg_entry = registry.async_get(entity_id)
    current = dict((reg_entry.options or {}).get("sensor") or {}) if reg_entry else {}
    if current.get("unit_of_measurement") != unit:
        current["unit_of_measurement"] = unit
        registry.async_update_entity_options(entity_id, "sensor", current)


# ── Frontend ──────────────────────────────────────────────────────────────────

async def _async_register_card_path(hass: HomeAssistant) -> None:
    """Serve the bundled card JS from the integration folder."""
    card_path = Path(__file__).parent / "www" / CARD_FILENAME
    if not await hass.async_add_executor_job(card_path.is_file):
        _LOGGER.error("Bundled card not found at %s", card_path)
        return
    await hass.http.async_register_static_paths(
        [StaticPathConfig(CARD_URL, str(card_path), cache_headers=False)]
    )


async def _card_version(hass: HomeAssistant) -> str:
    """Integration version, used to cache-bust the card URL."""
    try:
        integration = await async_get_integration(hass, DOMAIN)
    except IntegrationNotFound:
        return "0"
    return str(integration.version or "0")


async def _async_register_frontend_module(hass: HomeAssistant) -> None:
    """Make the bundled card available to every dashboard.

    frontend.add_extra_js_url is the mechanism Home Assistant provides for
    integrations that ship a JavaScript module. It works in storage *and* YAML
    mode and needs no manual "Resources" entry — the card simply appears in the
    card picker after installation.
    """
    versioned_url = f"{CARD_URL}?v={await _card_version(hass)}"
    try:
        frontend.add_extra_js_url(hass, versioned_url)
        _LOGGER.debug("Card registered with the frontend: %s", versioned_url)
    except Exception:  # noqa: BLE001 — never block setup over a frontend detail
        _LOGGER.exception(
            "Could not register the card with the frontend. Add it manually under "
            "Settings → Dashboards → Resources: %s (JavaScript module)",
            versioned_url,
        )
        return
    await _async_drop_stale_resources(hass)


async def _async_drop_stale_resources(hass: HomeAssistant) -> None:
    """Remove Lovelace resource entries that would load a second card copy.

    Older versions (and the separate vehicle-service-card repository) added
    resource entries. Loading the card twice under different URLs produces
    "custom element already defined" errors, so redundant entries are removed.
    """
    lovelace = hass.data.get("lovelace")
    resources = getattr(lovelace, "resources", None)
    if resources is None or getattr(resources, "store", None) is None:
        return  # YAML mode or unavailable — nothing we may change

    try:
        if not getattr(resources, "loaded", True):
            await resources.async_load()
            resources.loaded = True
        for item in list(resources.async_items()):
            url = str(item.get("url", "")).split("?")[0]
            if url == CARD_URL or url.endswith("/vehicle-service-card.js") or url.endswith(
                "/vehicle-service-compact-card.js"
            ):
                await resources.async_delete_item(item["id"])
                _LOGGER.info(
                    "Removed redundant Lovelace resource %s — the card is now "
                    "loaded by the integration itself",
                    item.get("url"),
                )
    except Exception:  # noqa: BLE001 — cosmetic cleanup, never fatal
        _LOGGER.debug("Could not clean up old Lovelace resources", exc_info=True)


# ── Vehicle data ──────────────────────────────────────────────────────────────

def _build_initial_vehicle(data: dict[str, Any]) -> dict[str, Any]:
    selected: list[str] = data.get(CONF_SERVICES, [])
    km = data.get(CONF_KM, 0)
    return {
        "make":        data.get(CONF_MAKE, ""),
        "model":       data.get(CONF_MODEL, ""),
        "fuel":        data.get(CONF_FUEL, ""),
        "country":     data.get(CONF_COUNTRY, ""),
        "unit":        data.get(CONF_UNIT, UNIT_KM),
        "ezDate":      data.get(CONF_EZ_DATE),
        "km":          km,
        "initialKm":   km,
        "plate":       data.get(CONF_PLATE, ""),
        "vin":         data.get(CONF_VIN, ""),
        "hsn":         data.get(CONF_HSN, ""),
        "entity":      data.get(CONF_ENTITY_KM, ""),
        "services":    selected,
        "intervals":   data.get(CONF_INTERVALS, {}),
        "lastService": {sid: {"km": None, "date": None} for sid in selected},
        "history":     [],
        "repairs":     [],
        "tires":       [],
    }


def _config_updates(
    data: dict[str, Any], store: VehicleServiceStore, vehicle_id: str
) -> dict[str, Any]:
    """Fields owned by the config entry, to be pushed into the store on setup."""
    vehicle = store.get_vehicle(vehicle_id) or {}
    updates: dict[str, Any] = {
        "make":      data.get(CONF_MAKE, ""),
        "model":     data.get(CONF_MODEL, ""),
        "fuel":      data.get(CONF_FUEL, ""),
        "country":   data.get(CONF_COUNTRY, ""),
        "unit":      data.get(CONF_UNIT, UNIT_KM),
        "ezDate":    data.get(CONF_EZ_DATE),
        "plate":     data.get(CONF_PLATE, ""),
        "vin":       data.get(CONF_VIN, ""),
        "hsn":       data.get(CONF_HSN, ""),
        "entity":    data.get(CONF_ENTITY_KM, ""),
        "services":  data.get(CONF_SERVICES, []),
        "intervals": data.get(CONF_INTERVALS, {}),
    }
    # The odometer in the config entry is the value entered at setup. Only when
    # the user edits it in the options flow does it override the live reading.
    entry_km = data.get(CONF_KM, 0)
    if entry_km != vehicle.get("initialKm"):
        updates["initialKm"] = entry_km
        updates["km"] = entry_km
    return updates


# ── Live KM tracking ──────────────────────────────────────────────────────────

def _setup_km_tracking(
    hass: HomeAssistant,
    entry: ConfigEntry,
    store: VehicleServiceStore,
    vehicle_id: str,
    entity_id: str,
) -> None:
    def _read(state) -> int | None:
        if state is None or state.state in ("unknown", "unavailable", ""):
            return None
        try:
            value = float(state.state)
        except (ValueError, TypeError):
            return None
        # Odometer entities in miles are converted, so a car integration
        # reporting miles still works.
        unit = (state.attributes or {}).get("unit_of_measurement")
        if unit == "mi":
            value *= 1.609344
        return int(value)

    async def _apply(km: int) -> None:
        vehicle = store.get_vehicle(vehicle_id)
        if vehicle is None or km <= (vehicle.get("km") or 0):
            return
        await store.async_update_km(vehicle_id, km)
        hass.bus.async_fire(EVENT_DATA_CHANGED, {"vehicle_id": vehicle_id, "source": "odometer"})

    @callback
    def _on_km_state_change(event) -> None:
        km = _read(event.data.get("new_state"))
        if km is not None:
            entry.async_create_task(hass, _apply(km))

    entry.async_on_unload(
        async_track_state_change_event(hass, [entity_id], _on_km_state_change)
    )

    # Pick up the current reading immediately so KM is right after a restart.
    km_now = _read(hass.states.get(entity_id))
    if km_now is not None:
        entry.async_create_task(hass, _apply(km_now))


# ── Shared helpers ────────────────────────────────────────────────────────────

def _notify(hass: HomeAssistant, vehicle_id: str) -> None:
    hass.bus.async_fire(EVENT_DATA_CHANGED, {"vehicle_id": vehicle_id})


def _payload(store: VehicleServiceStore, vehicle_id: str) -> dict[str, Any]:
    vehicle = store.get_vehicle(vehicle_id)
    return vehicle_payload(vehicle) if vehicle else {}


async def _bump_km(store: VehicleServiceStore, vehicle_id: str, km: int) -> None:
    """Raise the stored odometer if an entry reports a higher reading."""
    vehicle = store.get_vehicle(vehicle_id)
    if vehicle and km > (vehicle.get("km") or 0):
        await store.async_update_km(vehicle_id, km)


def _entry_ids_by_vehicle(hass: HomeAssistant) -> dict[str, str]:
    return {
        entry.data.get(CONF_VEHICLE_ID): entry.entry_id
        for entry in hass.config_entries.async_entries(DOMAIN)
    }


async def _swap_tires(
    store: VehicleServiceStore,
    vehicle_id: str,
    *,
    set_id: str | None,
    tire_type: str | None,
    entry_date: str,
    km: int | None,
    cost: float,
) -> None:
    """Fit a stored tire set again (seasonal swap). Raises TireSwapError."""
    vehicle = store.get_vehicle(vehicle_id) or {}
    if km is None:
        km = vehicle.get("km") or 0
    tset = find_swap_set(vehicle, set_id=set_id, tire_type=tire_type)
    await store.async_add_tire(vehicle_id, build_swap_entry(vehicle, tset, entry_date, km, cost))
    await _bump_km(store, vehicle_id, km)


def _repair_record(data: dict[str, Any]) -> dict[str, Any]:
    return {
        "date": data["entry_date"],
        "km": data["km"],
        "cat": data["category"],
        "desc": data.get("description", ""),
        "cost": data.get("cost", 0),
    }


def _tire_record(data: dict[str, Any]) -> dict[str, Any]:
    return {
        "date": data["entry_date"],
        "km": data["km"],
        "type": data.get("tire_type") or data.get("type"),
        "axle": data["axle"],
        "width": data.get("width"),
        "ratio": data.get("ratio"),
        "rim": data.get("rim"),
        "brand": data.get("brand", ""),
        "dot": data.get("dot", ""),
        "cost": data.get("cost", 0),
        "vl": data.get("vl", 0.0),
        "vr": data.get("vr", 0.0),
        "hl": data.get("hl", 0.0),
        "hr": data.get("hr", 0.0),
    }


_TIRE_FIELDS = {
    vol.Optional("width"): vol.Any(None, vol.Coerce(int)),
    vol.Optional("ratio"): vol.Any(None, vol.Coerce(int)),
    vol.Optional("rim"): vol.Any(None, vol.Coerce(int)),
    vol.Optional("brand", default=""): str,
    vol.Optional("dot", default=""): str,
    vol.Optional("cost", default=0): vol.Coerce(float),
    vol.Optional("vl", default=0.0): vol.Coerce(float),
    vol.Optional("vr", default=0.0): vol.Coerce(float),
    vol.Optional("hl", default=0.0): vol.Coerce(float),
    vol.Optional("hr", default=0.0): vol.Coerce(float),
}


# ── WebSocket API (used by the card) ──────────────────────────────────────────

def _register_websocket(hass: HomeAssistant) -> None:

    def vehicle_command(schema: dict):
        """Wrap a handler: load store, verify vehicle, translate KeyError."""
        def decorator(func):
            @websocket_api.websocket_command(schema)
            @websocket_api.async_response
            async def wrapper(hass, connection, msg):
                store = get_store(hass)
                await store.async_load()
                vid = msg["vehicle_id"]
                if store.get_vehicle(vid) is None:
                    connection.send_error(msg["id"], "not_found", f"Vehicle {vid} not found")
                    return
                try:
                    await func(hass, connection, msg, store, vid)
                except KeyError as err:
                    connection.send_error(msg["id"], "not_found", str(err))
                    return
                connection.send_result(msg["id"], {"vehicle": _payload(store, vid)})
                _notify(hass, vid)
            wrapper.__name__ = func.__name__
            return wrapper
        return decorator

    @websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/vehicles"})
    @websocket_api.async_response
    async def ws_get_vehicles(hass, connection, msg):
        store = get_store(hass)
        await store.async_load()
        entry_ids = _entry_ids_by_vehicle(hass)
        connection.send_result(msg["id"], {
            "vehicles": {
                vid: {**vehicle_payload(v), "entry_id": entry_ids.get(vid)}
                for vid, v in store.get_vehicles().items()
                if vid in entry_ids
            },
            "repair_categories": REPAIR_CATEGORIES,
        })

    service_entry_schema = {
        vol.Required("vehicle_id"): str,
        vol.Required("entry_date"): cv.date,
        vol.Required("km"): vol.Coerce(int),
        vol.Required("services"): [vol.In(ALL_SERVICE_IDS)],
        vol.Optional("notes", default=""): str,
        vol.Optional("cost", default=0): vol.Coerce(float),
    }

    @vehicle_command({vol.Required("type"): f"{DOMAIN}/add_service_entry", **service_entry_schema})
    async def ws_add_service_entry(hass, connection, msg, store, vid):
        await store.async_add_service_entry(
            vehicle_id=vid, entry_date=msg["entry_date"].isoformat(), km=msg["km"],
            services=msg["services"], notes=msg["notes"], cost=msg["cost"],
        )
        await _bump_km(store, vid, msg["km"])

    @vehicle_command({
        vol.Required("type"): f"{DOMAIN}/update_service_entry",
        vol.Required("entry_id"): str,
        **service_entry_schema,
    })
    async def ws_update_service_entry(hass, connection, msg, store, vid):
        await store.async_update_service_entry(
            vehicle_id=vid, entry_id=msg["entry_id"], entry_date=msg["entry_date"].isoformat(),
            km=msg["km"], services=msg["services"], notes=msg["notes"], cost=msg["cost"],
        )
        await _bump_km(store, vid, msg["km"])

    @vehicle_command({
        vol.Required("type"): f"{DOMAIN}/delete_service_entry",
        vol.Required("vehicle_id"): str,
        vol.Required("entry_id"): str,
    })
    async def ws_delete_service_entry(hass, connection, msg, store, vid):
        await store.async_delete_service_entry(vid, msg["entry_id"])

    repair_schema = {
        vol.Required("vehicle_id"): str,
        vol.Required("entry_date"): cv.date,
        vol.Required("km"): vol.Coerce(int),
        vol.Required("category"): vol.In(REPAIR_CATEGORIES),
        vol.Optional("description", default=""): str,
        vol.Optional("cost", default=0): vol.Coerce(float),
    }

    @vehicle_command({vol.Required("type"): f"{DOMAIN}/add_repair", **repair_schema})
    async def ws_add_repair(hass, connection, msg, store, vid):
        await store.async_add_repair(vid, _repair_record({**msg, "entry_date": msg["entry_date"].isoformat()}))
        await _bump_km(store, vid, msg["km"])

    @vehicle_command({
        vol.Required("type"): f"{DOMAIN}/update_repair",
        vol.Required("repair_id"): str,
        **repair_schema,
    })
    async def ws_update_repair(hass, connection, msg, store, vid):
        await store.async_update_repair(
            vid, msg["repair_id"], _repair_record({**msg, "entry_date": msg["entry_date"].isoformat()})
        )

    @vehicle_command({
        vol.Required("type"): f"{DOMAIN}/delete_repair",
        vol.Required("vehicle_id"): str,
        vol.Required("repair_id"): str,
    })
    async def ws_delete_repair(hass, connection, msg, store, vid):
        await store.async_delete_repair(vid, msg["repair_id"])

    tire_schema = {
        vol.Required("vehicle_id"): str,
        vol.Required("entry_date"): cv.date,
        vol.Required("km"): vol.Coerce(int),
        vol.Required("tire_type"): vol.In(TIRE_TYPES),
        vol.Required("axle"): vol.In(TIRE_AXLES),
        **_TIRE_FIELDS,
    }

    @vehicle_command({vol.Required("type"): f"{DOMAIN}/add_tire", **tire_schema})
    async def ws_add_tire(hass, connection, msg, store, vid):
        await store.async_add_tire(vid, _tire_record({**msg, "entry_date": msg["entry_date"].isoformat()}))
        await _bump_km(store, vid, msg["km"])

    @vehicle_command({
        vol.Required("type"): f"{DOMAIN}/update_tire",
        vol.Required("tire_id"): str,
        **tire_schema,
    })
    async def ws_update_tire(hass, connection, msg, store, vid):
        await store.async_update_tire(
            vid, msg["tire_id"], _tire_record({**msg, "entry_date": msg["entry_date"].isoformat()})
        )

    @vehicle_command({
        vol.Required("type"): f"{DOMAIN}/delete_tire",
        vol.Required("vehicle_id"): str,
        vol.Required("tire_id"): str,
    })
    async def ws_delete_tire(hass, connection, msg, store, vid):
        await store.async_delete_tire(vid, msg["tire_id"])

    @websocket_api.websocket_command({
        vol.Required("type"): f"{DOMAIN}/swap_tires",
        vol.Required("vehicle_id"): str,
        vol.Required("set_id"): str,
        vol.Required("entry_date"): cv.date,
        vol.Required("km"): vol.All(vol.Coerce(int), vol.Range(min=0)),
        vol.Optional("cost", default=0): vol.Coerce(float),
    })
    @websocket_api.async_response
    async def ws_swap_tires(hass, connection, msg):
        store = get_store(hass)
        await store.async_load()
        vid = msg["vehicle_id"]
        if store.get_vehicle(vid) is None:
            connection.send_error(msg["id"], "not_found", f"Vehicle {vid} not found")
            return
        try:
            await _swap_tires(
                store, vid, set_id=msg["set_id"], tire_type=None,
                entry_date=msg["entry_date"].isoformat(), km=msg["km"], cost=msg["cost"],
            )
        except TireSwapError as err:
            connection.send_error(msg["id"], err.code, err.code)
            return
        connection.send_result(msg["id"], {"vehicle": _payload(store, vid)})
        _notify(hass, vid)

    @vehicle_command({
        vol.Required("type"): f"{DOMAIN}/update_km",
        vol.Required("vehicle_id"): str,
        vol.Required("km"): vol.All(vol.Coerce(int), vol.Range(min=0)),
    })
    async def ws_update_km(hass, connection, msg, store, vid):
        await store.async_update_km(vid, msg["km"])

    for fn in (
        ws_get_vehicles,
        ws_add_service_entry, ws_update_service_entry, ws_delete_service_entry,
        ws_add_repair, ws_update_repair, ws_delete_repair,
        ws_add_tire, ws_update_tire, ws_delete_tire, ws_swap_tires,
        ws_update_km,
    ):
        websocket_api.async_register_command(hass, fn)


# ── HA services (for automations and scripts) ─────────────────────────────────

_VEHICLE_TARGET = {
    vol.Optional("device_id"): cv.string,
    vol.Optional("vehicle_id"): cv.string,
}


def _service_schema(fields: dict) -> vol.Schema:
    return vol.All(
        vol.Schema({**_VEHICLE_TARGET, **fields}),
        cv.has_at_least_one_key("device_id", "vehicle_id"),
    )


async def _resolve_vehicle(hass: HomeAssistant, call: ServiceCall) -> tuple[VehicleServiceStore, str]:
    """Find the vehicle a service call refers to — by device or by vehicle id."""
    store = get_store(hass)
    await store.async_load()

    vid = call.data.get("vehicle_id")
    device_id = call.data.get("device_id")
    if device_id and not vid:
        device = dr.async_get(hass).async_get(device_id)
        if device is not None:
            vid = next((ident for dom, ident in device.identifiers if dom == DOMAIN), None)

    if not vid or store.get_vehicle(vid) is None:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="vehicle_not_found",
            translation_placeholders={"vehicle": str(vid or device_id)},
        )
    return store, vid


def _call_km(store: VehicleServiceStore, vehicle_id: str, value: Any) -> int | None:
    """Odometer from an action call, given in the vehicle's distance unit."""
    if value is None:
        return None
    unit = (store.get_vehicle(vehicle_id) or {}).get("unit") or UNIT_KM
    return to_km(value, unit)


def _register_services(hass: HomeAssistant) -> None:

    async def handle_add_entry(call: ServiceCall) -> None:
        store, vid = await _resolve_vehicle(hass, call)
        km = _call_km(store, vid, call.data["km"])
        await store.async_add_service_entry(
            vehicle_id=vid, entry_date=call.data["entry_date"].isoformat(),
            km=km, services=call.data["services"],
            notes=call.data.get("notes", ""), cost=call.data.get("cost", 0),
        )
        await _bump_km(store, vid, km)
        _notify(hass, vid)

    hass.services.async_register(
        DOMAIN, HA_SERVICE_ADD_ENTRY, handle_add_entry,
        schema=_service_schema({
            vol.Required("entry_date"): cv.date,
            vol.Required("km"): vol.Coerce(int),
            vol.Required("services"): vol.All(cv.ensure_list, [vol.In(ALL_SERVICE_IDS)]),
            vol.Optional("notes", default=""): cv.string,
            vol.Optional("cost", default=0): vol.Coerce(float),
        }),
    )

    async def handle_update_km(call: ServiceCall) -> None:
        store, vid = await _resolve_vehicle(hass, call)
        await store.async_update_km(vid, _call_km(store, vid, call.data["km"]))
        _notify(hass, vid)

    hass.services.async_register(
        DOMAIN, HA_SERVICE_UPDATE_KM, handle_update_km,
        schema=_service_schema({
            vol.Required("km"): vol.All(vol.Coerce(int), vol.Range(min=0)),
        }),
    )

    async def handle_add_repair(call: ServiceCall) -> None:
        store, vid = await _resolve_vehicle(hass, call)
        km = _call_km(store, vid, call.data["km"])
        data = {**call.data, "entry_date": call.data["entry_date"].isoformat(), "km": km}
        await store.async_add_repair(vid, _repair_record(data))
        await _bump_km(store, vid, km)
        _notify(hass, vid)

    hass.services.async_register(
        DOMAIN, HA_SERVICE_ADD_REPAIR, handle_add_repair,
        schema=_service_schema({
            vol.Required("entry_date"): cv.date,
            vol.Required("km"): vol.Coerce(int),
            vol.Required("category"): vol.In(REPAIR_CATEGORIES),
            vol.Optional("description", default=""): cv.string,
            vol.Optional("cost", default=0): vol.Coerce(float),
        }),
    )

    async def handle_add_tire(call: ServiceCall) -> None:
        store, vid = await _resolve_vehicle(hass, call)
        km = _call_km(store, vid, call.data["km"])
        data = {**call.data, "entry_date": call.data["entry_date"].isoformat(), "km": km}
        await store.async_add_tire(vid, _tire_record(data))
        await _bump_km(store, vid, km)
        _notify(hass, vid)

    hass.services.async_register(
        DOMAIN, HA_SERVICE_ADD_TIRE, handle_add_tire,
        schema=_service_schema({
            vol.Required("entry_date"): cv.date,
            vol.Required("km"): vol.Coerce(int),
            vol.Required("type"): vol.In(TIRE_TYPES),
            vol.Required("axle"): vol.In(TIRE_AXLES),
            **_TIRE_FIELDS,
        }),
    )

    async def handle_swap_tires(call: ServiceCall) -> None:
        store, vid = await _resolve_vehicle(hass, call)
        entry_date = call.data.get("entry_date") or dt_util.now().date()
        try:
            await _swap_tires(
                store, vid,
                set_id=call.data.get("set_id") or None,
                tire_type=call.data.get("tire_type"),
                entry_date=entry_date.isoformat(),
                km=_call_km(store, vid, call.data.get("km")),
                cost=call.data.get("cost", 0),
            )
        except TireSwapError as err:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key=err.code
            ) from err
        _notify(hass, vid)

    hass.services.async_register(
        DOMAIN, HA_SERVICE_SWAP_TIRES, handle_swap_tires,
        schema=_service_schema({
            vol.Optional("tire_type"): vol.In(TIRE_TYPES),
            vol.Optional("set_id"): cv.string,
            vol.Optional("entry_date"): cv.date,
            vol.Optional("km"): vol.All(vol.Coerce(int), vol.Range(min=0)),
            vol.Optional("cost", default=0): vol.Coerce(float),
        }),
    )
