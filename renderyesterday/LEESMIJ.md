# Nieuwe website renderyesterday.com

Statische site in de kleuren van het logo-kleurenblad (gunmetal, champagne, crème, navy, brons, warm zilver).

- **Uploaden naar de webroot:** `index.html`, `privacy.html`, `voorwaarden.html`, `ry.css`, `ry.js`, `fonts/`, `assets/merk/`.
- **Blijft staan op de server:** `assets/video/`, `assets/posters/` en de oude bestanden (`site.css`, `site.js`, `legal.css`, `ry-logo-sm.png`). De filmpjes zitten niet in deze map.
- **Terugzetten:** upload de drie html-bestanden uit `backup-live-2026-12-22/`; alle andere oude bestanden zijn niet overschreven.
- **Logo aanpassen:** `python3 tools/maak-logo.py`, daarna `node tools/render.cjs`.

Lettertype Marcellus: SIL Open Font License.
