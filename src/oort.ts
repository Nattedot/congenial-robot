import locationsFile from "../data/oort/locations.json";
import routesFile from "../data/oort/routes.json";
import { startCase } from "./app";
import type { KnownLocation, RoutesFile } from "./types";

startCase({
  locations: locationsFile.locations as KnownLocation[],
  related: [], // geen gecontroleerde vergelijkbare zaken uit deze regio en periode
  routes: routesFile as RoutesFile,
  timeline: [
    { label: "Zondag 15 augustus", locationIds: ["departure"] },
    { label: "Nacht van 15 op 16 augustus", locationIds: ["destination"] },
    { label: "Maandag 16 augustus", locationIds: ["found"] }
  ],
  historic: { year: 1982, firstId: "found" },
  circlesKm: [0.5, 1, 2, 5],
  focusZoom: 15,
  confirmedText: "overeenkomstig gemeld door meerdere regionale media; positie ongeveer.",
  unconfirmedText: "waarnemingen en theorieën die niet zijn bevestigd. Die staan bewust niet op deze kaart.",
  routeText: "indicatieve wandelroute van nu, niet de route die het slachtoffer liep."
});
