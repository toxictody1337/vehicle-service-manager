"""Pure calculation tests: inspection rules per country, unit conversion."""
from datetime import date

import pytest

from custom_components.vehicle_service import calc
from custom_components.vehicle_service.const import from_km, to_km


def _vehicle(country, ez, last=None, fuel="petrol"):
    return {
        "country": country, "fuel": fuel, "ezDate": ez, "km": 0, "services": ["hu"],
        "intervals": {"hu": {"months": 24}},
        "lastService": {"hu": {"date": last, "km": None}},
    }


@pytest.mark.parametrize(
    ("country", "ez", "last", "fuel", "due", "interval"),
    [
        # Germany: first after 36 months, then 24
        ("DE", "2024-03-01", None, "petrol", "2027-03-01", 36),
        ("DE", "2019-03-01", "2025-05-10", "petrol", "2027-05-10", 24),
        # Netherlands petrol 4/2/2/1, diesel 3/1
        ("NL", "2020-01-01", None, "petrol", "2024-01-01", 48),
        ("NL", "2018-01-01", "2024-01-01", "petrol", "2026-01-01", 24),
        ("NL", "2018-01-01", "2025-12-01", "petrol", "2026-12-01", 12),  # done 1 month early at age 8
        ("NL", "2020-01-01", None, "diesel", "2023-01-01", 36),
        ("NL", "2020-01-01", "2023-01-01", "diesel", "2024-01-01", 12),
        # Austria 3/2/1 until May 2027, then 4/2/2/2/1
        ("AT", "2023-01-01", None, "petrol", "2026-01-01", 36),
        ("AT", "2024-06-01", None, "petrol", "2028-06-01", 48),
        ("AT", "2020-01-01", "2023-01-15", "petrol", "2025-01-15", 24),
        ("AT", "2018-01-01", "2023-01-15", "petrol", "2024-01-15", 12),
        # Switzerland 5/3/2
        ("CH", "2020-01-01", None, "petrol", "2025-01-01", 60),
        ("CH", "2020-01-01", "2025-01-01", "petrol", "2028-01-01", 36),
        ("CH", "2020-01-01", "2028-01-01", "petrol", "2030-01-01", 24),
        # UK 3/1, France 4/2, Spain 4/2 then yearly from 10, Luxembourg 4/2/1
        ("GB", "2023-05-01", None, "petrol", "2026-05-01", 36),
        ("GB", "2020-05-01", "2025-05-01", "petrol", "2026-05-01", 12),
        ("FR", "2022-07-01", None, "petrol", "2026-07-01", 48),
        ("ES", "2016-01-01", "2024-01-01", "petrol", "2026-01-01", 24),
        ("ES", "2016-01-01", "2026-01-01", "petrol", "2027-01-01", 12),
        ("LU", "2020-01-01", "2024-01-01", "petrol", "2026-01-01", 24),
        ("LU", "2020-01-01", "2026-01-01", "petrol", "2027-01-01", 12),
    ],
)
def test_inspection_due(country, ez, last, fuel, due, interval):
    result = calc.inspection_due(_vehicle(country, ez, last, fuel))
    assert result["due"] == date.fromisoformat(due)
    assert result["interval_months"] == interval


def test_custom_country_uses_own_interval():
    v = _vehicle("custom", "2024-03-01")
    assert calc.inspection_due(v) is None
    s = calc.calc_service(v, "hu")
    assert s["interval_months"] == 24
    assert s["due_date"] == "2026-03-01"


def test_hu_service_payload_uses_rule():
    v = _vehicle("DE", "2024-03-01")
    s = calc.calc_service(v, "hu")
    assert s["due_date"] == "2027-03-01"
    assert s["interval_months"] == 36
    assert s["inspection_name"] == "HU/AU"
    assert s["date_base_estimated"] is True


def test_add_months_clamps():
    assert calc.add_months(date(2024, 1, 31), 1) == date(2024, 2, 29)
    assert calc.add_months(date(2023, 1, 31), 1) == date(2023, 2, 28)
    assert calc.add_months(date(2024, 11, 15), 2) == date(2025, 1, 15)


def test_unit_conversion_roundtrip():
    assert to_km(10000, "mi") == 16093
    assert from_km(16093, "mi") == 10000
    assert to_km(1234, "km") == 1234
