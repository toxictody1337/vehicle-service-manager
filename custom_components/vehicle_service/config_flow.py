"""Config and options flow for Vehicle Service Manager.

Setup is designed to be finished in under a minute:

1. Vehicle — make, model, fuel type, first registration, odometer.
   Everything optional (plate, VIN, live odometer sensor, last inspection)
   sits in collapsed sections.
2. Service points — pre-selected from the fuel type. Default intervals are
   used unless the user ticks "adjust intervals".
3. Intervals — only shown when asked for.

Everything can be changed later under Settings → Devices & services →
Vehicle Service Manager → Configure.
"""
from __future__ import annotations

import uuid
from datetime import date
from typing import Any

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.config_entries import ConfigFlowResult
from homeassistant.core import callback
from homeassistant.data_entry_flow import section
from homeassistant.helpers import selector

from .const import (
    ALL_SERVICE_IDS,
    CONF_COUNTRY,
    CONF_UNIT,
    COUNTRY_CUSTOM,
    DISTANCE_UNITS,
    INSPECTION_COUNTRIES,
    SERVICE_HU,
    UNIT_KM,
    UNIT_MI,
    default_country,
    from_km,
    to_km,
    CONF_ENTITY_KM,
    CONF_EZ_DATE,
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
    CONF_VEHICLE_ID,
    CONF_VIN,
    DEFAULT_INTERVALS,
    DEFAULT_SETTINGS,
    DOMAIN,
    FUEL_OTHER,
    FUEL_PRESETS,
    FUEL_TYPES,
    OPT_DUE_KM,
    OPT_DUE_MONTHS,
    OPT_SOON_KM,
    OPT_SOON_MONTHS,
    OPT_TIRE_LEGAL_MIN,
    OPT_TIRE_WARN_SUMMER,
    OPT_TIRE_WARN_WINTER,
    OPT_TIRE_WEAR,
    SERVICE_INTERVAL_TYPE,
    default_intervals_for,
    settings_from_options,
)

OLDEST_YEAR = 1950
SECTION_DETAILS = "details"
SECTION_HU = "last_inspection"
CONF_CUSTOMIZE = "customize_intervals"
HU_KNOWN = "hu_known"


# ── Selectors ─────────────────────────────────────────────────────────────────

def _year_selector() -> selector.SelectSelector:
    current = date.today().year
    return selector.SelectSelector(
        selector.SelectSelectorConfig(
            options=[str(y) for y in range(current, OLDEST_YEAR - 1, -1)],
            mode=selector.SelectSelectorMode.DROPDOWN,
        )
    )


def _month_selector() -> selector.SelectSelector:
    return selector.SelectSelector(
        selector.SelectSelectorConfig(
            options=[str(m) for m in range(1, 13)],
            mode=selector.SelectSelectorMode.DROPDOWN,
            translation_key="month",
        )
    )


def _fuel_selector() -> selector.SelectSelector:
    return selector.SelectSelector(
        selector.SelectSelectorConfig(
            options=FUEL_TYPES,
            mode=selector.SelectSelectorMode.DROPDOWN,
            translation_key="fuel_type",
        )
    )


def _services_selector() -> selector.SelectSelector:
    return selector.SelectSelector(
        selector.SelectSelectorConfig(
            options=list(ALL_SERVICE_IDS),
            multiple=True,
            mode=selector.SelectSelectorMode.LIST,
            translation_key="service_point",
        )
    )


def _country_option(country: str | None) -> str:
    """Selector values must be lowercase (translation keys); stored values are ISO codes."""
    return (country or COUNTRY_CUSTOM).lower()


def _country_from_option(option: str | None) -> str:
    if not option or option == COUNTRY_CUSTOM:
        return COUNTRY_CUSTOM
    return option.upper()


def _country_selector() -> selector.SelectSelector:
    return selector.SelectSelector(
        selector.SelectSelectorConfig(
            options=[_country_option(c) for c in INSPECTION_COUNTRIES],
            mode=selector.SelectSelectorMode.DROPDOWN,
            translation_key="country",
        )
    )


def _unit_selector() -> selector.SelectSelector:
    return selector.SelectSelector(
        selector.SelectSelectorConfig(
            options=DISTANCE_UNITS,
            mode=selector.SelectSelectorMode.LIST,
            translation_key="distance_unit",
        )
    )


