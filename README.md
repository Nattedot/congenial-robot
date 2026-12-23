# Coldcase-kaarten

Open-source, statische webtool die de **openbaar gepubliceerde feiten** van een coldcase op een kaart zet. Elke zaak heeft een eigen pagina:

| Zaak | Pagina | Data |
| --- | --- | --- |
| Antoinette Bont, Groningen 1995 | `/` | `data/` |
| Petertje Oort, Purmerend 1982 | `/oort/` | `data/oort/` |

Doel: overzicht en context voor geïnteresseerden.

> **Disclaimer.** Dit is een onafhankelijk project. Het is **niet** van de politie of het OM en **geen opsporingstool**. Wie iets vindt of weet, raakt niets aan en belt de politie: **0800-6070** (Opsporingstiplijn), of **112** bij spoed. Officieel dossier zaak Bont: <https://www.politie.nl/bont>. Tips over andere coldcases: <https://www.politie.nl/informatie/ik-heb-een-tip-over-een-cold-case.html>.

## Zaak Antoinette Bont

- Drie punten uit het openbare dossier (`data/locations.json`), elk met bron-URL's, datum en betrouwbaarheid:
  1. Prostitutiezone, Praediniussingel, Groningen – laatst gezien in de nacht van 26 op 27 juli 1995.
  2. Winschoterdiep bij Zuidbroek – romp gevonden op 31 juli 1995.
  3. Peizerdiep bij Roderwolde – ledematen in een sporttas gevonden op 3 augustus 1995.
- Hemelsbrede afstanden en vooraf berekende rijroutes tussen de punten (OSRM), en een tijdlijn 26 juli t/m 3 augustus 1995.
- Instelbare cirkels van 5/10/20/30 km rond elk punt.
- Aparte laag "Overige onopgeloste zaken regio, jaren '90" (`data/related-cases.json`): alleen plaats, jaar, bronlink en de zin "Geen bewezen verband".
- Optionele PDOK Top10NL-lagen (waterlopen, wegen) en een legenda "bevestigd" vs. "niet bevestigd".
- Knop "Heb je informatie?" naar <https://www.politie.nl/bont>.

## Zaak Petertje Oort

- Drie punten (`data/oort/locations.json`):
  1. Boeierstraat, wijk Wheermolen – vertrek op zondag 15 augustus 1982.
  2. Wijk Overwhere – bestemming; vermissing gemeld rond 02.00 uur.
  3. Purmerringvaart nabij de Kwadijkerbrug – gevonden op maandag 16 augustus 1982, rond 15.00 uur.
- Cirkels van 0,5/1/2/5 km en indicatieve **wandel**routes. Welke route het slachtoffer liep, is niet bekend.
- Er is geen politie.nl-pagina over deze zaak gevonden; de feiten komen uit regionale media (RTV Purmerend, Groot-Waterland).
- Bewust weggelaten: de straat van de ouderlijke woning, details over het letsel, en niet-bevestigde of weerlegde getuigenverklaringen.
- Geen laag met overige zaken: er zijn geen gecontroleerde zaken uit deze regio en periode.

## Een zaak toevoegen

1. Maak `data/<zaak>/locations.json` en voeg de zaak toe aan `CASES` in `scripts/validate-data.mjs` en `scripts/compute-routes.mjs`.
2. Draai `npm run routes -- <zaak>`.
3. Maak `src/<zaak>.ts` en `<zaak>/index.html` (kopieer die van `oort`) en voeg de pagina toe aan `input` in `vite.config.ts`.

## Harde regels (ook voor bijdragers)

- Geen namen van verdachten, personen van interesse of bekenden – niet in code, data, commits of README.
- Geen "waarschijnlijke locatie" van het hoofd of een kansberekening die dat suggereert.
- Geen scraping van gesloten bronnen en geen persoonsgegevens (AVG).
- Alleen bronnen die publiek bereikbaar zijn (politie.nl, OM, grote media). Elk nieuw datapunt heeft een bron-URL.
- Respectvolle toon; het slachtoffer is geen sensatie.
- `npm run check` dwingt een deel hiervan af (verplichte velden, https-bronnen, alleen plaats/jaar/bron bij overige zaken, verboden termen).

## Over de data van de zaak Bont

| Punt | Positie | Opmerking |
| --- | --- | --- |
| Praediniussingel | straatmidden (OSM), straal 300 m | De straat staat in het Opsporing Verzocht-dossier; het politiebericht noemt alleen "prostitutiezone". Het tijdstip (vroege ochtend) is in de geraadpleegde bronnen **niet** vermeld; alleen "nacht van 26 op 27 juli". |
| Winschoterdiep | ruwe positie bij Zuidbroek, straal 1,5 km | Exacte vindplek niet gepubliceerd. |
| Peizerdiep | deel van het water het dichtst bij Roderwolde, straal 2 km | Alleen "bij een fietsbrug over het Peizerdiep" is gepubliceerd; de brug is niet vastgesteld. |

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
| `npm run routes` | routes van alle zaken opnieuw berekenen via OSRM; één zaak: `npm run routes -- oort` |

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
data/oort/                 zelfde opzet voor de zaak Oort
index.html, oort/          één HTML-pagina per zaak
scripts/compute-routes.mjs routes opnieuw berekenen
scripts/validate-data.mjs  datavalidatie en harde regels
src/                       Vite + vanilla TypeScript (strict), Leaflet
.github/workflows/         GitHub Pages deploy
```

## Techniek en bronnen

- Kaart "De omgeving in 1995/1982": historische topografische kaarten van Topotijdreis, bron: Kadaster. Volgens de licentietekst bij de dienst vrij te gebruiken met bronvermelding. De tegels staan in het Rijksdriehoeksstelsel; `src/historic.ts` rekent om.
- Vite 8, TypeScript (strict), Leaflet 1.9, OpenStreetMap-tiles (let op het [tile usage policy](https://operations.osmfoundation.org/policies/tiles/): niet geschikt voor zwaar verkeer; gebruik dan een eigen tileprovider).
- PDOK Top10NL WMS (Kadaster), routes via de publieke OSRM-servers (rijden: project-osrm.org, lopen: routing.openstreetmap.de) (alleen bij het genereren, niet in de browser).
- Geen backend, geen tracking, geen API-keys.

## Licentie

MIT, zie [LICENSE](LICENSE). Kaartdata © OpenStreetMap-bijdragers (ODbL); PDOK-data volgens hun gebruiksvoorwaarden.
