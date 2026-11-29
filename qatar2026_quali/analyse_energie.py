#!/usr/bin/env python3
"""Indirecte analyse van energie-inzet (MGU-K deployment / clipping) uit publieke car data.

Er is GEEN publiek kanaal voor batterijlading (SoC) of MGU-K-vermogen; OpenF1 geeft alleen
speed, throttle, brake, rpm, n_gear, drs (~3,7 Hz). Dit script leidt daaruit af:
  - langsversnelling a = dv/dt bij vol gas (>=98%, geen rem) als functie van snelheid,
  - waar de versnelling op de rechte stukken wegvalt ("clipping": de elektrische ondersteuning
    stopt of de MGU-K gaat oogsten terwijl de coureur vol gas blijft).

Dit is een AFLEIDING. Verstoringen: luchtweerstand, slipstream, wind, schakelmomenten, helling
en 1 km/h-afronding van de snelheid (ruis ~ +-1 m/s2). Er is geen enkele manier om hier SoC of
kW uit af te lezen; gebruik het alleen om twee coureurs onderling te vergelijken.

Invoer: raw/car_<nr>.json (OpenF1 car_data van Qatar Q3, door analyse_quali.py opgehaald).
"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

HERE = Path(__file__).resolve().parent
RAW, OUT = HERE / "raw", HERE / "output"
OUT.mkdir(exist_ok=True)
COL = {"VER": "#1E41FF", "HAD": "#FF8700"}
NUM = {"VER": 3, "HAD": 6}
# finishlijnpassage + rondetijd van de snelste Q3-ronde (zie analyse_quali.py, gecorrigeerd met positiedata)
LAP = {"VER": ("2026-11-28 18:59:21.802148", 82.332), "HAD": ("2026-11-28 18:59:30.607537", 82.291)}
LAP_LEN = 5386.7           # m, uit analyse_quali.py (speed-integratie; officieel 5419 m)
SMOOTH = 3                 # samples voor mediane afvlakking (~0,7 s)
FULL = 98                  # % gas dat als vol gas telt


def load(abbr: str) -> pd.DataFrame:
    car = pd.DataFrame(json.load(open(RAW / f"car_{NUM[abbr]}.json")))
    car["t"] = pd.to_datetime(car["date"], format="ISO8601", utc=True).dt.tz_localize(None)
    car = car.sort_values("t").drop_duplicates("t")
    start, dur = pd.Timestamp(LAP[abbr][0]), LAP[abbr][1]
    w = car[(car["t"] >= start) & (car["t"] <= start + pd.Timedelta(seconds=dur))].copy()
    w["time"] = (w["t"] - start).dt.total_seconds()
    w["v"] = w["speed"].astype(float) / 3.6                     # m/s
    w["v_s"] = w["v"].rolling(SMOOTH, center=True, min_periods=1).median()
    w["a"] = np.gradient(w["v_s"].to_numpy(), w["time"].to_numpy())  # m/s2
    d = np.concatenate([[0], np.cumsum(0.5 * (w["v"].to_numpy()[1:] + w["v"].to_numpy()[:-1]) * np.diff(w["time"].to_numpy()))])
    w["dist"] = d / d[-1] * LAP_LEN
    w["thr"] = w["throttle"].where(w["throttle"] <= 100)
    w["brk"] = w["brake"] > 0
    w["full"] = (w["thr"] >= FULL) & ~w["brk"]
    w["kmh"] = w["v_s"] * 3.6
    return w.reset_index(drop=True)


def main() -> None:
    D = {a: load(a) for a in NUM}
    for a, d in D.items():
        print(f"{a}: {len(d)} samples, mediaan dt {d['time'].diff().median():.2f} s, "
              f"{d['full'].sum()} vol-gas-samples")

    # ---- versnelling bij vol gas per snelheidsband
    bins = [(100, 150), (150, 200), (200, 250), (250, 280), (280, 300), (300, 340)]
    rows = []
    for lo, hi in bins:
        r = {"band_kmh": f"{lo}-{hi}"}
        for a, d in D.items():
            m = d[d["full"] & (d["kmh"] >= lo) & (d["kmh"] < hi)]
            r[f"{a}_n"] = len(m)
            r[f"{a}_acc_ms2"] = round(float(m["a"].mean()), 2) if len(m) else np.nan
        r["VER_min_HAD"] = round(r["VER_acc_ms2"] - r["HAD_acc_ms2"], 2) if len(rows) >= 0 else np.nan
        rows.append(r)
    tab = pd.DataFrame(rows)
    tab.to_csv(OUT / "qatar2026_Q3_energie_versnelling_vs_snelheid.csv", index=False)
    print("\n=== Gemiddelde versnelling bij vol gas (m/s2) per snelheidsband ===\n", tab.to_string(index=False))

    # ---- rechte stukken: waar valt de versnelling weg? (vol gas, geen rem, snelheid > 250 km/h)
    straights = {"Start/finish (T16>T1)": (0, 700), "Achterrecht (T11>T14)": (3300, 4100)}
    srows = []
    for name, (lo, hi) in straights.items():
        r = {"recht": name}
        for a, d in D.items():
            s = d[(d["dist"] >= lo) & (d["dist"] <= hi) & d["full"] & (d["kmh"] > 250)]
            if not len(s):
                continue
            ipk = s["kmh"].idxmax()
            pk = d.loc[ipk]
            # clipping-onset: eerste sample vóór de piek waar a < 0,5 m/s2 terwijl gas vol blijft
            pre = s[s["dist"] <= pk["dist"]]
            low = pre[pre["a"] < 0.5]
            r[f"{a}_top_kmh"] = round(pk["kmh"])
            r[f"{a}_top_op_m"] = round(pk["dist"])
            r[f"{a}_acc_300plus"] = round(float(s.loc[s["kmh"] >= 300, "a"].mean()), 2) if (s["kmh"] >= 300).any() else np.nan
            r[f"{a}_acc_laatste_150m"] = round(float(d[(d['dist'] > pk['dist'] - 150) & (d['dist'] <= pk['dist']) & d['full']]['a'].mean()), 2)
            r[f"{a}_vol_gas_tot_m"] = round(float(s["dist"].max()))
        srows.append(r)
    st = pd.DataFrame(srows)
    st.to_csv(OUT / "qatar2026_Q3_energie_rechte_stukken.csv", index=False)
    print("\n=== Rechte stukken (vol gas, > 250 km/h) ===\n", st.to_string(index=False))

    # ---- figuur
    plt.style.use("dark_background")
    fig, ax = plt.subplots(3, 1, figsize=(15, 13), gridspec_kw={"height_ratios": [1.5, 1.6, 1.6]})
    for a, d in D.items():
        f = d[d["full"]]
        ax[0].scatter(f["kmh"], f["a"], s=14, color=COL[a], alpha=0.7, label=f"{a} (vol gas, geen rem)")
    ax[0].axhline(0, color="#888", lw=0.8)
    ax[0].set_xlabel("Snelheid (km/h)")
    ax[0].set_ylabel("Versnelling dv/dt (m/s²)")
    ax[0].set_title("Qatar GP 2026 Q3: versnelling bij vol gas vs snelheid. Een val naar ~0 bij hoge snelheid = geen elektrische "
                    "ondersteuning meer / clipping.\nAfleiding uit car data (3,7 Hz); geen SoC of kW beschikbaar", fontsize=11)
    ax[0].legend()
    for k, (name, (lo, hi)) in enumerate(straights.items(), start=1):
        axs, axa = ax[k], ax[k].twinx()
        for a, d in D.items():
            s = d[(d["dist"] >= lo - 100) & (d["dist"] <= hi)]
            axs.plot(s["dist"], s["kmh"], color=COL[a], lw=1.8, label=f"{a} snelheid")
            axa.plot(s["dist"], s["a"].rolling(3, center=True, min_periods=1).mean(), color=COL[a], lw=1.0, ls="--", alpha=0.8)
            fb = s[~s["full"]]
            axs.scatter(fb["dist"], fb["kmh"], s=22, color="white", marker="x", alpha=0.6, zorder=4)
        axa.axhline(0, color="#888", lw=0.7)
        axa.set_ylabel("Versnelling (m/s²), stippellijn")
        axs.set_ylabel("Snelheid (km/h)")
        axs.set_xlabel("Afstand (m)")
        axs.set_title(f"{name}: lijn = snelheid, stippellijn = versnelling, wit kruis = niet vol gas of rem", fontsize=10)
        axs.grid(alpha=0.15)
    ax[1].legend(loc="lower right")
    fig.tight_layout()
    p = OUT / "qatar2026_Q3_energie_clipping.png"
    fig.savefig(p, dpi=130)
    plt.close(fig)
    print("\nopgeslagen:", p)


if __name__ == "__main__":
    main()
