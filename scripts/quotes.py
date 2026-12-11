#!/usr/bin/env python3
"""Archivio LOCALE delle quote MyCombo (round 20, protocollo in backtest/round20_parts/prereg.md). Nessuno scraping e nessuna chiamata di rete: le quote le inserisci tu a mano.
I dati stanno in data/private/ (cartella in .gitignore: non va mai nel repository).

  python scripts/quotes.py add                       # incolla la riga copiata da «Copia per archivio» (sito, «componi tu»); chiede bookmaker, quota, giocata, puntata
  python scripts/quotes.py add --line '<riga>' --quote Sisal=3.10:y:5 --quote Snai=3.25 [--force] [--replace] [--yes]
        --quote BOOKMAKER=QUOTA[:y|n[:PUNTATA]]  (ripetibile: piu' bookmaker sulla stessa combo); --force = accetta una partita gia' iniziata (solo per prove);
        --replace = sostituisce la quota gia' registrata dello stesso bookmaker; --yes = non chiede conferma davanti agli avvisi
  python scripts/quotes.py settle                    # chiude le righe delle partite finite (docs/history.csv + statistiche reali)
  python scripts/quotes.py report                    # scrive data/private/report_quotes.html
Opzione globale --dir CARTELLA (default data/private): per prove su una cartella temporanea.
Ogni `add` fa prima un backup datato del CSV in data/private/backup/."""
import argparse
import html
import json
import os
import shutil
import sys
from datetime import datetime, timezone

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO_ROOT)
import numpy as np
import pandas as pd

from config import MYCOMBO_VERSION, STATS_VERSION
from predictions import mycombo as MC

DEFAULT_DIR = os.path.join(REPO_ROOT, "data", "private")
CSV_NAME, REPORT_NAME = "mycombo_quotes.csv", "report_quotes.html"
COLS = ["id", "league", "match_date", "kickoff_utc", "home", "away", "legs", "k", "family", "p_model", "fair_odds", "n_scen", "mc_version", "stats_version", "emitted_at",
        "bookmaker", "odds", "played", "stake", "added_at", "settled", "hit", "leg_hits", "settled_on"]
DOMAINS = ["risultato", "gol", "tiri", "tiri in porta", "corner", "falli", "gialli", "parate", "espulsione"]
STAT_DOMAIN = {"tiri": "tiri", "sot": "tiri in porta", "corner": "corner", "falli": "falli", "gialli": "gialli", "par": "parate"}
MIN_VERDICT = 200
N_BOOT = 2000


# ───────────────────────────── codici delle giocate ─────────────────────────────
def decode(c: str):
    """Codice testuale del sito (predictions/mycombo_js.py: code) -> specifica del catalogo (predictions/mycombo.py)."""
    p = c.split(":")
    k = p[0]
    if k in ("res", "htres"):
        return (k, tuple(int(x) for x in p[1].split(",")))
    if k == "gtot":
        return ("gtot", p[1], float(p[2]))
    if k == "btts":
        return ("btts", p[1] == "1")
    if k == "htou":
        return ("htou", float(p[1]))
    if k == "team":
        return ("team", p[1], p[2], p[3], float(p[4]))
    if k == "tot":
        return ("tot", p[1], p[2], float(p[3]))
    if k == "red":
        return ("red", p[1] == "1")
    raise ValueError(f"codice di giocata sconosciuto: {c!r}")


def domain(spec) -> str:
    k = spec[0]
    if k in ("res", "htres"):
        return "risultato"
    if k in ("gtot", "btts", "htou"):
        return "gol"
    if k in ("team", "tot"):
        return STAT_DOMAIN[spec[1]]
    if k == "red":
        return "espulsione"
    raise ValueError(spec)


def family_of(codes: list) -> str:
    """Famiglia = insieme ordinato dei domini delle gambe (ordine fisso di DOMAINS) + numero di giocate: es. «gol+tiri in porta|3»."""
    doms = {domain(decode(c)) for c in codes}
    return "+".join(d for d in DOMAINS if d in doms) + f"|{len(codes)}"


