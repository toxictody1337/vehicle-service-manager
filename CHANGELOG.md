# Changelog

## 2.1.0

### Highlights
- **English and French** alongside German everywhere: setup wizard, entity names, actions and both cards. The language follows Home Assistant automatically and can be overridden per card (#1, #2, card #2).
- **Ready for HACS**: clean repository layout, brand icon included, validation workflows (hassfest, HACS, tests).
- **Visual card editor**: choose the vehicle, start tab, language and the order of vehicles (↑/↓) without YAML.

### Setup & configuration
- Setup in two steps: fuel type pre-selects the matching service points, default intervals are applied unless you want to adjust them.
- Optional fields (plate, live odometer, VIN, last inspection) are in collapsible sections.
- New configuration menu: *Vehicle data*, *Service points & intervals*, *Warning thresholds & tyres*.
- Warning thresholds (km / months for "due soon" and "due"), tyre wear rate, warning limits and legal minimum are now adjustable per vehicle.
- Entities of deselected service points are removed automatically.

### New
- **Roadworthiness test by country** (DE, AT incl. the 2027 change, CH, NL, GB, FR, IT, ES, LU or custom): legal first test and age-dependent follow-up intervals, due month shown in the card, entity name follows the country (HU/AU, Pickerl, MFK, APK, MOT …). Existing vehicles get the Home Assistant country.
- **Kilometres or miles** per vehicle — forms, card, odometer entity and actions; storage stays in km.
- **Seasonal tyre swap**: stored sets are listed with remaining tread and total distance; *Fit* / *⇄ Swap* re-fits a set with date and odometer only. Size, brand and DOT are taken over, wear continues across seasons. New action `swap_tires` (e.g. `tire_type: winter`).
- Costs for service entries and tyres (in addition to repairs) and a **total cost** sensor in your HA currency.
- **Next service** sensor.
- Tyre entries can be edited.
- Five new repair categories: exhaust, suspension/steering, wiper blades, lights, bodywork/glass.
- Actions accept the vehicle **device** instead of a copied ID.
- Live odometer sensors reporting miles are converted.
- Diagnostics download with VIN, plate and type code redacted.
- Card: ⚙ button opens the vehicle configuration; "Add vehicle" button when nothing is set up; "Up next" marker.

### Fixed
- A vehicle without a recorded inspection was due after 24 months instead of the first-test period (Germany: 36 months).
- Entity names were always German: a hard-coded name overrode the translations.
- `NameError: CARD_RESOURCES` in the log on every start (#3) — the old registration code is gone; the card is loaded via the frontend module API.
- HACS "Repository structure is not compliant" for the card (card #1) — the card ships inside the integration now; old card resources are removed automatically.
- Browser pop-ups (`alert` / `confirm`) replaced by in-card messages and confirmation.
- Backend errors are now shown in the dialog instead of being lost.

### Under the hood
- WebSocket commands and actions are registered once in `async_setup` (available before any vehicle loads).
- Input validated on the server (dates, service IDs, categories).
- Actions raise translated errors for unknown vehicles.

## 2.0.1
- Card bundled with the integration and registered via `frontend.add_extra_js_url`.

## 2.0.0
- Storage schema v2 with stable IDs for all entries; status calculation moved to the backend.
