"""Constants for Vehicle Service Manager."""

DOMAIN = "vehicle_service"
PLATFORMS = ["sensor", "binary_sensor"]

# Storage
STORAGE_VERSION = 2
STORAGE_KEY = "vehicle_service"

# Bundled Lovelace card
CARD_FILENAME = "vehicle-service-card.js"
CARD_URL = f"/{DOMAIN}/{CARD_FILENAME}"

# ── Config entry keys (entry.data) ────────────────────────────────────────────
CONF_VEHICLE_ID = "vehicle_id"
CONF_MAKE = "make"
CONF_MODEL = "model"
CONF_FUEL = "fuel_type"
CONF_EZ_DATE = "ez_date"           # first registration, ISO string
CONF_KM = "km"
CONF_PLATE = "plate"
CONF_VIN = "vin"
CONF_HSN = "hsn"
CONF_ENTITY_KM = "entity_km"       # optional HA entity for live odometer
CONF_SERVICES = "services"         # list of selected service IDs
CONF_INTERVALS = "intervals"       # {service_id: {km?: int, months?: int}}
CONF_INITIAL_HU_DATE = "initial_hu_date"
CONF_INITIAL_HU_KM = "initial_hu_km"
CONF_COUNTRY = "country"           # inspection rules (DE, AT, … or "custom")
CONF_UNIT = "distance_unit"        # "km" or "mi" — storage is always km

# ── Distance unit ─────────────────────────────────────────────────────────────
UNIT_KM = "km"
UNIT_MI = "mi"
DISTANCE_UNITS = [UNIT_KM, UNIT_MI]
KM_PER_MI = 1.609344


def to_km(value: float | None, unit: str | None) -> int:
    """Value entered in the vehicle's unit → stored kilometres."""
    value = float(value or 0)
    return int(round(value * KM_PER_MI)) if unit == UNIT_MI else int(round(value))


def from_km(value: float | None, unit: str | None) -> int:
    """Stored kilometres → value shown in the vehicle's unit."""
    value = float(value or 0)
    return int(round(value / KM_PER_MI)) if unit == UNIT_MI else int(round(value))


# ── Periodic roadworthiness inspection per country ────────────────────────────
# Passenger cars ≤ 3.5 t, private use. Each rule:
#   first:      months from first registration to the first inspection
#   young:      months between inspections while the car is "young"
#   old_after:  vehicle age in months (at the last inspection) from which
#               "old" applies; slightly below the legal age so an inspection
#               done a few weeks early still counts (None = never)
#   old:        months between inspections for older cars
# Sources: StVZO Anl. VIII (DE), KFG §57a (AT), VTS Art. 33 (CH), RDW (NL),
# DVSA (GB), service-public.fr (FR), ACI (IT), administracion.gob.es (ES),
# guichet.lu (LU). EU minimum: 4 years, then every 2 years.
COUNTRY_CUSTOM = "custom"
INSPECTION_COUNTRIES = ["DE", "AT", "CH", "NL", "GB", "FR", "IT", "ES", "LU", COUNTRY_CUSTOM]

INSPECTION_RULES: dict[str, dict] = {
    "DE": {"first": 36, "young": 24, "old_after": None, "old": 24},
    # 3-2-1 until 18 May 2027, then 4-2-2-2-1 (42. KFG-Novelle)
    "AT": {"first": 36, "young": 24, "old_after": 54, "old": 12},
    "AT_2027": {"first": 48, "young": 24, "old_after": 114, "old": 12},
    "CH": {"first": 60, "young": 36, "old_after": 84, "old": 24},
    "NL": {"first": 48, "young": 24, "old_after": 90, "old": 12},        # petrol / EV / hybrid
    "NL_DIESEL": {"first": 36, "young": 12, "old_after": None, "old": 12},  # diesel / LPG / CNG
    "GB": {"first": 36, "young": 12, "old_after": None, "old": 12},
    "FR": {"first": 48, "young": 24, "old_after": None, "old": 24},
    "IT": {"first": 48, "young": 24, "old_after": None, "old": 24},
    "ES": {"first": 48, "young": 24, "old_after": 114, "old": 12},
    "LU": {"first": 48, "young": 24, "old_after": 66, "old": 12},
}
AT_SWITCH_DATE = "2027-05-19"

# Short name of the inspection, used in entity names and the card.
INSPECTION_NAMES = {
    "DE": "HU/AU",
    "AT": "Pickerl §57a",
    "CH": "MFK",
    "NL": "APK",
    "GB": "MOT",
    "FR": "CT",
    "IT": "Revisione",
    "ES": "ITV",
    "LU": "CT",
    COUNTRY_CUSTOM: "HU/AU",
}


def default_country(hass_country: str | None) -> str:
    return hass_country if hass_country in INSPECTION_RULES else COUNTRY_CUSTOM

