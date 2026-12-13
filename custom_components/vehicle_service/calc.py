"""Status calculation for Vehicle Service Manager.

This module is the single source of truth for service due-status, tire wear
and cost totals. Sensors, binary sensors and the Lovelace card all consume the
results computed here — the frontend does not re-implement any of it.

User-adjustable thresholds live in ``vehicle["settings"]`` (pushed in from the
config entry options); anything missing falls back to ``DEFAULT_SETTINGS``.
"""
from __future__ import annotations

from datetime import date
from typing import Any

from .const import (
    AT_SWITCH_DATE,
    COUNTRY_CUSTOM,
    DEFAULT_SETTINGS,
    FUEL_DIESEL,
    FUEL_OTHER,
    INSPECTION_NAMES,
    INSPECTION_RULES,
    SERVICE_HU,
    OPT_DUE_KM,
    OPT_DUE_MONTHS,
    OPT_SOON_KM,
    OPT_SOON_MONTHS,
    OPT_TIRE_LEGAL_MIN,
    OPT_TIRE_WARN_SUMMER,
    OPT_TIRE_WARN_WINTER,
    OPT_TIRE_WEAR,
    PCT_DUE,
    PCT_SOON,
    PCT_WATCH,
    STATUS_DUE,
    STATUS_OK,
    STATUS_OVERDUE,
    STATUS_SOON,
    STATUS_TIERS,
    STATUS_WATCH,
    TIRE_POSITIONS,
)

DAYS_PER_MONTH = 30.44

# Lower number = more urgent; used to pick the "next" service.
_URGENCY = {STATUS_OVERDUE: 0, STATUS_DUE: 1, STATUS_SOON: 2, STATUS_WATCH: 3, STATUS_OK: 4}


def _settings(vehicle: dict[str, Any]) -> dict[str, Any]:
    merged = dict(DEFAULT_SETTINGS)
    merged.update({k: v for k, v in (vehicle.get("settings") or {}).items() if v is not None})
    return merged


def months_since(iso_date: str | None) -> float | None:
    """Months elapsed since an ISO date string, or None if unparseable."""
    if not iso_date:
        return None
    try:
        d = date.fromisoformat(iso_date)
    except (ValueError, TypeError):
        return None
    return (date.today() - d).days / DAYS_PER_MONTH


def add_months(d: date, months: int) -> date:
    """Calendar month arithmetic, clamping the day (31 Jan + 1 → 28/29 Feb)."""
    total = d.year * 12 + (d.month - 1) + months
    year, month = divmod(total, 12)
    month += 1
    for day in (d.day, 30, 29, 28):
        try:
            return date(year, month, min(d.day, day))
        except ValueError:
            continue
    return date(year, month, 28)


def _months_between(start: date, end: date) -> float:
    return (end - start).days / DAYS_PER_MONTH


def _parse(value: str | None) -> date | None:
    try:
        return date.fromisoformat(value) if value else None
    except (TypeError, ValueError):
        return None


def inspection_rule(vehicle: dict[str, Any]) -> tuple[str, dict[str, Any]] | None:
    """Country rule for the periodic inspection, or None for a custom interval."""
    country = vehicle.get("country") or COUNTRY_CUSTOM
    if country == "NL" and vehicle.get("fuel") in (FUEL_DIESEL, FUEL_OTHER):
        return country, INSPECTION_RULES["NL_DIESEL"]
    rule = INSPECTION_RULES.get(country)
    return (country, rule) if rule else None


def inspection_due(vehicle: dict[str, Any]) -> dict[str, Any] | None:
    """Next inspection date from the country rule.

    The first inspection is counted from first registration; later ones from
    the last recorded inspection, with the interval depending on the vehicle's
    age at that inspection (e.g. NL: every 2 years until 8, then yearly).
    """
    found = inspection_rule(vehicle)
    ez = _parse(vehicle.get("ezDate"))
    if found is None or ez is None:
        return None
    country, rule = found

    def compute(r: dict[str, Any]) -> tuple[date, int, date]:
        last = _parse(((vehicle.get("lastService") or {}).get(SERVICE_HU) or {}).get("date"))
        if last is None:
            return ez, r["first"], add_months(ez, r["first"])
        age = _months_between(ez, last)
        old = r["old_after"] is not None and age >= r["old_after"]
        interval = r["old"] if old else r["young"]
        return last, interval, add_months(last, interval)

    base, interval, due = compute(rule)
    # Austria lengthens its intervals for inspections due from 19 May 2027.
    if country == "AT" and due >= date.fromisoformat(AT_SWITCH_DATE):
        base, interval, due = compute(INSPECTION_RULES["AT_2027"])
    return {
        "country": country,
        "base": base,
        "due": due,
        "interval_months": interval,
        "estimated": base == ez and not ((vehicle.get("lastService") or {}).get(SERVICE_HU) or {}).get("date"),
    }


