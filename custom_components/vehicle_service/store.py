"""Persistent storage for Vehicle Service Manager.

A single shared store instance per HA instance is kept in hass.data[DOMAIN]["_store"].
Every config entry (= every vehicle) reads from and writes to this shared store so
there is exactly one in-memory dict and one .storage file.

Storage schema v2 gives every history, repair and tire entry a stable ``id``.
Entries are addressed by that id, never by list position — sorting in the
frontend can no longer delete the wrong record.
"""
from __future__ import annotations

import asyncio
import logging
import uuid
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from .const import DOMAIN, STORAGE_KEY, STORAGE_VERSION

_LOGGER = logging.getLogger(__name__)


def get_store(hass: HomeAssistant) -> VehicleServiceStore:
    """Return (or create) the single shared store for this HA instance."""
    if "_store" not in hass.data.setdefault(DOMAIN, {}):
        hass.data[DOMAIN]["_store"] = VehicleServiceStore(hass)
    return hass.data[DOMAIN]["_store"]


class _MigratingStore(Store):
    """Store subclass that upgrades old schema versions on load."""

    async def _async_migrate_func(
        self, old_major_version: int, old_minor_version: int, old_data: dict[str, Any]
    ) -> dict[str, Any]:
        if old_major_version < 2:
            old_data = _migrate_v1_to_v2(old_data)
        return old_data


def _migrate_v1_to_v2(data: dict[str, Any]) -> dict[str, Any]:
    """Add stable ids to all entries and seed initialKm."""
    migrated = 0
    for vehicle in (data.get("vehicles") or {}).values():
        for bucket in ("history", "repairs", "tires"):
            for entry in vehicle.get(bucket) or []:
                if not entry.get("id"):
                    entry["id"] = uuid.uuid4().hex
                    migrated += 1
        # Tires added through the HA service used to be stored raw, which put
        # the date under "entry_date" and dragged "vehicle_id" along.
        for entry in vehicle.get("tires") or []:
            if not entry.get("date") and entry.get("entry_date"):
                entry["date"] = entry.pop("entry_date")
            entry.pop("vehicle_id", None)
        if vehicle.get("initialKm") is None:
            # Lowest odometer reading we have ever seen for this vehicle is the
            # best available estimate for "km when tracking started".
            readings = [
                e.get("km") for e in (vehicle.get("history") or [])
                if isinstance(e.get("km"), int)
            ]
            vehicle["initialKm"] = min(readings) if readings else (vehicle.get("km") or 0)
    _LOGGER.info(
        "Vehicle service store migrated to schema v2 (%d entries received an id)",
        migrated,
    )
    return data