def combo_key(rid: str, codes: list) -> str:
    return rid + "|" + "+".join(sorted(codes))


# ───────────────────────────── CSV ─────────────────────────────
def paths(d):
    return os.path.join(d, CSV_NAME), os.path.join(d, "backup"), os.path.join(d, REPORT_NAME)


def load(d) -> pd.DataFrame:
    f = paths(d)[0]
    if not os.path.exists(f):
        return pd.DataFrame(columns=COLS)
    df = pd.read_csv(f, dtype={c: str for c in ("id", "league", "match_date", "kickoff_utc", "home", "away", "legs", "family", "mc_version", "stats_version", "emitted_at", "bookmaker", "added_at", "leg_hits", "settled_on")})
    for c in COLS:
        if c not in df:
            df[c] = np.nan
    return df[COLS]


def save(df: pd.DataFrame, d: str, backup: bool = False):
    os.makedirs(d, exist_ok=True)
    f, bk, _ = paths(d)
    if backup and os.path.exists(f):
        os.makedirs(bk, exist_ok=True)
        shutil.copy2(f, os.path.join(bk, f"mycombo_quotes_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}.csv"))
    out = df.copy()
    for c in ("p_model",):
        out[c] = out[c].astype(float).round(5)
    out.to_csv(f, index=False)


# ───────────────────────────── add ─────────────────────────────
def parse_line(text: str) -> dict:
    d = json.loads(text.strip())
    for k in ("id", "ko", "legs", "p", "mc", "sv", "at"):
        if k not in d:
            raise ValueError(f"riga incompleta: manca «{k}»")
    if not isinstance(d["legs"], list) or len(d["legs"]) < 2:
        raise ValueError("servono almeno 2 giocate")
    if d.get("fair") is None or not d["p"] > 0:
        raise ValueError("combo con probabilità zero: nessuna quota equa")
    [decode(c) for c in d["legs"]]                                           # codici validi
    parts = d["id"].split("|")
    if len(parts) != 4:
        raise ValueError("id partita non valido (atteso lega|data|casa|ospite)")
    return d


def parse_quote(q: str) -> dict:
    """BOOKMAKER=QUOTA[:y|n[:PUNTATA]]"""
    book, _, rest = q.partition("=")
    parts = rest.split(":")
    odds = float(parts[0].replace(",", "."))
    played = (parts[1].strip().lower() in ("y", "s", "si", "sì", "1", "yes")) if len(parts) > 1 and parts[1].strip() else False
    stake = float(parts[2].replace(",", ".")) if len(parts) > 2 and parts[2].strip() else np.nan
    if not book.strip() or not odds > 1:
        raise ValueError(f"quota non valida: {q!r} (atteso BOOKMAKER=QUOTA con QUOTA > 1)")
    return {"bookmaker": book.strip(), "odds": odds, "played": int(played), "stake": stake}


def warnings_for(d: dict, now: datetime, docs_dir: str) -> tuple:
    """(errori bloccanti, avvisi)."""
    errs, warns = [], []
    ko = datetime.strptime(d["ko"], "%Y-%m-%d %H:%M").replace(tzinfo=timezone.utc)
    if now >= ko:
        errs.append(f"la partita è già iniziata (calcio d'inizio {d['ko']} UTC, ora {now.strftime('%Y-%m-%d %H:%M')} UTC)")
    if d["mc"] != MYCOMBO_VERSION or d["sv"] != STATS_VERSION:
        warns.append(f"versioni della riga ({d['mc']} / {d['sv']}) diverse da quelle del codice locale ({MYCOMBO_VERSION} / {STATS_VERSION})")
    pj = os.path.join(docs_dir, "predictions.json")
    if os.path.exists(pj):
        try:
            pr = json.load(open(pj, encoding="utf-8"))
            if pr.get("generated_at") != d["at"]:
                warns.append(f"la riga è del {d['at']} ma le previsioni nel repository locale sono del {pr.get('generated_at')}: se la riga è più vecchia potrebbe non venire dalle previsioni correnti (git pull per allinearle)")
            lk, date, home, away = d["id"].split("|")
            fx = (pr.get("leagues", {}).get(lk) or {}).get("fixtures", [])
            if not any(f["date"] == date and f["home"] == home and f["away"] == away for f in fx):
                warns.append("la partita non è tra le previsioni correnti del repository locale")
        except (OSError, ValueError):
            warns.append("docs/predictions.json non leggibile: impossibile confrontare con le previsioni correnti")
    else:
        warns.append("docs/predictions.json non trovato: impossibile confrontare con le previsioni correnti")
    return errs, warns


