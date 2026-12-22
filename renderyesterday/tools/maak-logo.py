"""Maakt de vectorversies van het RY-logo (variant B, champagne).
De punten zijn nagetrokken van het kleurenblad. Draaien: python3 tools/maak-logo.py"""
from pathlib import Path
UIT = Path(__file__).resolve().parent.parent / "assets" / "merk"
BOX = (40, 30, 1660, 870)

R = "M62 64H535C685 64 775 160 775 285C775 400 715 487 628 520L797 850L525 843L390 558L302 556V835L66 830Z"
GAT = "M301 240H465C503 240 523 270 523 312C523 356 503 385 465 385H301Z"
GAT_IN = "M369 258H465C497 258 513 280 513 312C513 344 497 362 470 362H369Z"
Y = "M762 62H1050L1202 328L1358 61H1647L1325 553L1323 865L1068 858L1069 552Z"

DEFS = """<defs>
<linearGradient id="b" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#866841"/><stop offset=".45" stop-color="#977849"/><stop offset="1" stop-color="#b8935a"/></linearGradient>
<linearGradient id="z" gradientUnits="userSpaceOnUse" x1="600" y1="45" x2="760" y2="520"><stop offset="0" stop-color="#d6d0c6"/><stop offset=".2" stop-color="#f4f1ec"/><stop offset=".38" stop-color="#cfc8bd"/><stop offset=".58" stop-color="#83796f"/><stop offset=".78" stop-color="#c4bcb0"/><stop offset="1" stop-color="#a9a094"/></linearGradient>
<linearGradient id="k" gradientUnits="userSpaceOnUse" x1="600" y1="45" x2="720" y2="527"><stop offset="0" stop-color="#d9d3ca"/><stop offset=".2" stop-color="#fbf9f6"/><stop offset=".42" stop-color="#d3ccc1"/><stop offset=".56" stop-color="#94897c"/><stop offset=".74" stop-color="#d5cec4"/><stop offset="1" stop-color="#e6e1d9"/></linearGradient>
<linearGradient id="g" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#d8d1c7"/><stop offset=".5" stop-color="#8b8073"/><stop offset="1" stop-color="#e6e0d7"/></linearGradient>
<linearGradient id="w" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#fff"/><stop offset="1" stop-color="#e9e5df"/></linearGradient>
</defs>"""

def p(d, fill): return f'<path d="{d}" fill="{fill}" stroke="{fill}" stroke-width="1" stroke-linejoin="round"/>'  # dunne lijn dicht de naden

# zijkanten (diepte), daarna de schuine randen
ZIJ = "".join([
    p("M545 45C720 45 830 160 830 300C830 400 780 482 693 517L655 530L628 520C715 487 775 400 775 285C775 160 685 64 535 64Z", "url(#z)"),
    p("M655 524L693 517L855 842L822 861Z", "#aea599"),
    p("M326 573H371V833L327 851Z", "#6c6458"),
    p("M1071 45H1092L1220 272L1207 290Z", "#cfc9c0"),
    p("M1667 49L1682 48L1365 548L1345 558Z", "#b9b1a5"),
    p("M1345 558L1365 548L1363 862L1343 882Z", "#aba296"),
])
RAND = "".join([
    p("M54 45H545C705 45 798 155 798 295C798 408 745 488 660 527L628 520C715 487 775 400 775 285C775 160 685 64 535 64H62Z", "url(#k)"),
    p("M54 45L62 64L66 830L61 843Z", "#8d8377"),
    p("M61 843L66 830L302 835L327 851Z", "#dcd6cc"),
    p("M302 556L326 573L327 851L302 835Z", "#bdb5a9"),
    p("M302 556L390 558L386 573H326Z", "#d3ccc2"),
    p("M390 558L525 843L518 857L386 573Z", "#c9c2b7"),
    p("M518 857L525 843L797 850L822 861Z", "#ded8cf"),
    p("M628 520L660 527L822 861L797 850Z", "#e4dfd7"),
    p("M747 50L1071 44L1050 62H762Z", "#ddd7ce"),
    p("M747 50L762 62L1069 552L1056 552Z", "#cbc4b9"),
    p("M1056 552H1069L1068 858L1056 872Z", "#857b6f"),
    p("M1056 872L1068 858L1323 865L1343 882Z", "#dcd6cd"),
    p("M1323 865L1325 553L1345 558L1343 882Z", "#c3bbb0"),
    p("M1325 553L1647 61L1682 48L1667 60L1345 558Z", "#dcd7cf"),
    p("M1353 42L1682 48L1647 61H1358Z", "#e3ded6"),
    p("M1050 62L1071 44L1207 290L1202 328Z", "url(#w)"),
    p("M1202 328L1207 290L1220 272L1353 42L1358 61Z", "#978c7f"),
])
BINNEN = "".join([
    f'<path fill-rule="evenodd" d="{GAT}{GAT_IN}" fill="url(#g)"/>',
    p("M325 258H369V362L325 368Z", "#70675a"),
    p("M301 240L325 258V368L301 385Z", "#a59c8f"),
    p("M301 385L325 368L369 362H470L465 385Z", "#e4dfd6"),
])

def svg(inhoud, extra=""):
    x, y, b, h = BOX
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{x} {y} {b} {h}"{extra}>{DEFS}{inhoud}</svg>\n'

UIT.mkdir(parents=True, exist_ok=True)
vlak = f'<path fill-rule="evenodd" d="{R}{GAT}" fill="url(#b)"/><path d="{Y}" fill="url(#b)"/>'
(UIT / "ry.svg").write_text(svg(ZIJ + vlak + RAND + BINNEN))
# grote versie met geborsteld metaal en een zachte lichtval; tools/render.cjs maakt hier een webp van
glans = f"""<filter id="n" x="0" y="0" width="1" height="1"><feTurbulence type="fractalNoise" baseFrequency="0.0025 0.75" numOctaves="3" seed="7"/><feColorMatrix values="0 0 0 0 1  0 0 0 0 .95  0 0 0 0 .84  1.9 0 0 0 -.85"/></filter>
<filter id="d" x="0" y="0" width="1" height="1"><feTurbulence type="fractalNoise" baseFrequency="0.003 0.6" numOctaves="3" seed="21"/><feColorMatrix values="0 0 0 0 .2  0 0 0 0 .13  0 0 0 0 .05  1.9 0 0 0 -.85"/></filter>
<linearGradient id="s" gradientUnits="userSpaceOnUse" x1="150" y1="0" x2="1500" y2="900"><stop offset="0" stop-color="#fff3d8" stop-opacity=".38"/><stop offset=".22" stop-color="#fff3d8" stop-opacity="0"/><stop offset=".42" stop-color="#fff3d8" stop-opacity=".3"/><stop offset=".56" stop-color="#2a1a08" stop-opacity=".2"/><stop offset=".78" stop-color="#fff3d8" stop-opacity=".26"/><stop offset="1" stop-color="#2a1a08" stop-opacity=".16"/></linearGradient>
<clipPath id="c"><path clip-rule="evenodd" d="{R}{GAT}"/><path d="{Y}"/></clipPath>
<g clip-path="url(#c)"><rect x="40" y="30" width="1660" height="870" filter="url(#n)" opacity=".5"/><rect x="40" y="30" width="1660" height="870" filter="url(#d)" opacity=".55"/><rect x="40" y="30" width="1660" height="870" fill="url(#s)"/></g>"""
(UIT / "ry-groot-bron.svg").write_text(svg(ZIJ + vlak + glans + RAND + BINNEN))
