#!/usr/bin/env python3
"""Race-analyse VER vs HAD (of andere coureurs): rondetijden per stint, bandendegradatie
per compound en pitstopstrategie. Data: OpenF1 (api.openf1.org), geen telemetrie nodig.

Gebruik:
    python3 analyse_race.py                      # Qatar GP 2026 race (session_key 11428)
    python3 analyse_race.py --session 11420      # andere sessie, bv. Las Vegas
    python3 analyse_race.py --a NOR --b PIA

Let op: tijdens en 30 min rond een sessie geeft OpenF1 alleen data aan abonnees (HTTP 401).
Het script stopt dan met exitcode 2 en een duidelijke melding.

Definities (zelfde als in de app):
 - schone ronde: niet ronde 1, geen in-/uitronde, niet onder safety car/VSC,
   en <= 106% van de P25-rondetijd van die coureur.
 - degradatie: lineaire helling van rondetijd per ronde binnen een stint (s/ronde),
   ruw en met brandstofcorrectie (aanname: --fuel s per ronde, standaard 0,035).
   Baan-evolutie zit er NIET in verwerkt; vandaar ook het relatieve tempo A-B.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

OPENF1 = "https://api.openf1.org/v1"
COLORS = {"A": "#1E41FF", "B": "#FF8700"}
CMP_COL = {"SOFT": "#ff4040", "MEDIUM": "#ffd23f", "HARD": "#f1f1f1",
           "INTERMEDIATE": "#3ddc6b", "WET": "#3b8bff", "UNKNOWN": "#7d8596"}
MIN_CLEAN = 5
HERE = Path(__file__).resolve().parent


class LiveRestricted(Exception):
    pass


def log(msg: str) -> None:
    print(f"[race] {msg}", flush=True)


def fmt_lap(s: float | None) -> str:
    if s is None or not np.isfinite(s):
        return "-"
    m, r = divmod(float(s), 60)
    return f"{int(m)}:{r:06.3f}"


# ------------------------------------------------------------------ data
def get(endpoint: str, cache: Path, tag: str, refresh: bool, **params):
    path = cache / f"{endpoint}_{tag}.json"
    if path.exists() and not refresh:
        return json.loads(path.read_text())
    q = "&".join(f"{k}={urllib.parse.quote(str(v))}" for k, v in params.items())
    url = f"{OPENF1}/{endpoint}?{q}"
    last = None
    for attempt in range(6):
        try:
            with urllib.request.urlopen(url, timeout=120) as r:
                data = json.loads(r.read())
            path.write_text(json.dumps(data))
            time.sleep(0.4)  # blijf onder 3 req/s
            return data
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", "replace")
            if e.code == 404:
                path.write_text("[]")
                return []
            if e.code in (401, 403):
                raise LiveRestricted(f"HTTP {e.code} van api.openf1.org ({endpoint}): {body[:300]}")
            if e.code == 429:
                time.sleep(3 * (attempt + 1))
                last = e
                continue
            raise RuntimeError(f"HTTP {e.code} van api.openf1.org ({endpoint}): {body[:200]}")
        except (urllib.error.URLError, TimeoutError) as e:
            last = e
            time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"Netwerkfout/limiet naar api.openf1.org ({endpoint}): {last}")


def neutral_ranges(rc: list[dict]) -> list[tuple[str, int, int]]:
    """Safety car / VSC-periodes als (soort, eerste_ronde, laatste_ronde) op basis van race control."""
    ev = sorted([r for r in rc if r.get("category") == "SafetyCar" and r.get("lap_number") is not None],
                key=lambda r: r["date"])
    out, open_sc, open_vsc = [], None, None
    for r in ev:
        m = str(r.get("message", "")).upper()
        lap = int(r["lap_number"])
        # OpenF1 schrijft "VSC DEPLOYED" / "VSC ENDING"; oudere races "VIRTUAL SAFETY CAR DEPLOYED"
        if "VSC DEPLOYED" in m or "VIRTUAL SAFETY CAR DEPLOYED" in m:
            open_vsc = lap
        elif ("VSC ENDING" in m or "VIRTUAL SAFETY CAR ENDING" in m) and open_vsc is not None:
            out.append(("VSC", open_vsc, lap))
            open_vsc = None
        elif "SAFETY CAR DEPLOYED" in m and "VIRTUAL" not in m and "VSC" not in m:
            open_sc = lap
        elif "SAFETY CAR IN THIS LAP" in m and open_sc is not None:
            out.append(("SC", open_sc, lap))
            open_sc = None
    last = max((int(r["lap_number"]) for r in rc if r.get("lap_number") is not None), default=0)
    if open_sc is not None:
        out.append(("SC", open_sc, last))
    if open_vsc is not None:
        out.append(("VSC", open_vsc, last))
    return out


def analyse_driver(num: int, laps_raw: list[dict], stints_raw: list[dict], pits_raw: list[dict],
                   neutral: list[tuple[str, int, int]], fuel: float) -> dict:
    laps = pd.DataFrame(laps_raw)
    if laps.empty:
        return {"laps": laps, "stints": pd.DataFrame(), "pits": pd.DataFrame(), "thr": None}
    laps = laps.sort_values("lap_number").drop_duplicates("lap_number", keep="last").reset_index(drop=True)
    laps["date_start"] = pd.to_datetime(laps["date_start"], format="ISO8601", utc=True)
    pit_laps = {int(p["lap_number"]) for p in pits_raw if p.get("lap_number") is not None}
    out_laps = set(laps.loc[laps["is_pit_out_lap"].fillna(False).astype(bool), "lap_number"])
    laps["neutral"] = False
    for _, a, b in neutral:
        laps.loc[laps["lap_number"].between(a, b), "neutral"] = True
    laps["pit_in"] = laps["lap_number"].isin(pit_laps) | (laps["lap_number"] + 1).isin(out_laps)
    laps["pit_out"] = laps["lap_number"].isin(out_laps)
    base = (laps["lap_duration"].notna() & (laps["lap_number"] > 1) & ~laps["pit_in"] & ~laps["pit_out"]
            & ~laps["neutral"])
    valid = laps.loc[base, "lap_duration"].sort_values()
    thr = float(valid.iloc[int((len(valid) - 1) * 0.25)] * 1.06) if len(valid) else None
    laps["clean"] = base & (laps["lap_duration"] <= thr) if thr is not None else False
    max_lap = int(laps["lap_number"].max())

    rows = []
    for s in sorted(stints_raw, key=lambda s: s["stint_number"]):
        a = int(s["lap_start"])
        b = int(s["lap_end"]) if s.get("lap_end") is not None else max_lap
        age0 = int(s.get("tyre_age_at_start") or 0)
        inr = laps[(laps["lap_number"] >= a) & (laps["lap_number"] <= b)]
        cl = inr[inr["clean"]]
        row = {"stint": int(s["stint_number"]), "compound": str(s.get("compound") or "UNKNOWN").upper(),
               "lap_start": a, "lap_end": b, "laps": b - a + 1, "tyre_age_start": age0,
               "tyre_age_end": age0 + (b - a), "clean_laps": len(cl),
               "avg_clean_s": float(cl["lap_duration"].mean()) if len(cl) else np.nan,
               "best_s": float(inr.loc[inr["lap_duration"].notna() & ~inr["pit_out"], "lap_duration"].min())
               if inr["lap_duration"].notna().any() else np.nan,
               "slope_raw_s_per_lap": np.nan, "slope_fuelcorr_s_per_lap": np.nan}
        if len(cl) >= MIN_CLEAN:
            x = cl["lap_number"].to_numpy(float)
            y = cl["lap_duration"].to_numpy(float)
            row["slope_raw_s_per_lap"] = float(np.polyfit(x, y, 1)[0])
            row["slope_fuelcorr_s_per_lap"] = float(np.polyfit(x, y + fuel * (x - 1), 1)[0])
        rows.append(row)
    pits = pd.DataFrame([{"lap": int(p["lap_number"]), "pit_lane_s": p.get("pit_duration", p.get("lane_duration")),
                          "stationary_s": p.get("stop_duration")} for p in sorted(pits_raw, key=lambda p: p["lap_number"])])
    return {"laps": laps, "stints": pd.DataFrame(rows), "pits": pits, "thr": thr, "max_lap": max_lap}


def stint_of(stints: pd.DataFrame, lap: int):
    m = stints[(stints["lap_start"] <= lap) & (stints["lap_end"] >= lap)]
    return m.iloc[0] if len(m) else None


# ------------------------------------------------------------------ plots
def shade_neutral(ax, neutral, total):
    for kind, a, b in neutral:
        ax.axvspan(a - 0.5, min(b, total) + 0.5, color="#888888", alpha=0.18, lw=0)
        ax.text((a + b) / 2, ax.get_ylim()[1], kind, ha="center", va="top", fontsize=8, color="#bbbbbb")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--session", type=int, default=11428)
    ap.add_argument("--a", default="VER")
    ap.add_argument("--b", default="HAD")
    ap.add_argument("--fuel", type=float, default=0.035)
    ap.add_argument("--out", default=str(HERE / "output_race"))
    ap.add_argument("--cache", default=str(HERE / "raw_race"))
    ap.add_argument("--refresh", action="store_true", help="cache negeren en opnieuw ophalen")
    ap.add_argument("--title", default=None)
    args = ap.parse_args()
    out, cache = Path(args.out), Path(args.cache)
    out.mkdir(parents=True, exist_ok=True)
    cache.mkdir(parents=True, exist_ok=True)
    sk = args.session
    tag = str(sk)

    try:
        drivers = get("drivers", cache, tag, args.refresh, session_key=sk)
        num = {d["name_acronym"]: int(d["driver_number"]) for d in drivers}
        for acr in (args.a, args.b):
            if acr not in num:
                log(f"Coureur {acr} niet in deze sessie. Beschikbaar: {sorted(num)}")
                return 1
        sess = get("sessions", cache, tag, args.refresh, session_key=sk)
        stints = get("stints", cache, tag, args.refresh, session_key=sk)
        pits = get("pit", cache, tag, args.refresh, session_key=sk)
        rc = get("race_control", cache, tag, args.refresh, session_key=sk)
        result = get("session_result", cache, tag, args.refresh, session_key=sk)
        laps_raw = {a: get("laps", cache, f"{tag}_{num[a]}", args.refresh, session_key=sk, driver_number=num[a])
                    for a in (args.a, args.b)}
    except LiveRestricted as e:
        log("OpenF1 geeft nu geen gratis data (live-venster: 30 min voor tot 30 min na de sessie).")
        log(str(e))
        return 2

    if not any(laps_raw.values()):
        log("Geen rondedata beschikbaar voor deze sessie.")
        return 3
    sname = (sess[0]["country_name"] + " - " + sess[0]["session_name"]) if sess else f"sessie {sk}"
    title = args.title or sname
    log(f"{title}: {len(drivers)} coureurs, stints={len(stints)}, pits={len(pits)}, race control={len(rc)}")
    neutral = neutral_ranges(rc)
    log(f"Neutralisaties (soort, van ronde, tot ronde): {neutral}")

    A = {}
    for role, acr in (("A", args.a), ("B", args.b)):
        n = num[acr]
        A[role] = analyse_driver(n, laps_raw[acr], [s for s in stints if s["driver_number"] == n],
                                 [p for p in pits if p["driver_number"] == n], neutral, args.fuel)
        A[role]["acr"] = acr
        A[role]["num"] = n
    total = max(A["A"].get("max_lap", 0), A["B"].get("max_lap", 0))
    res = {int(r["driver_number"]): r for r in result}

    # ---------------- tabellen
    st_rows, pit_rows = [], []
    for role in "AB":
        d = A[role]
        for _, s in d["stints"].iterrows():
            st_rows.append({"driver": d["acr"], **s.to_dict()})
        for _, p in d["pits"].iterrows():
            pit_rows.append({"driver": d["acr"], **p.to_dict()})
    stint_df = pd.DataFrame(st_rows)
    pit_df = pd.DataFrame(pit_rows)
    if len(pit_df):
        pit_df["lap"] = pit_df["lap"].astype(int)
    # pitstops: van -> naar compound
    if len(pit_df):
        frm, to = [], []
        for _, p in pit_df.iterrows():
            ss = stint_df[stint_df["driver"] == p["driver"]].sort_values("stint")
            before = ss[ss["lap_end"] <= p["lap"]]
            after = ss[ss["lap_start"] > p["lap"]]
            frm.append(before.iloc[-1]["compound"] if len(before) else "?")
            to.append(after.iloc[0]["compound"] if len(after) else "?")
        pit_df["from"], pit_df["to"] = frm, to

    comp_rows = []
    if len(stint_df):
        for (drv, cmp_), g in stint_df.groupby(["driver", "compound"]):
            ok = g[g["slope_fuelcorr_s_per_lap"].notna()]
            w = ok["clean_laps"].to_numpy(float)
            comp_rows.append({
                "driver": drv, "compound": cmp_, "stints": len(g), "clean_laps": int(g["clean_laps"].sum()),
                "avg_clean_s": float(np.average(g["avg_clean_s"].dropna(), weights=g.loc[g["avg_clean_s"].notna(), "clean_laps"]))
                if g["avg_clean_s"].notna().any() and g.loc[g["avg_clean_s"].notna(), "clean_laps"].sum() > 0 else np.nan,
                "slope_raw_s_per_lap": float(np.average(ok["slope_raw_s_per_lap"], weights=w)) if len(ok) else np.nan,
                "slope_fuelcorr_s_per_lap": float(np.average(ok["slope_fuelcorr_s_per_lap"], weights=w)) if len(ok) else np.nan,
                "stints_in_slope": len(ok)})
    comp_df = pd.DataFrame(comp_rows)

    # ---------------- relatief tempo en gap
    la, lb = A["A"]["laps"], A["B"]["laps"]
    mg = la[["lap_number", "lap_duration", "clean", "date_start"]].merge(
        lb[["lap_number", "lap_duration", "clean", "date_start"]], on="lap_number", suffixes=("_a", "_b"))
    both = mg[mg["clean_a"] & mg["clean_b"]].copy()
    both["delta"] = both["lap_duration_a"] - both["lap_duration_b"]       # >0: A langzamer
    mg["gap"] = (mg["date_start_a"] - mg["date_start_b"]).dt.total_seconds()  # >0: A achter B
    mg = mg[mg["lap_number"] >= 2]
    rel = {}
    if len(both):
        rel = {"laps": len(both), "mean": float(both["delta"].mean()), "median": float(both["delta"].median())}
        log(f"Relatief tempo {args.a}-{args.b} op {rel['laps']} gezamenlijke schone ronden: "
            f"gemiddeld {rel['mean']:+.3f} s, mediaan {rel['median']:+.3f} s (>0 = {args.a} langzamer)")

    # ---------------- PNG 1: strategie en tempo
    plt.style.use("dark_background")
    fig, ax = plt.subplots(4, 1, figsize=(16, 17), sharex=False,
                           gridspec_kw={"height_ratios": [3.2, 1.8, 1.8, 1.4]})
    # P1 rondetijden
    allc = pd.concat([A[r]["laps"].loc[A[r]["laps"]["clean"], "lap_duration"] for r in "AB"])
    if len(allc):
        lo, hi = float(allc.min()), float(allc.max())
        pad = max(0.3, (hi - lo) * 0.06)
        ax[0].set_ylim(hi + pad, lo - pad)          # sneller = hoger
    for role in "AB":
        d = A[role]
        L = d["laps"]
        cl = L[L["clean"]]
        ax[0].plot(cl["lap_number"], cl["lap_duration"], color=COLORS[role], lw=1.0, alpha=0.8,
                   label=f"{d['acr']} (P{res[d['num']]['position']})" if d["num"] in res and res[d["num"]].get("position") else d["acr"])
        for _, r in cl.iterrows():
            s = stint_of(d["stints"], int(r["lap_number"]))
            ec = CMP_COL.get(s["compound"], "#777") if s is not None else "#777"
            ax[0].scatter(r["lap_number"], r["lap_duration"], s=34, color=COLORS[role], edgecolor=ec, linewidth=1.6, zorder=3)
        for _, p in d["pits"].iterrows():
            ax[0].axvline(p["lap"], color=COLORS[role], ls="--", lw=1, alpha=0.6)
    shade_neutral(ax[0], neutral, total)
    ax[0].set_ylabel("Rondetijd (s), schone ronden")
    ax[0].set_title(f"{title} - {args.a} vs {args.b}\nRing = bandcompound, stippellijn = pitstop, grijs = SC/VSC", fontsize=13)
    ax[0].legend(loc="upper right")
    # P2 gap
    if len(mg):
        ax[1].plot(mg["lap_number"], mg["gap"], color="white", lw=1.4)
        ax[1].axhline(0, color="#888", lw=0.8)
        ax[1].fill_between(mg["lap_number"], mg["gap"], 0, where=mg["gap"] > 0, color=COLORS["B"], alpha=0.3)
        ax[1].fill_between(mg["lap_number"], mg["gap"], 0, where=mg["gap"] < 0, color=COLORS["A"], alpha=0.4)
    ax[1].set_ylabel(f"Gap {args.a} t.o.v. {args.b} (s)\n>0 = {args.a} achter")
    shade_neutral(ax[1], neutral, total)
    # P3 relatief tempo
    if len(both):
        ax[2].scatter(both["lap_number"], both["delta"], s=18, color="#cccccc", zorder=3)
        roll = both.set_index("lap_number")["delta"].rolling(5, center=True, min_periods=3).median()
        ax[2].plot(roll.index, roll.values, color="white", lw=1.8)
        ax[2].axhline(0, color="#888", lw=0.8)
        ax[2].axhline(rel["median"], color="#9be36b", ls="--", lw=1)
        ax[2].text(total, rel["median"], f"  mediaan {rel['median']:+.3f} s", color="#9be36b", va="bottom", ha="right", fontsize=9)
        lim = max(1.2, float(np.nanpercentile(np.abs(both["delta"]), 95)) * 1.2)
        ax[2].set_ylim(-lim, lim)
    ax[2].set_ylabel(f"Tempo {args.a} - {args.b} (s)\n>0 = {args.a} langzamer")
    shade_neutral(ax[2], neutral, total)
    # P4 strategie
    for i, role in enumerate("AB"):
        d = A[role]
        y = 1 - i
        for _, s in d["stints"].iterrows():
            ax[3].barh(y, s["lap_end"] - s["lap_start"] + 1, left=s["lap_start"] - 0.5, height=0.62,
                       color=CMP_COL.get(s["compound"], "#777"), edgecolor="black")
            if s["laps"] >= 4:
                ax[3].text(s["lap_start"] - 0.5 + s["laps"] / 2, y, f"{s['compound'][0]} {int(s['laps'])}",
                           ha="center", va="center", color="black", fontsize=10, fontweight="bold")
        for _, p in d["pits"].iterrows():
            lane = p["pit_lane_s"]
            ax[3].text(p["lap"] + 0.5, y + 0.38, f"{lane:.1f}s" if pd.notna(lane) else "", ha="center", fontsize=8, color="white")
    ax[3].set_yticks([1, 0], [A["A"]["acr"], A["B"]["acr"]])
    ax[3].set_ylim(-0.6, 1.7)
    ax[3].legend(handles=[Patch(color=CMP_COL[k], label=k.title()) for k in ("SOFT", "MEDIUM", "HARD", "INTERMEDIATE", "WET")],
                 ncol=5, loc="upper center", fontsize=8, framealpha=0.3)
    ax[3].set_xlabel("Ronde")
    for a_ in ax:
        a_.set_xlim(0.5, total + 0.5)
        a_.grid(alpha=0.15)
    ax[0].set_xlim(0.5, total + 0.5)
    fig.tight_layout()
    p1 = out / f"race_{tag}_{args.a}_vs_{args.b}_strategie_tempo.png"
    fig.savefig(p1, dpi=130)
    plt.close(fig)
    log(f"opgeslagen: {p1}")

    # ---------------- PNG 2: degradatie per compound
    cmps = [c for c in ("SOFT", "MEDIUM", "HARD", "INTERMEDIATE", "WET") if len(stint_df) and (stint_df["compound"] == c).any()]
    if cmps:
        fig, axs = plt.subplots(1, len(cmps), figsize=(6.2 * len(cmps), 6), squeeze=False)
        for ax2, c in zip(axs[0], cmps):
            for role in "AB":
                d = A[role]
                L = d["laps"]
                for _, s in d["stints"][d["stints"]["compound"] == c].iterrows():
                    cl = L[L["clean"] & L["lap_number"].between(s["lap_start"], s["lap_end"])]
                    if not len(cl):
                        continue
                    age = s["tyre_age_start"] + (cl["lap_number"] - s["lap_start"])
                    corr = cl["lap_duration"] + args.fuel * (cl["lap_number"] - 1)
                    ax2.scatter(age, corr, s=22, color=COLORS[role], alpha=0.85)
                    if len(cl) >= MIN_CLEAN:
                        k, b0 = np.polyfit(age, corr, 1)
                        xs = np.array([age.min(), age.max()])
                        ax2.plot(xs, k * xs + b0, color=COLORS[role], lw=2, ls="--")
                        ax2.text(xs[1], k * xs[1] + b0, f" {k:+.3f}", color=COLORS[role], fontsize=9, va="center")
            ax2.set_title(f"{c.title()} (brandstofgecorrigeerd, {args.fuel:.3f} s/ronde)")
            ax2.set_xlabel("Bandleeftijd (ronden)")
            ax2.set_ylabel("Rondetijd + brandstofcorrectie (s)")
            ax2.grid(alpha=0.15)
        axs[0][0].legend(handles=[Patch(color=COLORS["A"], label=args.a), Patch(color=COLORS["B"], label=args.b)])
        fig.suptitle(f"{title}: rondetijd vs bandleeftijd per compound; getal = helling in s/ronde (>0 = trager). "
                     "Baan-evolutie niet gecorrigeerd.", fontsize=11)
        fig.tight_layout()
        p2 = out / f"race_{tag}_{args.a}_vs_{args.b}_degradatie.png"
        fig.savefig(p2, dpi=130)
        plt.close(fig)
        log(f"opgeslagen: {p2}")

    # ---------------- CSV + console
    stint_df.round(3).to_csv(out / f"race_{tag}_stints.csv", index=False)
    comp_df.round(3).to_csv(out / f"race_{tag}_compound_degradatie.csv", index=False)
    pit_df.to_csv(out / f"race_{tag}_pitstops.csv", index=False)
    lap_out = []
    for role in "AB":
        d = A[role]
        t = d["laps"][["lap_number", "lap_duration", "clean", "neutral", "pit_in", "pit_out"]].copy()
        t.insert(0, "driver", d["acr"])
        lap_out.append(t)
    pd.concat(lap_out).to_csv(out / f"race_{tag}_rondes.csv", index=False)
    pd.set_option("display.width", 250)
    pd.set_option("display.max_columns", 30)
    print("\n=== Stints ===\n", stint_df.round(3).to_string(index=False))
    print("\n=== Per compound ===\n", comp_df.round(3).to_string(index=False))
    print("\n=== Pitstops ===\n", pit_df.to_string(index=False))
    if len(mg):
        print(f"\nGap na laatste ronde: {mg['gap'].iloc[-1]:+.3f} s ({args.a} t.o.v. {args.b})")
    for role in "AB":
        d = A[role]
        r = res.get(d["num"], {})
        print(f"{d['acr']}: positie {r.get('position')}, rondes {d.get('max_lap')}, DNF={r.get('dnf')}, "
              f"drempel schone ronde {fmt_lap(d['thr'])}")
    json.dump({"session": sk, "neutral": neutral, "relative_pace": rel, "fuel": args.fuel},
              open(out / f"race_{tag}_summary.json", "w"), indent=2)
    return 0


if __name__ == "__main__":
    sys.exit(main())
