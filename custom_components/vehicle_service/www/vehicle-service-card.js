/**
 * Vehicle Service Manager — Lovelace cards
 *
 * Ships with the integration and is loaded automatically — no manual
 * resource entry needed. Defines:
 *   - vehicle-service-card          full dashboard with tabs
 *   - vehicle-service-compact-card  icon strip
 *   - a visual editor for both
 *
 * Status, tier colours, tire wear and cost totals are computed by the
 * integration and delivered with the vehicle payload. This file renders them.
 *
 * Card options (all optional, all editable in the visual editor):
 *   vehicle:      vehicle id — show only this vehicle (default: all, with switcher)
 *   default_tab:  status | history | repairs | tires   (full card only)
 *   language:     auto | de | en | fr                  (default: HA user language)
 *   order:        [vehicle ids] — order of the vehicle switcher (default: alphabetical)
 */

const DOMAIN = "vehicle_service";
const CARD_VERSION = "2.1.0";
const EVENT_DATA_CHANGED = `${DOMAIN}_data_changed`;
const TABS = ["status", "history", "repairs", "tires"];
const POSITIONS = ["vl", "vr", "hl", "hr"];

// ── i18n ──────────────────────────────────────────────────────────────────────

const STRINGS = {
  de: {
    title: "Vehicle Service Manager",
    subtitle: "Service-Status, Reparaturen und Reifentracking",
    loading: "Lade…",
    error: "Fehler",
    noVehicles: "Noch kein Fahrzeug angelegt.",
    addVehicle: "Fahrzeug hinzufügen",
    vehicleMissing: "Das in der Karte gewählte Fahrzeug existiert nicht mehr. Bitte die Karte bearbeiten.",
    settings: "Fahrzeug konfigurieren",
    odometer: "Tachostand",
    dueBy: "fällig",
    ok: "OK", soon: "Bald", due: "Fällig",
    tabs: { status: "Status", history: "Historie", repairs: "Reparaturen", tires: "Reifen" },
    noServicePoints: "Keine Service-Punkte konfiguriert.",
    noEntries: "Noch keine Einträge.",
    noRepairs: "Noch keine Reparaturen.",
    noTires: "Noch keine Reifen eingetragen.",
    entries: "Serviceeinträge",
    repairs: "Reparaturen",
    costs: "Kosten",
    costRows: { service: "Service", repairs: "Reparaturen", tires: "Reifen", total: "Gesamt" },
    mounted: "Aktuell montiert",
    tireHistory: "Reifenhistorie",
    addEntry: "+ Eintrag",
    addRepair: "+ Reparatur",
    addTire: "+ Reifen",
    swapTires: "⇄ Wechseln",
    stored: "Eingelagert",
    fit: "Montieren",
    chooseSet: "Welcher Satz wird montiert?",
    swapHint: "Größe, Marke und DOT werden übernommen. Der Verschleiß rechnet ab dem Profil beim letzten Abmontieren weiter.",
    swapTag: "Wechsel",
    setDriven: (km) => `Satz gesamt gefahren: ${km}`,
    lastDepth: "Restprofil",
    driven: "gefahren",
    needSet: "Bitte einen Reifensatz auswählen.",
    noRecord: "Kein Eintrag",
    baseEz: "Noch kein Eintrag – gerechnet ab Erstzulassung",
    baseKm: "Noch kein Eintrag – gerechnet ab Tachostand bei Anlage",
    kmOverdue: "Strecke überschritten",
    timeOverdue: "Zeit abgelaufen",
    monthsShort: "Mon.",
    next: "Als Nächstes",
    statusLabels: { ok: "OK", watch: "Im Blick", soon: "Bald fällig", due: "Fällig", overdue: "Überfällig" },
    tireLabels: { ok: "OK", warning: "Grenzwertig", critical: "Kritisch" },
    tireTypes: { summer: "Sommerreifen", winter: "Winterreifen", allseason: "Ganzjahresreifen" },
    axles: { all: "Alle vier", front: "Vorderachse", rear: "Hinterachse" },
    pos: { vl: "VL", vr: "VR", hl: "HL", hr: "HR" },
    wearNote: (wear, warn, min) => `Verschleiß: ${wear} mm / 10.000 km · Empfehlung: ${warn} mm · Minimum: ${min} mm`,
    autoHu: "Automatisch bei Fahrzeuganlage angelegt",
    dialogs: {
      service: "Serviceeintrag", editService: "Eintrag bearbeiten", repair: "Reparatur",
      editRepair: "Reparatur bearbeiten", tire: "Reifen eintragen", editTire: "Reifen bearbeiten", swap: "Reifen wechseln",
      km: "Kilometerstand aktualisieren", confirm: "Löschen?",
    },
    fields: {
      date: "Datum", km: "Tachostand", work: "Durchgeführte Arbeiten", notes: "Notizen",
      category: "Kategorie", description: "Beschreibung", cost: "Kosten", type: "Typ",
      axle: "Achse", size: "Größe", brand: "Marke", dot: "DOT", tread: "Profiltiefe",
    },
    placeholders: { notes: "z. B. Werkstatt, Teile", description: "z. B. Bremsbeläge vorne", brand: "z. B. Michelin" },
    save: "Speichern", update: "Aktualisieren", cancel: "Abbrechen", delete: "Löschen", edit: "Bearbeiten",
    confirmDelete: "Diesen Eintrag wirklich löschen? Das kann nicht rückgängig gemacht werden.",
    needDate: "Bitte ein Datum angeben.",
    needService: "Bitte mindestens einen Service-Punkt auswählen.",
    auto: "auto",
    week: "KW",
    repairCats: {
      brakes_front: "Bremsbeläge vorne", brakes_rear: "Bremsbeläge hinten", brakes_full: "Bremsen komplett",
      discs_front: "Bremsscheiben vorne", discs_rear: "Bremsscheiben hinten",
      shock_front: "Stoßdämpfer vorne", shock_rear: "Stoßdämpfer hinten",
      timing_belt: "Zahnriemen", battery: "Batterie", clutch: "Kupplung", exhaust: "Abgasanlage",
      suspension: "Fahrwerk / Lenkung", wipers: "Wischerblätter", lights: "Beleuchtung",
      bodywork: "Karosserie / Scheiben", other: "Sonstiges",
    },
    services: {
      oil: "Ölwechsel", inspection: "Inspektion", brake_fluid: "Bremsflüssigkeit",
      cabin_filter: "Innenraumfilter", air_filter: "Luftfilter", spark_plugs: "Zündkerzen",
      fuel_filter: "Kraftstofffilter", gearbox: "Getriebeöl", haldex: "Haldex-Öl",
      ac: "Klimawartung", hu: "Hauptuntersuchung (HU/AU)",
    },
    editor: {
      vehicle: "Fahrzeug", allVehicles: "Alle Fahrzeuge (mit Umschalter)",
      default_tab: "Start-Tab", language: "Sprache", auto: "Automatisch (HA-Sprache)",
      order: "Reihenfolge der Fahrzeuge", up: "Nach oben", down: "Nach unten",
    },
  },
  en: {
    title: "Vehicle Service Manager",
    subtitle: "Service status, repairs and tyre tracking",
    loading: "Loading…",
    error: "Error",
    noVehicles: "No vehicle set up yet.",
    addVehicle: "Add vehicle",
    vehicleMissing: "The vehicle selected for this card no longer exists. Please edit the card.",
    settings: "Configure vehicle",
    odometer: "Odometer",
    dueBy: "due",
    ok: "OK", soon: "Soon", due: "Due",
    tabs: { status: "Status", history: "History", repairs: "Repairs", tires: "Tyres" },
    noServicePoints: "No service points configured.",
    noEntries: "No entries yet.",
    noRepairs: "No repairs yet.",
    noTires: "No tyres recorded yet.",
    entries: "Service entries",
    repairs: "Repairs",
    costs: "Costs",
    costRows: { service: "Service", repairs: "Repairs", tires: "Tyres", total: "Total" },
    mounted: "Currently fitted",
    tireHistory: "Tyre history",
    addEntry: "+ Entry",
    addRepair: "+ Repair",
    addTire: "+ Tyres",
    swapTires: "⇄ Swap",
    stored: "In storage",
    fit: "Fit",
    chooseSet: "Which set is being fitted?",
    swapHint: "Size, brand and DOT are taken over. Wear continues from the tread depth when the set was last removed.",
    swapTag: "Swap",
    setDriven: (km) => `Set total: ${km}`,
    lastDepth: "Remaining tread",
    driven: "driven",
    needSet: "Please choose a tyre set.",
    noRecord: "No record",
    baseEz: "No record yet – counted from first registration",
    baseKm: "No record yet – counted from odometer at setup",
    kmOverdue: "distance exceeded",
    timeOverdue: "time exceeded",
    monthsShort: "mo.",
    next: "Up next",
    statusLabels: { ok: "OK", watch: "Keep an eye on it", soon: "Due soon", due: "Due", overdue: "Overdue" },
    tireLabels: { ok: "OK", warning: "Borderline", critical: "Critical" },
    tireTypes: { summer: "Summer tyres", winter: "Winter tyres", allseason: "All-season tyres" },
    axles: { all: "All four", front: "Front axle", rear: "Rear axle" },
    pos: { vl: "FL", vr: "FR", hl: "RL", hr: "RR" },
    wearNote: (wear, warn, min) => `Wear: ${wear} mm / 10,000 km · Recommended limit: ${warn} mm · Minimum: ${min} mm`,
    autoHu: "Created automatically when the vehicle was added",
    dialogs: {
      service: "Service entry", editService: "Edit entry", repair: "Repair",
      editRepair: "Edit repair", tire: "Add tyres", editTire: "Edit tyres", swap: "Swap tyres",
      km: "Update odometer", confirm: "Delete?",
    },
    fields: {
      date: "Date", km: "Odometer", work: "Work carried out", notes: "Notes",
      category: "Category", description: "Description", cost: "Cost", type: "Type",
      axle: "Axle", size: "Size", brand: "Brand", dot: "DOT", tread: "Tread depth",
    },
    placeholders: { notes: "e.g. garage, parts", description: "e.g. front brake pads", brand: "e.g. Michelin" },
    save: "Save", update: "Update", cancel: "Cancel", delete: "Delete", edit: "Edit",
    confirmDelete: "Really delete this entry? This cannot be undone.",
    needDate: "Please enter a date.",
    needService: "Please select at least one service point.",
    auto: "auto",
    week: "week",
    repairCats: {
      brakes_front: "Brake pads front", brakes_rear: "Brake pads rear", brakes_full: "Brakes complete",
      discs_front: "Brake discs front", discs_rear: "Brake discs rear",
      shock_front: "Shock absorbers front", shock_rear: "Shock absorbers rear",
      timing_belt: "Timing belt", battery: "Battery", clutch: "Clutch", exhaust: "Exhaust",
      suspension: "Suspension / steering", wipers: "Wiper blades", lights: "Lights / bulbs",
      bodywork: "Bodywork / glass", other: "Other",
    },
    services: {
      oil: "Oil change", inspection: "Inspection", brake_fluid: "Brake fluid",
      cabin_filter: "Cabin filter", air_filter: "Air filter", spark_plugs: "Spark plugs",
      fuel_filter: "Fuel filter", gearbox: "Gearbox oil", haldex: "Haldex oil",
      ac: "A/C service", hu: "Roadworthiness test",
    },
    editor: {
      vehicle: "Vehicle", allVehicles: "All vehicles (with switcher)",
      default_tab: "Start tab", language: "Language", auto: "Automatic (HA language)",
      order: "Vehicle order", up: "Move up", down: "Move down",
    },
  },
  fr: {
    title: "Vehicle Service Manager",
    subtitle: "Entretiens, réparations et suivi des pneus",
    loading: "Chargement…",
    error: "Erreur",
    noVehicles: "Aucun véhicule configuré.",
    addVehicle: "Ajouter un véhicule",
    vehicleMissing: "Le véhicule choisi pour cette carte n’existe plus. Veuillez modifier la carte.",
    settings: "Configurer le véhicule",
    odometer: "Kilométrage",
    dueBy: "échéance",
    ok: "OK", soon: "Bientôt", due: "À faire",
    tabs: { status: "État des entretiens", history: "Historique", repairs: "Réparations", tires: "Pneus" },
    noServicePoints: "Aucun point d’entretien configuré.",
    noEntries: "Aucune intervention pour l’instant.",
    noRepairs: "Aucune réparation pour l’instant.",
    noTires: "Aucun pneu enregistré.",
    entries: "Historique des entretiens",
    repairs: "Réparations",
    costs: "Coûts",
    costRows: { service: "Entretien", repairs: "Réparations", tires: "Pneus", total: "Total" },
    mounted: "Actuellement montés",
    tireHistory: "Historique des pneus",
    addEntry: "+ Ajouter une intervention",
    addRepair: "+ Réparation",
    addTire: "+ Pneus",
    swapTires: "⇄ Changer",
    stored: "Stockés",
    fit: "Monter",
    chooseSet: "Quel train est monté ?",
    swapHint: "Dimension, marque et DOT sont repris. L’usure continue depuis la profondeur au dernier démontage.",
    swapTag: "Changement",
    setDriven: (km) => `Total parcouru par ce train : ${km}`,
    lastDepth: "Profondeur restante",
    driven: "parcourus",
    needSet: "Veuillez choisir un train de pneus.",
    noRecord: "Aucune intervention",
    baseEz: "Aucune intervention – calculé depuis la 1re immatriculation",
    baseKm: "Aucune intervention – calculé depuis le kilométrage initial",
    kmOverdue: "distance dépassée",
    timeOverdue: "délai dépassé",
    monthsShort: "mois",
    next: "Prochain",
    statusLabels: { ok: "OK", watch: "À surveiller", soon: "Bientôt dû", due: "À effectuer", overdue: "En retard" },
    tireLabels: { ok: "OK", warning: "Limite", critical: "Critique" },
    tireTypes: { summer: "Pneus été", winter: "Pneus hiver", allseason: "Pneus 4 saisons" },
    axles: { all: "Les quatre", front: "Essieu avant", rear: "Essieu arrière" },
    pos: { vl: "AVG", vr: "AVD", hl: "ARG", hr: "ARD" },
    wearNote: (wear, warn, min) => `Usure : ${wear} mm / 10 000 km · Seuil conseillé : ${warn} mm · Minimum : ${min} mm`,
    autoHu: "Créé automatiquement à l’ajout du véhicule",
    dialogs: {
      service: "Intervention", editService: "Modifier l’intervention", repair: "Réparation",
      editRepair: "Modifier la réparation", tire: "Ajouter des pneus", editTire: "Modifier les pneus", swap: "Changer de pneus",
      km: "Actualiser le kilométrage", confirm: "Supprimer ?",
    },
    fields: {
      date: "Date", km: "Kilométrage", work: "Travaux effectués", notes: "Notes",
      category: "Catégorie", description: "Description", cost: "Coût", type: "Type",
      axle: "Essieu", size: "Dimension", brand: "Marque", dot: "DOT", tread: "Profondeur de sculpture",
    },
    placeholders: { notes: "p. ex. garage, pièces", description: "p. ex. plaquettes avant", brand: "p. ex. Michelin" },
    save: "Enregistrer", update: "Mettre à jour", cancel: "Annuler", delete: "Supprimer", edit: "Modifier",
    confirmDelete: "Supprimer vraiment cette entrée ? Cette action est irréversible.",
    needDate: "Veuillez indiquer une date.",
    needService: "Veuillez sélectionner au moins un point d’entretien.",
    auto: "auto",
    week: "sem.",
    repairCats: {
      brakes_front: "Plaquettes avant", brakes_rear: "Plaquettes arrière", brakes_full: "Freins complets",
      discs_front: "Disques avant", discs_rear: "Disques arrière",
      shock_front: "Amortisseurs avant", shock_rear: "Amortisseurs arrière",
      timing_belt: "Courroie de distribution", battery: "Batterie", clutch: "Embrayage", exhaust: "Échappement",
      suspension: "Train roulant / direction", wipers: "Balais d’essuie-glace", lights: "Éclairage",
      bodywork: "Carrosserie / vitrage", other: "Autre",
    },
    services: {
      oil: "Vidange", inspection: "Révision", brake_fluid: "Liquide de frein",
      cabin_filter: "Filtre d’habitacle", air_filter: "Filtre à air", spark_plugs: "Bougies",
      fuel_filter: "Filtre à carburant", gearbox: "Huile de boîte de vitesses", haldex: "Huile Haldex",
      ac: "Entretien de la climatisation", hu: "Contrôle technique",
    },
    editor: {
      vehicle: "Véhicule", allVehicles: "Tous les véhicules (avec sélecteur)",
      default_tab: "Onglet de départ", language: "Langue", auto: "Automatique (langue de HA)",
      order: "Ordre des véhicules", up: "Monter", down: "Descendre",
    },
  },
};

