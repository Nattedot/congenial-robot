// Valideert data/*.json: verplichte velden, bron-URL's (https), datums, coördinaten en de harde regels.
import { readFile } from "node:fs/promises";

const root = new URL("../", import.meta.url);
const read = async (p) => JSON.parse(await readFile(new URL(p, root), "utf8"));
const errors = [];
const summary = [];
const isUrl = (u) => typeof u === "string" && /^https:\/\/[^\s]+$/.test(u);
const inNL = (lat, lon) => lat > 50.5 && lat < 53.8 && lon > 3 && lon < 7.5;

// related: null = deze zaak heeft geen laag met overige zaken.
const CASES = [
  { name: "bont", dir: "data/", related: "data/related-cases.json" },
  { name: "oort", dir: "data/oort/", related: null }
];

for (const cfg of CASES) {
  const { locations } = await read(`${cfg.dir}locations.json`);
  const { routes } = await read(`${cfg.dir}routes.json`);
  const cases = cfg.related ? (await read(cfg.related)).cases : [];
  const err = (m) => errors.push(`[${cfg.name}] ${m}`);

  const ids = new Set();
  for (const l of locations) {
    if (ids.has(l.id)) err(`dubbel id ${l.id}`);
    ids.add(l.id);
    for (const k of ["title", "description", "date", "dateLabel", "status", "reliability", "reliabilityNote", "coordinateSource"])
      if (!l[k] || typeof l[k] !== "string") err(`${l.id}: veld ${k} ontbreekt`);
    if (!/^\d{4}-\d{2}-\d{2}$/.test(l.date)) err(`${l.id}: datum ongeldig`);
    if (!["bevestigd", "niet bevestigd"].includes(l.status)) err(`${l.id}: status ongeldig`);
    if (!["hoog", "midden", "laag"].includes(l.reliability)) err(`${l.id}: betrouwbaarheid ongeldig`);
    if (typeof l.lat !== "number" || typeof l.lon !== "number" || !inNL(l.lat, l.lon)) err(`${l.id}: coördinaten ongeldig`);
    if (l.approximate !== true && l.approximate !== false) err(`${l.id}: approximate ontbreekt`);
    if (!Array.isArray(l.sources) || l.sources.length === 0) err(`${l.id}: geen bronnen`);
    else for (const s of l.sources) if (!isUrl(s.url) || !s.name) err(`${l.id}: bron ongeldig`);
  }
  for (const c of cases) {
    for (const k of ["id", "place", "sourceName", "sourceUrl", "statusNote"]) if (!c[k]) err(`case ${c.id}: ${k} ontbreekt`);
    if (!Number.isInteger(c.year) || c.year < 1990 || c.year > 1999) err(`case ${c.id}: jaar buiten 1990-1999`);
    if (!isUrl(c.sourceUrl)) err(`case ${c.id}: bron-URL ongeldig`);
    if (!inNL(c.lat, c.lon)) err(`case ${c.id}: coördinaten ongeldig`);
    const allowed = new Set(["id", "place", "year", "lat", "lon", "sourceName", "sourceUrl", "statusNote"]);
    for (const k of Object.keys(c)) if (!allowed.has(k)) err(`case ${c.id}: onverwacht veld ${k} (alleen plaats/jaar/bron toegestaan)`);
  }
  const need = locations.length * (locations.length - 1) / 2;
  if (routes.length !== need) err(`routes: verwacht ${need}, kreeg ${routes.length} (draai npm run routes)`);
  for (const r of routes) if (!ids.has(r.from) || !ids.has(r.to) || !r.coordinates?.length) err(`route ${r.from}-${r.to} ongeldig`);

  // Harde regel: geen termen die op verdachten/personen van belang of een 'waarschijnlijke locatie' wijzen.
  const forbidden = [/verdacht/i, /persoon van interesse/i, /bekende van/i, /waarschijnlijke? (locatie|plek)/i, /kans(berekening)?\b.*\bhoofd/i];
  const blob = JSON.stringify({ locations, cases });
  for (const re of forbidden) if (re.test(blob)) err(`verboden term in data: ${re}`);
  summary.push(`${cfg.name}: ${locations.length} locaties, ${cases.length} overige zaken, ${routes.length} routes`);
}

if (errors.length) {
  console.error("Datavalidatie MISLUKT:\n- " + errors.join("\n- "));
  process.exit(1);
}
console.log(`Datavalidatie OK\n- ${summary.join("\n- ")}`);
