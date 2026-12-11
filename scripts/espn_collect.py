#!/usr/bin/env python3
"""Raccolta IN AVANTI, a basso volume, di eventi e statistiche per giocatore dal riepilogo (summary) pubblico di ESPN per le partite di campionato (round 13,
backtest/round13_parts/ESPN.md). NESSUNA raccolta storica: solo le partite giocate dal 1/12/2026 (START). Nessun modello e nessuna modifica al sito.

Per ogni (campionato, giorno) con partite nello storico (docs/history.csv) non ancora raccolto: una richiesta allo scoreboard del giorno (id degli eventi) e una al summary di ogni
partita finita (pausa >= 2 s, un solo nuovo tentativo dopo 5 s, poi si salta e si registra in failures.csv). Recupero dei buchi: tutte le partite non ancora raccolte dall'inizio, non
solo il giorno precedente; tetto di sicurezza MAX_SUMMARIES riepiloghi per giro (il resto va al giro successivo). Il processo esce SEMPRE con 0: se ESPN non risponde il workflow continua.

Uscita (data/espn/, con commit; stagione = anno di inizio, es. 2026 per il 2026/27):
  events_{stagione}.csv.gz   un evento per riga: gol, autogol (separato: chi lo commette e squadra che beneficia), rigori (segnato/parato/sbagliato), gialli, rossi (flag second_yellow), cambi
  players_{stagione}.csv.gz  un giocatore per riga: titolare, posizione, ingresso e uscita, minuti ricostruiti, statistiche, gialli e rossi RICOSTRUITI DAGLI EVENTI
  team_{stagione}.csv.gz     statistiche di squadra (boxscore) e gialli/rossi dagli eventi
  matches_{stagione}.csv.gz  una partita per riga con i controlli automatici (le incoerenti sono marcate, non scartate) e il confronto con football-data.co.uk
  days.csv, failures.csv, state.json
I JSON grezzi restano in data/cache/espn_summaries/ (ignorata da git).

Minuti: come li da' ESPN (arrotondati per eccesso: «14'» = 13:xx), con il recupero separato: «45'+2'» -> minute = 45, extra = 2; nessuna correzione.

Uso:  python scripts/espn_collect.py [--since AAAA-MM-GG] [--until AAAA-MM-GG] [--history docs/history.csv] [--dir data/espn] [--max-summaries 60] [--pause 2.0]
      python scripts/espn_collect.py --recheck     # solo: ricalcola il confronto con football-data per le partite gia' raccolte (il CSV si aggiorna con ritardo)"""
import argparse
import json
import os
import re
import sys
import time
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd
import requests

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO_ROOT)

START = "2026-12-01"
MAX_SUMMARIES = 60
MAX_REQUESTS = 120
PAUSE = 2.0
RETRY_WAIT = 5.0
MAX_ATTEMPTS = 3                       # tentativi totali per partita su giri diversi, poi si rinuncia (registrato)
BASE = "https://site.api.espn.com/apis/site/v2/sports/soccer/{code}/{what}"
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; football-predictor/1.0)"}
CODES = {"serie_a": "ita.1", "premier_league": "eng.1", "bundesliga": "ger.1", "la_liga": "esp.1", "ligue_1": "fra.1"}
DIV = {"serie_a": "I1", "premier_league": "E0", "bundesliga": "D1", "la_liga": "SP1", "ligue_1": "F1"}
TEAM_STATS = ["foulsCommitted", "yellowCards", "redCards", "offsides", "wonCorners", "saves", "possessionPct", "totalShots", "shotsOnTarget", "shotPct", "penaltyKickGoals", "penaltyKickShots",
              "accuratePasses", "totalPasses", "passPct", "accurateCrosses", "totalCrosses", "crossPct", "totalLongBalls", "accurateLongBalls", "longballPct", "blockedShots",
              "effectiveTackles", "totalTackles", "tacklePct", "interceptions", "effectiveClearance", "totalClearance"]
PLAYER_STATS = {"appearances": "appearances", "totalShots": "total_shots", "shotsOnTarget": "shots_on_target", "foulsCommitted": "fouls_committed", "foulsSuffered": "fouls_suffered",
                "saves": "saves", "shotsFaced": "shots_faced", "goalsConceded": "goals_conceded", "yellowCards": "yellow_cards_stat", "redCards": "red_cards_stat",
                "totalGoals": "goals", "goalAssists": "assists", "ownGoals": "own_goals", "offsides": "offsides"}