_ODOMETER_SELECTOR = selector.NumberSelector(
    selector.NumberSelectorConfig(min=0, max=3_000_000, step=1, mode=selector.NumberSelectorMode.BOX)
)

_TEXT = selector.TextSelector()
_KM_ENTITY_SELECTOR = selector.EntitySelector(selector.EntitySelectorConfig(domain="sensor"))
def _number(min_v: float, max_v: float, step: float, unit: str | None) -> selector.NumberSelector:
    config = selector.NumberSelectorConfig(
        min=min_v, max=max_v, step=step, mode=selector.NumberSelectorMode.BOX,
    )
    if unit:
        config["unit_of_measurement"] = unit
    return selector.NumberSelector(config)


def _suggest(value: Any) -> dict[str, Any]:
    return {"suggested_value": value} if value not in (None, "") else {}


def _parse_iso(value: str | None) -> date | None:
    try:
        return date.fromisoformat(value) if value else None
    except (ValueError, TypeError):
        return None


# ── Schemas ───────────────────────────────────────────────────────────────────

def _vehicle_schema(
    current: dict[str, Any], *, include_hu: bool, country: str, unit: str
) -> vol.Schema:
    """Vehicle form, shared by setup and options flow.

    Odometer values are shown and entered in the vehicle's distance unit and
    stored in kilometres.
    """
    ez = _parse_iso(current.get(CONF_EZ_DATE))
    today = date.today()
    unit = current.get(CONF_UNIT) or unit

    fields: dict[Any, Any] = {
        vol.Required(CONF_MAKE, description=_suggest(current.get(CONF_MAKE))): _TEXT,
        vol.Required(CONF_MODEL, description=_suggest(current.get(CONF_MODEL))): _TEXT,
        vol.Required(CONF_FUEL, default=current.get(CONF_FUEL) or FUEL_OTHER): _fuel_selector(),
        vol.Required("ez_month", default=str(ez.month) if ez else "1"): _month_selector(),
        vol.Required("ez_year", default=str(ez.year) if ez else str(today.year - 3)): _year_selector(),
        vol.Required(CONF_COUNTRY, default=_country_option(current.get(CONF_COUNTRY) or country)): _country_selector(),
        vol.Required(CONF_UNIT, default=unit): _unit_selector(),
        vol.Required(CONF_KM, default=from_km(current.get(CONF_KM, 0), unit)): _ODOMETER_SELECTOR,
        vol.Required(SECTION_DETAILS): section(
            vol.Schema({
                vol.Optional(CONF_PLATE, description=_suggest(current.get(CONF_PLATE))): _TEXT,
                vol.Optional(CONF_ENTITY_KM, description=_suggest(current.get(CONF_ENTITY_KM))): _KM_ENTITY_SELECTOR,
                vol.Optional(CONF_VIN, description=_suggest(current.get(CONF_VIN))): _TEXT,
                vol.Optional(CONF_HSN, description=_suggest(current.get(CONF_HSN))): _TEXT,
            }),
            {"collapsed": True},
        ),
    }
    if include_hu:
        fields[vol.Required(SECTION_HU)] = section(
            vol.Schema({
                vol.Required(HU_KNOWN, default=False): selector.BooleanSelector(),
                vol.Optional("hu_month", default="1"): _month_selector(),
                vol.Optional("hu_year", default=str(today.year)): _year_selector(),
                vol.Optional("hu_km", default=0): _ODOMETER_SELECTOR,
            }),
            {"collapsed": True},
        )
    return vol.Schema(fields)