def _status_from(
    pct: float, km_left: float | None, months_left: float | None, cfg: dict[str, Any]
) -> str:
    """Map percentage plus absolute buffers onto a 5-level status."""
    if pct >= 100:
        return STATUS_OVERDUE
    if (
        pct >= PCT_DUE
        or (km_left is not None and km_left <= cfg[OPT_DUE_KM])
        or (months_left is not None and months_left <= cfg[OPT_DUE_MONTHS])
    ):
        return STATUS_DUE
    if (
        pct >= PCT_SOON
        or (km_left is not None and km_left <= cfg[OPT_SOON_KM])
        or (months_left is not None and months_left <= cfg[OPT_SOON_MONTHS])
    ):
        return STATUS_SOON
    if pct >= PCT_WATCH:
        return STATUS_WATCH
    return STATUS_OK


def calc_service(vehicle: dict[str, Any], svc_id: str) -> dict[str, Any]:
    """Return the full status payload for one service point of one vehicle."""
    cfg = _settings(vehicle)
    last = (vehicle.get("lastService") or {}).get(svc_id) or {}
    intv = (vehicle.get("intervals") or {}).get(svc_id) or {}
    current_km: int = vehicle.get("km") or 0

    km_pct: float | None = None
    km_left: float | None = None
    time_pct: float | None = None
    months_left: float | None = None
    km_base_estimated = False
    date_base_estimated = False

    interval_km = intv.get("km")
    if interval_km:
        base_km = last.get("km")
        if base_km is None:
            # No service recorded yet — fall back to the odometer reading
            # entered when the vehicle was created, mirroring how ezDate is
            # used as the fallback for the time axis.
            base_km = vehicle.get("initialKm") or 0
            km_base_estimated = True
        driven = max(0, current_km - base_km)
        km_pct = round(min(100.0, driven / interval_km * 100), 1)
        km_left = float(max(0, interval_km - driven))

    interval_months = intv.get("months")
    due_date: str | None = None
    rule = inspection_due(vehicle) if svc_id == SERVICE_HU else None
    if rule is not None:
        # Country rule: first inspection counted from first registration,
        # later ones depending on the vehicle's age (see inspection_due).
        interval_km = None
        km_pct = km_left = None
        interval_months = rule["interval_months"]
        date_base_estimated = rule["estimated"]
        span = max(1.0, _months_between(rule["base"], rule["due"]))
        elapsed = _months_between(rule["base"], date.today())
        time_pct = round(max(0.0, min(100.0, elapsed / span * 100)), 1)
        months_left = round(max(0.0, _months_between(date.today(), rule["due"])), 1)
        due_date = rule["due"].isoformat()
    elif interval_months:
        base_date = last.get("date")
        if not base_date:
            base_date = vehicle.get("ezDate")
            date_base_estimated = True
        elapsed = months_since(base_date)
        if elapsed is None:
            time_pct = 0.0
            months_left = float(interval_months)
        else:
            time_pct = round(min(100.0, elapsed / interval_months * 100), 1)
            months_left = round(max(0.0, interval_months - elapsed), 1)
            base = _parse(base_date)
            if base:
                due_date = add_months(base, int(interval_months)).isoformat()

    known = [p for p in (km_pct, time_pct) if p is not None]
    pct = max(known) if known else 0.0
    status = _status_from(pct, km_left, months_left, cfg)

    return {
        "service_id": svc_id,
        "percentage": pct,
        "km_percentage": km_pct,
        "time_percentage": time_pct,
        "status": status,
        "tier": STATUS_TIERS[status],
        "km_left": km_left,
        "months_left": months_left,
        "interval_km": interval_km,
        "interval_months": interval_months,
        "last_service_date": last.get("date"),
        "last_service_km": last.get("km"),
        "km_base_estimated": km_base_estimated,
        "date_base_estimated": date_base_estimated,
        "due_date": due_date,
        **({"inspection_country": rule["country"],
            "inspection_name": INSPECTION_NAMES.get(rule["country"], "")} if rule else {}),
    }


