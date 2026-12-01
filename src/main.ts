import L from "leaflet";
import "leaflet/dist/leaflet.css";
import "./style.css";

import locationsFile from "../data/locations.json";
import relatedFile from "../data/related-cases.json";
import routesFile from "../data/routes.json";
import type { KnownLocation, RelatedCase, RoutesFile } from "./types";
import { byId, el, safeLink } from "./dom";
import { formatKm, formatMinutes, haversineM } from "./geo";

const locations = (locationsFile.locations as KnownLocation[]).slice().sort((a, b) => a.order - b.order);
const related = relatedFile.cases as RelatedCase[];
const routesData = routesFile as RoutesFile;
const nameOf = (id: string): string => locations.find((l) => l.id === id)?.title.split(":")[1]?.trim() ?? id;

const COLORS = { confirmed: "#b3261e", unconfirmed: "#5a5f66", route: "#1b6ca8" } as const;
const CIRCLE_KM = [5, 10, 20, 30] as const;
const CIRCLE_STYLE: Record<number, string> = { 5: "#1b6ca8", 10: "#2a8a6a", 20: "#b07d00", 30: "#7a4fb0" };

// ---------- Kaart ----------
const map = L.map(byId("map"), { zoomControl: true, minZoom: 7, maxZoom: 19 });
L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
  maxZoom: 19,
  attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>-bijdragers'
}).addTo(map);

const pdokWms = (layer: string): L.TileLayer.WMS =>
  L.tileLayer.wms("https://service.pdok.nl/brt/top10nl/wms/v1_0", {
    layers: layer,
    format: "image/png",
    transparent: true,
    version: "1.3.0",
    opacity: 0.85,
    attribution: '&copy; <a href="https://www.pdok.nl">PDOK</a> Top10NL (Kadaster)'
  });
const pdokWater = pdokWms("waterdeel");
const pdokRoads = pdokWms("wegdeel");

const allBounds = L.latLngBounds(locations.map((l) => [l.lat, l.lon] as [number, number]));
map.fitBounds(allBounds.pad(0.2));

// ---------- Bevestigde punten ----------
const markers = new Map<string, L.CircleMarker>();
const confirmedLayer = L.layerGroup().addTo(map);

function popupFor(l: KnownLocation): HTMLElement {
  const box = el("div", { className: "popup" }, [
    el("h3", { text: l.title }),
    el("p", { text: `${l.dateLabel}` }),
    el("p", { text: l.description }),
    el("p", { className: "meta", text: `Status: ${l.status} · Betrouwbaarheid: ${l.reliability}${l.approximate ? " · positie ongeveer" : ""}` }),
    el("p", { className: "meta", text: l.reliabilityNote })
  ]);
  const ul = el("ul", { className: "sources" });
  for (const s of l.sources) ul.append(el("li", {}, [safeLink(s.url, s.name)]));
  box.append(ul, el("p", { className: "meta" }, ["Coördinaat: ", safeLink(l.coordinateSourceUrl, l.coordinateSource)]));
  return box;
}

for (const l of locations) {
  if (l.approximate) {
    L.circle([l.lat, l.lon], {
      radius: l.radiusM, color: COLORS.confirmed, weight: 1.5, dashArray: "5 5", fillOpacity: 0.07, interactive: false
    }).addTo(confirmedLayer);
  }
  const m = L.circleMarker([l.lat, l.lon], {
    radius: 10, color: "#ffffff", weight: 2, fillColor: COLORS.confirmed, fillOpacity: 1
  }).bindPopup(popupFor(l), { maxWidth: 340 });
  m.bindTooltip(`${l.order}. ${l.title.split(":")[0] ?? l.title}`, { direction: "top", offset: [0, -8] });
  m.addTo(confirmedLayer);
  markers.set(l.id, m);
}

// ---------- Routes ----------
const routeLayer = L.layerGroup().addTo(map);
for (const r of routesData.routes) {
  L.polyline(r.coordinates, { color: COLORS.route, weight: 3, opacity: 0.8 })
    .bindTooltip(`${nameOf(r.from)} → ${nameOf(r.to)}: ${formatKm(r.distanceM)}, ca. ${formatMinutes(r.durationS)}`, { sticky: true })
    .addTo(routeLayer);
}

// ---------- Afstandentabel ----------
const tbody = byId<HTMLTableSectionElement>("distances").querySelector("tbody");
if (!tbody) throw new Error("tabel ontbreekt");
for (const r of routesData.routes) {
  const a = locations.find((l) => l.id === r.from);
  const b = locations.find((l) => l.id === r.to);
  if (!a || !b) continue;
  const btn = el("button", { className: "link", text: `${nameOf(a.id)} → ${nameOf(b.id)}`, attrs: { type: "button" } });
  btn.addEventListener("click", () => map.fitBounds(L.polyline(r.coordinates).getBounds().pad(0.1)));
  tbody.append(el("tr", {}, [
    el("td", {}, [btn]),
    el("td", { text: formatKm(haversineM(a.lat, a.lon, b.lat, b.lon)) }),
    el("td", { text: `${formatKm(r.distanceM)} · ${formatMinutes(r.durationS)}` })
  ]));
}
byId("route-note").textContent = `${routesData.note} Bron: ${routesData.engine}, berekend op ${routesData.generatedAt}.`;