def _parse_vehicle(user_input: dict[str, Any], errors: dict[str, str]) -> dict[str, Any]:
    """Validate the vehicle form and return config entry data."""
    details = user_input.get(SECTION_DETAILS) or {}
    data: dict[str, Any] = {}

    try:
        ez = date(int(user_input["ez_year"]), int(user_input["ez_month"]), 1)
        if ez > date.today():
            errors["ez_month"] = "date_in_future"
        data[CONF_EZ_DATE] = ez.isoformat()
    except (ValueError, KeyError):
        errors["ez_month"] = "invalid_date"

    vin = (details.get(CONF_VIN) or "").strip().upper()
    if vin and len(vin) != 17:
        errors["base"] = "vin_length"

    make = (user_input.get(CONF_MAKE) or "").strip()
    model = (user_input.get(CONF_MODEL) or "").strip()
    if not make:
        errors[CONF_MAKE] = "required"
    if not model:
        errors[CONF_MODEL] = "required"

    unit = user_input.get(CONF_UNIT) or UNIT_KM
    data.update({
        CONF_MAKE: make,
        CONF_MODEL: model,
        CONF_FUEL: user_input.get(CONF_FUEL) or FUEL_OTHER,
        CONF_COUNTRY: _country_from_option(user_input.get(CONF_COUNTRY)),
        CONF_UNIT: unit,
        CONF_KM: to_km(user_input.get(CONF_KM), unit),
        CONF_PLATE: (details.get(CONF_PLATE) or "").strip(),
        CONF_VIN: vin,
        CONF_HSN: (details.get(CONF_HSN) or "").strip(),
        CONF_ENTITY_KM: details.get(CONF_ENTITY_KM) or "",
    })

    hu = user_input.get(SECTION_HU) or {}
    if hu.get(HU_KNOWN):
        try:
            hu_date = date(int(hu["hu_year"]), int(hu["hu_month"]), 1)
            if hu_date > date.today():
                errors["base"] = "hu_in_future"
            data[CONF_INITIAL_HU_DATE] = hu_date.isoformat()
            data[CONF_INITIAL_HU_KM] = to_km(hu.get("hu_km"), unit)
        except (ValueError, KeyError):
            errors["base"] = "invalid_date"
    return data


def _services_schema(default: list[str], *, ask_customize: bool) -> vol.Schema:
    fields: dict[Any, Any] = {
        vol.Required(CONF_SERVICES, default=default): _services_selector(),
    }
    if ask_customize:
        fields[vol.Required(CONF_CUSTOMIZE, default=False)] = selector.BooleanSelector()
    return vol.Schema(fields)


def _ordered(selected: list[str]) -> list[str]:
    """Canonical order regardless of click order."""
    return [sid for sid in ALL_SERVICE_IDS if sid in selected]


def _uses_country_rule(sid: str, country: str) -> bool:
    """The inspection follows the country's legal schedule, not a fixed interval."""
    return sid == SERVICE_HU and country != COUNTRY_CUSTOM


def _intervals_schema(
    selected: list[str], current: dict[str, dict], *, unit: str = UNIT_KM, country: str = COUNTRY_CUSTOM
) -> vol.Schema:
    """Interval form for the selected service points (distances in the vehicle's unit)."""
    fields: dict = {}
    step = 500 if unit == UNIT_KM else 250
    for sid in selected:
        if _uses_country_rule(sid, country):
            continue
        itype = SERVICE_INTERVAL_TYPE.get(sid, "both")
        cur = current.get(sid)
        if cur is None:
            cur = DEFAULT_INTERVALS.get(sid, {})
        inner: dict = {}
        if itype != "time":
            inner[vol.Optional("km", default=from_km(cur.get("km", 0), unit))] = _number(0, 500_000, step, unit)
        if itype != "km":
            inner[vol.Optional("months", default=cur.get("months", 0))] = _number(0, 240, 1, None)
        # One block per service point, titled with its name.
        fields[vol.Required(sid)] = section(vol.Schema(inner), {"collapsed": False})
    return vol.Schema(fields)


def _collect_intervals(
    selected: list[str],
    user_input: dict[str, Any],
    *,
    unit: str = UNIT_KM,
    country: str = COUNTRY_CUSTOM,
    existing: dict[str, dict] | None = None,
) -> dict[str, dict]:
    intervals: dict[str, dict] = {}
    for sid in selected:
        if _uses_country_rule(sid, country):
            # Not shown in the form; keep what was there for a later switch to "custom".
            intervals[sid] = dict((existing or {}).get(sid) or DEFAULT_INTERVALS.get(sid, {}))
            continue
        itype = SERVICE_INTERVAL_TYPE.get(sid, "both")
        values = user_input.get(sid) or {}
        entry: dict[str, int] = {}
        if itype != "time":
            value = to_km(values.get("km"), unit)
            if value > 0:
                entry["km"] = value
        if itype != "km":
            value = int(values.get("months") or 0)
            if value > 0:
                entry["months"] = value
        intervals[sid] = entry
    return intervals


SECTION_DUE = "due_thresholds"
SECTION_TIRES = "tires"