def cmd_add(a):
    now = datetime.now(timezone.utc)
    line = a.line or input("Incolla la riga copiata da «Copia per archivio»: ")
    try:
        d = parse_line(line)
    except (ValueError, json.JSONDecodeError) as e:
        print(f"Riga non valida: {e}")
        return 2
    errs, warns = warnings_for(d, now, os.path.join(REPO_ROOT, "docs"))
    for w in warns:
        print("AVVISO:", w)
    for e in errs:
        print(("ATTENZIONE (ignorato con --force): " if a.force else "ERRORE: ") + e)
    if errs and not a.force:
        return 3
    interactive = not a.quote
    if warns and interactive and not a.yes:
        if input("Continuare comunque? [s/N] ").strip().lower() not in ("s", "si", "sì", "y", "yes"):
            return 4
    quotes = []
    try:
        if a.quote:
            quotes = [parse_quote(q) for q in a.quote]
        else:
            while True:
                book = input("Bookmaker (invio per finire): ").strip()
                if not book:
                    break
                odds = input("  Quota offerta: ").strip()
                played = input("  Giocata? [s/N] ").strip()
                stake = input("  Puntata (facoltativa, invio per saltare): ").strip()
                quotes.append(parse_quote(f"{book}={odds}:{'y' if played.lower() in ('s', 'si', 'sì', 'y', 'yes') else 'n'}:{stake}"))
    except ValueError as e:
        print(f"Quota non valida: {e}")
        return 2
    if not quotes:
        print("Nessuna quota inserita: niente da salvare.")
        return 2
    lk, date, home, away = d["id"].split("|")
    key = combo_key(d["id"], d["legs"])
    df = load(a.dir)
    keys = (df["id"] + "|" + df["legs"].map(lambda s: "+".join(sorted(str(s).split(" + "))))) if len(df) else pd.Series([], dtype=str)
    new = []
    for q in quotes:
        dup = (keys == key) & (df["bookmaker"].str.lower() == q["bookmaker"].lower()) if len(df) else pd.Series([], dtype=bool)
        if len(df) and dup.any():
            if not a.replace:
                print(f"ERRORE: {q['bookmaker']} ha già una quota su questa combo (usa --replace per sostituirla). Nessuna riga salvata.")
                return 5
            df = df[~dup]
            keys = keys[~dup]
        new.append({"id": d["id"], "league": lk, "match_date": date, "kickoff_utc": d["ko"], "home": home, "away": away, "legs": " + ".join(d["legs"]), "k": len(d["legs"]),
                    "family": family_of(d["legs"]), "p_model": d["p"], "fair_odds": d["fair"], "n_scen": d.get("n"), "mc_version": d["mc"], "stats_version": d["sv"], "emitted_at": d["at"],
                    **q, "added_at": now.strftime("%Y-%m-%d %H:%M:%S"), "settled": 0, "hit": np.nan, "leg_hits": np.nan, "settled_on": np.nan})
    df = pd.concat([df, pd.DataFrame(new, columns=COLS)], ignore_index=True)
    save(df, a.dir, backup=True)
    print(f"Salvate {len(new)} righe in {paths(a.dir)[0]}: {home} - {away} ({date}), famiglia {family_of(d['legs'])}, p modello {d['p']:.3f}, quota equa {d['fair']:.2f}; "
          + ", ".join(f"{q['bookmaker']} {q['odds']:.2f} (margine implicito {100 * (d['fair'] / q['odds'] - 1):+.1f}%, EV {100 * (d['p'] * q['odds'] - 1):+.1f}%)" for q in quotes))
    return 0