_MIN = re.compile(r"^(\d+)'(?:\+(\d+)')?$")


def season_of(date: str) -> int:
    y, m = int(date[:4]), int(date[5:7])
    return y if m >= 7 else y - 1


def parse_clock(display: str):
    """«45'+2'» -> (45, 2); «14'» -> (14, 0); None se non riconosciuto. Il minuto e' come lo da' ESPN (nessuna correzione)."""
    m = _MIN.match((display or "").strip())
    return (int(m.group(1)), int(m.group(2) or 0)) if m else (None, None)


def _f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return np.nan


# ───────────────────────────── parser di un summary ─────────────────────────────
def parse_summary(s: dict, league: str, date: str) -> dict:
    """Restituisce {"match": dict, "events": [dict], "players": [dict], "team": [dict]} da un summary ESPN. Solleva KeyError/ValueError se la struttura e' inattesa."""
    comp = s["header"]["competitions"][0]
    teams = {c["homeAway"]: c for c in comp["competitors"]}
    tid_side = {teams["home"]["team"]["id"]: "h", teams["away"]["team"]["id"]: "a"}
    espn_id = str(s["header"]["id"])
    score = {"h": int(teams["home"]["score"]), "a": int(teams["away"]["score"])}
    # giocatori: id -> (squadra, lato)
    who = {}
    for r in s.get("rosters") or []:
        side = "h" if r["homeAway"] == "home" else "a"
        for p in r.get("roster", []):
            who[str(p["athlete"]["id"])] = (str(r["team"]["id"]), side)
    ev = []
    for seq, k in enumerate(s.get("keyEvents") or []):
        tx = (k.get("type") or {}).get("text", "")
        text = k.get("text", "") or ""
        parts = [(str(p["athlete"].get("id")), p["athlete"].get("displayName")) for p in (k.get("participants") or []) if p.get("athlete")]
        if tx == "Own Goal":
            kind = "own_goal"
        elif tx.startswith("Penalty"):
            kind = "penalty"
        elif tx.startswith("Goal"):
            kind = "goal"
        elif tx == "Yellow Card":
            kind = "yellow"
        elif tx == "Red Card":
            kind = "red"
        elif tx == "Substitution":
            kind = "substitution"
        else:
            continue
        minute, extra = parse_clock((k.get("clock") or {}).get("displayValue"))
        team = k.get("team") or {}
        tid = str(team.get("id")) if team.get("id") is not None else None
        pid, pname = parts[0] if parts else (None, None)
        p2id, p2name = parts[1] if len(parts) > 1 else (None, None)
        ptid, pside = who.get(pid, (None, None))
        row = {"espn_id": espn_id, "league": league, "date": date, "seq": seq, "type": kind, "espn_type": tx, "period": (k.get("period") or {}).get("number"), "minute": minute, "extra": extra,
               "clock_display": (k.get("clock") or {}).get("displayValue"), "clock_seconds": (k.get("clock") or {}).get("value"), "team_id": tid, "team_name": team.get("displayName"),
               "side": tid_side.get(tid), "player_id": pid, "player_name": pname, "player_team_id": ptid, "player_side": pside, "player2_id": p2id, "player2_name": p2name,
               "is_goal": bool(k.get("scoringPlay")) and not k.get("shootout"), "is_penalty": kind == "penalty", "penalty_result": None, "is_own_goal": kind == "own_goal",
               "second_yellow": False, "shootout": bool(k.get("shootout")), "text": text[:200]}
        if kind == "penalty":
            row["penalty_result"] = {"Scored": "scored", "Saved": "saved", "Missed": "missed"}.get(tx.split("-", 1)[-1].strip(), tx.split("-", 1)[-1].strip().lower())
        if kind == "red":
            row["second_yellow"] = text.lower().startswith("second yellow")
        if kind == "own_goal":                       # team = squadra che beneficia (come da ESPN); player = chi lo commette (della squadra avversaria)
            row["benefit_side"], row["committer_side"] = row["side"], pside
        ev.append(row)
    # gialli/rossi dagli eventi
    yel, red, second = {}, {}, {}
    for e in ev:
        if e["type"] == "yellow" and e["player_id"]:
            yel[e["player_id"]] = yel.get(e["player_id"], 0) + 1
        if e["type"] == "red" and e["player_id"]:
            red[e["player_id"]] = red.get(e["player_id"], 0) + 1
            if e["second_yellow"]:
                second[e["player_id"]] = second.get(e["player_id"], 0) + 1
    red_min = {e["player_id"]: (e["minute"], e["extra"]) for e in ev if e["type"] == "red" and e["player_id"]}
    players = []
    for r in s.get("rosters") or []:
        side = "h" if r["homeAway"] == "home" else "a"
        for p in r.get("roster", []):
            a = p["athlete"]
            pid = str(a["id"])
            st = {x["name"]: _f(x.get("value", x.get("displayValue"))) for x in (p.get("stats") or [])}
            subs = [parse_clock((pl.get("clock") or {}).get("displayValue")) for pl in (p.get("plays") or []) if pl.get("substitution")]
            starter, sin, sout = bool(p.get("starter")), bool(p.get("subbedIn")), bool(p.get("subbedOut"))
            m_in = (0, 0) if starter else (subs[0] if sin and subs else (None, None))
            m_out = (None, None)
            if starter and sout and subs:
                m_out = subs[0]
            elif (not starter) and sin and sout and len(subs) > 1:
                m_out = subs[1]
            if pid in red_min:
                m_out = red_min[pid]
            apps = st.get("appearances", 0) or 0
            if (starter or sin) and m_in[0] is not None:
                mo = min(m_out[0], 90) if m_out[0] is not None else 90
                minutes = max(mo - m_in[0], 0)
            else:
                minutes = 0
            pos = p.get("position") or {}
            row = {"espn_id": espn_id, "league": league, "date": date, "team_id": str(r["team"]["id"]), "side": side, "player_id": pid, "name": a.get("displayName"),
                   "position_abbr": pos.get("abbreviation"), "position_name": pos.get("displayName"), "starter": starter, "sub_in": sin, "sub_out": sout,
                   "minute_in": m_in[0], "extra_in": m_in[1], "minute_out": m_out[0], "extra_out": m_out[1], "minutes_est": minutes if apps or starter or sin else 0,
                   "sub_for_id": str(((p.get("subbedInFor") or {}).get("athlete") or {}).get("id") or "") or None}
            for k_, c_ in PLAYER_STATS.items():
                row[c_] = st.get(k_, np.nan)
            row["yellows_events"] = yel.get(pid, 0)              # gialli dagli eventi (compreso il giallo che precede un secondo giallo)
            row["red_event"] = red.get(pid, 0)
            row["second_yellow"] = second.get(pid, 0)
            row["yellows_incl_second"] = yel.get(pid, 0) + second.get(pid, 0)
            players.append(row)
    pl = pd.DataFrame(players)
    team = []
    for t in (s.get("boxscore") or {}).get("teams", []):
        side = "h" if t["homeAway"] == "home" else "a"
        stt = {x["name"]: _f(x.get("value", x.get("displayValue"))) for x in t.get("statistics", [])}
        row = {"espn_id": espn_id, "league": league, "date": date, "team_id": str(t["team"]["id"]), "side": side, "team_name": t["team"]["displayName"], "score": score[side]}
        for n in TEAM_STATS:
            row[n] = stt.get(n, np.nan)
        ev_y = sum(1 for e in ev if e["type"] == "yellow" and e["player_side"] == side)
        ev_r = sum(1 for e in ev if e["type"] == "red" and e["player_side"] == side)
        ev_s = sum(1 for e in ev if e["type"] == "red" and e["second_yellow"] and e["player_side"] == side)
        row.update(yellows_events=ev_y, reds_events=ev_r, second_yellows=ev_s, yellows_incl_second=ev_y + ev_s, own_goals_committed=sum(1 for e in ev if e["type"] == "own_goal" and e["player_side"] == side))
        team.append(row)
    match = {"espn_id": espn_id, "league": league, "date": date, "kickoff_utc": (comp.get("date") or "")[:16].replace("T", " "), "home": teams["home"]["team"]["displayName"],
             "away": teams["away"]["team"]["displayName"], "home_id": str(teams["home"]["team"]["id"]), "away_id": str(teams["away"]["team"]["id"]), "hg": score["h"], "ag": score["a"],
             "n_events": len(ev), "n_players": len(players)}
    return {"match": match, "events": ev, "players": players, "team": team, "_pl": pl}