def _settings_schema(current: dict[str, Any], unit: str = UNIT_KM) -> vol.Schema:
    return vol.Schema({
        vol.Required(SECTION_DUE): section(vol.Schema({
            vol.Required(OPT_SOON_KM, default=from_km(current[OPT_SOON_KM], unit)): _number(0, 50_000, 100, unit),
            vol.Required(OPT_SOON_MONTHS, default=current[OPT_SOON_MONTHS]): _number(0, 24, 1, None),
            vol.Required(OPT_DUE_KM, default=from_km(current[OPT_DUE_KM], unit)): _number(0, 20_000, 100, unit),
            vol.Required(OPT_DUE_MONTHS, default=current[OPT_DUE_MONTHS]): _number(0, 12, 1, None),
        }), {"collapsed": False}),
        vol.Required(SECTION_TIRES): section(vol.Schema({
            vol.Required(OPT_TIRE_WEAR, default=current[OPT_TIRE_WEAR]): _number(0.1, 10, 0.1, "mm"),
            vol.Required(OPT_TIRE_WARN_SUMMER, default=current[OPT_TIRE_WARN_SUMMER]): _number(0, 10, 0.1, "mm"),
            vol.Required(OPT_TIRE_WARN_WINTER, default=current[OPT_TIRE_WARN_WINTER]): _number(0, 10, 0.1, "mm"),
            vol.Required(OPT_TIRE_LEGAL_MIN, default=current[OPT_TIRE_LEGAL_MIN]): _number(0, 10, 0.1, "mm"),
        }), {"collapsed": False}),
    })


def _clean_settings(user_input: dict[str, Any], unit: str = UNIT_KM) -> dict[str, Any]:
    flat = {**(user_input.get(SECTION_DUE) or {}), **(user_input.get(SECTION_TIRES) or {})}
    out: dict[str, Any] = {}
    for key, default in DEFAULT_SETTINGS.items():
        value = flat.get(key, default)
        if key in (OPT_SOON_KM, OPT_DUE_KM):
            out[key] = to_km(value, unit)
        else:
            out[key] = int(value) if isinstance(default, int) else round(float(value), 2)
    return out


# ── Config flow ───────────────────────────────────────────────────────────────

class VehicleServiceConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Set up one vehicle."""

    VERSION = 1

    def __init__(self) -> None:
        self._data: dict[str, Any] = {}

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        entered: dict[str, Any] = {}

        if user_input is not None:
            entered = _parse_vehicle(user_input, errors)
            if not errors:
                if entered[CONF_VIN]:
                    await self.async_set_unique_id(entered[CONF_VIN])
                    self._abort_if_unique_id_configured()
                self._data = entered
                return await self.async_step_services()

        return self.async_show_form(
            step_id="user",
            data_schema=_vehicle_schema(
                entered, include_hu=True,
                country=default_country(self.hass.config.country),
                unit=UNIT_MI if self.hass.config.units.length_unit == "mi" else UNIT_KM,
            ),
            errors=errors,
        )

    async def async_step_services(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}

        if user_input is not None:
            selected = _ordered(user_input.get(CONF_SERVICES) or [])
            if not selected:
                errors["base"] = "no_service_selected"
            else:
                self._data[CONF_SERVICES] = selected
                if user_input.get(CONF_CUSTOMIZE):
                    return await self.async_step_intervals()
                return self._create(default_intervals_for(selected))

        preset = FUEL_PRESETS.get(self._data.get(CONF_FUEL), FUEL_PRESETS[FUEL_OTHER])
        return self.async_show_form(
            step_id="services",
            data_schema=_services_schema(list(preset), ask_customize=True),
            errors=errors,
            description_placeholders={"vehicle": f"{self._data.get(CONF_MAKE, '')} {self._data.get(CONF_MODEL, '')}".strip()},
        )

    async def async_step_intervals(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        selected: list[str] = self._data.get(CONF_SERVICES, [])
        unit = self._data.get(CONF_UNIT, UNIT_KM)
        country = self._data.get(CONF_COUNTRY, COUNTRY_CUSTOM)
        schema = _intervals_schema(selected, {}, unit=unit, country=country)
        if user_input is not None or not schema.schema:
            return self._create(_collect_intervals(selected, user_input or {}, unit=unit, country=country))
        return self.async_show_form(
            step_id="intervals",
            data_schema=schema,
        )

    def _create(self, intervals: dict[str, dict]) -> ConfigFlowResult:
        data = {CONF_VEHICLE_ID: uuid.uuid4().hex, **self._data, CONF_INTERVALS: intervals}
        title = f"{data[CONF_MAKE]} {data[CONF_MODEL]}".strip()
        if data.get(CONF_PLATE):
            title = f"{title} ({data[CONF_PLATE]})"
        return self.async_create_entry(title=title, data=data)

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> VehicleServiceOptionsFlow:
        return VehicleServiceOptionsFlow()


# ── Options flow ──────────────────────────────────────────────────────────────

class VehicleServiceOptionsFlow(config_entries.OptionsFlow):
    """Change anything about a vehicle after setup.

    A menu offers three areas. Vehicle data, service points and intervals are
    written to ``entry.data``; thresholds go to ``entry.options``. Either
    change reloads the entry, which pushes it into the store immediately.
    Recorded history, repairs and tires are never touched.
    """

    def __init__(self) -> None:
        self._selected: list[str] = []

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        return self.async_show_menu(
            step_id="init",
            menu_options=["vehicle", "services", "settings"],
        )

    # ── Vehicle data ──

    async def async_step_vehicle(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        current = dict(self.config_entry.data)
        errors: dict[str, str] = {}

        if user_input is not None:
            data = _parse_vehicle(user_input, errors)
            # Unit switched but the odometer number left untouched: keep the
            # stored value instead of reinterpreting it in the new unit.
            old_unit = current.get(CONF_UNIT) or UNIT_KM
            if (
                data.get(CONF_UNIT) != old_unit
                and int(user_input.get(CONF_KM) or 0) == from_km(current.get(CONF_KM, 0), old_unit)
            ):
                data[CONF_KM] = current.get(CONF_KM, 0)
            current.update(data)
            if not errors:
                self._save_data(data)
                return self.async_create_entry(data=dict(self.config_entry.options))

        return self.async_show_form(
            step_id="vehicle",
            data_schema=_vehicle_schema(
                current, include_hu=False,
                country=current.get(CONF_COUNTRY) or default_country(self.hass.config.country),
                unit=current.get(CONF_UNIT) or UNIT_KM,
            ),
            errors=errors,
        )

    # ── Service points + intervals ──

    async def async_step_services(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            selected = _ordered(user_input.get(CONF_SERVICES) or [])
            if not selected:
                errors["base"] = "no_service_selected"
            else:
                self._selected = selected
                return await self.async_step_intervals()

        return self.async_show_form(
            step_id="services",
            data_schema=_services_schema(
                list(self.config_entry.data.get(CONF_SERVICES, [])), ask_customize=False
            ),
            errors=errors,
        )

    async def async_step_intervals(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        data = self.config_entry.data
        unit = data.get(CONF_UNIT) or UNIT_KM
        country = data.get(CONF_COUNTRY) or COUNTRY_CUSTOM
        existing = data.get(CONF_INTERVALS, {})
        schema = _intervals_schema(self._selected, existing, unit=unit, country=country)
        if user_input is not None or not schema.schema:
            user_input = user_input or {}
            self._save_data({
                CONF_SERVICES: self._selected,
                CONF_INTERVALS: _collect_intervals(
                    self._selected, user_input, unit=unit, country=country, existing=existing
                ),
            })
            return self.async_create_entry(data=dict(self.config_entry.options))

        return self.async_show_form(
            step_id="intervals",
            data_schema=schema,
        )

    # ── Thresholds ──

    async def async_step_settings(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        unit = self.config_entry.data.get(CONF_UNIT) or UNIT_KM
        if user_input is not None:
            return self.async_create_entry(
                data={**self.config_entry.options, **_clean_settings(user_input, unit)}
            )
        return self.async_show_form(
            step_id="settings",
            data_schema=_settings_schema(settings_from_options(self.config_entry.options), unit),
        )

    def _save_data(self, changes: dict[str, Any]) -> None:
        data = {**self.config_entry.data, **changes}
        title = f"{data.get(CONF_MAKE, '')} {data.get(CONF_MODEL, '')}".strip()
        if data.get(CONF_PLATE):
            title = f"{title} ({data[CONF_PLATE]})"
        self.hass.config_entries.async_update_entry(self.config_entry, title=title, data=data)