# ───────────────────────────── settle ─────────────────────────────
def _ht_from_cache(league: str, date: str, home_dc: str, away_dc: str):
    """Gol del primo tempo per squadra (HTHG, HTAG) dai CSV di football-data.co.uk in cache (data/cache), se la partita c'e'."""
    div = MC.LEAGUE_DIV.get(league)
    if not div or not isinstance(home_dc, str):
        return None
    cache = os.path.join(REPO_ROOT, "data", "cache")
    if not os.path.isdir(cache):
        return None
    day = pd.Timestamp(date)
    for f in sorted(os.listdir(cache), reverse=True):
        if not f.endswith(f"_{div}.csv"):
            continue
        try:
            x = pd.read_csv(os.path.join(cache, f), encoding="latin-1", on_bad_lines="skip", low_memory=False)
            x["d"] = pd.to_datetime(x["Date"], dayfirst=True, format="mixed", errors="coerce")
            m = x[(x["HomeTeam"] == home_dc) & (x["AwayTeam"] == away_dc) & ((x["d"] - day).abs() <= pd.Timedelta(days=1))]
            if len(m) and pd.notna(m.iloc[0].get("HTHG")) and pd.notna(m.iloc[0].get("HTAG")):
                return float(m.iloc[0]["HTHG"]), float(m.iloc[0]["HTAG"])
        except (OSError, ValueError, KeyError):
            continue
    return None


def actuals(h: pd.Series) -> dict:
    """Valori reali di una partita dalla riga di docs/history.csv (come il registro a carta: gol, statistiche per squadra, parate, espulsione); primo tempo per squadra dal CSV in cache."""
    v = {}
    hg, ag = h.get("hg"), h.get("ag")
    v["hg"], v["ag"] = (float(hg), float(ag)) if pd.notna(hg) and pd.notna(ag) else (np.nan, np.nan)
    try:
        sj = json.loads(h["stats_real_json"]) if isinstance(h.get("stats_real_json"), str) else {}
    except ValueError:
        sj = {}
    for stat in ("tiri", "sot", "corner", "gialli", "falli"):
        a, b = (sj.get(stat) or [np.nan, np.nan])
        v[f"{stat}_c"], v[f"{stat}_o"] = float(a), float(b)
    if pd.notna(h.get("saves_real_h")) and pd.notna(h.get("saves_real_a")):
        v["par_c"], v["par_o"] = float(h["saves_real_h"]), float(h["saves_real_a"])
    else:
        v["par_c"] = max(v["sot_o"] - v["ag"], 0.0) if np.isfinite(v["sot_o"]) and np.isfinite(v["ag"]) else np.nan
        v["par_o"] = max(v["sot_c"] - v["hg"], 0.0) if np.isfinite(v["sot_c"]) and np.isfinite(v["hg"]) else np.nan
    v["rosso"] = float(h["red_real"]) if pd.notna(h.get("red_real")) else np.nan
    ht = _ht_from_cache(h["league"], h["match_date"], h.get("home_dc"), h.get("away_dc"))
    v["hth"], v["ath"] = ht if ht else (np.nan, np.nan)
    return v


