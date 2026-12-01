// Berekent rijroutes tussen de punten met de publieke OSRM-demoserver en schrijft data/routes.json.
// Gebruik: npm run routes   (optioneel: OSRM_URL in .env of omgeving)
import { readFile, writeFile } from "node:fs/promises";

const OSRM = process.env.OSRM_URL || "https://router.project-osrm.org";
const root = new URL("../", import.meta.url);
const { locations } = JSON.parse(await readFile(new URL("data/locations.json", root), "utf8"));

const routes = [];
for (let i = 0; i < locations.length; i++) {
  for (let j = i + 1; j < locations.length; j++) {
    const a = locations[i], b = locations[j];
    const url = `${OSRM}/route/v1/driving/${a.lon},${a.lat};${b.lon},${b.lat}?overview=full&geometries=geojson`;
    const res = await fetch(url, { headers: { "User-Agent": "bont-coldcase-kaart/0.1 (open source, statisch)" } });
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
    await new Promise((r2) => setTimeout(r2, 1100));
  }
}
const out = {
  generatedAt: new Date().toISOString().slice(0, 10),
  engine: "OSRM (router.project-osrm.org), profiel driving, huidig wegennet",
  note: "Indicatief: huidig wegennet, niet dat van 1995. Routes zijn tussen ongeveer-posities.",
  routes
};
await writeFile(new URL("data/routes.json", root), JSON.stringify(out) + "\n");
console.log(`OK: ${routes.length} routes -> data/routes.json`);