# ── Fuel types and service presets ────────────────────────────────────────────
FUEL_PETROL = "petrol"
FUEL_DIESEL = "diesel"
FUEL_HYBRID = "hybrid"
FUEL_ELECTRIC = "electric"
FUEL_OTHER = "other"
FUEL_TYPES = [FUEL_PETROL, FUEL_DIESEL, FUEL_HYBRID, FUEL_ELECTRIC, FUEL_OTHER]

# Service IDs
SERVICE_OIL = "oil"
SERVICE_INSPECTION = "inspection"
SERVICE_BRAKE_FLUID = "brake_fluid"
SERVICE_CABIN_FILTER = "cabin_filter"
SERVICE_AIR_FILTER = "air_filter"
SERVICE_SPARK_PLUGS = "spark_plugs"
SERVICE_FUEL_FILTER = "fuel_filter"
SERVICE_GEARBOX = "gearbox"
SERVICE_HALDEX = "haldex"
SERVICE_AC = "ac"
SERVICE_HU = "hu"

ALL_SERVICE_IDS = [
    SERVICE_OIL,
    SERVICE_INSPECTION,
    SERVICE_BRAKE_FLUID,
    SERVICE_CABIN_FILTER,
    SERVICE_AIR_FILTER,
    SERVICE_SPARK_PLUGS,
    SERVICE_FUEL_FILTER,
    SERVICE_GEARBOX,
    SERVICE_HALDEX,
    SERVICE_AC,
    SERVICE_HU,
]

# Service points pre-selected in the setup wizard, per fuel type.
FUEL_PRESETS = {
    FUEL_PETROL: [
        SERVICE_OIL, SERVICE_INSPECTION, SERVICE_BRAKE_FLUID, SERVICE_CABIN_FILTER,
        SERVICE_AIR_FILTER, SERVICE_SPARK_PLUGS, SERVICE_AC, SERVICE_HU,
    ],
    FUEL_DIESEL: [
        SERVICE_OIL, SERVICE_INSPECTION, SERVICE_BRAKE_FLUID, SERVICE_CABIN_FILTER,
        SERVICE_AIR_FILTER, SERVICE_FUEL_FILTER, SERVICE_AC, SERVICE_HU,
    ],
    FUEL_HYBRID: [
        SERVICE_OIL, SERVICE_INSPECTION, SERVICE_BRAKE_FLUID, SERVICE_CABIN_FILTER,
        SERVICE_AIR_FILTER, SERVICE_SPARK_PLUGS, SERVICE_AC, SERVICE_HU,
    ],
    FUEL_ELECTRIC: [
        SERVICE_INSPECTION, SERVICE_BRAKE_FLUID, SERVICE_CABIN_FILTER, SERVICE_AC, SERVICE_HU,
    ],
    FUEL_OTHER: [SERVICE_OIL, SERVICE_INSPECTION, SERVICE_BRAKE_FLUID, SERVICE_HU],
}

# English fallback labels — only for logs and as a last resort when no
# translation is available. Everything user-facing goes through translations.
SERVICE_FALLBACK_LABELS = {
    SERVICE_OIL: "Oil change",
    SERVICE_INSPECTION: "Inspection",
    SERVICE_BRAKE_FLUID: "Brake fluid",
    SERVICE_CABIN_FILTER: "Cabin filter",
    SERVICE_AIR_FILTER: "Air filter",
    SERVICE_SPARK_PLUGS: "Spark plugs",
    SERVICE_FUEL_FILTER: "Fuel filter",
    SERVICE_GEARBOX: "Gearbox oil",
    SERVICE_HALDEX: "Haldex oil",
    SERVICE_AC: "A/C service",
    SERVICE_HU: "Roadworthiness test",
}

SERVICE_ICONS = {
    SERVICE_OIL: "mdi:oil",
    SERVICE_INSPECTION: "mdi:clipboard-check-outline",
    SERVICE_BRAKE_FLUID: "mdi:car-brake-alert",
    SERVICE_CABIN_FILTER: "mdi:fan",
    SERVICE_AIR_FILTER: "mdi:air-filter",
    SERVICE_SPARK_PLUGS: "mdi:lightning-bolt",
    SERVICE_FUEL_FILTER: "mdi:gas-station",
    SERVICE_GEARBOX: "mdi:cog-transfer",
    SERVICE_HALDEX: "mdi:car-4wd",
    SERVICE_AC: "mdi:air-conditioner",
    SERVICE_HU: "mdi:car-search",
}