def cmd_settle(a):
    from predictions import monitor
    df = load(a.dir)
    if df.empty:
        print("Archivio vuoto.")
        return 0
    hist = monitor.load_history()
    idx = {tuple(r): i for i, r in enumerate(hist[monitor.KEY].itertuples(index=False, name=None))}
    n_set = n_wait = n_prov = 0
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    for i in df.index[df["settled"].fillna(0).astype(int) == 0]:
        r = df.loc[i]
        j = idx.get((r["league"], r["match_date"], r["home"], r["away"]))
        if j is None or hist.loc[j, "result"] not in ("H", "D", "A"):
            n_wait += 1
            continue
        h = hist.loc[j]
        if h.get("result_source") == "espn":
            n_prov += 1
            continue
        v = actuals(h)
        specs = [decode(c) for c in str(r["legs"]).split(" + ")]
        if any(not np.isfinite(float(v[k])) for s in specs for k in MC.spec_needs(s)):
            n_wait += 1
            continue
        hits = [bool(MC.eval_spec(s, {k: float(x) for k, x in v.items()})) for s in specs]
        df.at[i, "settled"], df.at[i, "hit"] = 1, int(all(hits))
        df.at[i, "leg_hits"] = "|".join("1" if x else "0" for x in hits)
        df.at[i, "settled_on"] = now
        n_set += 1
    save(df, a.dir)
    print(f"Chiuse {n_set} righe; in attesa {n_wait} (partita non finita o dato mancante); {n_prov} con risultato provvisorio ESPN (si chiudono quando il CSV di football-data si aggiorna).")
    return 0


# ───────────────────────────── report ─────────────────────────────
def ci_block(x, weeks, seed=7):
    """Media e IC 95 % bootstrap a blocchi per settimana (ricampionamento delle settimane)."""
    x = np.asarray(x, float)
    if not len(x):
        return None
    codes, uniq = pd.factorize(np.asarray(weeks))
    sums, cnt = np.bincount(codes, x), np.bincount(codes).astype(float)
    if len(uniq) < 2:
        return float(x.mean()), None, None
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(uniq), size=(N_BOOT, len(uniq)))
    est = sums[idx].sum(1) / cnt[idx].sum(1)
    return float(x.mean()), float(np.percentile(est, 2.5)), float(np.percentile(est, 97.5))


def _f(x, d=1, pct=True):
    if x is None or (isinstance(x, float) and not np.isfinite(x)):
        return "–"
    return (f"{100 * x:+.{d}f}%" if pct else f"{x:+.{d}f}").replace(".", ",")


def _ci(t, d=1, pct=True):
    if t is None:
        return "–"
    if t[1] is None:
        return _f(t[0], d, pct) + " (IC non calcolabile: una sola settimana)"
    return f"{_f(t[0], d, pct)} [{_f(t[1], d, pct)}; {_f(t[2], d, pct)}]"


def group_stats(g: pd.DataFrame) -> dict:
    """Metriche del prereg su un insieme di righe (una per combo e bookmaker)."""
    g = g[g["odds"].notna() & g["p_model"].notna()].copy()
    g["p"] = g["p_model"].astype(float)
    g["q"] = g["odds"].astype(float)
    g["margin"] = (1 / g["p"]) / g["q"] - 1
    g["ev"] = g["p"] * g["q"] - 1
    g["week"] = pd.to_datetime(g["match_date"]).dt.strftime("%G-%V")
    s = g[g["settled"].fillna(0).astype(int) == 1].copy()
    s["hit"] = s["hit"].astype(float)
    uniq = s.drop_duplicates("combo")                                   # ogni combo conta una volta per vinte-contro-attese
    out = {"rows": len(g), "combos": int(g["combo"].nunique()), "closed_combos": int(len(uniq)), "closed_rows": int(len(s)),
           "margin": float(g["margin"].mean()) if len(g) else None, "ev": float(g["ev"].mean()) if len(g) else None}
    if len(uniq):
        out["wins"], out["exp"] = float(uniq["hit"].sum()), float(uniq["p"].sum())
        out["diff_ci"] = ci_block((uniq["hit"] - uniq["p"]).to_numpy(), uniq["week"].to_numpy())
    if len(s):
        pnl = (s["hit"] * s["q"] - 1)
        out["pnl_ci"] = ci_block(pnl.to_numpy(), s["week"].to_numpy())
        pl = s[s["played"].fillna(0).astype(int) == 1]
        st = pl["stake"].astype(float).fillna(1.0)
        out["pnl_played"] = float((st * (pl["hit"] * pl["q"] - 1)).sum()) if len(pl) else None
        out["n_played"] = int(len(pl))
    return out