const LANGUAGES = { de: "Deutsch", en: "English", fr: "Français" };
const KM_PER_MI = 1.609344;

// Proper names of the periodic inspection; Germany and "custom" use the
// translated label from STRINGS.services.hu.
const INSPECTION_LABELS = {
  AT: "Pickerl (§57a)", CH: "MFK", NL: "APK", GB: "MOT",
  FR: "Contrôle technique", IT: "Revisione", ES: "ITV", LU: "Contrôle technique",
};

const SVC_ICONS = {
  oil: "mdi:oil", inspection: "mdi:clipboard-check-outline", brake_fluid: "mdi:car-brake-alert",
  cabin_filter: "mdi:fan", air_filter: "mdi:air-filter", spark_plugs: "mdi:lightning-bolt",
  fuel_filter: "mdi:gas-station", gearbox: "mdi:cog-transfer", haldex: "mdi:car-4wd",
  ac: "mdi:air-conditioner", hu: "mdi:car-search",
};

const TIER_FG = {
  green: "var(--vsm-green, #3B6D11)", yellow: "var(--vsm-yellow, #BA7517)", red: "var(--vsm-red, #A32D2D)",
};
const TIER_BG = {
  green: "var(--vsm-green-bg, rgba(99,153,34,.16))",
  yellow: "var(--vsm-yellow-bg, rgba(239,159,39,.18))",
  red: "var(--vsm-red-bg, rgba(226,75,74,.16))",
};

const BRAND_COLORS = {
  volkswagen: "#00519F", vw: "#00519F", skoda: "#4BA82E", "škoda": "#4BA82E", audi: "#BB0A30", bmw: "#1C69D4",
  mercedes: "#9E9E9E", "mercedes-benz": "#9E9E9E", mini: "#000000", porsche: "#AE0521",
  opel: "#F7A600", ford: "#003476", seat: "#E2001A", cupra: "#1B1B1B", renault: "#FFCC00",
  peugeot: "#003189", fiat: "#9B0000", toyota: "#EB0A1E", honda: "#CC0000", mazda: "#910E10",
  nissan: "#C3002F", hyundai: "#002C5F", kia: "#05141F", volvo: "#003057", tesla: "#CC0000",
  dacia: "#005BBB", citroen: "#9E1B32", "citroën": "#9E1B32", suzuki: "#E30613", subaru: "#013C74",
  mitsubishi: "#E60012", lexus: "#1A1A1A", jeep: "#3F4B37", "land rover": "#005A2B", jaguar: "#1A1A1A",
  alfa: "#981E32", "alfa romeo": "#981E32", smart: "#F5A800", polestar: "#1A1A1A", byd: "#C8102E", mg: "#C8102E",
};

const TIRE_WIDTHS = [135, 145, 155, 165, 175, 185, 195, 205, 215, 225, 235, 245, 255, 265, 275, 285, 295, 305, 315, 325, 335];
const TIRE_RATIOS = [25, 30, 35, 40, 45, 50, 55, 60, 65, 70, 75, 80];
const TIRE_RIMS = [13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23];
const TREAD_STEPS = Array.from({ length: 25 }, (_, i) => +(i * 0.5).toFixed(1));

// ── Helpers ───────────────────────────────────────────────────────────────────

/** Escape anything that ends up inside innerHTML. */
function esc(value) {
  if (value === null || value === undefined) return "";
  return String(value)
    .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
}

function brandColor(make) {
  if (!make) return "#1976D2";
  return BRAND_COLORS[make.toLowerCase().trim()] || "#1976D2";
}

function initials(make) {
  if (!make) return "?";
  const words = make.trim().split(/\s+/);
  return words.length >= 2
    ? (words[0][0] + words[1][0]).toUpperCase()
    : make.slice(0, 2).toUpperCase();
}

function logoHtml(make, size = 20) {
  const color = brandColor(make);
  const font = size <= 16 ? Math.round(size * 0.5) : Math.round(size * 0.42);
  return `<div class="logo" style="width:${size}px;height:${size}px;border-radius:${size <= 20 ? "50%" : "8px"};background:${color};font-size:${font}px">${esc(initials(make))}</div>`;
}

function byDateDesc(a, b) {
  const da = a.date || "";
  const db = b.date || "";
  if (da !== db) return db.localeCompare(da);
  return (b.km || 0) - (a.km || 0);
}