# ───────────────────────────── controlli ─────────────────────────────
def checks(parsed: dict) -> dict:
    """Controlli automatici di una partita. Restituisce {"checks_failed": "a;b" | "", "status": "ok" | "incoerente", dettagli}."""
    m, ev, team, pl = parsed["match"], parsed["events"], parsed["team"], parsed["_pl"]
    failed = []
    score = {"h": m["hg"], "a": m["ag"]}
    # 1. gol dagli eventi (squadra che beneficia) = risultato
    eg = {"h": 0, "a": 0}
    for e in ev:
        if e["is_goal"] and e["side"] in eg:
            eg[e["side"]] += 1
    m["goals_events_h"], m["goals_events_a"] = eg["h"], eg["a"]
    if eg != score:
        failed.append("gol_eventi")
    tm = {t["side"]: t for t in team}
    if not tm or len(tm) < 2 or len(pl) == 0:
        failed.append("dati_mancanti")
    else:
        # 2. gol della squadra = gol dei suoi giocatori + autogol dei giocatori avversari
        for side, other in (("h", "a"), ("a", "h")):
            s_goals = pl[pl["side"] == side]["goals"].sum() + pl[pl["side"] == other]["own_goals"].sum()
            if abs(s_goals - score[side]) > 0.5:
                failed.append(f"gol_giocatori_{side}")
        # 3. somma dei giocatori = squadra
        for col_p, col_t, nm in (("total_shots", "totalShots", "tiri"), ("shots_on_target", "shotsOnTarget", "tiri_in_porta"), ("fouls_committed", "foulsCommitted", "falli"),
                                 ("saves", "saves", "parate"), ("yellow_cards_stat", "yellowCards", "gialli_stat"), ("red_cards_stat", "redCards", "rossi_stat")):
            for side in ("h", "a"):
                sp = pl[pl["side"] == side][col_p].sum()
                st = tm[side][col_t]
                if not (np.isnan(st)) and abs(sp - st) > 0.5:
                    failed.append(f"somma_{nm}_{side}")
        # statistiche di squadra tutte a zero (boxscore vuoto)
        if all((tm[s_]["totalShots"] == 0 and tm[s_]["foulsCommitted"] == 0) for s_ in ("h", "a")):
            failed.append("boxscore_vuoto")
    m["checks_failed"] = ";".join(failed)
    m["status"] = "ok" if not failed else "incoerente"
    return m


