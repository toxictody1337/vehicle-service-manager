# Vehicle Service Manager für Home Assistant

**English:** [README.md](README.md)

Service-Intervalle, Reparaturen, Reifen und Kosten für alle deine Fahrzeuge – in unter einer Minute eingerichtet, komplett über die Home-Assistant-Oberfläche. Integration und Dashboard-Karten kommen als **ein** Download: kein Eintrag unter *Ressourcen*, kein YAML.

Verfügbar auf **Deutsch, Englisch und Französisch** – Integration und Karten folgen automatisch der Sprache deines Home Assistant.

## Funktionen

- **Service-Status** als Ampel (OK · Im Blick · Bald fällig · Fällig · Überfällig), nach km *und* Zeit – was zuerst eintritt
- **11 Service-Punkte**, passend zum Antrieb vorausgewählt
- **Live-Kilometerstand** aus jedem Sensor (Fahrzeug-Integration, OBD-Dongle), Meilen werden umgerechnet
- **Kilometer oder Meilen** pro Fahrzeug
- **Hauptuntersuchung nach Land**: DE, AT, CH, NL, GB, FR, IT, ES, LU mit gesetzlicher Erstprüfung und Folgeintervallen – oder eigenes Intervall
- **Reparaturen** in 16 Kategorien, **Reifen** je Rad mit Profilprognose und DOT-Alter
- **Saisonaler Reifenwechsel** mit einem Tipp: Eingelagerte Sätze bleiben gespeichert, der Verschleiß läuft über die Saisons weiter
- **Kosten** für Service, Reparaturen und Reifen, inkl. Gesamtkosten-Sensor in deiner HA-Währung
- **Zwei Karten** (voll und kompakt) mit **grafischem Editor**
- **Echte Entitäten** für Automationen: Status, Fällig-Schalter, nächster Service, Kilometerstand, Profiltiefe, Gesamtkosten
- **Aktionen** für Automationen – Fahrzeug einfach als Gerät auswählen, keine IDs kopieren
- **Diagnose-Download** ohne persönliche Daten, direkt an ein Issue anhängbar

## Installation

### HACS (empfohlen)

[![In HACS öffnen](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=toxictody1337&repository=vehicle-service-manager&category=integration)

1. Button klicken oder in HACS: **⋮ → Benutzerdefinierte Repositories** → `https://github.com/toxictody1337/vehicle-service-manager`, Typ **Integration**.
2. **Vehicle Service Manager** herunterladen.
3. Home Assistant neu starten.

> **Bisher die separate `vehicle-service-card` installiert?** Die Karten sind jetzt eingebaut. Die alte Karte in HACS entfernen – die alte Dashboard-Ressource räumt die Integration selbst weg.

## Einrichtung

[![Integration hinzufügen](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=vehicle_service)

**Einstellungen → Geräte & Dienste → Integration hinzufügen → Vehicle Service Manager**

1. **Fahrzeug** – Hersteller, Modell, Antrieb, Erstzulassung, Kilometerstand. Kennzeichen, Live-Sensor, Fahrgestellnummer und letzte HU/AU sind optional (eingeklappt).
2. **Service-Punkte** – passend zum Antrieb vorausgewählt. Die empfohlenen Intervalle werden automatisch übernommen; mit *Intervalle jetzt anpassen* lassen sie sich direkt ändern.

Fertig. Pro Fahrzeug einen Eintrag anlegen.

> ⚠️ Die Standard-Intervalle sind Richtwerte. Bitte im Serviceheft prüfen und anpassen. Keine Haftung für falsche Werte.

### Später ändern

**Einstellungen → Geräte & Dienste → Vehicle Service Manager → (Fahrzeug) → ⚙ Konfigurieren** öffnet ein Menü:

| Menü | Was sich ändern lässt |
|---|---|
| Fahrzeugdaten | Hersteller, Modell, Antrieb, Erstzulassung, Kilometerstand, Kennzeichen, Live-Sensor, VIN |
| Service-Punkte & Intervalle | Punkte hinzufügen/entfernen, km- und Monats-Intervalle |
| Warnschwellen & Reifen | Wann ein Service gelb/rot wird; Reifenverschleiß pro 10.000 km; Warngrenzen; Mindestprofil |

Historie, Reparaturen und Reifen bleiben dabei immer erhalten. Entitäten entfernter Service-Punkte werden automatisch aufgeräumt. Das ⚙-Symbol in der Karte führt direkt dorthin.

## Dashboard-Karten

Die Karten werden automatisch geladen: Dashboard bearbeiten → **Karte hinzufügen** → nach **Vehicle Service Manager** suchen. Alles ist im grafischen Editor einstellbar (Fahrzeug, Start-Tab, Sprache).

## Hauptuntersuchung nach Land

Pro Fahrzeug unter *Fahrzeugdaten* wählbar (Standard: Land deines Home Assistant). Die erste Prüfung zählt ab Erstzulassung, die weiteren je nach Fahrzeugalter – z. B. Deutschland 3 Jahre, dann alle 2; Österreich 3/2/1, ab 19. Mai 2027 4/2/2/2/1; Schweiz 5/3/2; Niederlande 4/2/2/1 (Diesel 3/1). Die Karte zeigt den Fälligkeitsmonat. Vorschriften ändern sich – bitte bei der Behörde prüfen, keine Haftung.

## Kilometer oder Meilen

Pro Fahrzeug unter *Fahrzeugdaten*. Tachostand, Intervalle, Warnschwellen, Karte und Tachostand-Entität nutzen dann diese Einheit. Gespeichert wird immer in km, Umschalten verliert nichts. Aktionen erwarten `km` in der Einheit des Fahrzeugs.

## Reifenwechsel Sommer/Winter

Jeden Satz **einmal** mit *+ Reifen* anlegen. Wird ein Satz abmontiert, erscheint er unter **Eingelagert** mit Restprofil und gefahrenen Kilometern. Zur nächsten Saison auf **Montieren** (oder *⇄ Wechseln*) tippen, Datum und Kilometerstand bestätigen – Größe, Marke und DOT werden übernommen, der Verschleiß rechnet dort weiter, wo er aufgehört hat.

Für einen Dashboard-Knopf oder eine Automation:

```yaml
action: vehicle_service.swap_tires
data:
  device_id: 0123456789abcdef
  tire_type: winter      # zuletzt eingelagerter Wintersatz; Datum und km = heute / aktueller Stand
```

## Aktionen (für Automationen)

```yaml
action: vehicle_service.add_service_entry
data:
  device_id: 0123456789abcdef   # im UI einfach das Fahrzeug auswählen
  entry_date: "2026-03-15"
  km: 79500
  services: [oil, inspection]
  notes: Werkstatt Müller
  cost: 289.90
```

Weitere: `update_km`, `add_repair`, `add_tire`, `swap_tires`. Details und Beispiele im [englischen README](README.md#actions-for-automations).

## Hilfe

Bei Fehlern bitte die Diagnose-Datei anhängen: **Einstellungen → Geräte & Dienste → Vehicle Service Manager → ⋮ → Diagnose herunterladen**. VIN, Kennzeichen und HSN/TSN werden automatisch entfernt.