def verdict(st: dict) -> str:
    if st["closed_combos"] < MIN_VERDICT:
        return f"nessun verdetto (n = {st['closed_combos']} < {MIN_VERDICT})"
    if st["ev"] is None or st["ev"] <= 0:
        return "quota non sopra il prezzo equo"
    ci = st.get("diff_ci")
    if ci and ci[2] is not None and ci[2] < 0:
        return "quota sopra il prezzo equo, ma il modello sovrastima"
    return "quota sopra il prezzo equo, modello calibrato"


def table(head, rows):
    th = "".join(f"<th>{html.escape(h)}</th>" for h in head)
    tr = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return f'<div class="tw"><table><thead><tr>{th}</tr></thead><tbody>{tr}</tbody></table></div>'


CSS = """
:root{--bg:#f6f7f9;--card:#fff;--text:#1a1d21;--muted:#5d6672;--border:#dde1e6;--accent:#2f6fed;--green:#1f9d55;--red:#d64545}
@media (prefers-color-scheme: dark){:root{--bg:#0d1117;--card:#161b22;--text:#e6edf3;--muted:#8b949e;--border:#2b323b;--accent:#58a6ff;--green:#4ade80;--red:#f87171}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);font:15px/1.5 system-ui,-apple-system,Segoe UI,Roboto,sans-serif;padding:16px}
main{max-width:1100px;margin:0 auto}h1{font-size:1.4rem;margin:.2rem 0 .4rem}h2{font-size:1.05rem;margin:0 0 .3rem}
section{background:var(--card);border:1px solid var(--border);border-radius:12px;padding:14px 16px;margin:14px 0}
.note{color:var(--muted);font-size:.8rem;margin:.3rem 0}.tw{overflow-x:auto}table{border-collapse:collapse;width:100%;font-size:.8rem;font-variant-numeric:tabular-nums}
th,td{text-align:left;padding:5px 8px;border-bottom:1px solid var(--border);white-space:nowrap}th{color:var(--muted);font-weight:600}
.pos{color:var(--green);font-weight:700}.neg{color:var(--red);font-weight:700}.warn{border-left:4px solid var(--red);padding:8px 12px;background:var(--card);border-radius:8px;margin:12px 0;font-size:.85rem}
"""