def fd_compare(m: dict, team: list, fd_dir: str, cache: dict) -> dict:
    """Confronto con football-data.co.uk (se la partita e' gia' nel CSV): tiri, tiri in porta, corner, falli, gialli (due convenzioni), rossi."""
    from predictions import espn as espn_mod
    out = {"fd_found": False}
    lg = m["league"]
    y = season_of(m["date"])
    f = os.path.join(fd_dir, f"{str(y)[2:]}{str(y + 1)[2:]}_{DIV[lg]}.csv")
    if f not in cache:
        try:
            x = pd.read_csv(f, encoding="latin-1", on_bad_lines="skip", low_memory=False)
            x["d"] = pd.to_datetime(x["Date"], dayfirst=True, format="mixed", errors="coerce")
            cache[f] = x
        except (OSError, ValueError):
            cache[f] = None
    x = cache[f]
    if x is None:
        return out
    day = pd.Timestamp(m["date"])
    best, bs = None, 0.7
    for _, r in x[(x["d"] - day).abs() <= pd.Timedelta(days=1)].iterrows():
        sh = max(espn_mod._sim(r["HomeTeam"], n) for n in espn_mod._names_for(m["home"], m["home"]))
        sa = max(espn_mod._sim(r["AwayTeam"], n) for n in espn_mod._names_for(m["away"], m["away"]))
        if min(sh, sa) > bs:
            best, bs = r, min(sh, sa)
    if best is None:
        return out
    out["fd_found"] = True
    tm = {t["side"]: t for t in team}
    eq = {}
    for nm, (ch, ca), col in (("tiri", ("HS", "AS"), "totalShots"), ("tiri_in_porta", ("HST", "AST"), "shotsOnTarget"), ("corner", ("HC", "AC"), "wonCorners"), ("falli", ("HF", "AF"), "foulsCommitted")):
        ok = []
        for side, c in (("h", ch), ("a", ca)):
            v = best.get(c)
            ok.append(bool(pd.notna(v) and abs(float(v) - tm[side][col]) < 0.5))
        eq[nm] = all(ok)
    # gialli: convenzione A = soli eventi «Yellow Card»; convenzione B = A + secondi gialli
    for conv, col in (("eventi", "yellows_events"), ("eventi_piu_secondo", "yellows_incl_second")):
        eq[f"gialli_{conv}"] = all(bool(pd.notna(best.get(c)) and abs(float(best.get(c)) - tm[s_][col]) < 0.5) for s_, c in (("h", "HY"), ("a", "AY")))
    eq["rossi"] = all(bool(pd.notna(best.get(c)) and abs(float(best.get(c)) - tm[s_]["reds_events"]) < 0.5) for s_, c in (("h", "HR"), ("a", "AR")))
    out.update({f"fd_eq_{k}": v for k, v in eq.items()})
    return out


