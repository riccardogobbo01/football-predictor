#!/usr/bin/env python3
"""Analisi OFFLINE delle risposte ESPN gia' salvate da scripts/espn_probe.py (nessuna richiesta di rete): coerenza su 10 partite (round 13, backtest/round13_parts/ESPN.md).
  python scripts/espn_probe_analysis.py"""
import glob
import json
import os
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO_ROOT)
import numpy as np
import pandas as pd

D = os.path.join(REPO_ROOT, "data", "cache", "espn_probe")
FD = {"ita.1": "I1", "eng.1": "E0"}
STAT_TEAM = {"totalShots": "HS|AS", "shotsOnTarget": "HST|AST", "wonCorners": "HC|AC", "foulsCommitted": "HF|AF", "yellowCards": "HY|AY", "redCards": "HR|AR"}


def season_file(code, date):
    y = int(date[:4]) if int(date[5:7]) >= 7 else int(date[:4]) - 1
    return os.path.join(REPO_ROOT, "data", "cache", f"{str(y)[2:]}{str(y + 1)[2:]}_{FD[code]}.csv")


def fd_row(code, date, home, away):
    from predictions import espn
    f = season_file(code, date)
    x = pd.read_csv(f, encoding="latin-1", on_bad_lines="skip", low_memory=False)
    x["d"] = pd.to_datetime(x["Date"], dayfirst=True, format="mixed", errors="coerce")
    day = pd.Timestamp(date)
    best, bs = None, 0.7
    for _, r in x[(x["d"] - day).abs() <= pd.Timedelta(days=1)].iterrows():
        s = min(max(espn._sim(r["HomeTeam"], n) for n in espn._names_for(home, home)), max(espn._sim(r["AwayTeam"], n) for n in espn._names_for(away, away)))
        if s > bs:
            best, bs = r, s
    return best


def team_stats(s):
    out = {}
    for t in s["boxscore"]["teams"]:
        out[t["homeAway"]] = {x["name"]: float(x["displayValue"]) if x["displayValue"] not in ("", None) else np.nan for x in t["statistics"]}
    return out


def player_sums(s):
    out = {}
    for r in s["rosters"]:
        agg = {}
        for p in r["roster"]:
            for x in p.get("stats", []):
                agg[x["name"]] = agg.get(x["name"], 0.0) + float(x["value"])
        out[r["homeAway"]] = agg
    return out


def main():
    ids = [("ita.1", "401874769"), ("eng.1", "401879226"), ("ita.1", "736978"), ("ita.1", "401875031"), ("ita.1", "401874992"), ("ita.1", "401874994"),
           ("eng.1", "401879227"), ("eng.1", "401878752"), ("ita.1", "736976")]
    # la decima partita (736805, Pisa-Udinese 14/9/2025) e' stata scaricata solo per il test sul rigore: si include se presente
    if os.path.exists(os.path.join(D, "summary_ita.1_736805.json")):
        ids.append(("ita.1", "736805"))
    rows, tot = [], {"goals_ok": 0, "n": 0}
    cmp_n, cmp_eq = {}, {}
    sum_n, sum_eq = {}, {}
    for code, eid in ids:
        s = json.load(open(os.path.join(D, f"summary_{code}_{eid}.json"), encoding="utf-8"))
        hdr = s["header"]["competitions"][0]
        date = hdr["date"][:10]
        teams = {c["homeAway"]: c for c in hdr["competitors"]}
        home, away = teams["home"]["team"]["displayName"], teams["away"]["team"]["displayName"]
        score = {k: int(v["score"]) for k, v in teams.items()}
        tid = {v["team"]["id"]: k for k, v in teams.items()}
        # gol dagli eventi (scoringPlay, non ai rigori finali)
        ev_goals = {"home": 0, "away": 0}
        for k in s["keyEvents"]:
            if k.get("scoringPlay") and not k.get("shootout"):
                side = tid.get((k.get("team") or {}).get("id"))
                if side:
                    ev_goals[side] += 1
        goals_ok = ev_goals == {"home": score["home"], "away": score["away"]}
        tot["n"] += 1
        tot["goals_ok"] += goals_ok
        ts = team_stats(s)
        ps = player_sums(s)
        fd = fd_row(code, date, home, away)
        line = {"partita": f"{home} - {away} {date}", "score": f"{score['home']}-{score['away']}", "gol dagli eventi": f"{ev_goals['home']}-{ev_goals['away']}", "coerente": goals_ok, "football-data": "no" if fd is None else f"{int(fd['FTHG'])}-{int(fd['FTAG'])}"}
        if fd is not None:
            for k, cols in STAT_TEAM.items():
                for side, col in zip(("home", "away"), cols.split("|")):
                    v, w = ts[side].get(k), fd.get(col)
                    if pd.notna(v) and pd.notna(w):
                        cmp_n[k] = cmp_n.get(k, 0) + 1
                        cmp_eq[k] = cmp_eq.get(k, 0) + int(abs(v - float(w)) < 0.5)
        for k in ("totalShots", "shotsOnTarget", "foulsCommitted", "yellowCards", "redCards", "saves"):
            for side in ("home", "away"):
                a, b = ps[side].get(k), ts[side].get(k)
                if a is not None and pd.notna(b):
                    sum_n[k] = sum_n.get(k, 0) + 1
                    sum_eq[k] = sum_eq.get(k, 0) + int(abs(a - b) < 0.5)
        # gol dei giocatori contro gol della squadra
        for side in ("home", "away"):
            sum_n["totalGoals"] = sum_n.get("totalGoals", 0) + 1
            sum_eq["totalGoals"] = sum_eq.get("totalGoals", 0) + int(abs(ps[side].get("totalGoals", 0) - score[side]) < 0.5)
        rows.append(line)
    print(pd.DataFrame(rows).to_string(index=False))
    print(f"\nGol dagli eventi = risultato: {tot['goals_ok']}/{tot['n']}")
    print("\nSquadra ESPN (boxscore) contro football-data:")
    for k in STAT_TEAM:
        print(f"  {k:14s} {cmp_eq.get(k, 0)}/{cmp_n.get(k, 0)} uguali")
    print("\nSomma dei giocatori contro la squadra (boxscore):")
    for k in ("totalShots", "shotsOnTarget", "foulsCommitted", "yellowCards", "redCards", "saves", "totalGoals"):
        print(f"  {k:14s} {sum_eq.get(k, 0)}/{sum_n.get(k, 0)} uguali")


if __name__ == "__main__":
    main()
