import L from "leaflet";
import { byId, el } from "./dom";
import type { KnownLocation } from "./types";

/**
 * Tweede kaart met de topografische kaart van het jaar van de zaak (Kadaster / Topotijdreis).
 * Die tegels staan in het Rijksdriehoeksstelsel (EPSG:28992), daarom een eigen Leaflet-CRS.
 * De omrekening is de gangbare benadering van Schreutelkamp & Strang van Hees (afwijking onder ca. 1 m).
 */
const TILES = "https://tiles.arcgis.com/tiles/nSZVuSZjHpEZZbRo/arcgis/rest/services";
const ORIGIN = { x: -30515500, y: 31112400 };
const RES0 = 3251.206502413005; // meter per pixel op niveau 0
const X0 = 155000;
const Y0 = 463000;
const LAT0 = 52.1551744;
const LON0 = 5.38720621;

export function toRd(lat: number, lon: number): { x: number; y: number } {
  const p = 0.36 * (lat - LAT0);
  const l = 0.36 * (lon - LON0);
  return {
    x: X0 + 190094.945 * l - 11832.228 * p * l - 114.221 * p ** 2 * l - 32.391 * l ** 3 - 0.705 * p
      - 2.34 * p ** 3 * l - 0.608 * p * l ** 3 - 0.008 * l ** 2 + 0.148 * p ** 2 * l ** 3,
    y: Y0 + 309056.544 * p + 3638.893 * l ** 2 + 73.077 * p ** 2 - 157.984 * p * l ** 2 + 59.788 * p ** 3
      + 0.433 * l - 6.439 * p ** 2 * l ** 2 - 0.032 * p * l + 0.092 * l ** 4 - 0.054 * p * l ** 4
  };
}

export function fromRd(x: number, y: number): { lat: number; lon: number } {
  const u = (x - X0) * 1e-5;
  const v = (y - Y0) * 1e-5;
  return {
    lat: LAT0 + (3235.65389 * v - 32.58297 * u ** 2 - 0.2475 * v ** 2 - 0.84978 * u ** 2 * v - 0.0655 * v ** 3
      - 0.01709 * u ** 2 * v ** 2 - 0.00738 * u + 0.0053 * u ** 4 - 0.00039 * u ** 2 * v ** 3
      + 0.00033 * u ** 4 * v - 0.00012 * u * v) / 3600,
    lon: LON0 + (5260.52916 * u + 105.94684 * u * v + 2.45656 * u * v ** 2 - 0.81885 * u ** 3 + 0.05594 * u * v ** 3
      - 0.05607 * u ** 3 * v + 0.01199 * v - 0.00256 * u ** 3 * v ** 2 + 0.00128 * u * v ** 4
      + 0.00022 * v ** 2 - 0.00022 * u ** 2 + 0.00026 * u ** 5) / 3600
  };
}

const rdCrs = L.Util.extend({}, L.CRS.Earth, {
  code: "EPSG:28992",
  infinite: true,
  wrapLng: undefined,
  projection: {
    project: (ll: L.LatLng): L.Point => {
      const { x, y } = toRd(ll.lat, ll.lng);
      return L.point(x, y);
    },
    unproject: (pt: L.Point): L.LatLng => {
      const { lat, lon } = fromRd(pt.x, pt.y);
      return L.latLng(lat, lon);
    },
    bounds: L.bounds([-285401, 22598], [595401, 903401])
  },
  transformation: new L.Transformation(1, -ORIGIN.x, -1, ORIGIN.y),
  scale: (zoom: number): number => 2 ** zoom / RES0,
  zoom: (scale: number): number => Math.log2(scale * RES0)
}) as L.CRS;

export function startHistoric(locations: KnownLocation[], year: number, firstId: string): void {
  const buttons = byId("historic-places");
  const status = byId("historic-status");
  const map = L.map(byId("historic-map"), { crs: rdCrs, minZoom: 7, maxZoom: 12, zoomControl: false, scrollWheelZoom: false });
  L.control.zoom({ position: "bottomright" }).addTo(map);

  const tiles = L.tileLayer(`${TILES}/Historische_tijdreis_${year}/MapServer/tile/{z}/{y}/{x}`, {
    maxNativeZoom: 11,
    minZoom: 7,
    maxZoom: 12,
    attribution: 'Bron: <a href="https://www.kadaster.nl">Kadaster</a>, <a href="https://www.topotijdreis.nl">Topotijdreis</a>'
  }).addTo(map);
  tiles.on("tileerror", () => { status.textContent = "Een deel van de oude kaart kon niet worden geladen. Probeer het later opnieuw."; });
  tiles.on("loading", () => { status.textContent = ""; });

  const all = new Map<string, HTMLButtonElement>();
  const show = (l: KnownLocation): void => {
    map.setView([l.lat, l.lon], 10, { animate: false });
    for (const [id, b] of all) b.setAttribute("aria-pressed", String(id === l.id));
  };
  for (const l of locations) {
    L.circle([l.lat, l.lon], { radius: l.radiusM, color: "#b3261e", weight: 2, dashArray: "5 5", fill: false, interactive: false }).addTo(map);
    L.circleMarker([l.lat, l.lon], { radius: 8, color: "#ffffff", weight: 2, fillColor: "#b3261e", fillOpacity: 1 })
      .bindTooltip(l.title, { direction: "top", offset: [0, -8] }).addTo(map);
    const b = el("button", { className: "place", text: l.title, attrs: { type: "button", "aria-pressed": "false" } });
    b.addEventListener("click", () => show(l));
    all.set(l.id, b);
    buttons.append(b);
  }
  const first = locations.find((l) => l.id === firstId) ?? locations[0];
  if (first) show(first);
}
