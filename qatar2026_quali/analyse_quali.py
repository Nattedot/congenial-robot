"""Qatar GP 2026 kwalificatie: VER vs HAD (Red Bull), snelste Q3-ronde.

Databron
--------
1. Eerst wordt FastF1 geprobeerd (fastf1.get_session(2026, 'Qatar', 'Q').load()).
   Sinds 2026 geeft livetiming.formula1.com zonder F1-account HTTP 401 en de
   FastF1-mirror (livetiming-mirror.fastf1.dev) heeft deze sessie niet (404).
2. Fallback: OpenF1 (api.openf1.org). Dat is dezelfde F1-livetimingfeed
   (car data ~3.7 Hz, positiedata ~4 Hz). De ruwe data wordt in FastF1
   Telemetry-objecten gezet, zodat add_distance(), slice_by_time() en
   merge_channels() van FastF1 zelf gebruikt worden.

fastf1.utils.delta_time bestaat niet meer in FastF1 3.10; de delta wordt hier
op dezelfde manier berekend: tijd-als-functie-van-afstand van beide ronden
interpoleren op een gemeenschappelijk afstandsrooster.

Gebruik: python3 analyse_quali.py   (vanuit de repo-root of deze map)
"""

from __future__ import annotations

import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import fastf1
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.collections import LineCollection  # noqa: E402
from matplotlib.colors import ListedColormap  # noqa: E402
from fastf1.core import Telemetry  # noqa: E402

# ---------------------------------------------------------------- config
YEAR, GP, SESSION = 2026, "Qatar", "Q"
DRIVERS = {"VER": {"color": "#1E41FF"}, "HAD": {"color": "#FF8700"}}
OFFICIAL = {"VER": 82.332, "HAD": 82.291}  # door gebruiker opgegeven Q3-tijden
N_MINISECTORS = 25
OPENF1 = "https://api.openf1.org/v1"

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
CACHE = ROOT / "f1cache"
RAW = HERE / "raw"
OUT = HERE / "output"
for p in (CACHE, RAW, OUT):
    p.mkdir(parents=True, exist_ok=True)


def log(msg: str) -> None:
    print(f"[analyse] {msg}", flush=True)


def fmt_lap(sec: float) -> str:
    m, s = divmod(sec, 60)
    return f"{int(m)}:{s:06.3f}"


# ---------------------------------------------------------------- stap 1: FastF1
def try_fastf1():
    """Probeer de sessie via FastF1. Geeft (session, ok) terug."""
    fastf1.Cache.enable_cache(str(CACHE))
    session = fastf1.get_session(YEAR, GP, SESSION)
    log(f"FastF1 {fastf1.__version__}: {session.event['EventName']} - {session.name}")
    try:
        session.load()
        laps = session.laps  # gooit DataNotLoadedError als timing ontbrak
        if len(laps) == 0:
            raise RuntimeError("lege laps")
        return session, True
    except Exception as exc:  # noqa: BLE001
        log(f"FastF1 kon geen timing/telemetrie laden: {type(exc).__name__}: {exc}")
        return session, False


# ---------------------------------------------------------------- OpenF1 helpers
def openf1(endpoint: str, params: dict, cache_name: str, retries: int = 4):
    path = RAW / cache_name
    if path.exists():
        return json.loads(path.read_text())
    url = f"{OPENF1}/{endpoint}?{urllib.parse.urlencode(params)}"
    last = None
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(url, timeout=120) as r:
                data = json.loads(r.read())
            if isinstance(data, dict) and "detail" in data:
                raise RuntimeError(f"OpenF1 {endpoint}: {data['detail']}")
            path.write_text(json.dumps(data))
            return data
        except urllib.error.HTTPError as exc:
            last = exc
            if exc.code in (401, 403, 404):
                raise RuntimeError(
                    f"HTTP {exc.code} van api.openf1.org voor {endpoint}") from exc
        except (urllib.error.URLError, TimeoutError) as exc:
            last = exc
        time.sleep(2 ** attempt)
    raise RuntimeError(f"Netwerkfout naar api.openf1.org ({endpoint}): {last}")


def find_session_key() -> int:
    sessions = openf1("sessions", {"year": YEAR, "country_name": "Qatar"},
                      "sessions.json")
    q = [s for s in sessions if s["session_name"] == "Qualifying"]
    if not q:
        raise RuntimeError("Geen kwalificatiesessie Qatar 2026 in OpenF1")
    return q[0]["session_key"]