function todayIso() {
  const now = new Date();
  return new Date(now.getTime() - now.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
}

function navigate(path) {
  window.history.pushState(null, "", path);
  window.dispatchEvent(new CustomEvent("location-changed", { detail: { replace: false } }));
}

function resolveLanguage(hass, config) {
  const wanted = config && config.language && config.language !== "auto" ? config.language : null;
  const lang = wanted || (hass && ((hass.locale && hass.locale.language) || hass.language)) || "en";
  return lang;
}

function stringsFor(lang) {
  return STRINGS[String(lang).split("-")[0]] || STRINGS.en;
}

/** Alphabetical, then the user's chosen order (from the card editor) wins. */
function orderVehicles(entries, order) {
  const sorted = [...entries].sort(([, a], [, b]) => `${a.make} ${a.model}`.localeCompare(`${b.make} ${b.model}`));
  if (!Array.isArray(order) || !order.length) return sorted;
  const rank = (id) => { const i = order.indexOf(id); return i === -1 ? Number.MAX_SAFE_INTEGER : i; };
  return sorted
    .map((entry, i) => [entry, i])
    .sort(([[a], ia], [[b], ib]) => rank(a) - rank(b) || ia - ib)
    .map(([entry]) => entry);
}

async function fetchVehicles(hass) {
  return hass.callWS({ type: `${DOMAIN}/vehicles` });
}

// ── Shared base class ─────────────────────────────────────────────────────────

class VsmBaseCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._config = {};
    this._hass = null;
    this._vehicles = [];
    this._vehicleIds = [];
    this._repairCategories = [];
    this._current = 0;
    this._loading = true;
    this._error = null;
    this._unsubscribe = null;
    this._refreshPending = false;
    this._modal = null;
    this._lang = null;
  }

  setConfig(config) {
    this._config = { ...(config || {}) };
    if (this._hass) this._paint();
  }

  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    const lang = resolveLanguage(hass, this._config);
    if (first) {
      this._lang = lang;
      this._load();
      this._subscribe();
    } else if (lang !== this._lang) {
      this._lang = lang;
      if (!this._modal) this._paint();
    }
  }

  get hass() {
    return this._hass;
  }

  get t() {
    return stringsFor(this._locale);
  }

  get _locale() {
    return resolveLanguage(this._hass, this._config);
  }

  get _currency() {
    return (this._hass && this._hass.config && this._hass.config.currency) || "EUR";
  }

  get _currencySymbol() {
    try {
      const parts = new Intl.NumberFormat(this._locale, { style: "currency", currency: this._currency }).formatToParts(0);
      return (parts.find((p) => p.type === "currency") || {}).value || this._currency;
    } catch (_err) {
      return this._currency;
    }
  }

  disconnectedCallback() {
    if (this._unsubscribe) {
      this._unsubscribe();
      this._unsubscribe = null;
    }
  }

  connectedCallback() {
    if (this._hass && !this._unsubscribe) {
      this._subscribe();
      this._load();
    }
  }

  async _subscribe() {
    if (!this._hass || this._unsubscribe) return;
    try {
      this._unsubscribe = await this._hass.connection.subscribeEvents(
        () => this._requestRefresh(),
        EVENT_DATA_CHANGED,
      );
    } catch (err) {
      // Live updates are a convenience — the card still works without them.
      console.warn("[vehicle-service-card] could not subscribe to updates", err);
    }
  }

  /** Refresh, but never while a dialog is open — it would wipe typed input. */
  _requestRefresh() {
    if (this._modal) {
      this._refreshPending = true;
      return;
    }
    this._load();
  }

  async _load() {
    this._error = null;
    try {
      const result = await fetchVehicles(this._hass);
      let entries = orderVehicles(Object.entries(result.vehicles || {}), this._config.order);
      this._missing = false;
      if (this._config.vehicle) {
        const only = entries.filter(([id]) => id === this._config.vehicle);
        if (only.length) entries = only;
        else this._missing = entries.length > 0;
      }
      this._vehicleIds = entries.map(([id]) => id);
      this._vehicles = entries.map(([, vehicle]) => vehicle);
      this._repairCategories = result.repair_categories || [];
      if (this._current >= this._vehicles.length) this._current = 0;
    } catch (err) {
      this._error = err.message || String(err);
    }
    this._loading = false;
    this._paint();
  }

  _vehicle() {
    return this._vehicles[this._current];
  }

  _vehicleId() {
    return this._vehicleIds[this._current];
  }

  _fmtNum(value, digits = 0) {
    return Number(value).toLocaleString(this._locale, { maximumFractionDigits: digits, minimumFractionDigits: digits });
  }

  /** Distance unit of the current vehicle ("km" or "mi"); storage is always km. */
  get _unit() {
    const v = this._vehicle();
    return (v && v.unit) || "km";
  }

  _toUnit(km) {
    return this._unit === "mi" ? Math.round(Number(km || 0) / KM_PER_MI) : Math.round(Number(km || 0));
  }

  _toKm(value) {
    return this._unit === "mi" ? Math.round(Number(value || 0) * KM_PER_MI) : Math.round(Number(value || 0));
  }

  _fmtKm(km) {
    if (km === null || km === undefined) return "—";
    return `${this._fmtNum(this._toUnit(km))} ${this._unit}`;
  }

  _fmtMonth(iso) {
    if (!iso) return "—";
    const parsed = new Date(`${iso}T00:00:00`);
    return Number.isNaN(parsed.getTime())
      ? iso
      : parsed.toLocaleDateString(this._locale, { month: "2-digit", year: "numeric" });
  }

  _fmtDate(iso) {
    if (!iso) return "—";
    const parsed = new Date(`${iso}T00:00:00`);
    return Number.isNaN(parsed.getTime()) ? iso : parsed.toLocaleDateString(this._locale);
  }

  _fmtCost(value) {
    try {
      return Number(value).toLocaleString(this._locale, {
        style: "currency", currency: this._currency, minimumFractionDigits: 0, maximumFractionDigits: 2,
      });
    } catch (_err) {
      return `${this._fmtNum(value, 2)} ${this._currency}`;
    }
  }

  _serviceLabel(id) {
    if (id === "hu") {
      const country = (this._vehicle() || {}).country;
      if (country && INSPECTION_LABELS[country]) return INSPECTION_LABELS[country];
    }
    return this.t.services[id] || id;
  }

  _openSettings() {
    const v = this._vehicle();
    if (v && v.entry_id) navigate(`/config/integrations/integration/${DOMAIN}#config_entry=${v.entry_id}`);
    else navigate(`/config/integrations/integration/${DOMAIN}`);
  }

  _addVehicle() {
    navigate(`/_my_redirect/config_flow_start?domain=${DOMAIN}`);
  }

  _emptyState() {
    const t = this.t;
    const canAdd = this._hass && this._hass.user && this._hass.user.is_admin;
    return `<div class="empty-big">
      <ha-icon icon="mdi:car-wrench" class="empty-ico"></ha-icon>
      <div>${esc(t.noVehicles)}</div>
      ${canAdd ? `<button class="sbtn" id="btn-add-vehicle">${esc(t.addVehicle)}</button>` : ""}
    </div>`;
  }

  _placeholder() {
    const t = this.t;
    const icons = ["mdi:oil", "mdi:clipboard-check-outline", "mdi:car-brake-alert", "mdi:fan"]
      .map((icon) => `<div class="ph-ico"><ha-icon icon="${icon}"></ha-icon></div>`)
      .join("");
    return `<div class="ph">
      <div class="ph-title">${esc(t.title)}</div>
      <div class="ph-sub">${esc(t.subtitle)}</div>
      <div class="ph-row">${icons}</div>
    </div>`;
  }
}

// ── Full card ─────────────────────────────────────────────────────────────────

class VehicleServiceCard extends VsmBaseCard {
  constructor() {
    super();
    this._tab = null;
    this._editing = null;
    this._formError = "";
  }

  static getConfigElement() {
    return document.createElement("vehicle-service-card-editor");
  }

  static getStubConfig() {
    return {};
  }

  getCardSize() {
    return 8;
  }

  getGridOptions() {
    return { columns: 12, min_columns: 6, rows: "auto" };
  }

  setConfig(config) {
    super.setConfig(config);
    if (this._tab === null || !TABS.includes(this._tab)) {
      this._tab = TABS.includes(this._config.default_tab) ? this._config.default_tab : "status";
    }
  }

  _paint() {
    const t = this.t;
    if (this._tab === null) this._tab = "status";
    let body;
    if (!this._hass) body = this._placeholder();
    else if (this._loading) body = `<div class="loading"><div class="spin"></div>${esc(t.loading)}</div>`;
    else if (this._error) body = `<div class="errbox"><b>${esc(t.error)}</b><br>${esc(this._error)}</div>`;
    else if (this._missing) body = `<div class="errbox">${esc(t.vehicleMissing)}</div>`;
    else if (!this._vehicles.length) body = this._emptyState();
    else body = this._pills() + this._header() + this._metrics() + this._tabbar() + this._content();

    this.shadowRoot.innerHTML =
      `<style>${STYLE_FULL}</style><ha-card><div class="w">${body}${this._modal ? this._modalHtml() : ""}</div></ha-card>`;
    this._bind();
  }

  _pills() {
    if (this._vehicles.length < 2) return "";
    return `<div class="pills">${this._vehicles.map((v, i) => `
      <button class="pill${i === this._current ? " on" : ""}" data-index="${i}">
        ${logoHtml(v.make || "", 16)}${esc(`${v.make || ""} ${v.model || ""}`.trim())}
      </button>`).join("")}</div>`;
  }

  _header() {
    const t = this.t;
    const v = this._vehicle();
    const chips = [];
    if (v.plate) chips.push(`<span class="chip">${esc(v.plate)}</span>`);
    if (v.ezDate) chips.push(`<span class="chip">${esc(this._fmtDate(v.ezDate))}</span>`);
    if (v.entity) chips.push(`<span class="chip live"><ha-icon icon="mdi:access-point"></ha-icon> Live</span>`);
    const isAdmin = this._hass.user && this._hass.user.is_admin;
    const gear = isAdmin
      ? `<button class="iconbtn" id="btn-settings" title="${esc(t.settings)}"><ha-icon icon="mdi:cog-outline"></ha-icon></button>`
      : "";
    return `<div class="vhdr">${logoHtml(v.make || "", 34)}
      <div class="vhdr-text">
        <div class="vtit">${esc(`${v.make || ""} ${v.model || ""}`.trim())}</div>
        <div class="vmeta">${chips.join("")}</div>
      </div>${gear}</div>`;
  }