# ───────────────────────────── archivio ─────────────────────────────
KEYS = {"events": ["espn_id", "seq"], "players": ["espn_id", "player_id"], "team": ["espn_id", "side"], "matches": ["espn_id"]}


def upsert_csv(path: str, rows: pd.DataFrame, key: list):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if rows.empty:
        return
    if os.path.exists(path):
        old = pd.read_csv(path, dtype={"espn_id": str, "player_id": str, "team_id": str})
        gone = set(rows["espn_id"].astype(str))
        old = old[~old["espn_id"].astype(str).isin(gone)]
        rows = pd.concat([old, rows], ignore_index=True)
    rows = rows.sort_values(["date", "league", "espn_id"] + [k for k in key if k not in ("espn_id",)], kind="stable")
    rows.to_csv(path, index=False, compression="gzip")


def read_table(d: str, kind: str) -> pd.DataFrame:
    fs = sorted(f for f in os.listdir(d) if f.startswith(kind + "_") and f.endswith(".csv.gz")) if os.path.isdir(d) else []
    if not fs:
        return pd.DataFrame()
    return pd.concat([pd.read_csv(os.path.join(d, f), dtype={"espn_id": str, "player_id": str, "team_id": str}) for f in fs], ignore_index=True)


class Client:
    def __init__(self, pause, max_requests, log):
        self.pause, self.max_requests, self.n, self.log = pause, max_requests, 0, log
        self.s = requests.Session()
        self.s.headers.update(HEADERS)

    def get(self, what, code, **params):
        """(json | None, errore | None). Pausa prima di ogni richiesta; un solo nuovo tentativo (dopo RETRY_WAIT) per errori di rete, 429 e 5xx."""
        last = None
        for attempt in (0, 1):
            if self.n >= self.max_requests:
                return None, "tetto_richieste"
            time.sleep(self.pause if attempt == 0 else RETRY_WAIT)
            self.n += 1
            try:
                r = self.s.get(BASE.format(code=code, what=what), params=params, timeout=40)
                if r.status_code == 200:
                    return r.json(), None
                last = f"http_{r.status_code}"
                if r.status_code < 500 and r.status_code != 429:
                    return None, last
            except (requests.RequestException, ValueError) as e:
                last = type(e).__name__
        return None, last


def load_state(d):
    f = os.path.join(d, "state.json")
    return json.load(open(f, encoding="utf-8")) if os.path.exists(f) else {}


