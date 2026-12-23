import locationsFile from "../data/locations.json";
import relatedFile from "../data/related-cases.json";
import routesFile from "../data/routes.json";
import { startCase } from "./app";
import type { KnownLocation, RelatedCase, RoutesFile, TimelineEntry } from "./types";

const locations = locationsFile.locations as KnownLocation[];
const dayFmt = new Intl.DateTimeFormat("nl-NL", { weekday: "long", day: "numeric", month: "long", timeZone: "UTC" });

const timeline: TimelineEntry[] = [];
for (let d = new Date(Date.UTC(1995, 6, 26)); d <= new Date(Date.UTC(1995, 7, 3)); d.setUTCDate(d.getUTCDate() + 1)) {
  const day = d.toISOString().slice(0, 10);
  const entry: TimelineEntry = { label: dayFmt.format(d), locationIds: locations.filter((l) => l.date === day).map((l) => l.id) };
  if (day === "1995-07-26") entry.note = "Avond/nacht: begin van de nacht waarin het slachtoffer voor het laatst werd gezien.";
  timeline.push(entry);
}

startCase({
  locations,
  related: relatedFile.cases as RelatedCase[],
  routes: routesFile as RoutesFile,
  timeline,
  historic: { year: 1995, firstId: "torso" },
  circlesKm: [5, 10, 20, 30],
  focusZoom: 12,
  confirmedText: "openbaar gemeld door politie, OM of grote media; positie ongeveer.",
  unconfirmedText: "overige onopgeloste zaak uit de regio; geen bewezen verband met deze zaak.",
  routeText: "indicatieve rijroute (huidig wegennet)."
});