  _metrics() {
    const t = this.t;
    const counts = this._vehicle().status?.counts || { green: 0, yellow: 0, red: 0 };
    return `<div class="mets">
      <button class="met met-btn" id="met-km" title="${esc(t.dialogs.km)}">
        <div class="ml">${esc(t.odometer)} <ha-icon icon="mdi:pencil" class="tiny"></ha-icon></div>
        <div class="mv">${esc(this._fmtKm(this._vehicle().km))}</div>
      </button>
      <div class="met"><div class="ml" style="color:${TIER_FG.green}">${esc(t.ok)}</div><div class="mv" style="color:${TIER_FG.green}">${counts.green}</div></div>
      <div class="met"><div class="ml" style="color:${TIER_FG.yellow}">${esc(t.soon)}</div><div class="mv" style="color:${TIER_FG.yellow}">${counts.yellow}</div></div>
      <div class="met"><div class="ml" style="color:${TIER_FG.red}">${esc(t.due)}</div><div class="mv" style="color:${TIER_FG.red}">${counts.red}</div></div>
    </div>`;
  }

  _tabbar() {
    const t = this.t;
    return `<div class="tabbar">${TABS.map((id) => `
      <button class="tab${this._tab === id ? " on" : ""}" data-tab="${id}">${esc(t.tabs[id])}</button>`).join("")}</div>`;
  }

  _content() {
    const v = this._vehicle();
    if (this._tab === "history") return this._history(v);
    if (this._tab === "repairs") return this._repairs(v);
    if (this._tab === "tires") return this._tires(v);
    return this._status(v);
  }

  // ── Tab: status ──

  _status(v) {
    const t = this.t;
    const services = v.services || [];
    if (!services.length) return `<div class="tc"><div class="empty">${esc(t.noServicePoints)}</div></div>`;
    const nextId = v.status?.next_service;

    return `<div class="tc">${services.map((sid) => {
      const s = (v.status?.services || {})[sid];
      if (!s) return "";
      const fg = TIER_FG[s.tier];
      const bg = TIER_BG[s.tier];

      let basis;
      if (s.last_service_date) {
        basis = `${this._fmtDate(s.last_service_date)}${s.last_service_km != null ? ` · ${this._fmtKm(s.last_service_km)}` : ""}`;
      } else if (s.date_base_estimated && v.ezDate) {
        basis = `${t.baseEz} (${this._fmtDate(v.ezDate)})`;
      } else if (s.km_base_estimated) {
        basis = `${t.baseKm} (${this._fmtKm(v.initialKm)})`;
      } else {
        basis = t.noRecord;
      }

      const remaining = [];
      if (s.km_left !== null && s.km_left !== undefined) {
        remaining.push(s.km_left <= 0 ? t.kmOverdue : this._fmtKm(s.km_left));
      }
      if (s.months_left !== null && s.months_left !== undefined) {
        if (sid === "hu" && s.due_date) {
          remaining.push(`${s.months_left <= 0 ? t.timeOverdue : t.dueBy} ${this._fmtMonth(s.due_date)}`);
        } else {
          remaining.push(s.months_left <= 0 ? t.timeOverdue : `${this._fmtNum(s.months_left, 1)} ${t.monthsShort}`);
        }
      }
      const isNext = sid === nextId && s.status !== "ok";

      return `<div class="srow${isNext ? " next" : ""}">
        <div class="sico" style="background:${bg};color:${fg}"><ha-icon icon="${SVC_ICONS[sid] || "mdi:wrench"}"></ha-icon></div>
        <div class="sbod">
          <div class="snm">${esc(this._serviceLabel(sid))}${isNext ? `<span class="ntag">${esc(t.next)}</span>` : ""}</div>
          <div class="slt">${esc(basis)}</div>
          <div class="pbar"><div class="pfil" style="width:${Math.max(2, s.percentage)}%;background:${fg}"></div></div>
        </div>
        <div class="srt">
          <span class="badge" style="background:${bg};color:${fg}">${esc(t.statusLabels[s.status] || s.status)}</span>
          <div class="ssub">${esc(remaining.join(" · "))}</div>
        </div>
      </div>`;
    }).join("")}</div>`;
  }

  // ── Tab: history ──

  _history(v) {
    const t = this.t;
    const entries = [...(v.history || [])].sort(byDateDesc);
    const rows = entries.map((entry) => {
      const chips = (entry.services || []).map((sid) => `
        <span class="chip2"><ha-icon icon="${SVC_ICONS[sid] || "mdi:wrench"}"></ha-icon>${esc(this._serviceLabel(sid))}</span>`).join("");
      const notes = entry.notes || (entry.auto ? t.autoHu : "");
      return `<div class="hrow">
        <div class="hd">${esc(this._fmtDate(entry.date))}${entry.auto ? `<span class="atag">${esc(t.auto)}</span>` : ""}
          <div class="hkm">${esc(this._fmtKm(entry.km))}</div></div>
        <div class="hb">${notes ? `<div class="hn">${esc(notes)}</div>` : ""}<div class="chrow">${chips}</div></div>
        <div class="hright">
          ${entry.cost ? `<div class="rco">${esc(this._fmtCost(entry.cost))}</div>` : ""}
          <div class="hactions">
            <button class="ibtn" data-edit-service="${esc(entry.id)}" title="${esc(t.edit)}"><ha-icon icon="mdi:pencil-outline"></ha-icon></button>
            <button class="ibtn del" data-del-service="${esc(entry.id)}" title="${esc(t.delete)}"><ha-icon icon="mdi:delete-outline"></ha-icon></button>
          </div>
        </div>
      </div>`;
    }).join("");

    return `<div class="tc">
      <div class="shdr"><span>${esc(t.entries)}</span><button class="addbtn" id="btn-service">${esc(t.addEntry)}</button></div>
      ${rows || `<div class="empty">${esc(t.noEntries)}</div>`}
    </div>`;
  }

  // ── Tab: repairs ──

  _repairs(v) {
    const t = this.t;
    const entries = [...(v.repairs || [])].sort(byDateDesc);
    const rows = entries.map((entry) => `
      <div class="rrow">
        <div class="rico"><ha-icon icon="mdi:wrench"></ha-icon></div>
        <div class="rbod">
          <div class="rnm">${esc(t.repairCats[entry.cat] || entry.cat)}</div>
          ${entry.desc ? `<div class="rdsc">${esc(entry.desc)}</div>` : ""}
          <div class="rmt">${esc(this._fmtDate(entry.date))}${entry.km ? ` · ${esc(this._fmtKm(entry.km))}` : ""}</div>
        </div>
        <div class="hright">
          ${entry.cost ? `<div class="rco">${esc(this._fmtCost(entry.cost))}</div>` : ""}
          <div class="hactions">
            <button class="ibtn" data-edit-repair="${esc(entry.id)}" title="${esc(t.edit)}"><ha-icon icon="mdi:pencil-outline"></ha-icon></button>
            <button class="ibtn del" data-del-repair="${esc(entry.id)}" title="${esc(t.delete)}"><ha-icon icon="mdi:delete-outline"></ha-icon></button>
          </div>
        </div>
      </div>`).join("");

    const costs = v.status?.costs || { service: 0, repairs: 0, tires: 0, total: 0 };
    const costBlock = costs.total > 0
      ? `<div class="shdr mt"><span>${esc(t.costs)}</span></div>
        <div class="costs">
          ${["service", "repairs", "tires"].map((k) => `<div class="crow"><span>${esc(t.costRows[k])}</span><span>${esc(this._fmtCost(costs[k] || 0))}</span></div>`).join("")}
          <div class="crow total"><span>${esc(t.costRows.total)}</span><span>${esc(this._fmtCost(costs.total))}</span></div>
        </div>`
      : "";

    return `<div class="tc">
      <div class="shdr"><span>${esc(t.repairs)}</span><button class="addbtn" id="btn-repair">${esc(t.addRepair)}</button></div>
      ${rows || `<div class="empty">${esc(t.noRepairs)}</div>`}
      ${costBlock}
    </div>`;
  }

  // ── Tab: tires ──

  _tires(v) {
    const t = this.t;
    const tireStatus = v.status?.tires || {};
    const tracked = Object.values(tireStatus).filter(Boolean);

    let currentHtml = `<div class="empty">${esc(t.noTires)}</div>`;
    if (tracked.length) {
      const worst = tracked.reduce((acc, cur) => (cur.depth_mm < acc.depth_mm ? cur : acc));
      const fg = TIER_FG[worst.tier];
      const wheels = POSITIONS.map((pos) => {
        const s = tireStatus[pos];
        const label = t.pos[pos];
        if (!s) return `<div class="tw"><div class="twp">${esc(label)}</div><div class="twv muted">—</div></div>`;
        const color = TIER_FG[s.tier];
        return `<div class="tw">
          <div class="twp">${esc(label)}</div>
          <div class="twv" style="color:${color}">${esc(this._fmtNum(s.depth_mm, 1))} mm</div>
          <div class="twbar"><div style="width:${s.remaining_pct}%;background:${color}"></div></div>
          <div class="twl" style="color:${color}">${esc(t.tireLabels[s.status])}</div>
          ${s.km_to_warn_limit ? `<div class="twkm">~${esc(this._fmtKm(s.km_to_warn_limit))}</div>` : ""}
        </div>`;
      }).join("");

      const info = [worst.size, worst.brand].filter(Boolean).map((x) => `<span class="ms">${esc(x)}</span>`).join("");
      const dot = worst.dot && worst.dot.length === 4
        ? `<span class="ms">DOT ${esc(t.week)} ${esc(worst.dot.slice(0, 2))}/20${esc(worst.dot.slice(2))}</span>`
        : "";
      const mountedSet = (v.status?.tire_sets || []).find((ts) => ts.set_id === worst.set_id);
      const setKm = mountedSet && mountedSet.mountings > 1
        ? `<span class="ms">${esc(t.setDriven(this._fmtKm(mountedSet.driven_km)))}</span>`
        : "";

      currentHtml = `
        <div class="tire-hdr">
          <div class="tire-badge" style="background:${TIER_BG[worst.tier]};color:${fg}">${esc(t.tireTypes[worst.tire_type] || worst.tire_type)}</div>
          <div style="color:${fg};font-size:12px;font-weight:500">● ${esc(t.tireLabels[worst.status])}</div>
        </div>
        <div class="tire-info">${info}${dot}${setKm}</div>
        <div class="tgrid">${wheels}</div>
        <div class="tnote">${esc(t.wearNote(
          this._fmtNum(worst.wear_mm_per_10000km ?? 1.5, 1),
          this._fmtNum(worst.warn_limit_mm, 1),
          this._fmtNum(worst.legal_min_mm, 1),
        ))}</div>`;
    }

    const stored = (v.status?.tire_sets || []).filter((ts) => !ts.mounted);
    const storedRows = stored.map((ts) => `
      <div class="setrow">
        <div class="tire-badge sm" style="background:${TIER_BG.green};color:${TIER_FG.green}">${esc(t.tireTypes[ts.tire_type] || ts.tire_type)}</div>
        <div class="setbody">
          <div class="tline">${[ts.size ? `<span class="mono">${esc(ts.size)}</span>` : "", esc(ts.brand)].filter(Boolean).join(" · ")}</div>
          <div class="tsub">${esc(t.lastDepth)} ${esc(this._fmtNum(ts.min_depth_mm, 1))} mm · ${esc(this._fmtKm(ts.driven_km))} ${esc(t.driven)}${ts.dot ? ` · DOT ${esc(ts.dot)}` : ""}</div>
        </div>
        <button class="addbtn" data-fit-set="${esc(ts.set_id)}">${esc(t.fit)}</button>
      </div>`).join("");

    const history = [...(v.tires || [])].sort(byDateDesc);
    const historyRows = history.map((entry) => `
      <div class="hrow">
        <div class="hd">${esc(this._fmtDate(entry.date))}${entry.swap ? `<span class="atag">${esc(t.swapTag)}</span>` : ""}<div class="hkm">${esc(this._fmtKm(entry.km))}</div></div>
        <div class="hb">
          <div class="tline">${esc(t.tireTypes[entry.type] || entry.type)} · ${esc(t.axles[entry.axle] || entry.axle)}
            ${entry.width && entry.ratio && entry.rim ? ` · <span class="mono">${esc(`${entry.width}/${entry.ratio} R${entry.rim}`)}</span>` : ""}</div>
          ${entry.brand ? `<div class="tsub">${esc(entry.brand)}</div>` : ""}
        </div>
        <div class="hright">
          ${entry.cost ? `<div class="rco">${esc(this._fmtCost(entry.cost))}</div>` : ""}
          <div class="hactions">
            <button class="ibtn" data-edit-tire="${esc(entry.id)}" title="${esc(t.edit)}"><ha-icon icon="mdi:pencil-outline"></ha-icon></button>
            <button class="ibtn del" data-del-tire="${esc(entry.id)}" title="${esc(t.delete)}"><ha-icon icon="mdi:delete-outline"></ha-icon></button>
          </div>
        </div>
      </div>`).join("");

    return `<div class="tc">
      <div class="shdr"><span>${esc(t.mounted)}</span><div class="btnrow">
        ${stored.length ? `<button class="addbtn" id="btn-swap">${esc(t.swapTires)}</button>` : ""}
        <button class="addbtn" id="btn-tire">${esc(t.addTire)}</button></div></div>
      <div class="tcard">${currentHtml}</div>
      ${stored.length ? `<div class="shdr mt"><span>${esc(t.stored)}</span></div>${storedRows}` : ""}
      ${history.length ? `<div class="shdr mt"><span>${esc(t.tireHistory)}</span></div>${historyRows}` : ""}
    </div>`;
  }

