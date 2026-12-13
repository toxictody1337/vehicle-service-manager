"""Sensor platform for Vehicle Service Manager."""
from __future__ import annotations

from datetime import timedelta
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfLength
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .calc import calc_all_services, calc_costs, calc_service, calc_tire, next_service
from .const import (
    ALL_SERVICE_IDS,
    COUNTRY_CUSTOM,
    INSPECTION_NAMES,
    SERVICE_HU,
    UNIT_MI,
    CONF_VEHICLE_ID,
    DOMAIN,
    EVENT_DATA_CHANGED,
    SERVICE_ICONS,
    STATUS_OK,
    STATUS_OPTIONS,
    TIRE_POSITIONS,
)
from .store import VehicleServiceStore, get_store

# Time-based intervals only move by the day; hourly is plenty. Data changes
# made through the card or services refresh the entities immediately.
SCAN_INTERVAL = timedelta(hours=1)
PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up sensor entities for one vehicle."""
    store = get_store(hass)
    await store.async_load()
    vehicle_id: str = entry.data[CONF_VEHICLE_ID]
    vehicle = store.get_vehicle(vehicle_id)
    if vehicle is None:
        return

    entities: list[_VehicleEntity] = [
        ServiceStatusSensor(store, vehicle_id, svc_id)
        for svc_id in vehicle.get("services", [])
    ]
    entities.append(NextServiceSensor(store, vehicle_id))
    entities.append(KmSensor(store, vehicle_id))
    entities.append(TotalCostSensor(store, vehicle_id, hass.config.currency))
    entities.extend(TireDepthSensor(store, vehicle_id, pos) for pos in TIRE_POSITIONS)

    async_add_entities(entities, update_before_add=True)

    @callback
    def _on_data_changed(event) -> None:
        if event.data.get("vehicle_id") != vehicle_id:
            return
        for entity in entities:
            if entity.hass is not None:
                entity.async_schedule_update_ha_state(force_refresh=True)

    entry.async_on_unload(hass.bus.async_listen(EVENT_DATA_CHANGED, _on_data_changed))


def inspection_placeholders(store: VehicleServiceStore, vehicle_id: str) -> dict[str, str]:
    """Name of the periodic inspection in the vehicle's country (HU/AU, MOT, APK …)."""
    country = (store.get_vehicle(vehicle_id) or {}).get("country") or COUNTRY_CUSTOM
    return {"inspection": INSPECTION_NAMES.get(country, INSPECTION_NAMES[COUNTRY_CUSTOM])}


def device_info_for(store: VehicleServiceStore, vehicle_id: str) -> DeviceInfo:
    vehicle = store.get_vehicle(vehicle_id) or {}
    make = vehicle.get("make", "")
    model = vehicle.get("model", "")
    return DeviceInfo(
        identifiers={(DOMAIN, vehicle_id)},
        name=f"{make} {model}".strip() or "Vehicle",
        manufacturer=make or None,
        model=model or None,
        serial_number=vehicle.get("vin") or None,
    )


class _VehicleEntity(SensorEntity):
    """Shared plumbing for all vehicle sensors."""

    _attr_has_entity_name = True
    _attr_should_poll = True

    def __init__(self, store: VehicleServiceStore, vehicle_id: str) -> None:
        self._store = store
        self._vehicle_id = vehicle_id
        self._extra: dict[str, Any] = {}
        self._attr_device_info = device_info_for(store, vehicle_id)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return self._extra

    @property
    def available(self) -> bool:
        return self._store.get_vehicle(self._vehicle_id) is not None

    def _vehicle(self) -> dict[str, Any] | None:
        return self._store.get_vehicle(self._vehicle_id)


class ServiceStatusSensor(_VehicleEntity):
    """Due status of one service point: ok / watch / soon / due / overdue."""

    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = STATUS_OPTIONS

    def __init__(self, store: VehicleServiceStore, vehicle_id: str, svc_id: str) -> None:
        super().__init__(store, vehicle_id)
        self._svc_id = svc_id
        self._attr_unique_id = f"{vehicle_id}_{svc_id}_status"
        self._attr_translation_key = svc_id
        if svc_id == SERVICE_HU:
            self._attr_translation_placeholders = inspection_placeholders(store, vehicle_id)
        self._attr_icon = SERVICE_ICONS.get(svc_id, "mdi:car-wrench")
        self._attr_native_value = STATUS_OK

    async def async_update(self) -> None:
        vehicle = self._vehicle()
        if vehicle is None:
            return
        result = calc_service(vehicle, self._svc_id)
        self._attr_native_value = result["status"]
        self._extra = {"vehicle_id": self._vehicle_id, **result}