# Interval type: "km", "time", "both"
SERVICE_INTERVAL_TYPE = {
    SERVICE_OIL: "both",
    SERVICE_INSPECTION: "both",
    SERVICE_BRAKE_FLUID: "time",
    SERVICE_CABIN_FILTER: "both",
    SERVICE_AIR_FILTER: "both",
    SERVICE_SPARK_PLUGS: "both",
    SERVICE_FUEL_FILTER: "both",
    SERVICE_GEARBOX: "km",
    SERVICE_HALDEX: "both",
    SERVICE_AC: "time",
    SERVICE_HU: "time",
}

# Default intervals
DEFAULT_INTERVALS = {
    SERVICE_OIL:          {"km": 30000, "months": 24},
    SERVICE_INSPECTION:   {"km": 30000, "months": 12},
    SERVICE_BRAKE_FLUID:  {"months": 24},
    SERVICE_CABIN_FILTER: {"km": 60000, "months": 24},
    SERVICE_AIR_FILTER:   {"km": 90000, "months": 72},
    SERVICE_SPARK_PLUGS:  {"km": 60000, "months": 48},
    SERVICE_FUEL_FILTER:  {"km": 90000, "months": 72},
    SERVICE_GEARBOX:      {"km": 60000},
    SERVICE_HALDEX:       {"km": 40000, "months": 36},
    SERVICE_AC:           {"months": 24},
    SERVICE_HU:           {"months": 24},
}


def default_intervals_for(services: list[str]) -> dict[str, dict[str, int]]:
    """Default intervals for a list of service points."""
    return {sid: dict(DEFAULT_INTERVALS.get(sid, {})) for sid in services}


# Repair categories (single source of truth — card reads these over WebSocket)
REPAIR_CATEGORIES = [
    "brakes_front", "brakes_rear", "brakes_full",
    "discs_front", "discs_rear",
    "shock_front", "shock_rear",
    "timing_belt", "battery", "clutch",
    "exhaust", "suspension", "wipers", "lights", "bodywork", "other",
]

TIRE_TYPES = ["summer", "winter", "allseason"]
TIRE_AXLES = ["all", "front", "rear"]
TIRE_POSITIONS = ["vl", "vr", "hl", "hr"]

# ── Status ────────────────────────────────────────────────────────────────────
# The integration computes status and ships it with the vehicle payload; the
# frontend does not re-implement any of it.

STATUS_OK = "ok"
STATUS_WATCH = "watch"
STATUS_SOON = "soon"
STATUS_DUE = "due"
STATUS_OVERDUE = "overdue"
STATUS_OPTIONS = [STATUS_OK, STATUS_WATCH, STATUS_SOON, STATUS_DUE, STATUS_OVERDUE]

# 5-level sensor states -> 3-level colour tier used by the card
STATUS_TIERS = {
    STATUS_OK: "green",
    STATUS_WATCH: "green",
    STATUS_SOON: "yellow",
    STATUS_DUE: "red",
    STATUS_OVERDUE: "red",
}

# Percentage thresholds (fixed)
PCT_WATCH = 50
PCT_SOON = 70
PCT_DUE = 90

# A service counts as "due" for binary sensors at these states
DUE_STATES = (STATUS_DUE, STATUS_OVERDUE)

# ── User-adjustable settings (entry.options, "Advanced settings" in the UI) ──
OPT_SOON_KM = "soon_km"
OPT_SOON_MONTHS = "soon_months"
OPT_DUE_KM = "due_km"
OPT_DUE_MONTHS = "due_months"
OPT_TIRE_WEAR = "tire_wear_mm_per_10000km"
OPT_TIRE_WARN_SUMMER = "tire_warn_summer_mm"
OPT_TIRE_WARN_WINTER = "tire_warn_winter_mm"
OPT_TIRE_LEGAL_MIN = "tire_legal_min_mm"

DEFAULT_SETTINGS = {
    OPT_SOON_KM: 3000,
    OPT_SOON_MONTHS: 3,
    OPT_DUE_KM: 1000,
    OPT_DUE_MONTHS: 1,
    OPT_TIRE_WEAR: 1.5,
    OPT_TIRE_WARN_SUMMER: 3.0,
    OPT_TIRE_WARN_WINTER: 4.0,
    OPT_TIRE_LEGAL_MIN: 1.6,
}


def settings_from_options(options: dict | None) -> dict:
    """Merge stored options over the defaults."""
    merged = dict(DEFAULT_SETTINGS)
    for key in DEFAULT_SETTINGS:
        if options and options.get(key) is not None:
            merged[key] = options[key]
    return merged


# HA service call names
HA_SERVICE_ADD_ENTRY = "add_service_entry"
HA_SERVICE_UPDATE_KM = "update_km"
HA_SERVICE_ADD_REPAIR = "add_repair"
HA_SERVICE_ADD_TIRE = "add_tire"
HA_SERVICE_SWAP_TIRES = "swap_tires"

# Events
EVENT_DATA_CHANGED = f"{DOMAIN}_data_changed"