  // ── Dialogs ──

  _field(label, inner) {
    return `<div class="mfld"><label>${esc(label)}</label>${inner}</div>`;
  }

  _select(id, options, selected) {
    return `<select id="${id}">${options.map((o) => {
      const value = o.value !== undefined ? o.value : o;
      const label = o.label !== undefined ? o.label : o;
      return `<option value="${esc(value)}"${String(value) === String(selected) ? " selected" : ""}>${esc(label)}</option>`;
    }).join("")}</select>`;
  }

  _costField(value) {
    return this._field(
      `${this.t.fields.cost} (${this._currencySymbol})`,
      `<input id="f-cost" type="number" min="0" step="0.01" inputmode="decimal" value="${esc(value || "")}">`,
    );
  }

  _modalHtml() {
    const t = this.t;
    const m = this._modal;
    const danger = m.danger ? " danger" : "";
    return `<div class="overlay" id="overlay"><div class="mbox" role="dialog" aria-modal="true">
      <div class="mhdr">${esc(m.title)}<button class="closebtn" id="modal-close" aria-label="${esc(t.cancel)}"><ha-icon icon="mdi:close"></ha-icon></button></div>
      ${m.inner}
      <div class="merr" id="modal-err">${esc(this._formError)}</div>
      <div class="mbtn-row">
        <button class="cbtn" id="modal-cancel">${esc(t.cancel)}</button>
        <button class="sbtn${danger}" id="${m.saveId}">${esc(m.saveLabel)}</button>
      </div>
    </div></div>`;
  }

  _openModal(title, inner, saveId, saveLabel, extra = {}) {
    this._modal = { title, inner, saveId, saveLabel, ...extra };
    this._formError = "";
    this._paint();
  }

  _closeModal() {
    this._modal = null;
    this._editing = null;
    this._formError = "";
    if (this._refreshPending) {
      this._refreshPending = false;
      this._load();
    } else {
      this._paint();
    }
  }

  _showError(message) {
    this._formError = message;
    const el = this.shadowRoot.querySelector("#modal-err");
    if (el) el.textContent = message;
  }

  _serviceCheckboxes(checked = []) {
    return (this._vehicle().services || []).map((sid) => `
      <label class="cblabel"><input type="checkbox" class="svc-cb" value="${esc(sid)}"${checked.includes(sid) ? " checked" : ""}>
      ${esc(this._serviceLabel(sid))}</label>`).join("");
  }

  _showServiceModal(entry) {
    const t = this.t;
    const v = this._vehicle();
    this._editing = entry || null;
    const inner = `
      <div class="mrow2">
        ${this._field(t.fields.date, `<input id="f-date" type="date" value="${esc(entry?.date || todayIso())}">`)}
        ${this._field(`${t.fields.km} (${this._unit})`, `<input id="f-km" type="number" min="0" inputmode="numeric" value="${esc(this._toUnit(entry?.km ?? v.km ?? 0))}">`)}
      </div>
      ${this._field(t.fields.work, `<div class="cbgrid">${this._serviceCheckboxes(entry?.services || [])}</div>`)}
      ${this._field(t.fields.notes, `<input id="f-notes" type="text" placeholder="${esc(t.placeholders.notes)}" value="${esc(entry?.notes || "")}">`)}
      ${this._costField(entry?.cost)}`;
    this._openModal(entry ? t.dialogs.editService : t.dialogs.service, inner, "save-service", entry ? t.update : t.save);
  }

  _showRepairModal(entry) {
    const t = this.t;
    const v = this._vehicle();
    this._editing = entry || null;
    const cats = (this._repairCategories.length ? this._repairCategories : Object.keys(t.repairCats))
      .map((c) => ({ value: c, label: t.repairCats[c] || c }));
    const inner = `
      <div class="mrow2">
        ${this._field(t.fields.date, `<input id="f-date" type="date" value="${esc(entry?.date || todayIso())}">`)}
        ${this._field(`${t.fields.km} (${this._unit})`, `<input id="f-km" type="number" min="0" inputmode="numeric" value="${esc(this._toUnit(entry?.km ?? v.km ?? 0))}">`)}
      </div>
      ${this._field(t.fields.category, this._select("f-cat", cats, entry?.cat || cats[0]?.value))}
      ${this._field(t.fields.description, `<input id="f-desc" type="text" placeholder="${esc(t.placeholders.description)}" value="${esc(entry?.desc || "")}">`)}
      ${this._costField(entry?.cost)}`;
    this._openModal(entry ? t.dialogs.editRepair : t.dialogs.repair, inner, "save-repair", entry ? t.update : t.save);
  }

  _showTireModal(entry) {
    const t = this.t;
    const v = this._vehicle();
    this._editing = entry || null;
    const treads = TREAD_STEPS.map((p) => ({ value: p, label: `${this._fmtNum(p, 1)} mm` }));
    const tread = (pos) => {
      const val = entry ? Number(entry[pos] || 0) : 8;
      const rounded = Math.round(val * 2) / 2;
      return this._select(`f-${pos}`, treads, rounded);
    };
    const dot = entry?.dot || "";
    const inner = `
      <div class="mrow2">
        ${this._field(t.fields.date, `<input id="f-date" type="date" value="${esc(entry?.date || todayIso())}">`)}
        ${this._field(`${t.fields.km} (${this._unit})`, `<input id="f-km" type="number" min="0" inputmode="numeric" value="${esc(this._toUnit(entry?.km ?? v.km ?? 0))}">`)}
      </div>
      <div class="mrow2">
        ${this._field(t.fields.type, this._select("f-type", Object.entries(t.tireTypes).map(([value, label]) => ({ value, label })), entry?.type || "summer"))}
        ${this._field(t.fields.axle, this._select("f-axle", Object.entries(t.axles).map(([value, label]) => ({ value, label })), entry?.axle || "all"))}
      </div>
      ${this._field(t.fields.size, `<div class="sizerow">
        ${this._select("f-width", TIRE_WIDTHS, entry?.width || 205)}<span class="sep">/</span>
        ${this._select("f-ratio", TIRE_RATIOS, entry?.ratio || 55)}<span class="sep">R</span>
        ${this._select("f-rim", TIRE_RIMS, entry?.rim || 16)}</div>`)}
      <div class="mrow2">
        ${this._field(t.fields.brand, `<input id="f-brand" type="text" placeholder="${esc(t.placeholders.brand)}" value="${esc(entry?.brand || "")}">`)}
        ${this._field(t.fields.dot, `<input id="f-dot" type="text" inputmode="numeric" maxlength="4" placeholder="2323" value="${esc(dot)}"><div class="hint" id="dot-hint">${dot.length === 4 ? esc(`${t.week} ${dot.slice(0, 2)} / 20${dot.slice(2)}`) : ""}</div>`)}
      </div>
      ${this._field(t.fields.tread, `<div class="profgrid">
        ${POSITIONS.map((pos) => `<div><label class="plbl">${esc(t.pos[pos])}</label>${tread(pos)}</div>`).join("")}
      </div>`)}
      ${this._costField(entry?.cost)}`;
    this._openModal(entry ? t.dialogs.editTire : t.dialogs.tire, inner, "save-tire", entry ? t.update : t.save);
  }

  _showSwapModal(preselect) {
    const t = this.t;
    const v = this._vehicle();
    const stored = (v.status?.tire_sets || []).filter((ts) => !ts.mounted);
    const selected = preselect || (stored[0] && stored[0].set_id);
    const options = stored.map((ts) => `
      <label class="setopt">
        <input type="radio" name="swap-set" value="${esc(ts.set_id)}"${ts.set_id === selected ? " checked" : ""}>
        <div>
          <div class="tline">${esc(t.tireTypes[ts.tire_type] || ts.tire_type)}${ts.size ? ` · <span class="mono">${esc(ts.size)}</span>` : ""}${ts.brand ? ` · ${esc(ts.brand)}` : ""}</div>
          <div class="tsub">${esc(t.lastDepth)} ${esc(this._fmtNum(ts.min_depth_mm, 1))} mm · ${esc(this._fmtKm(ts.driven_km))} ${esc(t.driven)}${ts.dot ? ` · DOT ${esc(ts.dot)}` : ""}</div>
        </div>
      </label>`).join("");
    const inner = `
      ${this._field(t.chooseSet, `<div class="setlist">${options}</div>`)}
      <div class="mrow2">
        ${this._field(t.fields.date, `<input id="f-date" type="date" value="${esc(todayIso())}">`)}
        ${this._field(`${t.fields.km} (${this._unit})`, `<input id="f-km" type="number" min="0" inputmode="numeric" value="${esc(this._toUnit(v.km ?? 0))}">`)}
      </div>
      ${this._costField("")}
      <div class="hint">${esc(t.swapHint)}</div>`;
    this._openModal(t.dialogs.swap, inner, "save-swap", t.fit);
  }