def run(a, log=print):
    d = a.dir
    os.makedirs(d, exist_ok=True)
    cache_dir = a.cache
    os.makedirs(cache_dir, exist_ok=True)
    today = datetime.now(timezone.utc).date()
    until = a.until or (today - timedelta(days=1)).strftime("%Y-%m-%d")
    since = a.since or START
    hist = pd.read_csv(a.history, usecols=["league", "match_date"], dtype=str)
    hist = hist[hist["league"].isin(CODES) & (hist["match_date"] >= since) & (hist["match_date"] <= until)]
    pairs = sorted(set(zip(hist["match_date"], hist["league"])))
    days_f, fail_f = os.path.join(d, "days.csv"), os.path.join(d, "failures.csv")
    days = pd.read_csv(days_f, dtype=str) if os.path.exists(days_f) else pd.DataFrame(columns=["league", "date", "history_matches", "espn_final", "collected", "status", "checked_at"])
    fails = pd.read_csv(fail_f, dtype={"espn_id": str}) if os.path.exists(fail_f) else pd.DataFrame(columns=["espn_id", "league", "date", "step", "reason", "attempts", "last_try_utc"])
    done_pairs = {(r.date, r.league) for r in days.itertuples() if r.status == "done"}
    have = set(read_table(d, "matches")["espn_id"].astype(str)) if len(read_table(d, "matches")) else set()
    todo = [(dt, lg) for dt, lg in pairs if (dt, lg) not in done_pairs]
    log(f"ESPN: {len(pairs)} (giorno, campionato) con partite dal {since} al {until}; da raccogliere {len(todo)}; summary gia' raccolti {len(have)}")
    cli = Client(a.pause, a.max_requests, log)
    n_sum, n_ok, n_fail, stop = 0, 0, 0, False
    buf = {"events": [], "players": [], "team": [], "matches": []}
    fd_cache = {}
    fd_dir = os.path.join(REPO_ROOT, "data", "cache")
    now_s = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")
    for dt, lg in todo:
        if stop:
            break
        board, err = cli.get("scoreboard", CODES[lg], dates=dt.replace("-", ""))
        if board is None:
            log(f"  {lg} {dt}: scoreboard non disponibile ({err}): rimandato")
            fails = pd.concat([fails, pd.DataFrame([{"espn_id": "", "league": lg, "date": dt, "step": "scoreboard", "reason": err, "attempts": 1, "last_try_utc": now_s}])], ignore_index=True)
            continue
        finals = [e for e in board.get("events", []) if e["status"]["type"]["state"] == "post"]
        n_hist = int(((hist["match_date"] == dt) & (hist["league"] == lg)).sum())
        collected, pending = 0, 0
        for e in finals:
            eid = str(e["id"])
            if eid in have:
                collected += 1
                continue
            prev = fails[(fails["espn_id"] == eid) & (fails["step"] == "summary")]
            if len(prev) and int(prev["attempts"].max()) >= MAX_ATTEMPTS:
                collected += 1                       # rinuncia registrata
                continue
            if n_sum >= a.max_summaries:
                pending += 1
                stop = True
                continue
            cf = os.path.join(cache_dir, f"{CODES[lg]}_{eid}.json")
            s, err = None, None
            if os.path.exists(cf):
                s = json.load(open(cf, encoding="utf-8"))
            else:
                n_sum += 1
                s, err = cli.get("summary", CODES[lg], event=eid)
                if s is not None:
                    json.dump(s, open(cf, "w", encoding="utf-8"), ensure_ascii=False)
            try:
                if s is None:
                    raise RuntimeError(err or "sconosciuto")
                parsed = parse_summary(s, lg, str(e["date"])[:10])
                m = checks(parsed)
                m.update(fd_compare(m, parsed["team"], fd_dir, fd_cache))
                for k_, rows in (("events", parsed["events"]), ("players", parsed["players"]), ("team", parsed["team"]), ("matches", [m])):
                    buf[k_] += rows
                collected += 1
                n_ok += 1
                have.add(eid)
                log(f"  {lg} {dt} {m['home']} - {m['away']} {m['hg']}-{m['ag']}: {m['status']}" + (f" ({m['checks_failed']})" if m["checks_failed"] else ""))
            except Exception as ex:                  # una partita che fallisce non ferma le altre
                n_fail += 1
                att = int(prev["attempts"].max()) + 1 if len(prev) else 1
                fails = fails[~((fails["espn_id"] == eid) & (fails["step"] == "summary"))]
                fails = pd.concat([fails, pd.DataFrame([{"espn_id": eid, "league": lg, "date": dt, "step": "summary", "reason": f"{type(ex).__name__}: {str(ex)[:80]}", "attempts": att, "last_try_utc": now_s}])], ignore_index=True)
                log(f"  {lg} {dt} evento {eid}: NON raccolto ({type(ex).__name__}: {str(ex)[:80]}), tentativo {att}/{MAX_ATTEMPTS}")
                pending += 0 if att >= MAX_ATTEMPTS else 1
        status = "done" if pending == 0 and not (stop and n_sum >= a.max_summaries and finals and collected < len(finals)) else "partial"
        if dt >= (today - timedelta(days=1)).strftime("%Y-%m-%d") and len(finals) < n_hist:
            status = "partial"                        # partite di ieri non ancora finali su ESPN: si riprova
        days = days[~((days["league"] == lg) & (days["date"] == dt))]
        days = pd.concat([days, pd.DataFrame([{"league": lg, "date": dt, "history_matches": n_hist, "espn_final": len(finals), "collected": collected, "status": status, "checked_at": now_s}])], ignore_index=True)
        if len(finals) != n_hist:
            log(f"  AVVISO {lg} {dt}: {n_hist} partite nello storico, {len(finals)} finali su ESPN")
        flush(d, buf)
        days.to_csv(days_f, index=False)
        fails.to_csv(fail_f, index=False)
    flush(d, buf)
    days.to_csv(days_f, index=False)
    fails.to_csv(fail_f, index=False)
    recheck(d, fd_dir, fd_cache, log)
    st = load_state(d)
    full = sorted(r.date for r in days.itertuples() if r.status == "done")
    st.update(start=START, last_run_utc=now_s, summaries_this_run=n_sum, ok_this_run=n_ok, failed_this_run=n_fail, requests_this_run=cli.n, pending_pairs=int(len(todo) - sum(1 for dt, lg in todo if ((days["date"] == dt) & (days["league"] == lg) & (days["status"] == "done")).any())),
              last_success_date=full[-1] if full else st.get("last_success_date"), matches_total=int(len(have)))
    json.dump(st, open(os.path.join(d, "state.json"), "w", encoding="utf-8"), indent=1)
    log(f"ESPN: raccolte {n_ok} partite ({n_sum} summary, {cli.n} richieste), {n_fail} non raccolte; in attesa {st['pending_pairs']} (giorno, campionato)")
    return 0