def calc_all_services(vehicle: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Status payload for every configured service point of a vehicle."""
    return {sid: calc_service(vehicle, sid) for sid in vehicle.get("services") or []}


def next_service(services: dict[str, dict[str, Any]]) -> dict[str, Any] | None:
    """The most urgent service point (highest status, then highest percentage)."""
    if not services:
        return None
    return min(
        services.values(),
        key=lambda s: (_URGENCY.get(s["status"], 9), -s["percentage"]),
    )


# ── Tires ─────────────────────────────────────────────────────────────────────

def current_tire_set(vehicle: dict[str, Any], position: str) -> dict[str, Any] | None:
    """Newest tire entry that actually covers the given wheel position.

    Front and rear axles can be tracked as separate entries, so the newest
    entry overall is not necessarily the one mounted on this wheel.
    """
    candidates = [t for t in _tires_in_order(vehicle) if _to_float(t.get(position))]
    return candidates[-1] if candidates else None


def _tire_order(entry: dict[str, Any]) -> tuple[str, int]:
    return (entry.get("date") or "", entry.get("km") or 0)


def _tires_in_order(vehicle: dict[str, Any]) -> list[dict[str, Any]]:
    """Tire entries oldest first; entries on the same day keep insertion order."""
    return sorted(vehicle.get("tires") or [], key=_tire_order)


def tire_set_id(entry: dict[str, Any]) -> str:
    """Physical tire set an entry belongs to.

    Every new set starts with its own entry id. A seasonal swap creates a new
    mounting entry that carries the set_id of the set being re-fitted, so all
    mountings of the same tyres can be tied together.
    """
    return entry.get("set_id") or entry.get("id") or ""


def _to_float(value: Any) -> float:
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        return 0.0


def calc_tire(vehicle: dict[str, Any], position: str) -> dict[str, Any] | None:
    """Projected tread depth for one wheel position, or None if untracked."""
    entry = current_tire_set(vehicle, position)
    if entry is None:
        return None

    cfg = _settings(vehicle)
    wear_per_km = float(cfg[OPT_TIRE_WEAR]) / 10000
    legal_min = float(cfg[OPT_TIRE_LEGAL_MIN])

    original = _to_float(entry.get(position))
    mounted_km = int(entry.get("km") or 0)
    current_km = vehicle.get("km") or 0
    driven = max(0, current_km - mounted_km)
    depth = round(max(0.0, original - driven * wear_per_km), 2)

    tire_type = entry.get("type") or "summer"
    warn_mm = float(
        cfg[OPT_TIRE_WARN_WINTER] if tire_type in ("winter", "allseason")
        else cfg[OPT_TIRE_WARN_SUMMER]
    )

    if depth <= legal_min:
        status, tier = "critical", "red"
    elif depth <= warn_mm:
        status, tier = "warning", "yellow"
    else:
        status, tier = "ok", "green"

    km_to_limit = None
    if depth > warn_mm and wear_per_km > 0:
        km_to_limit = int(round((depth - warn_mm) / wear_per_km))

    return {
        "position": position,
        "depth_mm": depth,
        "original_depth_mm": original,
        "remaining_pct": round(min(100.0, depth / original * 100), 1) if original else 0.0,
        "mounted_km": mounted_km,
        "driven_km": driven,
        "status": status,
        "tier": tier,
        "warn_limit_mm": warn_mm,
        "legal_min_mm": legal_min,
        "wear_mm_per_10000km": float(cfg[OPT_TIRE_WEAR]),
        "km_to_warn_limit": km_to_limit,
        "tire_type": tire_type,
        "brand": entry.get("brand") or "",
        "size": _tire_size(entry),
        "dot": entry.get("dot") or "",
        "entry_id": entry.get("id"),
        "set_id": tire_set_id(entry),
    }


def _tire_size(entry: dict[str, Any]) -> str:
    width, ratio, rim = entry.get("width"), entry.get("ratio"), entry.get("rim")
    if width and ratio and rim:
        return f"{width}/{ratio} R{rim}"
    return ""


def calc_all_tires(vehicle: dict[str, Any]) -> dict[str, dict[str, Any] | None]:
    return {pos: calc_tire(vehicle, pos) for pos in TIRE_POSITIONS}


# ── Tire sets and seasonal swaps ──────────────────────────────────────────────

def tire_sets(vehicle: dict[str, Any]) -> list[dict[str, Any]]:
    """All physical tire sets with their current or last-known state.

    For every mounting of a set, the tyres are worn from the km at which they
    were fitted until the km at which another entry covered the same wheel
    (or until today, if they are still on the car). The depths shown for a set
    in storage are therefore the projected depths at the moment it was taken
    off — exactly what a swap needs to continue the projection.
    """
    cfg = _settings(vehicle)
    wear_per_km = float(cfg[OPT_TIRE_WEAR]) / 10000
    current_km = vehicle.get("km") or 0
    entries = _tires_in_order(vehicle)
    sets: dict[str, dict[str, Any]] = {}

    for index, entry in enumerate(entries):
        positions = [p for p in TIRE_POSITIONS if _to_float(entry.get(p))]
        if not positions:
            continue
        mounted_km = int(entry.get("km") or 0)
        depths: dict[str, float] = {}
        still_on: list[str] = []
        driven_max = 0
        for pos in positions:
            removed_km = next(
                (int(later.get("km") or 0) for later in entries[index + 1:] if _to_float(later.get(pos))),
                None,
            )
            if removed_km is None:
                still_on.append(pos)
                end_km = current_km
            else:
                end_km = removed_km
            driven = max(0, end_km - mounted_km)
            driven_max = max(driven_max, driven)
            depths[pos] = round(max(0.0, _to_float(entry.get(pos)) - driven * wear_per_km), 2)

        sid = tire_set_id(entry)
        tset = sets.setdefault(sid, {"set_id": sid, "driven_km": 0, "mountings": 0})
        tset["driven_km"] += driven_max
        tset["mountings"] += 1
        tset.update({
            "tire_type": entry.get("type") or "summer",
            "axle": entry.get("axle") or "all",
            "width": entry.get("width"),
            "ratio": entry.get("ratio"),
            "rim": entry.get("rim"),
            "size": _tire_size(entry),
            "brand": entry.get("brand") or "",
            "dot": entry.get("dot") or "",
            "depths": depths,
            "min_depth_mm": min(depths.values()),
            "mounted": bool(still_on),
            "last_date": entry.get("date"),
            "last_km": mounted_km,
            "last_entry_id": entry.get("id"),
        })

    return sorted(sets.values(), key=lambda s: (s["last_date"] or "", s["last_km"]), reverse=True)


class TireSwapError(Exception):
    """A swap could not be built; ``code`` is a translation key."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


def find_swap_set(
    vehicle: dict[str, Any], set_id: str | None = None, tire_type: str | None = None
) -> dict[str, Any]:
    """The stored set to fit — by id, or the newest stored set of a type."""
    sets = tire_sets(vehicle)
    if set_id:
        chosen = next((s for s in sets if s["set_id"] == set_id), None)
        if chosen is None:
            raise TireSwapError("tire_set_not_found")
        if chosen["mounted"]:
            raise TireSwapError("tire_set_mounted")
        return chosen
    stored = [s for s in sets if not s["mounted"] and (not tire_type or s["tire_type"] == tire_type)]
    if not stored:
        raise TireSwapError("tire_set_not_found")
    return stored[0]


def build_swap_entry(
    vehicle: dict[str, Any], tset: dict[str, Any], entry_date: str, km: int, cost: float = 0.0
) -> dict[str, Any]:
    """New mounting entry for a stored set, continuing from its last depths."""
    record: dict[str, Any] = {
        "date": entry_date,
        "km": km,
        "type": tset["tire_type"],
        "axle": tset["axle"],
        "width": tset["width"],
        "ratio": tset["ratio"],
        "rim": tset["rim"],
        "brand": tset["brand"],
        "dot": tset["dot"],
        "cost": cost,
        "set_id": tset["set_id"],
        "swap": True,
    }
    for pos in TIRE_POSITIONS:
        record[pos] = tset["depths"].get(pos, 0.0)
    return record


# ── Costs ─────────────────────────────────────────────────────────────────────

def calc_costs(vehicle: dict[str, Any]) -> dict[str, float]:
    """Sum of recorded costs per category."""
    def total(bucket: str) -> float:
        return round(sum(_to_float(e.get("cost")) for e in vehicle.get(bucket) or []), 2)

    service = total("history")
    repairs = total("repairs")
    tires = total("tires")
    return {
        "service": service,
        "repairs": repairs,
        "tires": tires,
        "total": round(service + repairs + tires, 2),
    }


# ── Vehicle summary ───────────────────────────────────────────────────────────

def vehicle_payload(vehicle: dict[str, Any]) -> dict[str, Any]:
    """Vehicle data enriched with everything the card needs to render."""
    services = calc_all_services(vehicle)
    tiers = [s["tier"] for s in services.values()]
    nxt = next_service(services)
    return {
        **vehicle,
        "settings": _settings(vehicle),
        "status": {
            "services": services,
            "next_service": nxt["service_id"] if nxt else None,
            "tires": calc_all_tires(vehicle),
            "tire_sets": tire_sets(vehicle),
            "costs": calc_costs(vehicle),
            "counts": {
                "green": tiers.count("green"),
                "yellow": tiers.count("yellow"),
                "red": tiers.count("red"),
            },
        },
    }
