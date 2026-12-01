#!/usr/bin/env python3
"""Sonda di ESPN come seconda fonte per eventi e giocatori (round 13, backtest/round13_parts/ESPN.md). SOLO sonda: tetto rigido di richieste (contatore persistente in
data/cache/espn_probe/count.json), pausa >= 1,5 s, nessun download massivo, risposte grezze in data/cache/espn_probe/ (ignorata da git). Nessuna chiave.

Endpoint pubblici (non documentati) gia' usati dal progetto come ripiego (predictions/espn.py):
  scoreboard: https://site.api.espn.com/apis/site/v2/sports/soccer/{codice}/scoreboard?dates=AAAAMMGG[-AAAAMMGG]
  summary:    https://site.api.espn.com/apis/site/v2/sports/soccer/{codice}/summary?event={id}

Uso:  python scripts/espn_probe.py board <codice> <date>        # scoreboard (una richiesta), salva il JSON
      python scripts/espn_probe.py summary <codice> <event_id>  # summary di una partita (una richiesta)
      python scripts/espn_probe.py ci                            # una partita, per il workflow manuale probe_sources.yml (2 richieste)"""
import json
import os
import sys
import time

import requests

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(REPO_ROOT, "data", "cache", "espn_probe")
BASE = "https://site.api.espn.com/apis/site/v2/sports/soccer/{code}/{what}"
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; football-predictor/1.0)"}
CAP = int(os.environ.get("ESPN_PROBE_CAP", "48"))
PAUSE = 1.5
CODES = {"I1": "ita.1", "E0": "eng.1", "D1": "ger.1", "SP1": "esp.1", "F1": "fra.1"}


def _count():
    fp = os.path.join(OUT, "count.json")
    return json.load(open(fp)) if os.path.exists(fp) else {"n": 0, "log": []}


