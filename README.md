# Kaart coldcase Antoinette Bont (Groningen, 1995)

Open-source, statische webtool die de **openbaar gepubliceerde feiten** van de coldcase Antoinette Bont op een kaart zet. Doel: overzicht en context voor geïnteresseerden.

> **Disclaimer.** Dit is een onafhankelijk project. Het is **niet** van de politie of het OM en **geen opsporingstool**. Wie iets vindt of weet, raakt niets aan en belt de politie: **0800-6070** (Opsporingstiplijn), of **112** bij spoed. Meer informatie en het officiële dossier: <https://www.politie.nl/bont>.

## Wat de kaart toont

- Drie punten uit het openbare dossier (`data/locations.json`), elk met bron-URL's, datum en betrouwbaarheid:
  1. Prostitutiezone, Praediniussingel, Groningen – laatst gezien in de nacht van 26 op 27 juli 1995.
  2. Winschoterdiep bij Zuidbroek – romp gevonden op 31 juli 1995.
  3. Peizerdiep bij Roderwolde – ledematen in een sporttas gevonden op 3 augustus 1995.
- Hemelsbrede afstanden en vooraf berekende rijroutes tussen de punten (OSRM), en een tijdlijn 26 juli t/m 3 augustus 1995.
- Instelbare cirkels van 5/10/20/30 km rond elk punt.
- Aparte laag "Overige onopgeloste zaken regio, jaren '90" (`data/related-cases.json`): alleen plaats, jaar, bronlink en de zin "Geen bewezen verband".
- Optionele PDOK Top10NL-lagen (waterlopen, wegen) en een legenda "bevestigd" vs. "niet bevestigd".
- Knop "Heb je informatie?" naar <https://www.politie.nl/bont>.

## Harde regels (ook voor bijdragers)

- Geen namen van verdachten, personen van interesse of bekenden – niet in code, data, commits of README.
- Geen "waarschijnlijke locatie" van het hoofd of een kansberekening die dat suggereert.
- Geen scraping van gesloten bronnen en geen persoonsgegevens (AVG).
- Alleen bronnen die publiek bereikbaar zijn (politie.nl, OM, grote media). Elk nieuw datapunt heeft een bron-URL.
- Respectvolle toon; het slachtoffer is geen sensatie.
- `npm run check` dwingt een deel hiervan af (verplichte velden, https-bronnen, alleen plaats/jaar/bron bij overige zaken, verboden termen).

## Over de data (eerlijk)

| Punt | Positie | Opmerking |
| --- | --- | --- |
| Praediniussingel | straatmidden (OSM), straal 300 m | De straat staat in het Opsporing Verzocht-dossier; het politiebericht noemt alleen "prostitutiezone". Het tijdstip (vroege ochtend) is in de geraadpleegde bronnen **niet** vermeld; alleen "nacht van 26 op 27 juli". |
| Winschoterdiep | ruwe positie bij Zuidbroek, straal 1,5 km | Exacte vindplek niet gepubliceerd. |
| Peizerdiep | dorpscentrum Roderwolde, straal 2 km | Alleen "bij een fietsbrug over het Peizerdiep" is gepubliceerd; de brug is niet vastgesteld. |

Alle coördinaten zijn **ongeveer** en gemarkeerd als `approximate: true` met `radiusM`. Pas ze aan in `data/locations.json` als een officiële bron preciezer is.

De overige zaken zijn overgenomen uit politie-coldcasekalenders (2017/2018) en NOS; hun status ("nog onopgelost") is **niet opnieuw gecontroleerd** en kan achterhaald zijn. Controleer vóór uitbreiden altijd de actuele bron.

## Installatie

Vereist: Node.js 20 of hoger.

```bash
git clone <jouw-fork-url>
cd <repo>
npm install
cp .env.example .env   # optioneel; er zijn geen API-keys nodig
npm run dev            # http://localhost:5173
```

Scripts:

| Commando | Doel |
| --- | --- |
| `npm run dev` | ontwikkelserver |
| `npm run check` | valideert `data/*.json` |
| `npm run typecheck` | TypeScript strict |
| `npm run build` | check + typecheck + productiebuild in `dist/` |
| `npm run preview` | productiebuild lokaal bekijken |
| `npm run routes` | rijroutes opnieuw berekenen via OSRM en wegschrijven naar `data/routes.json` |

## Deploy naar GitHub Pages

1. Zet de repo op GitHub.
2. Ga naar **Settings → Pages → Build and deployment → Source: GitHub Actions**.
3. Push naar `main`. De workflow `.github/workflows/deploy.yml` bouwt met `VITE_BASE=/<repo-naam>/` en publiceert `dist/`.
4. Eigen domein of user-site? Zet `VITE_BASE=/` in de workflow.

Handmatig: `VITE_BASE=/<repo-naam>/ npm run build` en publiceer de map `dist/`.

## Structuur

```
data/locations.json        drie bevestigde punten (bron, datum, betrouwbaarheid)
data/related-cases.json    overige onopgeloste zaken (plaats, jaar, bron)
data/routes.json           vooraf berekende OSRM-routes (gegenereerd)
scripts/compute-routes.mjs routes opnieuw berekenen
scripts/validate-data.mjs  datavalidatie en harde regels
src/                       Vite + vanilla TypeScript (strict), Leaflet
.github/workflows/         GitHub Pages deploy
```

## Techniek en bronnen

- Vite 8, TypeScript (strict), Leaflet 1.9, OpenStreetMap-tiles (let op het [tile usage policy](https://operations.osmfoundation.org/policies/tiles/): niet geschikt voor zwaar verkeer; gebruik dan een eigen tileprovider).
- PDOK Top10NL WMS (Kadaster), rijroutes via de publieke OSRM-demoserver (alleen bij het genereren, niet in de browser).
- Geen backend, geen tracking, geen API-keys.

## Licentie

MIT, zie [LICENSE](LICENSE). Kaartdata © OpenStreetMap-bijdragers (ODbL); PDOK-data volgens hun gebruiksvoorwaarden.