def flush(d, buf):
    if not buf["matches"]:
        return
    ev, pl, tm, mt = (pd.DataFrame(buf[k]) for k in ("events", "players", "team", "matches"))
    for kind, df in (("events", ev), ("players", pl), ("team", tm), ("matches", mt)):
        if df.empty:
            continue
        df["season"] = df["date"].map(season_of)
        for sea, g in df.groupby("season"):
            upsert_csv(os.path.join(d, f"{kind}_{sea}.csv.gz"), g.drop(columns="season"), KEYS[kind])
    for k in buf:
        buf[k] = []


def recheck(d, fd_dir, fd_cache, log):
    """Ricalcola il confronto con football-data per le partite raccolte senza riga nel CSV (il CSV si aggiorna con ritardo)."""
    mt = read_table(d, "matches")
    if mt.empty or "fd_found" not in mt:
        return
    pend = mt[~mt["fd_found"].fillna(False).astype(bool)]
    if pend.empty:
        return
    tm = read_table(d, "team")
    upd = []
    for _, r in pend.iterrows():
        t = tm[tm["espn_id"].astype(str) == str(r["espn_id"])].to_dict("records")
        if len(t) < 2:
            continue
        res = fd_compare(r.to_dict(), t, fd_dir, fd_cache)
        if res.get("fd_found"):
            row = r.to_dict()
            row.update(res)
            upd.append(row)
    if upd:
        df = pd.DataFrame(upd)
        df["season"] = df["date"].map(season_of)
        for sea, g in df.groupby("season"):
            upsert_csv(os.path.join(d, f"matches_{sea}.csv.gz"), g.drop(columns="season"), KEYS["matches"])
        log(f"ESPN: confronto con football-data aggiornato per {len(upd)} partite")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--since")
    ap.add_argument("--until")
    ap.add_argument("--history", default=os.path.join(REPO_ROOT, "docs", "history.csv"))
    ap.add_argument("--dir", default=os.path.join(REPO_ROOT, "data", "espn"))
    ap.add_argument("--cache", default=os.path.join(REPO_ROOT, "data", "cache", "espn_summaries"))
    ap.add_argument("--max-summaries", type=int, default=MAX_SUMMARIES)
    ap.add_argument("--max-requests", type=int, default=MAX_REQUESTS)
    ap.add_argument("--pause", type=float, default=PAUSE)
    ap.add_argument("--recheck", action="store_true")
    a = ap.parse_args(argv)
    try:
        if a.recheck:
            recheck(a.dir, os.path.join(REPO_ROOT, "data", "cache"), {}, print)
            return 0
        return run(a)
    except Exception as ex:                          # mai bloccare il workflow
        print(f"ESPN: raccolta interrotta ({type(ex).__name__}: {str(ex)[:150]}); il resto del workflow continua")
        return 0


if __name__ == "__main__":
    sys.exit(main())