  _showKmModal() {
    const t = this.t;
    const v = this._vehicle();
    const inner = this._field(`${t.odometer} (${this._unit})`, `<input id="f-km" type="number" min="0" inputmode="numeric" class="big" value="${esc(this._toUnit(v.km || 0))}">`);
    this._openModal(t.dialogs.km, inner, "save-km", t.save);
  }

  _showConfirm(message) {
    const t = this.t;
    return new Promise((resolve) => {
      this._confirmResolve = resolve;
      this._openModal(t.dialogs.confirm, `<div class="cmsg">${esc(message)}</div>`, "confirm-ok", t.delete, { danger: true });
    });
  }

  async _send(message) {
    try {
      await this._hass.callWS(message);
      this._closeModal();
      await this._load();
    } catch (err) {
      if (this._modal) this._showError(err.message || String(err));
      else {
        this._error = err.message || String(err);
        this._paint();
      }
    }
  }

  // ── Events ──

  _bind() {
    const root = this.shadowRoot;
    const t = this.t;
    const $ = (sel) => root.querySelector(sel);
    const $$ = (sel) => Array.from(root.querySelectorAll(sel));
    const on = (sel, fn) => { const el = $(sel); if (el) el.addEventListener("click", fn); };

    on("#btn-add-vehicle", () => this._addVehicle());
    if (!this._vehicles.length) return;

    $$(".pill").forEach((el) => el.addEventListener("click", () => {
      this._current = parseInt(el.dataset.index, 10);
      this._paint();
    }));
    $$(".tab").forEach((el) => el.addEventListener("click", () => {
      this._tab = el.dataset.tab;
      this._paint();
    }));

    on("#btn-settings", () => this._openSettings());
    on("#met-km", () => this._showKmModal());
    on("#btn-service", () => this._showServiceModal(null));
    on("#btn-repair", () => this._showRepairModal(null));
    on("#btn-tire", () => this._showTireModal(null));
    on("#btn-swap", () => this._showSwapModal(null));
    $$("[data-fit-set]").forEach((el) => el.addEventListener("click", () => this._showSwapModal(el.dataset.fitSet)));

    const cancel = () => {
      if (this._confirmResolve) { this._confirmResolve(false); this._confirmResolve = null; }
      this._closeModal();
    };
    on("#modal-close", cancel);
    on("#modal-cancel", cancel);
    const overlay = $("#overlay");
    if (overlay) {
      overlay.addEventListener("click", (ev) => { if (ev.target === overlay) cancel(); });
      overlay.addEventListener("keydown", (ev) => { if (ev.key === "Escape") cancel(); });
      const first = overlay.querySelector("input, select");
      if (first) setTimeout(() => first.focus(), 0);
    }
    on("#confirm-ok", () => {
      const resolve = this._confirmResolve;
      this._confirmResolve = null;
      this._modal = null;
      if (resolve) resolve(true);
    });

    const vehicleId = this._vehicleId();
    const find = (bucket, id) => (this._vehicle()[bucket] || []).find((e) => e.id === id);

    $$("[data-edit-service]").forEach((el) => el.addEventListener("click", () => {
      const entry = find("history", el.dataset.editService);
      if (entry) this._showServiceModal(entry);
    }));
    $$("[data-edit-repair]").forEach((el) => el.addEventListener("click", () => {
      const entry = find("repairs", el.dataset.editRepair);
      if (entry) this._showRepairModal(entry);
    }));
    $$("[data-edit-tire]").forEach((el) => el.addEventListener("click", () => {
      const entry = find("tires", el.dataset.editTire);
      if (entry) this._showTireModal(entry);
    }));

    const del = (dataKey, type, idKey) => $$(`[data-${dataKey}]`).forEach((el) => el.addEventListener("click", async () => {
      const id = el.getAttribute(`data-${dataKey}`);
      if (!(await this._showConfirm(t.confirmDelete))) return;
      await this._send({ type: `${DOMAIN}/${type}`, vehicle_id: vehicleId, [idKey]: id });
    }));
    del("del-service", "delete_service_entry", "entry_id");
    del("del-repair", "delete_repair", "repair_id");
    del("del-tire", "delete_tire", "tire_id");

    const num = (sel, parse = parseFloat) => {
      const el = $(sel);
      const value = el ? parse(el.value, 10) : NaN;
      return Number.isNaN(value) ? 0 : value;
    };

    on("#save-swap", () => {
      const picked = root.querySelector('input[name="swap-set"]:checked');
      const date = $("#f-date").value;
      if (!picked) return this._showError(t.needSet);
      if (!date) return this._showError(t.needDate);
      return this._send({
        type: `${DOMAIN}/swap_tires`, vehicle_id: vehicleId, set_id: picked.value,
        entry_date: date, km: this._toKm(num("#f-km", parseInt)), cost: num("#f-cost"),
      });
    });

    on("#save-km", () => this._send({ type: `${DOMAIN}/update_km`, vehicle_id: vehicleId, km: this._toKm(num("#f-km", parseInt)) }));

    on("#save-service", () => {
      const date = $("#f-date").value;
      const services = $$(".svc-cb:checked").map((cb) => cb.value);
      if (!date) return this._showError(t.needDate);
      if (!services.length) return this._showError(t.needService);
      const payload = {
        vehicle_id: vehicleId, entry_date: date, km: this._toKm(num("#f-km", parseInt)), services,
        notes: $("#f-notes").value, cost: num("#f-cost"),
      };
      return this._send(this._editing
        ? { type: `${DOMAIN}/update_service_entry`, entry_id: this._editing.id, ...payload }
        : { type: `${DOMAIN}/add_service_entry`, ...payload });
    });

    on("#save-repair", () => {
      const date = $("#f-date").value;
      if (!date) return this._showError(t.needDate);
      const payload = {
        vehicle_id: vehicleId, entry_date: date, km: this._toKm(num("#f-km", parseInt)), category: $("#f-cat").value,
        description: $("#f-desc").value, cost: num("#f-cost"),
      };
      return this._send(this._editing
        ? { type: `${DOMAIN}/update_repair`, repair_id: this._editing.id, ...payload }
        : { type: `${DOMAIN}/add_repair`, ...payload });
    });

    on("#save-tire", () => {
      const date = $("#f-date").value;
      if (!date) return this._showError(t.needDate);
      const payload = {
        vehicle_id: vehicleId,
        entry_date: date,
        km: this._toKm(num("#f-km", parseInt)),
        tire_type: $("#f-type").value,
        axle: $("#f-axle").value,
        width: num("#f-width", parseInt),
        ratio: num("#f-ratio", parseInt),
        rim: num("#f-rim", parseInt),
        brand: $("#f-brand").value,
        dot: $("#f-dot").value.replace(/\D/g, "").slice(0, 4),
        cost: num("#f-cost"),
        vl: num("#f-vl"), vr: num("#f-vr"), hl: num("#f-hl"), hr: num("#f-hr"),
      };
      return this._send(this._editing
        ? { type: `${DOMAIN}/update_tire`, tire_id: this._editing.id, ...payload }
        : { type: `${DOMAIN}/add_tire`, ...payload });
    });

    const dotInput = $("#f-dot");
    if (dotInput) dotInput.addEventListener("input", (event) => {
      const value = event.target.value.replace(/\D/g, "").slice(0, 4);
      event.target.value = value;
      const hint = $("#dot-hint");
      if (hint) hint.textContent = value.length === 4 ? `${t.week} ${value.slice(0, 2)} / 20${value.slice(2)}` : "";
    });
  }
}

// ── Compact card ──────────────────────────────────────────────────────────────

class VehicleServiceCompactCard extends VsmBaseCard {
  static getConfigElement() {
    const el = document.createElement("vehicle-service-card-editor");
    el.compact = true;
    return el;
  }

  static getStubConfig() {
    return {};
  }

  getCardSize() {
    return 3;
  }

  getGridOptions() {
    return { columns: 6, min_columns: 3, rows: "auto" };
  }

  _paint() {
    const t = this.t;
    let body;
    if (!this._hass) body = this._placeholder();
    else if (this._loading) body = `<div class="loading"><div class="spin"></div></div>`;
    else if (this._error) body = `<div class="errbox">${esc(t.error)}: ${esc(this._error)}</div>`;
    else if (this._missing) body = `<div class="errbox">${esc(t.vehicleMissing)}</div>`;
    else if (!this._vehicles.length) body = this._emptyState();
    else body = this._main();

    this.shadowRoot.innerHTML =
      `<style>${STYLE_COMPACT}</style><ha-card><div class="w">${body}</div></ha-card>`;
    this.shadowRoot.querySelectorAll(".cpill").forEach((el) => el.addEventListener("click", () => {
      this._current = parseInt(el.dataset.index, 10);
      this._paint();
    }));
    const add = this.shadowRoot.querySelector("#btn-add-vehicle");
    if (add) add.addEventListener("click", () => this._addVehicle());
  }

  _main() {
    const t = this.t;
    const v = this._vehicle();
    const pills = this._vehicles.length > 1
      ? `<div class="cpills">${this._vehicles.map((vv, i) => `
          <button class="cpill${i === this._current ? " on" : ""}" data-index="${i}"
            title="${esc(`${vv.make || ""} ${vv.model || ""}`.trim())}">${logoHtml(vv.make || "", 14)}</button>`).join("")}</div>`
      : "";

    const icons = (v.services || []).map((sid) => {
      const s = (v.status?.services || {})[sid];
      if (!s) return "";
      return `<div class="iico" style="background:${TIER_BG[s.tier]};color:${TIER_FG[s.tier]}"
        title="${esc(`${this._serviceLabel(sid)} — ${t.statusLabels[s.status]}`)}">
        <ha-icon icon="${SVC_ICONS[sid] || "mdi:wrench"}"></ha-icon></div>`;
    }).join("");

    const tires = Object.values(v.status?.tires || {}).filter(Boolean);
    let tireIcon = "";
    if (tires.length) {
      const worst = tires.reduce((acc, cur) => (cur.depth_mm < acc.depth_mm ? cur : acc));
      tireIcon = `<div class="iico" style="background:${TIER_BG[worst.tier]};color:${TIER_FG[worst.tier]}"
        title="${esc(`${t.tabs.tires} — ${t.tireLabels[worst.status]}`)}">
        <ha-icon icon="mdi:car-tire-alert"></ha-icon></div>`;
    }

    const nextId = v.status?.next_service;
    const next = nextId ? v.status.services[nextId] : null;
    const nextLine = next && next.status !== "ok"
      ? `<div class="cnext" style="color:${TIER_FG[next.tier]}">${esc(t.next)}: ${esc(this._serviceLabel(nextId))} · ${esc(t.statusLabels[next.status])}</div>`
      : "";

    return `${pills}
      <div class="chdr">${logoHtml(v.make || "", 28)}
        <div class="chdr-text">
          <div class="cvtit">${esc(`${v.make || ""} ${v.model || ""}`.trim())}</div>
          <div class="cvkm">${esc(this._fmtKm(v.km))}${v.plate ? ` · ${esc(v.plate)}` : ""}</div>
        </div>
      </div>
      ${nextLine}
      <div class="igrid">${icons}${tireIcon}</div>`;
  }
}