def coverage_html(df: pd.DataFrame) -> str:
    """Sezione «copertura»: combo registrate e chiuse per famiglia e per bookmaker, e quante ne mancano alla soglia per il verdetto (MIN_VERDICT combo chiuse: il verdetto e' solo per famiglia)."""
    def bar(done):
        pctv = min(100, int(round(100 * done / MIN_VERDICT)))
        return f'<div style="background:var(--border);border-radius:6px;height:8px;min-width:90px"><div style="background:var(--accent);width:{pctv}%;height:8px;border-radius:6px"></div></div>'

    out = [f'<section><h2>Copertura: quanto manca ai {MIN_VERDICT} combo chiuse per il verdetto</h2>']
    if df.empty:
        out.append(f'<p class="note">Nessuna combo registrata. Il verdetto per famiglia richiede almeno {MIN_VERDICT} combo <b>chiuse</b> (partita finita e esito calcolato) nella famiglia; '
                   'per ogni famiglia questa sezione mostrerà combo registrate, chiuse e quante ne mancano. Una famiglia è l\'insieme dei domini delle gambe (risultato, gol, tiri, tiri in porta, corner, falli, gialli, parate, espulsione) più il numero di giocate.</p>')
        out.append(table(["Famiglia", "Combo registrate", "Chiuse", "Mancano ai " + str(MIN_VERDICT), "Avanzamento"], [["–", 0, 0, "–", ""]]))
        out.append(table(["Bookmaker", "Righe registrate", "Combo", "Chiuse (righe)", "Mancano ai " + str(MIN_VERDICT), "Avanzamento"], [["–", 0, 0, 0, "–", ""]]))
        return "".join(out) + "</section>"
    d = df.copy()
    d["closed"] = d["settled"].fillna(0).astype(int) == 1
    rows = []
    tot_reg = tot_closed = 0
    for fam, g in sorted(d.groupby("family"), key=lambda kv: (-kv[1]["combo"].nunique(), str(kv[0]))):
        reg, closed = int(g["combo"].nunique()), int(g[g["closed"]]["combo"].nunique())
        tot_reg, tot_closed = tot_reg + reg, tot_closed + closed
        miss = max(0, MIN_VERDICT - closed)
        rows.append([html.escape(str(fam)), reg, closed, ("<b>0</b> (verdetto possibile)" if miss == 0 else str(miss)), bar(closed)])
    rows.append(["<b>Totale</b>", tot_reg, tot_closed, "", ""])
    out.append(table(["Famiglia", "Combo registrate", "Chiuse", "Mancano ai " + str(MIN_VERDICT), "Avanzamento"], rows))
    rows = []
    for bk, g in sorted(d.groupby("bookmaker"), key=lambda kv: str(kv[0]).lower()):
        closed = int(g["closed"].sum())
        miss = max(0, MIN_VERDICT - closed)
        rows.append([html.escape(str(bk)), int(len(g)), int(g["combo"].nunique()), closed, ("<b>0</b>" if miss == 0 else str(miss)), bar(closed)])
    out.append(table(["Bookmaker", "Righe registrate", "Combo", "Chiuse (righe)", "Mancano ai " + str(MIN_VERDICT), "Avanzamento"], rows))
    out.append(f'<p class="note">Il verdetto del prereg si dà per famiglia, con almeno {MIN_VERDICT} combo chiuse (ogni combo conta una volta anche se ha più bookmaker). Per bookmaker la soglia è solo un riferimento di campione: le metriche per bookmaker non hanno verdetto.</p>')
    return "".join(out) + "</section>"


