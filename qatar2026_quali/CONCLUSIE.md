# Qatar GP 2026 kwalificatie: VER vs HAD (snelste Q3-ronde)

Bron: F1-livetiming via OpenF1 (`api.openf1.org`, session_key 11424), verwerkt met FastF1-Telemetry.
FastF1 kon de sessie niet direct laden: `livetiming.formula1.com` geeft HTTP 401 (F1-account vereist)
en `livetiming-mirror.fastf1.dev` geeft 404 voor deze sessie.

Rondetijden kloppen: HAD 1:22.291 (ronde 11), VER 1:22.332 (ronde 11), gelijk aan het OpenF1 Q3-resultaat.

| Sector | VER | HAD | VER − HAD |
|---|---|---|---|
| S1 | 30.371 | 30.392 | −0.021 (VER) |
| S2 | 27.688 | 27.606 | **+0.082 (HAD)** |
| S3 | 24.273 | 24.293 | −0.020 (VER) |

## Waar wint Hadjar
Alles zit in sector 2, in de langzame en middelsnelle bochten:
- T6 (langzaamste bocht): HAD 99 km/h minimumsnelheid tegen VER 94 km/h.
- T7: +0.060 s voor HAD. HAD komt met hogere snelheid aan (~251 tegen ~245 km/h). Het rempunt van VER is hier onzeker (57 m tussen samples door een gat in de feed).
- T9–T10: +0.055 s samen. In T10 HAD 149 tegen 143 km/h minimum, apex ~14 m later.
- Ook T2 (+0.030 s, 174 tegen 172 km/h) en de aanloop naar T4 (+0.044 s op het stuk T2→T4).

## Waar wint Verstappen
De snelle bochten en de wisselingen van richting:
- T5: −0.039 s. VER gaat minimaal naar 21 % gas, HAD naar 5 %.
- T8 (199 tegen 191 km/h) en T11 (241 tegen 230 km/h).
- T14–T15: VER houdt in T14 vol gas, HAD gaat terug naar 41 %. In T15 gaat VER naar 29 % gas, HAD naar 0 %.
- Uitgang T16 en het startrecht: −0.033 s.
- T1: −0.029 s. VER remt ~13 m later, maar dat valt binnen de meetresolutie van ~20 m.

Topsnelheden zijn gelijk (326/326 km/h op het startrecht, 319/319 op het achterrecht, speedtrap 319/318).
Er is dus geen aanwijzing voor een verschil in luchtweerstand of energie-inzet.

## Wat zegt dit over setup en balans (interpretatie, geen setupdata beschikbaar)
VER verliest juist waar mechanische grip en rotatie bij lage snelheid tellen (T2, T6, T7, T10): lagere minimumsnelheid en eerder wachten met gas.
Dat past bij zijn klacht over onderstuur. De auto draait niet in bij lage snelheid.
In de snelle bochten (T5, T8, T11, T14, T15) kan hij juist eerder of langer vol gas geven dan Hadjar. Dat wijst op een stabiele achterkant bij hoge snelheid.
Het lijkt erop dat VER een stabielere maar meer front-limited afstelling reed. Hadjar reed vermoedelijk een beweeglijkere auto: sneller door de langzame bochten, maar hij moet liften in de snelle bochten.
Op Lusail (veel snelle bochten) is dat netto bijna gelijk. Het verschil is 0.05 %.
Het patroon is consistent: in Q3-run 1 was HAD ook 0.042 s sneller (1:22.357 tegen 1:22.399), in Q2 0.091 s.

## Betrouwbaarheid
- Sectortijden zijn officiële timing en het meest betrouwbaar.
- Car data ~3.7 Hz, met gaten tot 0.96 s. Rempunten hebben daardoor ±10–30 m resolutie (kolom `*_rempunt_resolutie_m`); bij T7 voor VER is dat 57 m.
- Delta-trace: de afstand is verankerd op start, S1, S2 en finish. Pieken in remzones (T6, T10, T16) zijn deels uitlijningsruis. Kijk naar het netto verschil per segment, niet naar de piekhoogte.
- Minisectorverschillen < ~0.015 s zijn niet significant.
