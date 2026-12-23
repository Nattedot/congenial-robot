// Berekent routes tussen de punten van elke zaak en schrijft het routes.json-bestand van die zaak.
// Gebruik: npm run routes          (alle zaken)
//          npm run routes -- oort  (één zaak)
// Optioneel: OSRM_URL en OSRM_FOOT_URL als omgevingsvariabele.
import { readFile, writeFile } from "node:fs/promises";

const root = new URL("../", import.meta.url);
const CASES = {
  bont: {
    dir: "data/",
    base: `${process.env.OSRM_URL || "https://router.project-osrm.org"}/route/v1/driving`,
    engine: "OSRM (router.project-osrm.org), profiel driving, huidig wegennet",
    note: "Indicatief: huidig wegennet, niet dat van 1995. Routes zijn tussen ongeveer-posities."
  },
  oort: {
    dir: "data/oort/",
    base: `${process.env.OSRM_FOOT_URL || "https://routing.openstreetmap.de/routed-foot"}/route/v1/foot`,
    engine: "OSRM (routing.openstreetmap.de), profiel foot",
    note: "Indicatief: huidige paden, niet die van 1982, en niet de route die het slachtoffer liep. Routes zijn tussen ongeveer-posities."
  }
};

const wanted = process.argv.slice(2);
for (const w of wanted) if (!(w in CASES)) throw new Error(`Onbekende zaak '${w}'. Kies uit: ${Object.keys(CASES).join(", ")}`);

for (const id of wanted.length ? wanted : Object.keys(CASES)) {
  const cfg = CASES[id];
  const { locations } = JSON.parse(await readFile(new URL(`${cfg.dir}locations.json`, root), "utf8"));
  const routes = [];
  for (let i = 0; i < locations.length; i++) {
    for (let j = i + 1; j < locations.length; j++) {
      const a = locations[i], b = locations[j];
      const url = `${cfg.base}/${a.lon},${a.lat};${b.lon},${b.lat}?overview=full&geometries=geojson`;
      const res = await fetch(url, { headers: { "User-Agent": "coldcase-kaart/0.2 (open source, statisch)" } });
      if (!res.ok) throw new Error(`OSRM ${res.status} voor ${a.id}->${b.id}`);
      const data = await res.json();
      if (data.code !== "Ok" || !data.routes?.[0]) throw new Error(`OSRM code ${data.code} voor ${a.id}->${b.id}`);
      const r = data.routes[0];
      routes.push({
        from: a.id, to: b.id,
        distanceM: Math.round(r.distance),
        durationS: Math.round(r.duration),
        coordinates: r.geometry.coordinates.map(([lon, lat]) => [Number(lat.toFixed(5)), Number(lon.toFixed(5))])
      });
      await new Promise((done) => setTimeout(done, 1100));
    }
  }
  const out = { generatedAt: new Date().toISOString().slice(0, 10), engine: cfg.engine, note: cfg.note, routes };
  await writeFile(new URL(`${cfg.dir}routes.json`, root), JSON.stringify(out) + "\n");
  console.log(`OK: ${id}: ${routes.length} routes -> ${cfg.dir}routes.json`);
}