// ── Visual editor ─────────────────────────────────────────────────────────────

class VehicleServiceCardEditor extends HTMLElement {
  constructor() {
    super();
    this._config = {};
    this._vehicles = null;
    this.compact = false;
  }

  setConfig(config) {
    this._config = { ...(config || {}) };
    this._render();
  }

  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    if (first) {
      fetchVehicles(hass)
        .then((res) => {
          this._vehicles = orderVehicles(Object.entries(res.vehicles || {}), this._config.order).map(([id, v]) => ({
            value: id, label: `${v.make || ""} ${v.model || ""}${v.plate ? ` (${v.plate})` : ""}`.trim(),
          }));
          this._render();
        })
        .catch(() => { this._vehicles = []; this._render(); });
    }
    if (this._form) this._form.hass = hass;
  }

  get _t() {
    return stringsFor(resolveLanguage(this._hass, this._config));
  }

  _schema() {
    const t = this._t;
    const schema = [
      {
        name: "vehicle",
        selector: { select: { mode: "dropdown", options: [{ value: "all", label: t.editor.allVehicles }, ...(this._vehicles || [])] } },
      },
    ];
    if (!this.compact) {
      schema.push({
        name: "default_tab",
        selector: { select: { mode: "dropdown", options: TABS.map((id) => ({ value: id, label: t.tabs[id] })) } },
      });
    }
    schema.push({
      name: "language",
      selector: {
        select: {
          mode: "dropdown",
          options: [{ value: "auto", label: t.editor.auto }, ...Object.entries(LANGUAGES).map(([value, label]) => ({ value, label }))],
        },
      },
    });
    return schema;
  }

  _render() {
    if (!this._hass) return;
    if (!this._form) {
      this._form = document.createElement("ha-form");
      this._form.computeLabel = (s) => this._t.editor[s.name] || s.name;
      this._form.addEventListener("value-changed", (ev) => this._changed(ev.detail.value));
      this.appendChild(this._form);
    }
    this._form.hass = this._hass;
    this._form.schema = this._schema();
    this._form.data = {
      vehicle: this._config.vehicle || "all",
      default_tab: this._config.default_tab || "status",
      language: this._config.language || "auto",
    };
    this._renderOrder();
  }

  /** Up/down list to choose the vehicle order (only when showing all vehicles). */
  _renderOrder() {
    if (!this._orderBox) {
      this._orderBox = document.createElement("div");
      this._orderBox.style.cssText = "margin-top:16px";
      this._orderBox.addEventListener("click", (ev) => {
        const btn = ev.target.closest("button[data-move]");
        if (!btn) return;
        this._move(parseInt(btn.dataset.index, 10), btn.dataset.move === "up" ? -1 : 1);
      });
      this.appendChild(this._orderBox);
    }
    const vehicles = this._vehicles || [];
    if (this._config.vehicle || vehicles.length < 2) {
      this._orderBox.innerHTML = "";
      return;
    }
    const t = this._t.editor;
    const btn = (dir, i, disabled) => `<button data-move="${dir}" data-index="${i}" title="${esc(t[dir])}"${disabled ? " disabled" : ""}
      style="background:none;border:none;cursor:${disabled ? "default" : "pointer"};opacity:${disabled ? ".3" : "1"};color:var(--primary-text-color);padding:4px;display:flex">
      <ha-icon icon="mdi:arrow-${dir}"></ha-icon></button>`;
    this._orderBox.innerHTML = `
      <div style="font-size:14px;font-weight:500;margin-bottom:6px;color:var(--primary-text-color)">${esc(t.order)}</div>
      ${vehicles.map((v, i) => `
        <div style="display:flex;align-items:center;gap:6px;padding:6px 10px;border:1px solid var(--divider-color);border-radius:8px;margin-bottom:6px">
          <span style="flex:1;color:var(--primary-text-color)">${i + 1}. ${esc(v.label)}</span>
          ${btn("up", i, i === 0)}${btn("down", i, i === vehicles.length - 1)}
        </div>`).join("")}`;
  }

  _move(index, delta) {
    const list = [...(this._vehicles || [])];
    const target = index + delta;
    if (target < 0 || target >= list.length) return;
    [list[index], list[target]] = [list[target], list[index]];
    this._vehicles = list;
    this._changed({ order: list.map((v) => v.value) });
    this._render();
  }

  _changed(value) {
    const config = { ...this._config, ...value };
    if (!config.vehicle || config.vehicle === "all") delete config.vehicle;
    if (!config.language || config.language === "auto") delete config.language;
    if (this.compact || !config.default_tab || config.default_tab === "status") delete config.default_tab;
    if (!Array.isArray(config.order) || !config.order.length) delete config.order;
    this._config = config;
    this.dispatchEvent(new CustomEvent("config-changed", { detail: { config }, bubbles: true, composed: true }));
  }
}

// ── Styles ────────────────────────────────────────────────────────────────────

const STYLE_SHARED = `
:host{display:block}
ha-card{height:100%;overflow:hidden}
.w{font-family:var(--primary-font-family,sans-serif);color:var(--primary-text-color);position:relative}
button{font-family:inherit}
.logo{display:flex;align-items:center;justify-content:center;font-weight:700;color:#fff;flex-shrink:0;letter-spacing:-.5px}
.loading{display:flex;align-items:center;gap:10px;padding:20px;color:var(--secondary-text-color);font-size:13px}
.spin{width:18px;height:18px;border:2px solid var(--divider-color);border-top-color:var(--primary-color);border-radius:50%;animation:spin .8s linear infinite;flex-shrink:0}
@keyframes spin{to{transform:rotate(360deg)}}
.errbox{padding:12px;background:rgba(163,45,45,.12);border:1px solid var(--error-color,#A32D2D);border-radius:8px;font-size:12px;line-height:1.6}
.empty{text-align:center;padding:18px;color:var(--secondary-text-color);font-size:12px;line-height:1.7}
.empty-big{display:flex;flex-direction:column;align-items:center;gap:10px;text-align:center;padding:22px 12px;color:var(--secondary-text-color);font-size:13px}
.empty-ico{--mdc-icon-size:36px;color:var(--primary-color)}
.sbtn{padding:8px 18px;background:var(--primary-color);color:var(--text-primary-color,#fff);border:none;border-radius:8px;font-size:13px;font-weight:500;cursor:pointer}
.ph{padding:16px}
.ph-title{font-size:14px;font-weight:500;margin-bottom:6px}
.ph-sub{font-size:11px;color:var(--secondary-text-color);margin-bottom:10px}
.ph-row{display:flex;gap:6px}
.ph-ico{background:${TIER_BG.green};color:${TIER_FG.green};border-radius:8px;width:36px;height:36px;display:flex;align-items:center;justify-content:center;--mdc-icon-size:20px}
`;

