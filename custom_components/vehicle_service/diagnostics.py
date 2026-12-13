"""Diagnostics support for Vehicle Service Manager.

Settings → Devices & services → Vehicle Service Manager → ⋮ → Download
diagnostics. Personal identifiers are redacted so the file can be attached to
a GitHub issue as-is.
"""
from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .calc import vehicle_payload
from .const import CONF_HSN, CONF_PLATE, CONF_VEHICLE_ID, CONF_VIN
from .store import get_store

TO_REDACT = {CONF_VIN, CONF_PLATE, CONF_HSN, "vin", "plate", "hsn"}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ConfigEntry
) -> dict[str, Any]:
    store = get_store(hass)
    await store.async_load()
    vehicle = store.get_vehicle(entry.data.get(CONF_VEHICLE_ID, ""))
    return {
        "entry": {
            "data": async_redact_data(dict(entry.data), TO_REDACT),
            "options": dict(entry.options),
        },
        "vehicle": async_redact_data(vehicle_payload(vehicle), TO_REDACT) if vehicle else None,
    }
