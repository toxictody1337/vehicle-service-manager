# Vehicle Service Manager for Home Assistant

[![HACS](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://hacs.xyz)
[![Validate](https://github.com/toxictody1337/vehicle-service-manager/actions/workflows/validate.yml/badge.svg)](https://github.com/toxictody1337/vehicle-service-manager/actions/workflows/validate.yml)

**Deutsch:** [README.de.md](README.de.md)

Keep track of service intervals, repairs, tyres and costs for all your vehicles — set up in under a minute, entirely from the Home Assistant UI. The integration and its dashboard cards come as **one** download: nothing to add under *Resources*, no YAML.

Available in **English, German and French** — the integration and the cards follow your Home Assistant language automatically.

## Features

- **Service status** with a traffic-light system (OK · Keep an eye on it · Due soon · Due · Overdue), by distance *and* time, whichever comes first
- **11 service points**: oil change, inspection, brake fluid, cabin filter, air filter, spark plugs, fuel filter, gearbox oil, Haldex oil, A/C service, roadworthiness test — pre-selected by fuel type
- **Live odometer** from any sensor (car integration, OBD dongle); miles are converted
- **Kilometres or miles** per vehicle
- **Roadworthiness test by country**: DE, AT, CH, NL, GB, FR, IT, ES, LU with the legal first test and follow-up intervals — or your own interval
- **Repairs** in 16 categories, **tyres** per wheel with tread-depth projection and DOT age
- **Seasonal tyre swap** in one tap: stored sets are remembered, wear continues across seasons
- **Costs** for services, repairs and tyres, with a total-cost sensor in your HA currency
- **Two dashboard cards** (full and compact) with a **visual editor**
- **Real entities** for automations: status, due flags, next service, odometer, tread depth, total cost
- **Actions** (services) for automations, addressed by device: no IDs to copy
- **Diagnostics download** with personal data removed, ready to attach to an issue
- Multiple vehicles, everything editable afterwards

## Installation

### HACS (recommended)

[![Open your Home Assistant instance and open this repository in HACS.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=toxictody1337&repository=vehicle-service-manager&category=integration)

1. Click the button above, or in HACS: **⋮ → Custom repositories** → `https://github.com/toxictody1337/vehicle-service-manager`, type **Integration**.
2. Download **Vehicle Service Manager**.
3. Restart Home Assistant.

### Manual

Copy `custom_components/vehicle_service` into your `config/custom_components/` folder and restart Home Assistant.

> **Coming from the separate `vehicle-service-card` repository?** The cards are now built in. Remove the old card in HACS; the integration also removes the old dashboard resource automatically.

## Setup

[![Add integration](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=vehicle_service)

**Settings → Devices & services → Add integration → Vehicle Service Manager**

1. **Vehicle** — make, model, fuel type, first registration, odometer. Licence plate, live odometer sensor, VIN and last roadworthiness test are optional (collapsed).
2. **Service points** — pre-selected from the fuel type. The recommended intervals are applied automatically; tick *Adjust intervals now* if you want to change them right away.

That's it. Add one integration entry per vehicle.

> ⚠️ The default intervals are guidelines. Check your service booklet and adjust them. No liability for incorrect values.

### Changing things later

**Settings → Devices & services → Vehicle Service Manager → (vehicle) → ⚙ Configure** opens a menu:

| Menu | What you can change |
|---|---|
| Vehicle data | Make, model, fuel type, first registration, odometer, plate, live sensor, VIN |
| Service points & intervals | Add or remove service points, change km / month intervals |
| Warning thresholds & tyres | When a service turns yellow or red; tyre wear per 10,000 km; warning limits; legal minimum |

Recorded history, repairs and tyres are never touched by these changes. Entities of removed service points are cleaned up automatically. The ⚙ button on the card takes you straight there.

## Dashboard cards

The cards are loaded automatically. Edit a dashboard → **Add card** → search for **Vehicle Service Manager**.

| Card | Use |
|---|---|
| `custom:vehicle-service-card` | Full card with tabs: status, history, repairs & costs, tyres. Add, edit and delete entries directly. |
| `custom:vehicle-service-compact-card` | Icon strip with colour status and the next due service. |

Everything can be set in the visual editor; YAML is optional:

```yaml
type: custom:vehicle-service-card
vehicle: 3f2a1c9b8d7e4f5a   # optional – only this vehicle (default: all, with switcher)
default_tab: status          # optional – status | history | repairs | tires
language: auto               # optional – auto | de | en | fr
order: [3f2a1c9b8d7e4f5a]    # optional – vehicle order in the switcher (editor: ↑/↓)
```

Colours can be themed with `--vsm-green`, `--vsm-yellow`, `--vsm-red` (and `-bg` variants).

## Entities

Per vehicle (one device per vehicle):

| Entity | State |
|---|---|
| `sensor.<vehicle>_<service>` | `ok` / `watch` / `soon` / `due` / `overdue`, attributes include `percentage`, `km_left`, `months_left`, `last_service_date` |
| `sensor.<vehicle>_next_service` | The most urgent service point |
| `sensor.<vehicle>_odometer` | Current odometer |
| `sensor.<vehicle>_total_cost` | Sum of all recorded costs (attributes per category) |
| `sensor.<vehicle>_tyre_front_left` … | Projected tread depth in mm |
| `binary_sensor.<vehicle>_<service>_due` | On at *due* or *overdue* |
| `binary_sensor.<vehicle>_service_due` | On if anything is due (attributes list which) |

Entity IDs depend on your system language at the time the vehicle was added.

## Actions (for automations)

All actions take the vehicle **device**, so you pick the car from a list. Alternatively pass `vehicle_id` (attribute of every entity).

```yaml
action: vehicle_service.add_service_entry
data:
  device_id: 0123456789abcdef
  entry_date: "2026-03-15"
  km: 79500
  services: [oil, inspection]
  notes: Garage Müller
  cost: 289.90
```

| Action | Purpose |
|---|---|
| `vehicle_service.add_service_entry` | Record a completed service |
| `vehicle_service.update_km` | Set the odometer |
| `vehicle_service.add_repair` | Record a repair |
| `vehicle_service.add_tire` | Record a new set of tyres |
| `vehicle_service.swap_tires` | Fit a stored set again — just say `tire_type: winter` |

### Example: notification when something is due

```yaml
triggers:
  - trigger: state
    entity_id: binary_sensor.volkswagen_golf_service_due
    to: "on"
actions:
  - action: notify.mobile_app_phone
    data:
      title: Service due
      message: "{{ state_attr('binary_sensor.volkswagen_golf_service_due', 'due_labels') | join(', ') }}"
```

## Roadworthiness test by country

Choose the country per vehicle (default: your Home Assistant country). The first test is counted from first registration, later tests depending on the vehicle's age:

| Country | Name | First | Then |
|---|---|---|---|
| Germany | HU/AU | 3 years | every 2 years |
| Austria | Pickerl §57a | 3 years | 2 years, then yearly — from 19 May 2027: 4 / 2 / 2 / 2, then yearly |
| Switzerland | MFK | 5 years | 3 years, then every 2 |
| Netherlands | APK | 4 years (diesel/LPG 3) | every 2 until 8 years, then yearly (diesel/LPG yearly) |
| United Kingdom | MOT | 3 years | yearly |
| France | Contrôle technique | 4 years | every 2 years |
| Italy | Revisione | 4 years | every 2 years |
| Spain | ITV | 4 years | every 2, from 10 years yearly |
| Luxembourg | Contrôle technique | 4 years | 2 years, then yearly |
| Custom | — | your interval | your interval |

The card shows the due month. Rules change — please check with your local authority; no liability.

## Kilometres or miles

Set per vehicle under *Vehicle data*. Odometer, intervals, thresholds, the card and the odometer entity use that unit; data is always stored in km, so switching back and forth loses nothing. Actions (`km` field) take values in the vehicle's unit.

## Seasonal tyre swap

Enter each set **once** with *+ Tyres*. When a set comes off, it appears under **In storage** with its remaining tread and total distance. Next season tap **Fit** (or *⇄ Swap*), confirm date and odometer — size, brand and DOT are taken over and wear continues from where it stopped.

For a dashboard button or an automation:

```yaml
action: vehicle_service.swap_tires
data:
  device_id: 0123456789abcdef
  tire_type: winter      # newest stored winter set; date and odometer default to today / current
```

## How the status is calculated

For each service point, distance and time since the last service (or since setup / first registration when nothing is recorded yet) are compared with the interval. The higher percentage wins.

| Status | Rule (defaults, adjustable) |
|---|---|
| Overdue | 100 % reached |
| Due | ≥ 90 % or less than 1,000 km / 1 month left |
| Due soon | ≥ 70 % or less than 3,000 km / 3 months left |
| Keep an eye on it | ≥ 50 % |
| OK | below that |

Tyre wear is projected at 1.5 mm per 10,000 km from the tread depth entered when the tyres were fitted (adjustable).

## Translations

Want another language? See [the translation issue template](.github/ISSUE_TEMPLATE/translation.yml). Two files are involved: `translations/<lang>.json` and the `STRINGS` block in `www/vehicle-service-card.js`.

## Support

Please attach the diagnostics file to bug reports: **Settings → Devices & services → Vehicle Service Manager → ⋮ → Download diagnostics**. VIN, plate and type code are removed automatically.

## License

MIT