def get(what, code, **params):
    """Una richiesta (conteggiata e con pausa); restituisce (status, json | None, secondi, byte, intestazioni utili)."""
    os.makedirs(OUT, exist_ok=True)
    st = _count()
    if st["n"] >= CAP:
        raise SystemExit(f"TETTO RAGGIUNTO: {st['n']}/{CAP} richieste gia' usate. Nessuna richiesta fatta.")
    st["n"] += 1
    st["log"].append({"n": st["n"], "what": what, "code": code, "params": params, "utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
    json.dump(st, open(os.path.join(OUT, "count.json"), "w"), indent=1)
    time.sleep(PAUSE)
    t0 = time.time()
    r = requests.get(BASE.format(code=code, what=what), params=params, headers=HEADERS, timeout=40)
    dt = time.time() - t0
    try:
        d = r.json()
    except ValueError:
        d = None
    hd = {k: r.headers.get(k) for k in ("content-type", "cache-control", "server", "x-ratelimit-remaining", "retry-after", "access-control-allow-origin") if r.headers.get(k)}
    return r.status_code, d, round(dt, 2), len(r.content), hd


def save(name, d):
    json.dump(d, open(os.path.join(OUT, name), "w", encoding="utf-8"), ensure_ascii=False)


def board(code, dates):
    s, d, dt, n, hd = get("scoreboard", code, dates=dates)
    print(f"[{_count()['n']}/{CAP}] scoreboard {code} {dates}: HTTP {s}, {n} byte, {dt}s, eventi {len((d or {}).get('events', []))}, {hd}")
    if d:
        save(f"board_{code}_{dates}.json", d)
    return d


def summary(code, eid):
    s, d, dt, n, hd = get("summary", code, event=eid)
    print(f"[{_count()['n']}/{CAP}] summary {code} {eid}: HTTP {s}, {n} byte, {dt}s, chiavi {sorted((d or {}).keys())[:14]}")
    if d:
        save(f"summary_{code}_{eid}.json", d)
    return d


def ci():
    """Una partita (Serie A, ultima domenica o sabato con partite finite): scoreboard (una data per richiesta, gli intervalli danno HTTP 400) + summary; esce con 0 anche se bloccato (serve il rapporto)."""
    import datetime as dt_
    today = dt_.datetime.utcnow().date()
    days = [today - dt_.timedelta(days=k) for k in range(1, 9)]
    cand = [d for d in days if d.weekday() == 6] + [d for d in days if d.weekday() == 5]
    try:
        evs, tried = [], 0
        for d in cand[:3]:
            tried += 1
            b = board("ita.1", d.strftime("%Y%m%d"))
            evs = [e for e in (b or {}).get("events", []) if e["status"]["type"]["state"] == "post"]
            if evs:
                break
        if not evs:
            print(f"nessuna partita finita nei {tried} giorni provati")
            return 0
        e = evs[-1]
        d = summary("ita.1", e["id"])
        if d:
            ro = d.get("rosters") or []
            ke = d.get("keyEvents") or []
            print("partita:", e["name"], e["date"][:10], "| keyEvents:", len(ke), "| rosters:", len(ro), "| giocatori con statistiche:",
                  sum(1 for t in ro for p in t.get("roster", []) if p.get("stats")), "| boxscore squadre:", len((d.get("boxscore") or {}).get("teams", [])))
    except SystemExit:
        raise
    except Exception as ex:
        print("ESPN ERRORE:", type(ex).__name__, str(ex)[:120])
    return 0


if __name__ == "__main__" and sys.argv[1] != "depth":
    m = sys.argv[1]
    if m == "board":
        board(sys.argv[2], sys.argv[3])
    elif m == "summary":
        summary(sys.argv[2], sys.argv[3])
    else:
        sys.exit(ci())


# ───────────────────────────── profondita' storica ─────────────────────────────
SEASON_FILE = {"2016/17": "1617", "2019/20": "1920", "2022/23": "2223"}
SUMMARY_CELLS = {("2016/17", c) for c in CODES} | {("2019/20", "I1"), ("2019/20", "E0"), ("2022/23", "I1"), ("2022/23", "E0")}


def candidate_dates(season, div):
    """Date con almeno 3 partite nel CSV di football-data (cache locale), intorno alla decima giornata: ordinate per vicinanza al 25% della stagione."""
    import pandas as pd
    x = pd.read_csv(os.path.join(REPO_ROOT, "data", "cache", f"{SEASON_FILE[season]}_{div}.csv"), encoding="latin-1", on_bad_lines="skip", low_memory=False)
    x["d"] = pd.to_datetime(x["Date"], dayfirst=True, format="mixed", errors="coerce")
    c = x.groupby("d").size()
    c = c[c >= 3]
    ds = sorted(c.index)
    target = ds[len(ds) // 4]
    return [d.strftime("%Y%m%d") for d in sorted(ds, key=lambda d: abs((d - target).days))]


def block_report(ev, sm=None):
    """Blocchi presenti per una partita: dal riepilogo dello scoreboard (`ev`) e, se c'e', dal summary `sm`."""
    comp = ev["competitions"][0]
    det = comp.get("details") or []
    out = {"stato": ev["status"]["type"]["state"], "dettagli(eventi)": len(det), "gol": sum(1 for x in det if x.get("scoringPlay")),
           "cartellini": sum(1 for x in det if x.get("yellowCard") or x.get("redCard")),
           "stat_squadra": sorted({s["name"] for c in comp["competitors"] for s in (c.get("statistics") or [])} & {"totalShots", "shotsOnTarget", "wonCorners", "foulsCommitted", "saves"})}
    if sm:
        ro = sm.get("rosters") or []
        pl = [p for t in ro for p in t.get("roster", [])]
        keys = sm.get("keyEvents") or []
        out.update({"keyEvents": len(keys), "sostituzioni": sum(1 for k in keys if k["type"]["text"] == "Substitution"), "rosters(giocatori)": len(pl),
                    "giocatori con stats": sum(1 for p in pl if p.get("stats")), "con posizione": sum(1 for p in pl if p.get("position")), "titolari": sum(1 for p in pl if p.get("starter")),
                    "boxscore squadre": len((sm.get("boxscore") or {}).get("teams", [])),
                    "stat_giocatore": sorted({s["name"] for p in pl for s in (p.get("stats") or [])} & {"totalShots", "shotsOnTarget", "foulsCommitted", "foulsSuffered", "saves", "yellowCards", "redCards", "totalGoals", "goalAssists"})})
    return out


def depth():
    res = {}
    for season in SEASON_FILE:
        for div, code in CODES.items():
            dates = candidate_dates(season, div)
            cell = {"tentativi": []}
            ev_ok = None
            for k, dt in enumerate(dates[:3]):                       # la prima data piu' al massimo altre 2 partite/giorni prima di concludere
                b = board(code, dt)
                evs = [e for e in (b or {}).get("events", []) if e["status"]["type"]["state"] == "post"]
                cell["tentativi"].append({"data": dt, "eventi": len(evs)})
                good = [e for e in evs if (e["competitions"][0].get("details") or []) and any(s["name"] == "totalShots" for c in e["competitions"][0]["competitors"] for s in (c.get("statistics") or []))]
                if good:
                    ev_ok = good[0]
                    break
                if evs and k == 2:
                    ev_ok = evs[0]
            if ev_ok is None:
                cell["esito"] = "nessuna partita con dati"
                res[f"{season}|{div}"] = cell
                continue
            sm = summary(code, ev_ok["id"]) if (season, div) in SUMMARY_CELLS else None
            cell.update(partita=ev_ok["name"], data=ev_ok["date"][:10], id=ev_ok["id"], blocchi=block_report(ev_ok, sm))
            res[f"{season}|{div}"] = cell
    json.dump(res, open(os.path.join(OUT, "depth.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for key, c in res.items():
        print(key, c.get("partita"), c.get("data"), json.dumps(c.get("blocchi"), ensure_ascii=False)[:330], "| tentativi", len(c["tentativi"]))


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "depth":
    depth()