def to_dt(series) -> pd.Series:
    # ns-resolutie: FastF1 rekent met ns-timedeltas; pandas 3 weigert anders
    # verliesgevende casts tussen us en ns
    return (pd.to_datetime(series, format="ISO8601", utc=True)
            .dt.tz_localize(None).dt.as_unit("ns"))


# ---------------------------------------------------------------- data opbouwen
def build_driver(abbr: str, number: int, skey: int, t0: pd.Timestamp | None):
    laps = pd.DataFrame(openf1("laps", {"session_key": skey, "driver_number": number},
                               f"laps_{number}.json"))
    car = pd.DataFrame(openf1("car_data", {"session_key": skey, "driver_number": number},
                              f"car_{number}.json"))
    pos = pd.DataFrame(openf1("location", {"session_key": skey, "driver_number": number},
                              f"loc_{number}.json"))
    laps["date_start"] = to_dt(laps["date_start"])
    for df in (car, pos):
        df["Date"] = to_dt(df["date"])
        df.sort_values("Date", inplace=True)
        df.drop_duplicates("Date", inplace=True)
        df.reset_index(drop=True, inplace=True)
    return laps, car, pos


class _SessionRef:
    """Minimale sessie-referentie: FastF1 Telemetry.slice_by_time() gebruikt
    alleen session.t0_date om SessionTime naar Date om te rekenen."""

    def __init__(self, t0_date: pd.Timestamp):
        self.t0_date = t0_date


def make_telemetry(car: pd.DataFrame, pos: pd.DataFrame, t0: pd.Timestamp):
    ref = _SessionRef(t0)
    ct = Telemetry(pd.DataFrame({
        "Date": car["Date"],
        "SessionTime": car["Date"] - t0,
        "Time": car["Date"] - t0,
        "Speed": car["speed"].astype(float),
        "RPM": car["rpm"].astype(float),
        "nGear": car["n_gear"].astype(int),
        # 104 is in de F1-feed een 'ongeldig/stilstand'-waarde
        "Throttle": car["throttle"].where(car["throttle"] <= 100, np.nan).astype(float),
        "Brake": car["brake"].between(1, 100),
        "Source": "car",
    }), session=ref)
    pt = Telemetry(pd.DataFrame({
        "Date": pos["Date"],
        "SessionTime": pos["Date"] - t0,
        "Time": pos["Date"] - t0,
        "X": pos["x"].astype(float),
        "Y": pos["y"].astype(float),
        "Z": pos["z"].astype(float),
        "Source": "pos",
    }), session=ref)
    return ct, pt


def finish_line_point(pos_by_driver, laps_by_driver):
    """Mediaan-XY op de 'date_start' van alle niet-outlap-ronden = finishlijn."""
    pts = []
    for abbr, laps in laps_by_driver.items():
        pos = pos_by_driver[abbr]
        t = (pos["Date"] - pos["Date"].iloc[0]).dt.total_seconds().to_numpy()
        for _, l in laps[~laps["is_pit_out_lap"] & laps["date_start"].notna()].iterrows():
            ts = (l["date_start"] - pos["Date"].iloc[0]).total_seconds()
            pts.append((np.interp(ts, t, pos["x"]), np.interp(ts, t, pos["y"])))
    pts = np.array(pts)
    return np.median(pts, axis=0)


def refine_lap_start(pos: pd.DataFrame, approx: pd.Timestamp, line_xy, track_dir):
    """Tijdstip waarop de auto de finishlijn passeert, rond de OpenF1-starttijd.

    Projecteert positie op de rijrichting van het rechte stuk en zoekt de
    nuldoorgang (lineaire interpolatie tussen samples).
    """
    win = pos[(pos["Date"] > approx - pd.Timedelta(seconds=3)) &
              (pos["Date"] < approx + pd.Timedelta(seconds=3))]
    s = (win[["x", "y"]].to_numpy() - line_xy) @ track_dir
    t = (win["Date"] - approx).dt.total_seconds().to_numpy()
    idx = np.where((s[:-1] < 0) & (s[1:] >= 0))[0]
    if len(idx) == 0:
        return approx, None
    i = idx[np.argmin(np.abs(t[idx]))]
    tc = t[i] + (0 - s[i]) * (t[i + 1] - t[i]) / (s[i + 1] - s[i])
    return approx + pd.Timedelta(seconds=float(tc)), float(tc)