def cmd_report(a):
    df = load(a.dir)
    _, _, out_path = paths(a.dir)
    os.makedirs(a.dir, exist_ok=True)
    df = df.copy()
    df["combo"] = df["id"] + "|" + df["legs"].map(lambda s: "+".join(sorted(str(s).split(" + "))))
    n_c = int(df["combo"].nunique()) if len(df) else 0
    sec = [f'<h1>Archivio quote MyCombo</h1><p class="note">Report locale (non va nel repository) · generato il {datetime.now().strftime("%Y-%m-%d %H:%M")} · protocollo: backtest/round20_parts/prereg.md. '
           f'{len(df)} righe (combo × bookmaker), {n_c} combo, {int((df["settled"].fillna(0) == 1).sum()) if len(df) else 0} righe chiuse. Verdetto per famiglia solo con almeno {MIN_VERDICT} combo chiuse.</p>']

    def block(title, key, order=None, with_verdict=False):
        rows = []
        groups = sorted(df.groupby(key), key=lambda kv: str(kv[0])) if len(df) else []
        for name, g in groups:
            st = group_stats(g)
            r = [html.escape(str(name)), st["combos"], st["closed_combos"], _f(st["margin"]), _f(st["ev"]),
                 f'{st["wins"]:.0f} / {st["exp"]:.2f}' if "wins" in st else "–", _ci(st.get("diff_ci"), 1, True) if "diff_ci" in st else "–", _ci(st.get("pnl_ci"), 1, True) if "pnl_ci" in st else "–",
                 (_f(st["pnl_played"], 2, False) + f' ({st["n_played"]} giocate)') if st.get("pnl_played") is not None else "–"]
            if with_verdict:
                r.insert(3, html.escape(verdict(st)))
            rows.append(r)
        head = [title, "Combo", "Chiuse", "Margine implicito medio", "EV medio (modello)", "Vinte / attese", "Vinte − attese (per combo) [IC 95%]", "P&L a carta per riga, puntata 1 [IC 95%]", "P&L giocate (puntate indicate)"]
        if with_verdict:
            head.insert(3, "Verdetto")
        return f"<section><h2>{html.escape(title)}</h2>" + (table(head, rows) if rows else '<p class="note">Nessun dato.</p>') + "</section>"

    sec.append(coverage_html(df))
    if len(df):
        df["family_k"] = df["family"]
    sec.append(block("Famiglia", "family", with_verdict=True))
    sec.append(block("Bookmaker", "bookmaker"))
    sec.append(block("Numero di giocate", "k"))
    sec.append('<p class="note">Margine implicito = quota equa / quota offerta − 1 (negativo = quota sopra il prezzo equo). EV = p·q − 1 secondo il modello. «Vinte − attese»: media di (vinta − p) con bootstrap a blocchi per settimana. '
               'P&amp;L a carta: puntata fissa di 1 su tutte le combo registrate, giocate o no.</p>')
    # combo con EV > 0
    rows = []
    if len(df):
        ev = df[df["odds"].astype(float) * df["p_model"].astype(float) > 1].copy()
        ev["evv"] = ev["odds"].astype(float) * ev["p_model"].astype(float) - 1
        for _, r in ev.sort_values("evv", ascending=False).iterrows():
            st = "in attesa" if int(r["settled"] or 0) == 0 else ("<span class='pos'>vinta</span>" if float(r["hit"]) == 1 else "<span class='neg'>persa</span>")
            rows.append([html.escape(f"{r['home']} - {r['away']}"), r["match_date"], html.escape(r["legs"]), f"{float(r['p_model']) * 100:.1f}%", f"{float(r['fair_odds']):.2f}", html.escape(str(r["bookmaker"])),
                         f"{float(r['odds']):.2f}", _f(float(r["evv"])), "sì" if int(r["played"] or 0) else "no", st])
    sec.append("<section><h2>Combo con EV &gt; 0 secondo il modello</h2>" + (table(["Partita", "Data", "Gambe", "p modello", "Quota equa", "Bookmaker", "Quota", "EV", "Giocata", "Esito"], rows) if rows
               else '<p class="note">Nessuna combo con quota sopra il prezzo equo.</p>') + '<p class="note">Elenco di controllo, non un consiglio di gioco: p da 4.000 scenari (errore standard fino a ±0,8 punti).</p></section>')
    open(out_path, "w", encoding="utf-8").write('<!doctype html><html lang="it"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Archivio quote MyCombo</title>'
                                                 f'<style>{CSS}</style></head><body><main>{"".join(sec)}</main></body></html>')
    print("Scritto", out_path)
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="Archivio locale delle quote MyCombo")
    ap.add_argument("--dir", default=DEFAULT_DIR)
    sub = ap.add_subparsers(dest="cmd", required=True)
    pa = sub.add_parser("add")
    pa.add_argument("--line")
    pa.add_argument("--quote", action="append", help="BOOKMAKER=QUOTA[:y|n[:PUNTATA]] (ripetibile)")
    pa.add_argument("--force", action="store_true")
    pa.add_argument("--replace", action="store_true")
    pa.add_argument("--yes", action="store_true")
    sub.add_parser("settle")
    sub.add_parser("report")
    a = ap.parse_args(argv)
    return {"add": cmd_add, "settle": cmd_settle, "report": cmd_report}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
