"""Binary sensor platform for Vehicle Service Manager."""
from __future__ import annotations

from datetime import timedelta
from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.translation import async_get_translations

from .calc import calc_service
from .const import (
    CONF_VEHICLE_ID,
    DOMAIN,
    DUE_STATES,
    EVENT_DATA_CHANGED,
    SERVICE_FALLBACK_LABELS,
    SERVICE_HU,
    SERVICE_ICONS,
    STATUS_OVERDUE,
)
from .sensor import device_info_for, inspection_placeholders
from .store import VehicleServiceStore, get_store

SCAN_INTERVAL = timedelta(hours=1)
PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up one binary sensor per service point plus one overall sensor."""
    store = get_store(hass)
    await store.async_load()
    vehicle_id: str = entry.data[CONF_VEHICLE_ID]
    vehicle = store.get_vehicle(vehicle_id)
    if vehicle is None:
        return

    labels = await _service_labels(hass)

    entities: list[_VehicleBinaryEntity] = [
        ServiceDueSensor(store, vehicle_id, svc_id)
        for svc_id in vehicle.get("services", [])
    ]
    entities.append(AnyServiceDueSensor(store, vehicle_id, labels))

    async_add_entities(entities, update_before_add=True)

    @callback
    def _on_data_changed(event) -> None:
        if event.data.get("vehicle_id") != vehicle_id:
            return
        for entity in entities:
            if entity.hass is not None:
                entity.async_schedule_update_ha_state(force_refresh=True)

    entry.async_on_unload(hass.bus.async_listen(EVENT_DATA_CHANGED, _on_data_changed))


async def _service_labels(hass: HomeAssistant) -> dict[str, str]:
    """Service point names in the system language, for the due_labels attribute."""
    prefix = f"component.{DOMAIN}.selector.service_point.options."
    try:
        translations = await async_get_translations(
            hass, hass.config.language, "selector", {DOMAIN}
        )
    except Exception:  # noqa: BLE001 — attribute text only
        translations = {}
    labels = dict(SERVICE_FALLBACK_LABELS)
    for key, value in translations.items():
        if key.startswith(prefix):
            # Strip hints such as "(petrol only)" from the selector labels.
            labels[key[len(prefix):]] = value.split(" (")[0]
    return labels


class _VehicleBinaryEntity(BinarySensorEntity):
    _attr_has_entity_name = True
    _attr_should_poll = True
    _attr_device_class = BinarySensorDeviceClass.PROBLEM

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


class ServiceDueSensor(_VehicleBinaryEntity):
    """On when a service point has reached 'due' or 'overdue'."""

    def __init__(self, store: VehicleServiceStore, vehicle_id: str, svc_id: str) -> None:
        super().__init__(store, vehicle_id)
        self._svc_id = svc_id
        self._attr_unique_id = f"{vehicle_id}_{svc_id}_due"
        self._attr_translation_key = f"{svc_id}_due"
        if svc_id == SERVICE_HU:
            self._attr_translation_placeholders = inspection_placeholders(store, vehicle_id)
        self._attr_icon = SERVICE_ICONS.get(svc_id, "mdi:car-wrench")

    async def async_update(self) -> None:
        vehicle = self._store.get_vehicle(self._vehicle_id)
        if vehicle is None:
            self._attr_is_on = False
            return
        result = calc_service(vehicle, self._svc_id)
        self._attr_is_on = result["status"] in DUE_STATES
        self._extra = {"vehicle_id": self._vehicle_id, **result}


class AnyServiceDueSensor(_VehicleBinaryEntity):
    """On when ANY service point of the vehicle is due or overdue."""

    _attr_icon = "mdi:car-wrench"
    _attr_translation_key = "any_due"

    def __init__(
        self, store: VehicleServiceStore, vehicle_id: str, labels: dict[str, str]
    ) -> None:
        super().__init__(store, vehicle_id)
        self._labels = labels
        self._attr_unique_id = f"{vehicle_id}_any_due"

    async def async_update(self) -> None:
        vehicle = self._store.get_vehicle(self._vehicle_id)
        if vehicle is None:
            self._attr_is_on = False
            return

        due: list[str] = []
        overdue: list[str] = []
        for svc_id in vehicle.get("services", []):
            status = calc_service(vehicle, svc_id)["status"]
            if status in DUE_STATES:
                due.append(svc_id)
                if status == STATUS_OVERDUE:
                    overdue.append(svc_id)

        self._attr_is_on = bool(due)
        self._extra = {
            "vehicle_id": self._vehicle_id,
            "due_services": due,
            "due_count": len(due),
            "overdue_services": overdue,
            "overdue_count": len(overdue),
            "due_labels": [self._labels.get(s, s) for s in due],
        }