# ---------------------------------------------------------------- analyse
def main() -> int:
    session, ff1_ok = try_fastf1()
    circuit_info = None
    if ff1_ok:
        log("FastF1 heeft data; deze route is in deze omgeving niet getest.")
    # Bochtinformatie: session.get_circuit_info() vereist geladen sessie-info;
    # die ontbreekt (401). Dezelfde bron (MultiViewer API) via fastf1.mvapi.
    try:
        circuit_info = session.get_circuit_info()
    except Exception as exc:  # noqa: BLE001
        log(f"session.get_circuit_info() faalt ({type(exc).__name__}); "
            "fallback fastf1.mvapi.get_circuit_info(circuit_key=150)")
        from fastf1 import mvapi
        circuit_info = mvapi.get_circuit_info(year=YEAR, circuit_key=150)
    if circuit_info is None:
        log("Geen bochtinformatie beschikbaar; bochtnummers worden weggelaten.")

    skey = find_session_key()
    drivers = pd.DataFrame(openf1("drivers", {"session_key": skey}, "drivers.json"))
    result = pd.DataFrame(openf1("session_result", {"session_key": skey}, "result.json"))
    numbers = {a: int(drivers.loc[drivers["name_acronym"] == a, "driver_number"].iloc[0])
               for a in DRIVERS}
    log(f"OpenF1 session_key={skey}, nummers: {numbers}")

    raw = {}
    for abbr, num in numbers.items():
        raw[abbr] = build_driver(abbr, num, skey, None)
    t0 = min(raw[a][1]["Date"].iloc[0] for a in raw)

    # Q3-begin: officiële Q3-tijd staat in session_result.duration[2];
    # snelste ronde = ronde waarvan lap_duration gelijk is aan die Q3-tijd,
    # gecontroleerd dat het in het laatste sessiedeel ligt.
    laps_by, pos_by, tel = {}, {}, {}
    for abbr, num in numbers.items():
        laps, car, pos = raw[abbr]
        laps_by[abbr], pos_by[abbr] = laps, pos
        tel[abbr] = make_telemetry(car, pos, t0)

    line_xy = finish_line_point(pos_by, laps_by)
    # rijrichting op het rechte stuk: uit 2 samples rond de finish van HAD
    hp = pos_by["HAD"]
    d = np.linalg.norm(hp[["x", "y"]].to_numpy() - line_xy, axis=1)
    i = int(np.argmin(d))
    vec = hp[["x", "y"]].to_numpy()[min(i + 2, len(hp) - 1)] - hp[["x", "y"]].to_numpy()[max(i - 2, 0)]
    track_dir = vec / np.linalg.norm(vec)

    sel = {}
    report = []
    for abbr in DRIVERS:
        laps = laps_by[abbr]
        res = result[result["driver_number"] == numbers[abbr]].iloc[0]
        q3_official_api = res["duration"][2]
        timed = laps[laps["lap_duration"].notna()]
        # Q3 = laatste blok na een pauze; bepaal via de pauzes tussen ronden
        st = laps.sort_values("date_start").reset_index(drop=True)
        ends = st["date_start"] + pd.to_timedelta(st["lap_duration"].fillna(0), unit="s")
        pauses = (st["date_start"].shift(-1) - ends).dt.total_seconds()
        # outlaps met lange voorafgaande pauze in de pits = run-starts;
        # Q-delen: de lap_duration van een 'outlap' omvat de garagetijd,
        # dus sessiedelen herkennen we aan de grote garagepauzes (>400 s)
        big = st[st["is_pit_out_lap"] & (st["lap_duration"].fillna(9999) > 400)]
        q3_start = big["date_start"].iloc[-1] if len(big) >= 2 else st["date_start"].iloc[0]
        # NB: na de 2e grote pauze (Q2->Q3) komt in Q3 nog een outlap met korte pauze
        # (tweede run). Alle ronden vanaf het laatste blok >400 s zijn Q3.
        q3 = timed[(timed["date_start"] >= q3_start) & (timed["lap_duration"] < 100)]
        fastest = q3.loc[q3["lap_duration"].idxmin()]
        lt = float(fastest["lap_duration"])
        ok = abs(lt - OFFICIAL[abbr]) < 0.0005 and abs(lt - q3_official_api) < 0.0005
        report.append(
            f"{abbr}: snelste Q3-ronde = ronde {int(fastest['lap_number'])}, "
            f"{fmt_lap(lt)} (opgegeven {fmt_lap(OFFICIAL[abbr])}, OpenF1 Q3-resultaat "
            f"{fmt_lap(q3_official_api)}) -> {'KLOPT' if ok else 'WIJKT AF'}")
        start_ref, corr = refine_lap_start(pos_by[abbr], fastest["date_start"], line_xy, track_dir)
        report.append(f"   starttijd OpenF1 {fastest['date_start'].time()} -> finishlijnpassage "
                      f"{start_ref.time()} (correctie {corr*1000 if corr is not None else float('nan'):+.0f} ms)")
        end_ref, corr_end = refine_lap_start(
            pos_by[abbr], start_ref + pd.Timedelta(seconds=lt), line_xy, track_dir)
        report.append(f"   controle: finishlijnpassage einde ronde ligt "
                      f"{corr_end*1000 if corr_end is not None else float('nan'):+.0f} ms "
                      "van start + officiële rondetijd")
        sel[abbr] = dict(lap=fastest, laptime=lt, start=start_ref,
                         end=start_ref + pd.Timedelta(seconds=lt), ok=ok)
    for r in report:
        log(r)

    # ------------------------------------------------ telemetrie per ronde
    lapdata = {}
    for abbr, s in sel.items():
        ct, pt = tel[abbr]
        ts, te = s["start"] - t0, s["end"] - t0
        cl = ct.slice_by_time(ts, te, pad=1, pad_side="both", interpolate_edges=True)
        pl = pt.slice_by_time(ts, te, pad=1, pad_side="both", interpolate_edges=True)
        merged = cl.merge_channels(pl, frequency="original")
        merged = merged[(merged["SessionTime"] >= ts) & (merged["SessionTime"] <= te)]
        merged = merged.reset_index(drop=True)
        merged["Time"] = merged["SessionTime"] - ts
        merged = Telemetry(merged, session=ct.session).add_distance()
        lapdata[abbr] = merged
        log(f"{abbr}: {len(merged)} samples, geïntegreerde afstand "
            f"{merged['Distance'].iloc[-1]:.1f} m, Time eind "
            f"{merged['Time'].iloc[-1].total_seconds():.3f} s")

    # Afstandsverankering. Speed-integratie op ~3.7 Hz drift een paar meter per
    # ronde; in remzones geeft 1 m fout al 10-40 ms delta. Daarom wordt de
    # afstand van elke coureur piecewise-lineair geschaald op vier ankers die
    # uit de officiële timing komen: start, S1-lijn, S2-lijn, finish (moment
    # = som van de sectortijden). Zo valt de delta op de sectorlijnen exact
    # samen met de officiële sectorverschillen.
    anchors_raw = {}
    for a in lapdata:
        lp, df = sel[a]["lap"], lapdata[a]
        tt = df["Time"].dt.total_seconds().to_numpy()
        s1 = float(lp["duration_sector_1"])
        s2 = s1 + float(lp["duration_sector_2"])
        anchors_raw[a] = [0.0, float(np.interp(s1, tt, df["Distance"])),
                          float(np.interp(s2, tt, df["Distance"])),
                          float(df["Distance"].iloc[-1])]
    common = np.mean([anchors_raw[a] for a in lapdata], axis=0)
    L = float(common[-1])
    sector_d = [float(common[1]), float(common[2])]
    for a in lapdata:
        lapdata[a]["Dist"] = np.interp(lapdata[a]["Distance"], anchors_raw[a], common)
        seg_scale = np.diff(common) / np.diff(anchors_raw[a])
        log(f"{a}: afstandsankers ruw {np.round(anchors_raw[a], 1).tolist()} m, "
            f"schaal per sector {np.round((seg_scale - 1) * 100, 2).tolist()} %")
    log(f"Gemeenschappelijke rondelengte voor vergelijking: {L:.1f} m "
        "(officieel Lusail: 5419 m; verschil komt van speed-integratie)")
    log(f"Sectorgrenzen (m): S1/S2 {sector_d[0]:.0f}, S2/S3 {sector_d[1]:.0f}")

    # alleen echte car-samples (geen ingevoegde positie-/interpolatie-samples)
    # voor snelheid/gas/rem/versnelling: anders lijkt de resolutie beter dan hij is
    lapcar = {a: lapdata[a][lapdata[a]["Source"] == "car"].reset_index(drop=True)
              for a in lapdata}
    for a in lapcar:
        log(f"{a}: Source-telling {lapdata[a]['Source'].value_counts().to_dict()}")

    grid = np.arange(0, L, 1.0)

    def t_of_d(a):
        df = lapdata[a]
        return np.interp(grid, df["Dist"], df["Time"].dt.total_seconds())

    delta = t_of_d("VER") - t_of_d("HAD")  # >0: VER langzamer

    # bochtafstanden: dichtstbijzijnde punt op HAD's ronde
    corners = None
    if circuit_info is not None:
        ref = lapdata["HAD"]
        corners = circuit_info.corners.copy()
        xy = ref[["X", "Y"]].to_numpy()
        corners["Dist"] = [float(ref["Dist"].iloc[np.argmin(np.hypot(*(xy - [cx, cy]).T))])
                           for cx, cy in corners[["X", "Y"]].to_numpy()]
        corners = corners.sort_values("Dist").reset_index(drop=True)
        corners["Name"] = corners["Number"].astype(str) + corners["Letter"].fillna("").astype(str)

    # ------------------------------------------------ PNG 1: telemetrie
    plt.style.use("dark_background")
    fig, axes = plt.subplots(5, 1, figsize=(16, 15), sharex=True,
                             gridspec_kw={"height_ratios": [3.2, 1.6, 1.4, 0.8, 1.2]})
    for a, c in DRIVERS.items():
        df = lapcar[a]
        lab = f"{a} {fmt_lap(sel[a]['laptime'])}"
        axes[0].plot(df["Dist"], df["Speed"], color=c["color"], lw=1.6, label=lab)
        axes[2].plot(df["Dist"], df["Throttle"], color=c["color"], lw=1.3)
        axes[4].step(df["Dist"], df["nGear"], where="post", color=c["color"], lw=1.3)
    # rem: aan/uit als twee banden
    for k, (a, c) in enumerate(DRIVERS.items()):
        df = lapcar[a]
        b = df["Brake"].astype(bool).to_numpy()
        axes[3].fill_between(df["Dist"], k, k + 0.8, where=b, step="post",
                             color=c["color"], lw=0)
    axes[3].set_yticks([0.4, 1.4], list(DRIVERS))
    axes[3].set_ylim(-0.1, 1.9)
    axes[1].plot(grid, delta, color="white", lw=1.4)
    axes[1].axhline(0, color="grey", lw=0.8)
    axes[1].fill_between(grid, delta, 0, where=delta > 0, color=DRIVERS["HAD"]["color"],
                         alpha=0.35, label="HAD sneller (VER verliest)")
    axes[1].fill_between(grid, delta, 0, where=delta < 0, color=DRIVERS["VER"]["color"],
                         alpha=0.45, label="VER sneller")
    axes[1].legend(loc="upper left", fontsize=8, framealpha=0.3)

    ymin = min(lapcar[a]["Speed"].min() for a in lapcar)
    ymax = max(lapcar[a]["Speed"].max() for a in lapcar)
    axes[0].set_ylim(ymin - 35, ymax + 15)
    if corners is not None:
        for _, cr in corners.iterrows():
            for ax in axes:
                ax.axvline(cr["Dist"], color="grey", ls=":", lw=0.6, alpha=0.6)
            axes[0].text(cr["Dist"], ymin - 30, cr["Name"], ha="center", va="bottom",
                         fontsize=9, color="white")
    for sd in sector_d:
        for ax in axes:
            ax.axvline(sd, color="#9be36b", ls="--", lw=0.9, alpha=0.8)
    axes[0].text(sector_d[0], ymax + 8, " S1|S2", color="#9be36b", fontsize=8)
    axes[0].text(sector_d[1], ymax + 8, " S2|S3", color="#9be36b", fontsize=8)

    axes[0].set_ylabel("Snelheid (km/h)")
    axes[1].set_ylabel("Delta VER t.o.v.\nHAD (s)")
    axes[2].set_ylabel("Gas (%)")
    axes[3].set_ylabel("Rem")
    axes[4].set_ylabel("Versnelling")
    axes[4].set_xlabel("Afstand (m)")
    axes[0].legend(loc="lower right")
    for ax in axes:
        ax.grid(alpha=0.15)
    fig.suptitle(f"Qatar GP 2026 kwalificatie - snelste Q3-ronde VER vs HAD "
                 f"(delta eind {delta[-1]:+.3f} s)\nData: F1-livetiming via OpenF1, "
                 "verwerkt met FastF1 Telemetry; car data ~3.7 Hz", fontsize=13)
    fig.tight_layout()
    f1png = OUT / "qatar2026_Q3_VER_vs_HAD_telemetrie.png"
    fig.savefig(f1png, dpi=130)
    plt.close(fig)
    log(f"opgeslagen: {f1png}")

    # ------------------------------------------------ tabel per bocht
    def at(a, d, col):
        df = lapcar[a]
        return float(np.interp(d, df["Dist"], df[col].astype(float)))

    def delta_at(d):
        return float(np.interp(d, grid, delta))

    rows = []
    if corners is not None:
        cd = corners["Dist"].to_numpy()
        bounds = [0.0] + [(cd[i] + cd[i + 1]) / 2 for i in range(len(cd) - 1)] + [L]
        for i, cr in corners.iterrows():
            lo, hi = bounds[i], bounds[i + 1]
            row = {"Bocht": cr["Name"], "Afstand_apex_m": round(cr["Dist"]),
                   "Segment_van_m": round(lo), "Segment_tot_m": round(hi)}
            for a in DRIVERS:
                df = lapcar[a]
                seg = df[(df["Dist"] >= lo) & (df["Dist"] <= hi)]
                imin = seg["Speed"].idxmin()
                row[f"{a}_min_kmh"] = int(round(seg.loc[imin, "Speed"]))
                row[f"{a}_min_op_m"] = round(seg.loc[imin, "Dist"])
                # rempunt: eerste rem-sample in de aanloop naar het minimum
                pre = df[(df["Dist"] >= lo - 0) & (df["Dist"] <= seg.loc[imin, "Dist"])]
                br = pre[pre["Brake"].astype(bool)]
                if len(br):
                    k0 = br.index[0]
                    row[f"{a}_rempunt_m"] = round(br["Dist"].iloc[0])
                    # afstand tot vorige sample = onzekerheid van het rempunt
                    row[f"{a}_rempunt_resolutie_m"] = (
                        round(df.loc[k0, "Dist"] - df.loc[k0 - 1, "Dist"]) if k0 > 0 else None)
                else:
                    row[f"{a}_rempunt_m"] = None
                    row[f"{a}_rempunt_resolutie_m"] = None
                row[f"{a}_min_gas_pct"] = (int(round(seg["Throttle"].min()))
                                           if seg["Throttle"].notna().any() else None)
                row[f"{a}_min_versn"] = int(seg["nGear"].min())
            d_gain = delta_at(hi) - delta_at(lo)  # >0: VER verliest in dit segment
            row["Delta_segment_s"] = round(d_gain, 3)
            row["Sneller"] = "HAD" if d_gain > 0.0005 else ("VER" if d_gain < -0.0005 else "gelijk")
            rows.append(row)
    corner_df = pd.DataFrame(rows)

    # rechte stukken: aaneengesloten vol-gas-stukken (>=98 %) van >=300 m bij beide
    def full_runs(a):
        df = lapcar[a]
        m = (df["Throttle"] >= 98).to_numpy()
        runs, start = [], None
        for k, v in enumerate(m):
            if v and start is None:
                start = k
            if (not v or k == len(m) - 1) and start is not None:
                endk = k if v else k - 1
                d0, d1 = df["Dist"].iloc[start], df["Dist"].iloc[endk]
                if d1 - d0 >= 300:
                    runs.append((d0, d1))
                start = None
        return runs

    runs = []
    for d0, d1 in full_runs("HAD"):
        for e0, e1 in full_runs("VER"):
            lo, hi = max(d0, e0), min(d1, e1)
            if hi - lo >= 250:
                runs.append((lo, hi))
    # samenvoegen van het rechte stuk dat over de finish loopt
    straight_rows = []
    for lo, hi in runs:
        name = "Recht"
        if corners is not None:
            before = corners[corners["Dist"] <= lo]
            after = corners[corners["Dist"] >= hi]
            name = (f"T{before['Name'].iloc[-1] if len(before) else corners['Name'].iloc[-1]}"
                    f" -> T{after['Name'].iloc[0] if len(after) else corners['Name'].iloc[0]}")
        r = {"Recht_stuk": name, "Van_m": round(lo), "Tot_m": round(hi)}
        for a in DRIVERS:
            df = lapcar[a]
            seg = df[(df["Dist"] >= lo - 50) & (df["Dist"] <= hi + 150)]
            imax = seg["Speed"].idxmax()
            r[f"{a}_top_kmh"] = int(round(seg.loc[imax, "Speed"]))
            r[f"{a}_top_op_m"] = round(seg.loc[imax, "Dist"])
            r[f"{a}_eind_kmh"] = int(round(at(a, hi, "Speed")))
        dg = delta_at(hi) - delta_at(lo)
        r["Delta_segment_s"] = round(dg, 3)
        r["Sneller"] = "HAD" if dg > 0.0005 else ("VER" if dg < -0.0005 else "gelijk")
        straight_rows.append(r)
    # het startrecht loopt over de finish: samenvoegen tot één rij
    wrap = [r for r in straight_rows if r["Van_m"] <= 60 or r["Tot_m"] >= round(L) - 60]
    if len(wrap) == 2:
        first, last = sorted(wrap, key=lambda r: r["Van_m"])
        merged_r = {"Recht_stuk": "Start/finish (T16 -> T1)",
                    "Van_m": last["Van_m"], "Tot_m": first["Tot_m"]}
        for a in DRIVERS:
            top_first = first[f"{a}_top_kmh"] >= last[f"{a}_top_kmh"]
            merged_r[f"{a}_top_kmh"] = max(first[f"{a}_top_kmh"], last[f"{a}_top_kmh"])
            merged_r[f"{a}_top_op_m"] = (first if top_first else last)[f"{a}_top_op_m"]
            merged_r[f"{a}_eind_kmh"] = first[f"{a}_eind_kmh"]
        dg = first["Delta_segment_s"] + last["Delta_segment_s"]
        merged_r["Delta_segment_s"] = round(dg, 3)
        merged_r["Sneller"] = "HAD" if dg > 0.0005 else ("VER" if dg < -0.0005 else "gelijk")
        straight_rows = [r for r in straight_rows if r not in wrap] + [merged_r]
        straight_rows.sort(key=lambda r: r["Tot_m"])
    straight_df = pd.DataFrame(straight_rows)

    # sectoren
    sec_rows = []
    sb = [0.0] + sector_d + [L]
    for k in range(3):
        r = {"Sector": f"S{k+1}", "Van_m": round(sb[k]), "Tot_m": round(sb[k + 1])}
        for a in DRIVERS:
            lp = sel[a]["lap"]
            r[f"{a}_tijd_s"] = float(lp[f"duration_sector_{k+1}"])
            df = lapcar[a]
            seg = df[(df["Dist"] >= sb[k]) & (df["Dist"] <= sb[k + 1])]
            r[f"{a}_min_kmh"] = int(round(seg["Speed"].min()))
            r[f"{a}_top_kmh"] = int(round(seg["Speed"].max()))
        r["Verschil_VER_min_HAD_s"] = round(r["VER_tijd_s"] - r["HAD_tijd_s"], 3)
        r["Sneller"] = "HAD" if r["Verschil_VER_min_HAD_s"] > 0 else (
            "VER" if r["Verschil_VER_min_HAD_s"] < 0 else "gelijk")
        sec_rows.append(r)
    sector_df = pd.DataFrame(sec_rows)
    speeds = {a: {k: int(sel[a]["lap"][k]) for k in ("i1_speed", "i2_speed", "st_speed")}
              for a in DRIVERS}

    # CSV: bochten (+ rechte stukken en sectoren als aparte CSV's)
    corner_csv = OUT / "qatar2026_Q3_VER_vs_HAD_bochten.csv"
    corner_df.to_csv(corner_csv, index=False)
    straight_df.to_csv(OUT / "qatar2026_Q3_VER_vs_HAD_rechte_stukken.csv", index=False)
    sector_df.to_csv(OUT / "qatar2026_Q3_VER_vs_HAD_sectoren.csv", index=False)

    # ------------------------------------------------ PNG 2: minisectoren
    edges = np.linspace(0, L, N_MINISECTORS + 1)
    tv, th = t_of_d("VER"), t_of_d("HAD")
    ms_rows = []
    for k in range(N_MINISECTORS):
        a_, b_ = edges[k], edges[k + 1]
        dv = np.interp(b_, grid, tv) - np.interp(a_, grid, tv) if b_ < grid[-1] else \
            sel["VER"]["laptime"] - np.interp(a_, grid, tv)
        dh = np.interp(b_, grid, th) - np.interp(a_, grid, th) if b_ < grid[-1] else \
            sel["HAD"]["laptime"] - np.interp(a_, grid, th)
        ms_rows.append({"Minisector": k + 1, "Van_m": round(a_), "Tot_m": round(b_),
                        "VER_s": round(dv, 3), "HAD_s": round(dh, 3),
                        "VER_min_HAD_s": round(dv - dh, 3),
                        "Sneller": "VER" if dv < dh else "HAD"})
    ms_df = pd.DataFrame(ms_rows)
    ms_df.to_csv(OUT / "qatar2026_Q3_VER_vs_HAD_minisectoren.csv", index=False)

    ref = lapdata["HAD"]
    x, y = ref["X"].to_numpy(), ref["Y"].to_numpy()
    rot = float(circuit_info.rotation) if circuit_info is not None else 0.0
    ang = np.deg2rad(rot)
    R = np.array([[np.cos(ang), -np.sin(ang)], [np.sin(ang), np.cos(ang)]])
    xy = np.column_stack([x, y]) @ R.T
    seg_idx = np.clip(np.searchsorted(edges, ref["Dist"].to_numpy(), side="right") - 1,
                      0, N_MINISECTORS - 1)
    fastest_is_ver = (ms_df["Sneller"] == "VER").to_numpy()
    colors_val = fastest_is_ver[seg_idx].astype(int)
    pts = xy.reshape(-1, 1, 2)
    segs = np.concatenate([pts[:-1], pts[1:]], axis=1)
    cmap = ListedColormap([DRIVERS["HAD"]["color"], DRIVERS["VER"]["color"]])
    lc = LineCollection(segs, cmap=cmap, norm=plt.Normalize(0, 1), linewidth=6)
    lc.set_array(colors_val[:-1])

    fig, ax = plt.subplots(figsize=(11, 11))
    ax.plot(xy[:, 0], xy[:, 1], color="#333333", lw=12, zorder=0)
    ax.add_collection(lc)
    # minisector-nummers en grenzen
    for k in range(N_MINISECTORS):
        mid = (edges[k] + edges[k + 1]) / 2
        j = int(np.argmin(np.abs(ref["Dist"].to_numpy() - mid)))
        ax.text(xy[j, 0], xy[j, 1], str(k + 1), fontsize=7, color="white",
                ha="center", va="center", zorder=5,
                bbox=dict(boxstyle="circle,pad=0.15", fc="black", ec="none", alpha=0.7))
    if corners is not None:
        cxy = corners[["X", "Y"]].to_numpy() @ R.T
        cen = xy.mean(axis=0)
        for (cx, cy), name in zip(cxy, corners["Name"]):
            v = np.array([cx, cy]) - cen
            v = v / (np.linalg.norm(v) + 1e-9) * 450
            ax.text(cx + v[0], cy + v[1], f"T{name}", color="#bbbbbb", fontsize=9,
                    ha="center", va="center")
    ax.plot(*xy[0], marker="s", color="white", ms=8, zorder=6)
    n_ver = int(fastest_is_ver.sum())
    ax.set_title(f"Qatar GP 2026 Q3 - snelste coureur per minisector ({N_MINISECTORS})\n"
                 f"VER sneller in {n_ver}, HAD sneller in {N_MINISECTORS - n_ver} "
                 f"minisectoren - wit vierkant = start/finish", fontsize=13)
    from matplotlib.lines import Line2D
    ax.legend(handles=[Line2D([0], [0], color=DRIVERS["VER"]["color"], lw=6,
                              label=f"VER {fmt_lap(sel['VER']['laptime'])}"),
                       Line2D([0], [0], color=DRIVERS["HAD"]["color"], lw=6,
                              label=f"HAD {fmt_lap(sel['HAD']['laptime'])}")],
              loc="center", bbox_to_anchor=(0.55, 0.25), framealpha=0.3, fontsize=12)
    ax.set_aspect("equal")
    ax.axis("off")
    fig.tight_layout()
    f2png = OUT / "qatar2026_Q3_VER_vs_HAD_minisectoren.png"
    fig.savefig(f2png, dpi=130)
    plt.close(fig)
    log(f"opgeslagen: {f2png}")

    # ------------------------------------------------ console-samenvatting
    pd.set_option("display.width", 250)
    pd.set_option("display.max_columns", 30)
    print("\n=== Sectoren ===\n", sector_df.to_string(index=False))
    print("\n=== Snelheidsvallen (OpenF1 i1/i2/speedtrap, km/h) ===\n", speeds)
    print("\n=== Bochten ===\n", corner_df.to_string(index=False))
    print("\n=== Rechte stukken ===\n", straight_df.to_string(index=False))
    print("\n=== Minisectoren ===\n", ms_df.to_string(index=False))
    print(f"\nDelta eind: {delta[-1]:+.3f} s, max VER-achterstand {delta.max():+.3f} s "
          f"op {grid[delta.argmax()]:.0f} m, max VER-voorsprong {delta.min():+.3f} s "
          f"op {grid[delta.argmin()]:.0f} m")
    summary = {"laps": {a: {"lap": int(sel[a]["lap"]["lap_number"]),
                            "time": sel[a]["laptime"], "matches_official": bool(sel[a]["ok"])}
                        for a in sel},
               "lap_length_m": L, "sector_bounds_m": sector_d, "speed_traps": speeds,
               "delta_end_s": float(delta[-1])}
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