const STYLE_FULL = STYLE_SHARED + `
.w{padding:12px 14px 16px}
.pills{display:flex;gap:6px;flex-wrap:wrap;margin-bottom:12px}
.pill{display:flex;align-items:center;gap:5px;padding:4px 10px;border:1px solid var(--divider-color);border-radius:20px;cursor:pointer;font-size:12px;color:var(--secondary-text-color);background:none}
.pill.on{background:var(--primary-color);color:var(--text-primary-color,#fff);border-color:var(--primary-color)}
.vhdr{display:flex;align-items:center;gap:10px;margin-bottom:12px}
.vhdr-text{flex:1;min-width:0}
.vtit{font-size:16px;font-weight:500;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.vmeta{display:flex;gap:5px;flex-wrap:wrap;margin-top:3px}
.chip{display:inline-flex;align-items:center;gap:3px;font-size:11px;padding:1px 7px;border-radius:20px;border:1px solid var(--divider-color);color:var(--secondary-text-color);--mdc-icon-size:12px}
.chip.live{background:var(--info-color,#2196F3);color:#fff;border-color:transparent}
.iconbtn{background:none;border:none;cursor:pointer;color:var(--secondary-text-color);padding:6px;border-radius:50%;display:flex;--mdc-icon-size:20px}
.iconbtn:hover{background:var(--secondary-background-color);color:var(--primary-text-color)}
.mets{display:grid;grid-template-columns:repeat(4,1fr);gap:8px;margin-bottom:12px}
.met{background:var(--secondary-background-color);border-radius:8px;padding:8px 10px;text-align:left;min-width:0}
.met-btn{border:none;cursor:pointer;font:inherit;color:inherit;width:100%}
.met-btn:hover{outline:1px solid var(--primary-color)}
.tiny{--mdc-icon-size:11px;vertical-align:-1px}
.ml{font-size:11px;color:var(--secondary-text-color);margin-bottom:2px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.mv{font-size:16px;font-weight:500;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.tabbar{display:flex;border-bottom:1px solid var(--divider-color);margin-bottom:12px;overflow-x:auto;scrollbar-width:none}
.tab{padding:7px 12px;font-size:12px;font-weight:500;cursor:pointer;border:none;background:none;color:var(--secondary-text-color);border-bottom:2px solid transparent;margin-bottom:-1px;white-space:nowrap}
.tab.on{color:var(--primary-text-color);border-bottom-color:var(--primary-color)}
.srow{display:flex;align-items:flex-start;gap:10px;padding:8px 0;border-bottom:1px solid var(--divider-color)}
.srow:last-child{border-bottom:none}
.sico{width:36px;height:36px;border-radius:8px;display:flex;align-items:center;justify-content:center;flex-shrink:0;--mdc-icon-size:20px}
.sbod{flex:1;min-width:0}
.snm{font-size:13px;font-weight:500;display:flex;align-items:center;gap:6px;flex-wrap:wrap}
.ntag{font-size:10px;font-weight:500;padding:1px 6px;border-radius:10px;background:var(--primary-color);color:var(--text-primary-color,#fff)}
.slt{font-size:11px;color:var(--secondary-text-color);margin-top:1px}
.pbar{height:4px;border-radius:2px;background:var(--divider-color);overflow:hidden;margin:4px 0 2px}
.pfil{height:100%;border-radius:2px;transition:width .4s}
.srt{flex-shrink:0;text-align:right;padding-left:8px}
.ssub{font-size:10px;color:var(--secondary-text-color);margin-top:3px;white-space:nowrap}
.badge{display:inline-flex;padding:2px 8px;border-radius:20px;font-size:11px;font-weight:500;white-space:nowrap}
.shdr{display:flex;align-items:center;justify-content:space-between;font-size:13px;font-weight:500;margin-bottom:8px}
.shdr.mt{margin-top:14px}
.btnrow{display:flex;gap:6px}
.setrow{display:flex;align-items:center;gap:10px;padding:8px 0;border-bottom:1px solid var(--divider-color)}
.setrow:last-of-type{border-bottom:none}
.setbody{flex:1;min-width:0}
.tire-badge.sm{font-size:11px;padding:2px 8px;flex-shrink:0}
.setlist{display:flex;flex-direction:column;gap:6px}
.mfld label.setopt{display:flex;margin:0;color:var(--primary-text-color);font-size:12px;align-items:flex-start;gap:10px;padding:8px 10px;border:1px solid var(--divider-color);border-radius:8px;cursor:pointer}
.mbox .setopt input,.mbox .cblabel input{width:auto;padding:0;margin:3px 0 0;flex-shrink:0;background:none;border:none}
.setopt:has(input:checked){border-color:var(--primary-color);background:var(--secondary-background-color)}
.addbtn{padding:4px 10px;font-size:11px;border-radius:20px;border:1px solid var(--primary-color);color:var(--primary-color);background:none;cursor:pointer;white-space:nowrap}
.hrow{display:grid;grid-template-columns:100px 1fr auto;gap:10px;padding:9px 0;border-bottom:1px solid var(--divider-color);align-items:start}
.hrow:last-child{border-bottom:none}
.hd{font-size:12px;font-weight:500}
.hkm{font-size:10px;color:var(--secondary-text-color);margin-top:2px}
.hn{font-size:11px;color:var(--secondary-text-color);margin-bottom:4px}
.hright{display:flex;flex-direction:column;align-items:flex-end;gap:2px}
.hactions{display:flex;gap:0}
.chrow{display:flex;flex-wrap:wrap}
.chip2{display:inline-flex;align-items:center;gap:3px;padding:2px 6px;border-radius:20px;font-size:10px;border:1px solid var(--divider-color);background:var(--secondary-background-color);color:var(--secondary-text-color);margin:2px;--mdc-icon-size:11px}
.atag{display:inline-block;font-size:10px;padding:1px 5px;border-radius:20px;background:rgba(33,150,243,.15);color:var(--info-color,#1565C0);margin-left:4px}
.rrow{display:flex;align-items:flex-start;gap:10px;padding:8px 0;border-bottom:1px solid var(--divider-color)}
.rrow:last-child{border-bottom:none}
.rico{width:36px;height:36px;border-radius:8px;background:var(--info-color,#2196F3);color:#fff;display:flex;align-items:center;justify-content:center;flex-shrink:0;--mdc-icon-size:20px}
.rbod{flex:1;min-width:0}
.rnm{font-size:13px;font-weight:500}
.rdsc{font-size:11px;color:var(--secondary-text-color);margin-top:1px}
.rmt{font-size:10px;color:var(--secondary-text-color);margin-top:2px}
.rco{font-size:12px;font-weight:500;white-space:nowrap}
.costs{background:var(--secondary-background-color);border-radius:8px;padding:8px 12px}
.crow{display:flex;justify-content:space-between;font-size:12px;padding:3px 0;color:var(--secondary-text-color)}
.crow.total{color:var(--primary-text-color);font-weight:600;border-top:1px solid var(--divider-color);margin-top:4px;padding-top:6px}
.ibtn{background:none;border:none;cursor:pointer;color:var(--secondary-text-color);padding:4px;opacity:.6;flex-shrink:0;display:flex;--mdc-icon-size:16px;border-radius:6px}
.ibtn:hover{opacity:1;background:var(--secondary-background-color)}
.ibtn.del:hover{color:var(--error-color,#A32D2D)}
.tcard{background:var(--secondary-background-color);border-radius:8px;padding:10px 12px;margin-bottom:8px}
.tire-hdr{display:flex;align-items:center;justify-content:space-between;margin-bottom:8px}
.tire-badge{display:flex;align-items:center;gap:5px;padding:3px 10px;border-radius:20px;font-size:12px;font-weight:500}
.tire-info{display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:10px}
.ms{font-size:11px;color:var(--secondary-text-color)}
.mono{font-family:var(--code-font-family,monospace)}
.tline{font-size:12px;font-weight:500}
.tsub{font-size:11px;color:var(--secondary-text-color)}
.tgrid{display:grid;grid-template-columns:repeat(4,1fr);gap:6px}
.tw{background:var(--card-background-color,var(--ha-card-background));border-radius:8px;padding:7px 8px;border:1px solid var(--divider-color);min-width:0}
.twp{font-size:10px;color:var(--secondary-text-color);font-weight:600;margin-bottom:3px}
.twv{font-size:13px;font-weight:500;white-space:nowrap}
.twv.muted{color:var(--disabled-text-color)}
.twbar{height:4px;border-radius:2px;background:var(--divider-color);overflow:hidden;margin:3px 0 2px}
.twbar div{height:100%;border-radius:2px}
.twl{font-size:10px;font-weight:500}
.twkm{font-size:9px;color:var(--secondary-text-color);margin-top:1px}
.tnote{font-size:10px;color:var(--secondary-text-color);margin-top:8px}
.overlay{position:fixed;inset:0;background:rgba(0,0,0,.55);z-index:999;display:flex;align-items:center;justify-content:center}
.mbox{background:var(--card-background-color,var(--ha-card-background,#fff));border-radius:12px;padding:18px;width:min(460px,92vw);max-height:88vh;overflow-y:auto;border:1px solid var(--divider-color);box-shadow:0 8px 32px rgba(0,0,0,.3)}
.mhdr{font-size:15px;font-weight:500;display:flex;align-items:center;justify-content:space-between;margin-bottom:14px}
.closebtn{background:none;border:none;cursor:pointer;color:var(--secondary-text-color);padding:2px;display:flex}
.mfld{margin-bottom:10px}
.mfld label{display:block;font-size:12px;color:var(--secondary-text-color);margin-bottom:4px}
.mbox input,.mbox select{width:100%;padding:8px 10px;border-radius:8px;border:1px solid var(--divider-color);background:var(--secondary-background-color);color:var(--primary-text-color);font-size:13px;box-sizing:border-box;font-family:inherit}
.mbox input:focus,.mbox select:focus{outline:2px solid var(--primary-color);outline-offset:-1px}
.mbox input.big{font-size:18px;font-weight:500;text-align:right}
.mrow2{display:grid;grid-template-columns:1fr 1fr;gap:10px}
.cbgrid{display:grid;grid-template-columns:1fr 1fr;gap:6px}
.mfld label.cblabel{display:flex;margin:0;color:var(--primary-text-color);align-items:center;gap:7px;padding:7px 10px;border:1px solid var(--divider-color);border-radius:8px;cursor:pointer;font-size:12px}
.cblabel input{width:auto;margin:0}
.merr{color:var(--error-color,#A32D2D);font-size:12px;min-height:16px;margin-top:4px}
.cmsg{font-size:13px;line-height:1.5}
.mbtn-row{display:flex;justify-content:flex-end;gap:8px;margin-top:10px}
.sbtn.danger{background:var(--error-color,#A32D2D)}
.cbtn{padding:8px 16px;background:none;color:var(--secondary-text-color);border:1px solid var(--divider-color);border-radius:8px;font-size:13px;cursor:pointer}
.sizerow{display:flex;align-items:center;gap:6px}
.sep{font-size:14px;font-weight:500;color:var(--secondary-text-color);flex-shrink:0}
.hint{font-size:11px;color:var(--secondary-text-color);margin-top:4px;min-height:14px}
.profgrid{display:grid;grid-template-columns:repeat(4,1fr);gap:8px}
.plbl{display:block;font-size:10px;color:var(--secondary-text-color);margin-bottom:3px;font-weight:600}
@media(max-width:520px){.mets{grid-template-columns:repeat(2,1fr)}.tgrid{grid-template-columns:repeat(2,1fr)}}
@media(max-width:400px){.cbgrid{grid-template-columns:1fr}.hrow{grid-template-columns:84px 1fr auto}.mrow2{grid-template-columns:1fr}.profgrid{grid-template-columns:repeat(2,1fr)}}
`;

const STYLE_COMPACT = STYLE_SHARED + `
.w{padding:10px 12px 12px}
.cpills{display:flex;gap:4px;margin-bottom:8px}
.cpill{padding:2px 6px;border:1px solid var(--divider-color);border-radius:12px;cursor:pointer;background:none;display:flex;align-items:center}
.cpill.on{background:var(--primary-color);border-color:var(--primary-color)}
.chdr{display:flex;align-items:center;gap:8px;margin-bottom:8px}
.chdr-text{flex:1;min-width:0}
.cvtit{font-size:13px;font-weight:500;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.cvkm{font-size:11px;color:var(--secondary-text-color)}
.cnext{font-size:11px;font-weight:500;margin-bottom:6px}
.igrid{display:flex;flex-wrap:wrap;gap:6px;margin-top:4px}
.iico{width:38px;height:38px;border-radius:9px;display:flex;align-items:center;justify-content:center;--mdc-icon-size:22px;flex-shrink:0}
`;

// ── Registration ──────────────────────────────────────────────────────────────

const ELEMENTS = {
  "vehicle-service-card": VehicleServiceCard,
  "vehicle-service-compact-card": VehicleServiceCompactCard,
  "vehicle-service-card-editor": VehicleServiceCardEditor,
};
for (const [tag, cls] of Object.entries(ELEMENTS)) {
  if (!customElements.get(tag)) customElements.define(tag, cls);
}

window.customCards = window.customCards || [];
const pickerLang = stringsFor((navigator.language || "en"));
for (const card of [
  {
    type: "vehicle-service-card",
    name: "Vehicle Service Manager",
    description: pickerLang.subtitle,
  },
  {
    type: "vehicle-service-compact-card",
    name: "Vehicle Service Manager – Compact",
    description: pickerLang.subtitle,
  },
]) {
  if (!window.customCards.some((c) => c.type === card.type)) {
    window.customCards.push({
      ...card,
      preview: true,
      documentationURL: "https://github.com/toxictody1337/vehicle-service-manager",
    });
  }
}

console.info(
  `%c VEHICLE-SERVICE-CARD %c v${CARD_VERSION} `,
  "background:#1976D2;color:#fff;font-weight:bold",
  "background:#4CAF50;color:#fff",
);