class NextServiceSensor(_VehicleEntity):
    """The most urgent service point of the vehicle."""

    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = ALL_SERVICE_IDS
    _attr_translation_key = "next_service"
    _attr_icon = "mdi:calendar-clock"

    def __init__(self, store: VehicleServiceStore, vehicle_id: str) -> None:
        super().__init__(store, vehicle_id)
        self._attr_unique_id = f"{vehicle_id}_next_service"

    async def async_update(self) -> None:
        vehicle = self._vehicle()
        if vehicle is None:
            return
        nxt = next_service(calc_all_services(vehicle))
        if nxt is None:
            self._attr_native_value = None
            self._extra = {"vehicle_id": self._vehicle_id}
            return
        self._attr_native_value = nxt["service_id"]
        self._extra = {"vehicle_id": self._vehicle_id, **nxt}


class KmSensor(_VehicleEntity):
    """Current odometer reading of a vehicle."""

    _attr_device_class = SensorDeviceClass.DISTANCE
    _attr_state_class = SensorStateClass.TOTAL_INCREASING
    _attr_suggested_display_precision = 0
    _attr_translation_key = "odometer"
    _attr_icon = "mdi:counter"

    def __init__(self, store: VehicleServiceStore, vehicle_id: str) -> None:
        super().__init__(store, vehicle_id)
        self._attr_unique_id = f"{vehicle_id}_km"
        # Stored in km; Home Assistant converts for display. A vehicle set to
        # miles gets miles as display unit (see _sync_odometer_unit).
        self._attr_native_unit_of_measurement = UnitOfLength.KILOMETERS
        if (store.get_vehicle(vehicle_id) or {}).get("unit") == UNIT_MI:
            self._attr_suggested_unit_of_measurement = UnitOfLength.MILES

    async def async_update(self) -> None:
        vehicle = self._vehicle()
        if vehicle is None:
            return
        self._attr_native_value = vehicle.get("km", 0)
        self._extra = {
            "vehicle_id": self._vehicle_id,
            "initial_km": vehicle.get("initialKm"),
            "source_entity": vehicle.get("entity") or None,
        }


class TotalCostSensor(_VehicleEntity):
    """Sum of all recorded costs (service + repairs + tires)."""

    _attr_device_class = SensorDeviceClass.MONETARY
    _attr_state_class = SensorStateClass.TOTAL
    _attr_suggested_display_precision = 2
    _attr_translation_key = "total_cost"
    _attr_icon = "mdi:cash-multiple"

    def __init__(self, store: VehicleServiceStore, vehicle_id: str, currency: str) -> None:
        super().__init__(store, vehicle_id)
        self._attr_unique_id = f"{vehicle_id}_total_cost"
        self._attr_native_unit_of_measurement = currency or "EUR"

    async def async_update(self) -> None:
        vehicle = self._vehicle()
        if vehicle is None:
            return
        costs = calc_costs(vehicle)
        self._attr_native_value = costs["total"]
        self._extra = {
            "vehicle_id": self._vehicle_id,
            "service_cost": costs["service"],
            "repair_cost": costs["repairs"],
            "tire_cost": costs["tires"],
        }


class TireDepthSensor(_VehicleEntity):
    """Projected tread depth for one wheel position."""

    _attr_native_unit_of_measurement = UnitOfLength.MILLIMETERS
    _attr_device_class = SensorDeviceClass.DISTANCE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 1
    _attr_icon = "mdi:tire"

    def __init__(self, store: VehicleServiceStore, vehicle_id: str, position: str) -> None:
        super().__init__(store, vehicle_id)
        self._position = position
        self._attr_unique_id = f"{vehicle_id}_tire_{position}"
        self._attr_translation_key = f"tire_{position}"

    async def async_update(self) -> None:
        vehicle = self._vehicle()
        if vehicle is None:
            return
        result = calc_tire(vehicle, self._position)
        if result is None:
            self._attr_native_value = None
            self._extra = {"vehicle_id": self._vehicle_id}
            return
        self._attr_native_value = result["depth_mm"]
        self._extra = {"vehicle_id": self._vehicle_id, **result}