// ---------- Cirkels ----------
const circleGroups = new Map<number, L.LayerGroup>();
const circleBox = byId("circle-controls");
for (const km of CIRCLE_KM) {
  const group = L.layerGroup();
  for (const l of locations) {
    L.circle([l.lat, l.lon], {
      radius: km * 1000, color: CIRCLE_STYLE[km], weight: 1.5, fillOpacity: 0.03, interactive: false
    }).addTo(group);
  }
  circleGroups.set(km, group);
  const id = `circle-${km}`;
  const input = el("input", { attrs: { type: "checkbox", id } });
  input.addEventListener("change", () => {
    if (input.checked) group.addTo(map);
    else group.remove();
  });
  const label = el("label", { className: "chip", attrs: { for: id } }, [input, el("span", { text: `${km} km` })]);
  label.style.setProperty("--chip", CIRCLE_STYLE[km] ?? "#444");
  circleBox.append(label);
}

// ---------- Overige zaken ----------
const relatedLayer = L.layerGroup();
const seen = new Map<string, number>();
for (const c of related) {
  const key = `${c.lat.toFixed(3)},${c.lon.toFixed(3)}`;
  const n = seen.get(key) ?? 0;
  seen.set(key, n + 1);
  // Zaken in dezelfde plaats krijgen een kleine visuele verschuiving (±0,7 km) zodat ze niet over elkaar liggen.
  const lat = c.lat + n * 0.006;
  const lon = c.lon + n * 0.006;
  const box = el("div", { className: "popup" }, [
    el("h3", { text: "Onopgeloste zaak (regio)" }),
    el("p", { text: `${c.place}, ${c.year}` }),
    el("p", { className: "strong", text: "Geen bewezen verband." }),
    el("p", { className: "meta", text: c.statusNote }),
    el("p", {}, [safeLink(c.sourceUrl, c.sourceName)]),
    el("p", { className: "meta", text: n > 0 ? "Markering iets verschoven; plaatsmarkering, niet de plaats delict." : "Plaatsmarkering, niet de plaats delict." })
  ]);
  L.circleMarker([lat, lon], {
    radius: 7, color: COLORS.unconfirmed, weight: 2, dashArray: "3 3", fillColor: "#ffffff", fillOpacity: 0.9
  }).bindPopup(box, { maxWidth: 320 }).bindTooltip(`${c.place}, ${c.year}`).addTo(relatedLayer);
}

// ---------- Legenda ----------
const legend = byId("legend");
const item = (swatchClass: string, title: string, text: string): HTMLLIElement =>
  el("li", {}, [el("span", { className: `sw ${swatchClass}`, attrs: { "aria-hidden": "true" } }), el("span", {}, [el("strong", { text: title }), ` – ${text}`])]);
legend.append(
  item("sw-confirmed", "Bevestigd", "openbaar gemeld door politie, OM of grote media; positie ongeveer."),
  item("sw-unconfirmed", "Niet bevestigd", "overige onopgeloste zaak uit de regio; geen bewezen verband met deze zaak."),
  item("sw-approx", "Stippelcirkel", "onzekerheid van de ongeveer-positie."),
  item("sw-route", "Blauwe lijn", "indicatieve rijroute (huidig wegennet).")
);

// ---------- Tijdlijn ----------
const timeline = byId("timeline");
const days: string[] = [];
for (let d = new Date(Date.UTC(1995, 6, 26)); d <= new Date(Date.UTC(1995, 7, 3)); d.setUTCDate(d.getUTCDate() + 1)) days.push(d.toISOString().slice(0, 10));
const dayFmt = new Intl.DateTimeFormat("nl-NL", { weekday: "long", day: "numeric", month: "long", timeZone: "UTC" });
for (const day of days) {
  const events = locations.filter((l) => l.date === day);
  const li = el("li", { className: events.length ? "has-event" : "" });
  li.append(el("span", { className: "day", text: dayFmt.format(new Date(`${day}T00:00:00Z`)) }));
  if (day === "1995-07-26") li.append(el("span", { className: "ev-note", text: "Avond/nacht: begin van de nacht waarin het slachtoffer voor het laatst werd gezien." }));
  for (const ev of events) {
    const b = el("button", { className: "link", text: ev.title, attrs: { type: "button" } });
    b.addEventListener("click", () => {
      const m = markers.get(ev.id);
      if (!m) return;
      map.setView(m.getLatLng(), Math.max(map.getZoom(), 12));
      m.openPopup();
    });
    li.append(b, el("span", { className: "ev-note", text: ev.dateLabel }));
  }
  timeline.append(li);
}

// ---------- Laag-schakelaars ----------
const bind = (id: string, layer: L.Layer): void => {
  const input = byId<HTMLInputElement>(id);
  input.addEventListener("change", () => (input.checked ? layer.addTo(map) : layer.remove()));
};
bind("toggle-routes", routeLayer);
bind("toggle-related", relatedLayer);
bind("toggle-pdok-water", pdokWater);
bind("toggle-pdok-roads", pdokRoads);