class VehicleServiceStore:
    """Single shared store — holds ALL vehicles in one .storage file."""

    def __init__(self, hass: HomeAssistant) -> None:
        self._hass = hass
        self._store = _MigratingStore(hass, STORAGE_VERSION, STORAGE_KEY)
        self._data: dict[str, Any] = {"vehicles": {}}
        self._loaded = False
        self._load_lock = asyncio.Lock()

    async def async_load(self) -> None:
        """Load once. Safe to call concurrently from several config entries."""
        if self._loaded:
            return
        async with self._load_lock:
            if self._loaded:
                return
            stored = await self._store.async_load()
            self._data = stored if stored else {"vehicles": {}}
            self._data.setdefault("vehicles", {})
            self._loaded = True
            _LOGGER.debug(
                "Vehicle service store loaded – %d vehicle(s)",
                len(self._data["vehicles"]),
            )

    async def async_save(self) -> None:
        await self._store.async_save(self._data)

    # ── Vehicle CRUD ──────────────────────────────────────────────────────────

    def get_vehicles(self) -> dict[str, Any]:
        return self._data.get("vehicles", {})

    def get_vehicle(self, vehicle_id: str) -> dict[str, Any] | None:
        return self._data.get("vehicles", {}).get(vehicle_id)

    def require_vehicle(self, vehicle_id: str) -> dict[str, Any]:
        vehicle = self.get_vehicle(vehicle_id)
        if vehicle is None:
            raise KeyError(f"Vehicle {vehicle_id} not found")
        return vehicle

    async def async_add_vehicle(self, vehicle_id: str, vehicle_data: dict[str, Any]) -> None:
        self._data.setdefault("vehicles", {})[vehicle_id] = vehicle_data
        await self.async_save()

    async def async_update_vehicle(self, vehicle_id: str, updates: dict[str, Any]) -> None:
        """Apply config-flow changes without touching recorded data."""
        vehicle = self.require_vehicle(vehicle_id)
        vehicle.update(updates)
        # Dropping a service point must not leave a stale lastService record.
        selected = vehicle.get("services") or []
        vehicle["lastService"] = {
            sid: val for sid, val in (vehicle.get("lastService") or {}).items()
            if sid in selected
        }
        for sid in selected:
            vehicle["lastService"].setdefault(sid, {"km": None, "date": None})
        self._recalc_last_service(vehicle)
        await self.async_save()

    async def async_set_settings(self, vehicle_id: str, settings: dict[str, Any]) -> None:
        """Store user-adjustable thresholds (from the config entry options)."""
        vehicle = self.require_vehicle(vehicle_id)
        if vehicle.get("settings") == settings:
            return
        vehicle["settings"] = settings
        await self.async_save()

    async def async_remove_vehicle(self, vehicle_id: str) -> None:
        self._data.get("vehicles", {}).pop(vehicle_id, None)
        await self.async_save()

    # ── KM ────────────────────────────────────────────────────────────────────

    async def async_update_km(self, vehicle_id: str, km: int) -> None:
        vehicle = self.get_vehicle(vehicle_id)
        if vehicle is None:
            return
        if vehicle.get("km") == km:
            return
        vehicle["km"] = km
        await self.async_save()

    # ── Service history ───────────────────────────────────────────────────────

    def get_history(self, vehicle_id: str) -> list[dict[str, Any]]:
        vehicle = self.get_vehicle(vehicle_id)
        return vehicle.get("history", []) if vehicle else []

    async def async_add_service_entry(
        self,
        vehicle_id: str,
        entry_date: str,
        km: int,
        services: list[str],
        notes: str = "",
        auto: bool = False,
        cost: float = 0.0,
    ) -> dict[str, Any]:
        vehicle = self.require_vehicle(vehicle_id)
        entry = {
            "id": uuid.uuid4().hex,
            "date": entry_date,
            "km": km,
            "services": services,
            "notes": notes,
            "cost": cost,
            "auto": auto,
        }
        vehicle.setdefault("history", []).append(entry)
        self._recalc_last_service(vehicle)
        await self.async_save()
        return entry

    async def async_update_service_entry(
        self, vehicle_id: str, entry_id: str, entry_date: str, km: int,
        services: list[str], notes: str = "", cost: float = 0.0,
    ) -> dict[str, Any]:
        vehicle = self.require_vehicle(vehicle_id)
        entry = _find(vehicle.get("history"), entry_id)
        entry.update({
            "date": entry_date, "km": km, "services": services, "notes": notes,
            "cost": cost,
        })
        self._recalc_last_service(vehicle)
        await self.async_save()
        return entry

    async def async_delete_service_entry(self, vehicle_id: str, entry_id: str) -> None:
        vehicle = self.require_vehicle(vehicle_id)
        _remove(vehicle.get("history"), entry_id)
        self._recalc_last_service(vehicle)
        await self.async_save()

    def _recalc_last_service(self, vehicle: dict[str, Any]) -> None:
        """Rebuild lastService from history — newest entry per service point.

        "Newest" is decided by date first and odometer second, so back-dating a
        forgotten entry cannot overwrite a more recent one.
        """
        last_service: dict[str, Any] = {}
        for entry in vehicle.get("history") or []:
            key = (entry.get("date") or "", entry.get("km") or 0)
            for svc_id in entry.get("services") or []:
                current = last_service.get(svc_id)
                if current is None or key >= (current["date"] or "", current["km"] or 0):
                    last_service[svc_id] = {"km": entry.get("km"), "date": entry.get("date")}
        for svc_id in vehicle.get("services") or []:
            last_service.setdefault(svc_id, {"km": None, "date": None})
        vehicle["lastService"] = last_service

    # ── Repairs ───────────────────────────────────────────────────────────────

    def get_repairs(self, vehicle_id: str) -> list[dict[str, Any]]:
        vehicle = self.get_vehicle(vehicle_id)
        return vehicle.get("repairs", []) if vehicle else []

    async def async_add_repair(self, vehicle_id: str, repair: dict[str, Any]) -> dict[str, Any]:
        vehicle = self.require_vehicle(vehicle_id)
        repair = {"id": uuid.uuid4().hex, **repair}
        vehicle.setdefault("repairs", []).append(repair)
        await self.async_save()
        return repair

    async def async_update_repair(
        self, vehicle_id: str, repair_id: str, updates: dict[str, Any]
    ) -> dict[str, Any]:
        vehicle = self.require_vehicle(vehicle_id)
        repair = _find(vehicle.get("repairs"), repair_id)
        repair.update(updates)
        await self.async_save()
        return repair

    async def async_delete_repair(self, vehicle_id: str, repair_id: str) -> None:
        vehicle = self.require_vehicle(vehicle_id)
        _remove(vehicle.get("repairs"), repair_id)
        await self.async_save()

    # ── Tires ─────────────────────────────────────────────────────────────────

    def get_tires(self, vehicle_id: str) -> list[dict[str, Any]]:
        vehicle = self.get_vehicle(vehicle_id)
        return vehicle.get("tires", []) if vehicle else []

    async def async_add_tire(self, vehicle_id: str, tire: dict[str, Any]) -> dict[str, Any]:
        vehicle = self.require_vehicle(vehicle_id)
        tire = {"id": uuid.uuid4().hex, **tire}
        vehicle.setdefault("tires", []).append(tire)
        await self.async_save()
        return tire

    async def async_update_tire(
        self, vehicle_id: str, tire_id: str, updates: dict[str, Any]
    ) -> dict[str, Any]:
        vehicle = self.require_vehicle(vehicle_id)
        tire = _find(vehicle.get("tires"), tire_id)
        tire.update(updates)
        await self.async_save()
        return tire

    async def async_delete_tire(self, vehicle_id: str, tire_id: str) -> None:
        vehicle = self.require_vehicle(vehicle_id)
        _remove(vehicle.get("tires"), tire_id)
        await self.async_save()


# ── Helpers ───────────────────────────────────────────────────────────────────

def _find(entries: list[dict[str, Any]] | None, entry_id: str) -> dict[str, Any]:
    for entry in entries or []:
        if entry.get("id") == entry_id:
            return entry
    raise KeyError(f"Entry {entry_id} not found")


def _remove(entries: list[dict[str, Any]] | None, entry_id: str) -> None:
    for index, entry in enumerate(entries or []):
        if entry.get("id") == entry_id:
            entries.pop(index)
            return
    raise KeyError(f"Entry {entry_id} not found")
