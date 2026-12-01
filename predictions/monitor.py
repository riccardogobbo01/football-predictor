"""
Monitoraggio (Step 8): storico delle previsioni emesse in docs/history.csv e log-loss
mobile di with_xg, without_xg e mercato.

Una riga per partita (chiave: campionato, data, casa, trasferta). Finché la partita non è
stata giocata la riga viene riscritta a ogni esecuzione con l'ultima previsione (quella
emessa più vicina al calcio d'inizio); una volta giocata resta congelata e si aggiungono
i risultati. Per ogni partita si salvano le probabilità:

  model_version  versione del modello che ha emesso la riga (config.MODEL_VERSION); le righe precedenti alla
         colonna valgono config.LEGACY_MODEL_VERSION. La log-loss mobile usa solo la versione corrente.
  referee_source   fonte dell'arbitro: aia | fantacalcio | football-data.org (predictions/referee_sources.py)
  referee, referee_first_seen   arbitro designato (football-data.org) e data/ora UTC in cui e' comparso per la prima volta per
         quella partita (serve a misurare con quanto anticipo vengono designati); yellow_pred / yellow_real = gialli totali
         previsti (ultima emissione) e reali; stats_version = versione del modello delle statistiche (config.STATS_VERSION,
         separata da MODEL_VERSION, che riguarda solo il modello 1X2; le righe precedenti valgono config.LEGACY_STATS_VERSION)
  kickoff  calcio d'inizio (UTC) secondo football-data.org: dopo quell'istante la riga non si riscrive piu' (upsert) e una partita
         gia' iniziata e senza previsione non viene aggiunta: nello storico resta la previsione emessa prima del calcio d'inizio
  p_*    del modello EMESSO (model_used: with_xg, o without_xg se è scattato il ripiego)
  pw_*   di with_xg (vuote se non utilizzabile per quella partita)
  po_*   di without_xg
  mkt_*  del mercato senza margine (metodo power): da football-data.co.uk/fixtures.csv
         al momento dell'emissione; se non c'erano, dalle quote medie del CSV dei risultati
         quando la partita si gioca (mkt_source = "csv_avg")

Salvare entrambi i modelli per ogni partita permette di confrontarli sulle STESSE partite
anche quando in produzione ne viene emesso uno solo.

La log-loss mobile usa le ultime `window` partite giocate, della versione corrente del modello, per cui sono
disponibili contemporaneamente with_xg, without_xg e mercato (stesso insieme per tutti e tre).
"""
import io
import json
import logging
import os
import sys
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import requests

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from backtest import models  # noqa: E402
from config import LEGACY_MODEL_VERSION, LEGACY_STATS_VERSION, MODEL_VERSION, STATS_VERSION  # noqa: E402

log = logging.getLogger(__name__)

FIXTURES_URL = "https://www.football-data.co.uk/fixtures.csv"
HISTORY_PATH = os.path.join(REPO_ROOT, "docs", "history.csv")
WINDOW = 200
MIN_N = 30     # sotto questa soglia il riquadro mostra solo lo stato di raccolta dati

LEAGUE_CODE = {"serie_a": "I1", "premier_league": "E0", "bundesliga": "D1",
               "la_liga": "SP1", "ligue_1": "F1"}
KEY = ["league", "match_date", "home", "away"]

P3 = ["home", "draw", "away"]
SV_LINES = ("15", "25", "35", "45")          # linee delle parate di squadra: 1,5 / 2,5 / 3,5 / 4,5
COLUMNS = (["issued_on", "league", "match_date", "matchday", "home", "away", "home_dc", "away_dc",
            "model_used", "model_version", "fallback_reason"]
           + [f"p_{k}" for k in P3] + [f"pw_{k}" for k in P3] + [f"po_{k}" for k in P3]
           + [f"mkt_{k}" for k in P3] + ["mkt_source", "rec_score", "rec_prob", "hg", "ag", "result"]
           + ["referee", "referee_first_seen", "yellow_pred", "yellow_real", "stats_version"]
           + ["shots_pred", "shots_real", "sot_pred", "sot_real", "fouls_pred", "fouls_real", "ht_goals_pred", "ht_goals_real"]
           + ["kickoff", "referee_source", "p_o25", "result_source", "corners_real", "exp_h", "exp_a", "p_o15", "p_o35", "p_btts", "stats_json", "stats_real_json"]
           + [f"bm_{s}_{x}" for s in ("tiri", "sot", "corner", "falli", "gialli") for x in ("h", "a")]
           + [f"odds_avg_{x}" for x in ("h", "d", "a")]
           + ["saves_pred_h", "saves_pred_a"] + [f"sv_{t}_o{ln}" for t in ("h", "a") for ln in SV_LINES] + ["red_p", "saves_real_h", "saves_real_a", "red_real"])
# s7-parate-rossi (congelate al calcio d'inizio come le altre colonne di previsione, upsert): saves_pred_h/_a = parate attese della squadra di casa / ospite (tiri in porta dell'avversario meno gol
# dell'avversario, scenari di MyCombo con tiri in porta condizionati ai gol); sv_h_o15 … sv_a_o45 = probabilita' Over 1,5 / 2,5 / 3,5 / 4,5 parate della squadra; red_p = probabilita' di almeno un rosso
# nella partita (modello delle espulsioni, stima indicativa). Reali (dal CSV di football-data.co.uk): saves_real_h/_a = max(0, tiri in porta avversari − gol avversari) (gli autogol non sono separabili),
# red_real = rossi totali (HR + AR).
# odds_avg_h/d/a = quote MEDIE 1X2 pre-partita di fixtures.csv (AvgH/AvgD/AvgA) all'ultima emissione prima del calcio d'inizio (come mkt_*: non si riscrivono dopo l'inizio);
# servono al monitoraggio a carta (predictions/paper_monitor.py) come ripiego quando il CSV stagionale di football-data.co.uk non ha ancora la partita.
# bm_<statistica>_h/_a = medie attese di base (casa/ospite, con effetto arbitro, PRIMA del livello stagionale) al momento dell'emissione: servono a
# ricalcolare ogni giorno il livello stagionale dalle partite giocate dopo l'ultimo allenamento (predictions/levels.py)
# totali previsti (ultima emissione) e reali per tiri, tiri in porta, falli e gol del primo tempo: serve al monitoraggio dei modelli delle statistiche
REAL_COLS = {"yellow_real": ("HY", "AY"), "shots_real": ("HS", "AS"), "sot_real": ("HST", "AST"),
             "fouls_real": ("HF", "AF"), "ht_goals_real": ("HTHG", "HTAG"), "corners_real": ("HC", "AC")}
# result_source = "csv" (football-data.co.uk, fonte principale) | "espn" (provvisorio: sostituito dal CSV appena aggiornato) | "football-data.org" (coppe)
# exp_h/exp_a, p_o15/p_o25/p_o35/p_btts = gol attesi e probabilita' emessi; stats_json = medie, intervalli [min, max, prob.] e totali delle 5 statistiche
# emessi (serve al resoconto settimanale, scripts/weekly_report.py); stats_real_json = valori reali per squadra {stat: [casa, ospite]} delle stesse 5 statistiche
# (tiri, tiri in porta, corner, gialli, falli) per confrontarli con gli intervalli
STAT_JSON_KEYS = {"tiri": "shots", "sot": "sot", "corner": "corners", "gialli": "yellows", "falli": "fouls"}
# kickoff = calcio d'inizio (UTC, "AAAA-MM-GG HH:MM") secondo football-data.org: dopo quell'istante la riga non si riscrive piu' (upsert)
PROB_COLS = [c for c in COLUMNS if c.split("_")[0] in ("p", "pw", "po", "mkt") and c != "mkt_source"]


def empty_history() -> pd.DataFrame:
    return pd.DataFrame(columns=COLUMNS)


def load_history(path: str = HISTORY_PATH) -> pd.DataFrame:
    if not os.path.exists(path):
        return empty_history()
    h = pd.read_csv(path, dtype={"matchday": str, "home_dc": str, "away_dc": str,
                                 "fallback_reason": str, "mkt_source": str, "result": str, "rec_score": str,
                                 "model_version": str, "referee": str, "referee_first_seen": str, "stats_version": str, "kickoff": str,
                                 "referee_source": str, "result_source": str, "stats_json": str, "stats_real_json": str})
    for c in COLUMNS:
        if c not in h.columns:
            h[c] = np.nan
    h["model_version"] = h["model_version"].astype(object).where(h["model_version"].notna(), LEGACY_MODEL_VERSION)
    h["stats_version"] = h["stats_version"].astype(object).where(h["stats_version"].notna(), LEGACY_STATS_VERSION)
    for c in ("referee", "referee_first_seen", "kickoff", "referee_source", "result_source", "stats_json", "stats_real_json"):     # colonne di testo: se mancano nel CSV nascono float
        h[c] = h[c].astype(object)
    h["rec_score"] = h["rec_score"].astype(object)      # colonna di testo ("2-1"): se manca nel CSV nasce float
    return h[COLUMNS]


def save_history(h: pd.DataFrame, path: str = HISTORY_PATH) -> None:
    h = h.sort_values(["match_date", "league", "home"]).reset_index(drop=True)
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    h[COLUMNS].to_csv(path, index=False, float_format="%.5f")


# ── Mercato dalle fixture future ───────────────────────────────────────────────

def _market_from_odds(oh, od, oa):
    P = models.market_probs(np.asarray(oh, float), np.asarray(od, float), np.asarray(oa, float), "power")
    return P


def fixtures_market(url: str = FIXTURES_URL, session=None) -> pd.DataFrame:
    """Quote delle prossime partite (football-data.co.uk/fixtures.csv) come probabilità senza
    margine. Colonne: Division, date, HomeTeam, AwayTeam, mkt_home/draw/away. Vuoto se non disponibile."""
    cols = ["Division", "date", "HomeTeam", "AwayTeam"] + [f"mkt_{k}" for k in P3] + ["odds_avg_h", "odds_avg_d", "odds_avg_a"]
    try:
        resp = (session or requests).get(url, timeout=30, headers={"User-Agent": "Mozilla/5.0"})
        resp.raise_for_status()
        fx = pd.read_csv(io.StringIO(resp.content.decode("utf-8-sig", errors="replace")),
                         on_bad_lines="skip")
    except Exception as e:   # servizio esterno: la mancanza di quote non deve fermare nulla
        log.warning("fixtures.csv non disponibile (%s): nessuna quota di mercato all'emissione", e)
        return pd.DataFrame(columns=cols)

    fx = fx[fx["Div"].isin(LEAGUE_CODE.values())].copy()
    for trio in (("AvgH", "AvgD", "AvgA"), ("B365H", "B365D", "B365A")):
        if all(c in fx.columns for c in trio):
            o = fx[list(trio)].apply(pd.to_numeric, errors="coerce")
            if o.notna().all(axis=1).any():
                break
    else:
        return pd.DataFrame(columns=cols)
    ok = o.notna().all(axis=1) & (o > 1).all(axis=1)
    fx, o = fx[ok], o[ok]
    if fx.empty:
        return pd.DataFrame(columns=cols)
    P = _market_from_odds(o.iloc[:, 0], o.iloc[:, 1], o.iloc[:, 2])
    is_avg = trio[0] == "AvgH"                                  # le quote medie si registrano solo se la fonte e' la media (con B365 di ripiego restano vuote)
    out = pd.DataFrame({"Division": fx["Div"].values,
                        "date": pd.to_datetime(fx["Date"], dayfirst=True, format="mixed", errors="coerce").values,
                        "HomeTeam": fx["HomeTeam"].astype(str).str.strip().values,
                        "AwayTeam": fx["AwayTeam"].astype(str).str.strip().values,
                        "mkt_home": P[:, 0], "mkt_draw": P[:, 1], "mkt_away": P[:, 2],
                        "odds_avg_h": o.iloc[:, 0].values if is_avg else np.nan, "odds_avg_d": o.iloc[:, 1].values if is_avg else np.nan,
                        "odds_avg_a": o.iloc[:, 2].values if is_avg else np.nan})
    return out.dropna(subset=["date"])


def attach_fixture_market(rows: list[dict], fx: pd.DataFrame) -> None:
    """Riempie mkt_* nelle righe nuove con le quote di fixtures.csv (chiave: lega, squadre CSV,
    data entro ±1 giorno)."""
    if fx.empty:
        return
    for r in rows:
        if not r["home_dc"] or not r["away_dc"]:
            continue
        d = pd.Timestamp(r["match_date"])
        hit = fx[(fx.Division == LEAGUE_CODE[r["league"]]) & (fx.HomeTeam == r["home_dc"])
                 & (fx.AwayTeam == r["away_dc"]) & ((fx.date - d).abs() <= pd.Timedelta(days=1))]
        if len(hit):
            h = hit.iloc[0]
            r["mkt_home"], r["mkt_draw"], r["mkt_away"] = h.mkt_home, h.mkt_draw, h.mkt_away
            r["mkt_source"] = "fixtures"
            for c in ("odds_avg_h", "odds_avg_d", "odds_avg_a"):
                if c in h.index:
                    r[c] = h[c]


def backfill_odds(history: pd.DataFrame, fx: pd.DataFrame, since: str = "2026-11-11") -> int:
    """Riempie odds_avg_h/d/a (SOLO dove mancano, mai sovrascrivendo) nelle righe con match_date >= since, dalle quote medie di fixtures.csv
    (chiave: lega, squadre CSV, data entro ±1 giorno). Non tocca nessun'altra colonna. Restituisce le righe riempite."""
    cols = ["odds_avg_h", "odds_avg_d", "odds_avg_a"]
    if fx is None or fx.empty or not all(c in fx.columns for c in cols):
        return 0
    n = 0
    fxv = fx[fx[cols].notna().all(axis=1)]
    for i in history.index[(history["match_date"].astype(str) >= since) & history[cols].isna().any(axis=1) & history["home_dc"].notna() & history["away_dc"].notna()
                           & history["league"].isin(LEAGUE_CODE)]:
        r = history.loc[i]
        d = pd.Timestamp(r["match_date"])
        hit = fxv[(fxv.Division == LEAGUE_CODE[r["league"]]) & (fxv.HomeTeam == r["home_dc"]) & (fxv.AwayTeam == r["away_dc"]) & ((fxv.date - d).abs() <= pd.Timedelta(days=1))]
        if len(hit):
            h = hit.iloc[0]
            for c in cols:
                if pd.isna(history.at[i, c]):
                    history.at[i, c] = float(h[c])
            n += 1
    return n


def backfill_odds_csv(history: pd.DataFrame, matches: pd.DataFrame, since: str = "2026-11-11") -> int:
    """Come backfill_odds ma dal CSV stagionale di football-data.co.uk (colonne Division, HomeTeam, AwayTeam, date, odds_h/d/a = quote medie pre-partita):
    solo dove odds_avg_* manca, mai sovrascrivendo. Restituisce le righe riempite."""
    cols = ["odds_avg_h", "odds_avg_d", "odds_avg_a"]
    if matches is None or not len(matches):
        return 0
    m = matches[matches[["odds_h", "odds_d", "odds_a"]].notna().all(axis=1)]
    idx = {}
    for r in m.itertuples(index=False):
        idx.setdefault((r.Division, r.HomeTeam, r.AwayTeam), []).append(r)
    n = 0
    for i in history.index[(history["match_date"].astype(str) >= since) & history[cols].isna().any(axis=1) & history["home_dc"].notna() & history["away_dc"].notna()
                           & history["league"].isin(LEAGUE_CODE)]:
        r = history.loc[i]
        d = pd.Timestamp(r["match_date"])
        hit = next((c for c in idx.get((LEAGUE_CODE[r["league"]], r["home_dc"], r["away_dc"]), []) if abs((pd.Timestamp(c.date).normalize() - d).days) <= 1), None)
        if hit is not None:
            for c, v in zip(cols, (hit.odds_h, hit.odds_d, hit.odds_a)):
                if pd.isna(history.at[i, c]):
                    history.at[i, c] = float(v)
            n += 1
    return n


# ── Aggiornamento dello storico ────────────────────────────────────────────────

def make_row(league, fix, pred, probs, issued_on) -> dict:
    """Riga di storico per una partita. pred = previsione emessa (stack_predictor.predict_pairs),
    probs = {"with_xg": (h,d,a)|None, "without_xg": (h,d,a)} (stack_predictor.probs_by_model)."""
    row = {c: np.nan for c in COLUMNS}
    row.update(issued_on=issued_on, league=league, match_date=fix["date"], matchday=str(fix["matchday"]),
               home=fix["home"], away=fix["away"], home_dc=fix.get("home_dc"), away_dc=fix.get("away_dc"),
               model_used=pred["model"], model_version=MODEL_VERSION, stats_version=STATS_VERSION, fallback_reason=pred["fallback_reason"] or np.nan,
               p_home=pred["prob_home"], p_draw=pred["prob_draw"], p_away=pred["prob_away"])
    if pred.get("prob_o25") is not None:
        row["p_o25"] = float(pred["prob_o25"])                   # probabilita' di Over 2,5 al momento dell'emissione (monitoraggio della calibrazione)
    for col, key in (("p_o15", "prob_o15"), ("p_o35", "prob_o35"), ("p_btts", "prob_btts"), ("exp_h", "exp_goals_home"), ("exp_a", "exp_goals_away")):
        if pred.get(key) is not None:
            row[col] = float(pred[key])
    if pred.get("rec_score"):
        row["rec_score"] = f"{pred['rec_score'][0]}-{pred['rec_score'][1]}"      # risultato consigliato (esito piu' probabile, poi punteggio)
        row["rec_prob"] = pred["rec_score"][2] / 100
    if fix.get("time"):
        row["kickoff"] = f"{fix['date']} {fix['time']}"
    ref = fix.get("referee")
    if isinstance(ref, str) and ref.strip():
        row["referee"] = ref.strip()
        row["referee_source"] = fix.get("referee_source") or "football-data.org"
        row["referee_first_seen"] = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")
    for tag, name in (("pw", "with_xg"), ("po", "without_xg")):
        if probs.get(name) is not None:
            row[f"{tag}_home"], row[f"{tag}_draw"], row[f"{tag}_away"] = probs[name]
    return row


def _started(kickoff, now) -> bool:
    """True se il calcio d'inizio (UTC, "AAAA-MM-GG HH:MM") e' gia' passato. Calcio d'inizio ignoto = False."""
    if not isinstance(kickoff, str) or not kickoff:
        return False
    return pd.Timestamp(kickoff) <= now


def upsert(history: pd.DataFrame, new_rows: list[dict], today, now=None) -> pd.DataFrame:
    """Aggiunge le partite nuove e riscrive quelle non ancora giocate (match_date >= oggi) con l'ultima previsione. Le righe già con
    risultato non si toccano. Se la nuova riga non ha quote di mercato si tiene quella già salvata.

    Nessuna previsione emessa dopo il calcio d'inizio: se la partita è già iniziata (kickoff <= now, UTC) la riga esistente resta quella
    emessa prima del calcio d'inizio (si completa solo il campo kickoff se mancava) e una partita già iniziata che non è nello storico
    non viene aggiunta. now = istante corrente in UTC (default: adesso)."""
    today = pd.Timestamp(today).strftime("%Y-%m-%d")
    now = pd.Timestamp(now) if now is not None else pd.Timestamp.now(tz="UTC").tz_localize(None)
    h = history.copy()
    idx = {tuple(r): i for i, r in enumerate(h[KEY].itertuples(index=False, name=None))}
    add = []
    for r in new_rows:
        k = (r["league"], r["match_date"], r["home"], r["away"])
        if k not in idx:
            if _started(r.get("kickoff"), now):
                log.info("  Partita gia' iniziata e senza previsione precedente, non registrata: %s - %s (%s)", r["home"], r["away"], r["kickoff"])
                continue
            add.append(r)
            continue
        i = idx[k]
        if pd.notna(h.at[i, "result"]) or str(h.at[i, "match_date"]) < today:
            continue
        ko = h.at[i, "kickoff"] if pd.notna(h.at[i, "kickoff"]) else r.get("kickoff")
        if _started(ko, now):                                  # partita iniziata: resta la previsione emessa prima del calcio d'inizio
            if pd.isna(h.at[i, "kickoff"]) and isinstance(ko, str):
                h.at[i, "kickoff"] = ko
            continue
        old_mkt = {c: h.at[i, c] for c in ("mkt_home", "mkt_draw", "mkt_away", "mkt_source")}
        old_odds = {c: h.at[i, c] for c in ("odds_avg_h", "odds_avg_d", "odds_avg_a")}
        old_ref = {c: h.at[i, c] for c in ("referee", "referee_first_seen", "referee_source")}
        for c in COLUMNS:
            if c in r:
                h.at[i, c] = r[c]
        if pd.notna(old_ref["referee_first_seen"]):            # la prima comparsa dell'arbitro non si perde mai
            h.at[i, "referee_first_seen"] = old_ref["referee_first_seen"]
        if pd.isna(r.get("referee")) and pd.notna(old_ref["referee"]):
            h.at[i, "referee"] = old_ref["referee"]            # l'API ha smesso di indicarlo: si tiene l'ultimo noto (e la sua fonte)
            h.at[i, "referee_source"] = old_ref["referee_source"]
        if pd.isna(r.get("mkt_home")) and pd.notna(old_mkt["mkt_home"]):
            for c, v in old_mkt.items():
                h.at[i, c] = v
        if pd.isna(r.get("odds_avg_h")) and pd.notna(old_odds["odds_avg_h"]):          # la quota gia' registrata non si perde se fixtures.csv non ha piu' la partita
            for c, v in old_odds.items():
                h.at[i, c] = v
    if add:
        h = pd.concat([h, pd.DataFrame(add, columns=COLUMNS)], ignore_index=True)
    return h


# colonne CSV (casa, ospite) e chiavi dell'evento ESPN per le 5 statistiche di stats_real_json
REAL_JSON_CSV = {"tiri": ("HS", "AS"), "sot": ("HST", "AST"), "corner": ("HC", "AC"), "gialli": ("HY", "AY"), "falli": ("HF", "AF")}
REAL_JSON_ESPN = {"tiri": ("shots_h", "shots_a"), "sot": ("sot_h", "sot_a"), "corner": ("corners_h", "corners_a"), "gialli": ("yellow_h", "yellow_a"), "falli": ("fouls_h", "fouls_a")}


def real_json_from(get, cols: dict) -> str | None:
    """Testo JSON {stat: [casa, ospite]} dei valori reali; get(nome) -> valore o None; solo le statistiche con entrambi i lati finiti."""
    out = {}
    for stat, (a, b) in cols.items():
        va, vb = get(a), get(b)
        if va is not None and vb is not None and np.isfinite(va) and np.isfinite(vb):
            out[stat] = [int(va), int(vb)]
    return json.dumps(out, separators=(",", ":")) if out else None


def stats_json_from(st) -> str | None:
    """Testo JSON compatto delle 5 statistiche emesse (medie, intervalli [min, max, prob.], totale) dal dict `expected_stats`; None se non ci sono intervalli."""
    sj = {}
    for stat, key in STAT_JSON_KEYS.items():
        o = (st or {}).get(key)
        if o and "int_total" in o:
            sj[stat] = {"h": o["home"], "a": o["away"], "t": o["total"], "ih": o["int_home"], "ia": o["int_away"], "it": o["int_total"]}
    return json.dumps(sj, separators=(",", ":")) if sj else None


def attach_yellows(rows: list[dict], stats_list: list, preds: list | None = None) -> None:
    """Mette in ogni riga (in place) i totali previsti dal modello delle statistiche: gialli (con l'effetto arbitro), tiri, tiri in porta,
    falli e, da `preds` (previsioni 1X2 con il primo tempo), i gol attesi del primo tempo."""
    for i, (r, st) in enumerate(zip(rows, stats_list)):
        for key, col in (("yellows", "yellow_pred"), ("shots", "shots_pred"), ("sot", "sot_pred"), ("fouls", "fouls_pred")):
            y = (st or {}).get(key)
            if y:
                r[col] = float(y["total"])
        for stat, key in (("tiri", "shots"), ("sot", "sot"), ("corner", "corners"), ("falli", "fouls"), ("gialli", "yellows")):
            b = ((st or {}).get(key) or {}).get("base")
            if b:
                r[f"bm_{stat}_h"], r[f"bm_{stat}_a"] = float(b[0]), float(b[1])
        sj = stats_json_from(st)
        if sj:
            r["stats_json"] = sj
        fh = ((preds or [None] * len(rows))[i] or {}).get("first_half")
        if fh:
            r["ht_goals_pred"] = float(fh["exp_total"])


def attach_rare(rows: list[dict], fixtures: list) -> None:
    """Parate attese, probabilita' delle linee di squadra e probabilita' di espulsione (dal dict di ogni partita: `mycombo` = vista di MyCombo con `saves`, `rare` = modello delle espulsioni)."""
    for r, f in zip(rows, fixtures):
        mc = (f or {}).get("mycombo") or {}
        sv = mc.get("saves")
        if sv:
            r["saves_pred_h"], r["saves_pred_a"] = float(sv["c"]["mean"]), float(sv["o"]["mean"])
            for side, key in (("h", "c"), ("a", "o")):
                for ln in SV_LINES:
                    v = sv[key]["over"].get(f"{ln[0]}.{ln[1]}")
                    if v is not None:
                        r[f"sv_{side}_o{ln}"] = float(v)
        red = ((f or {}).get("rare") or {}).get("red") or ((mc.get("rare") or {}).get("red"))
        if red and red.get("p") is not None:
            r["red_p"] = float(red["p"])


def _fill_new_real(h: pd.DataFrame, i, r) -> None:
    """Parate e rossi reali di una partita dal CSV (se mancano): saves_real_h = tiri in porta ospite − gol ospite, saves_real_a = tiri in porta casa − gol casa (minimo 0); red_real = HR + AR."""
    hst, ast, hg, ag = (getattr(r, c, np.nan) for c in ("HST", "AST", "hg", "ag"))
    if pd.isna(h.at[i, "saves_real_h"]) and np.isfinite(ast) and np.isfinite(ag) and np.isfinite(hst) and np.isfinite(hg):
        h.at[i, "saves_real_h"], h.at[i, "saves_real_a"] = float(max(ast - ag, 0)), float(max(hst - hg, 0))
    hr, ar = getattr(r, "HR", np.nan), getattr(r, "AR", np.nan)
    if pd.isna(h.at[i, "red_real"]) and np.isfinite(hr) and np.isfinite(ar):
        h.at[i, "red_real"] = float(hr + ar)


def fill_referees(history: pd.DataFrame, found: list[dict], max_days_apart: int = 3) -> int:
    """Riempie (in place) l'arbitro delle righe giocate che non lo hanno, da football-data.org (partite finite recenti).
    found: [{"league", "date", "home_dc", "away_dc", "referee"}]. Non imposta referee_first_seen: l'arbitro non è stato
    visto prima della partita, quindi non entra nella misura dell'anticipo. Restituisce il numero di righe riempite."""
    n = 0
    for f in found:
        m = history[(history.league == f["league"]) & (history.home_dc == f["home_dc"]) & (history.away_dc == f["away_dc"])
                    & history.referee.isna()]
        m = m[(pd.to_datetime(m.match_date) - pd.Timestamp(f["date"])).abs() <= pd.Timedelta(days=max_days_apart)]
        for i in m.index:
            history.at[i, "referee"] = f["referee"]
            history.at[i, "referee_source"] = "football-data.org"
            n += 1
    return n


def fill_results(history: pd.DataFrame, results: pd.DataFrame, today, max_days_apart: int = 3) -> pd.DataFrame:
    """Per le partite già giocate senza risultato cerca hg/ag nei CSV dei risultati
    (colonne Division, date, HomeTeam, AwayTeam, hg, ag, odds_h/d/a) e, se mancano, riempie anche
    il mercato con le quote medie del CSV."""
    h = history.copy()
    today = pd.Timestamp(today)
    results = results.dropna(subset=["hg", "ag"])
    by_key = {}
    for r in results.itertuples(index=False):
        by_key.setdefault((r.Division, r.HomeTeam, r.AwayTeam), []).append(r)

    n_new = 0
    for i, row in h.iterrows():
        provisional = row.get("result_source") == "espn"          # risultato e statistiche provvisori da ESPN: il CSV li sostituisce
        if (pd.notna(row["result"]) and not provisional) or pd.Timestamp(row["match_date"]) > today:
            continue
        if not isinstance(row["home_dc"], str) or not isinstance(row["away_dc"], str):
            continue
        d = pd.Timestamp(row["match_date"])
        cands = [r for r in by_key.get((LEAGUE_CODE[row["league"]], row["home_dc"], row["away_dc"]), [])
                 if abs((r.date - d).days) <= max_days_apart]
        if not cands:
            continue
        r = min(cands, key=lambda c: abs((c.date - d).days))
        h.at[i, "hg"], h.at[i, "ag"] = int(r.hg), int(r.ag)
        h.at[i, "result"] = "H" if r.hg > r.ag else ("D" if r.hg == r.ag else "A")
        h.at[i, "result_source"] = "csv"
        rj = real_json_from(lambda c: getattr(r, c, None), REAL_JSON_CSV)
        if rj:
            h.at[i, "stats_real_json"] = rj
        for col, (a_, b_) in REAL_COLS.items():
            if hasattr(r, a_) and hasattr(r, b_) and np.isfinite(getattr(r, a_)) and np.isfinite(getattr(r, b_)):
                h.at[i, col] = float(getattr(r, a_) + getattr(r, b_))
        _fill_new_real(h, i, r)
        n_new += 1
        if pd.isna(row["mkt_home"]):
            o = np.array([r.odds_h, r.odds_d, r.odds_a], float)
            if np.isfinite(o).all() and (o > 1).all():
                P = _market_from_odds(o[:1], o[1:2], o[2:])[0]
                h.at[i, "mkt_home"], h.at[i, "mkt_draw"], h.at[i, "mkt_away"] = P
                h.at[i, "mkt_source"] = "csv_avg"
    # valori reali anche per le righe giocate prima dell'introduzione delle colonne (o con risultato ma senza valori)
    cols_here = [c for c, (a_, b_) in REAL_COLS.items() if a_ in results.columns and b_ in results.columns]
    if cols_here:
        missing = (h["result"].notna() & (h[cols_here].isna().any(axis=1) | h["stats_real_json"].isna() | (h["saves_pred_h"].notna() & h["saves_real_h"].isna()) | (h["red_p"].notna() & h["red_real"].isna()))
                   & h["league"].isin(LEAGUE_CODE))
        for i, row in h[missing].iterrows():
            if not isinstance(row["home_dc"], str) or not isinstance(row["away_dc"], str) or row["league"] not in LEAGUE_CODE:
                continue
            d = pd.Timestamp(row["match_date"])
            cands = [r for r in by_key.get((LEAGUE_CODE[row["league"]], row["home_dc"], row["away_dc"]), [])
                     if abs((r.date - d).days) <= max_days_apart]
            if cands:
                r = min(cands, key=lambda c: abs((c.date - d).days))
                for col in cols_here:
                    a_, b_ = REAL_COLS[col]
                    if pd.isna(h.at[i, col]) and np.isfinite(getattr(r, a_)) and np.isfinite(getattr(r, b_)):
                        h.at[i, col] = float(getattr(r, a_) + getattr(r, b_))
                if pd.isna(h.at[i, "stats_real_json"]):
                    rj = real_json_from(lambda c: getattr(r, c, None), REAL_JSON_CSV)
                    if rj:
                        h.at[i, "stats_real_json"] = rj
                _fill_new_real(h, i, r)
    if n_new:
        log.info("Storico: %d risultati nuovi", n_new)
    return h


ESPN_REAL = {"shots_real": ("shots_h", "shots_a"), "sot_real": ("sot_h", "sot_a"), "corners_real": ("corners_h", "corners_a"),
             "fouls_real": ("fouls_h", "fouls_a"), "yellow_real": ("yellow_h", "yellow_a")}


def apply_espn(h: pd.DataFrame, i, ev: dict, source: str = "espn", set_result: bool = True) -> None:
    """Scrive (in place) risultato (90 minuti) e statistiche di un evento ESPN sulla riga i dello storico; i valori gia' presenti non si sovrascrivono
    tranne il risultato quando `set_result` e la riga non ne ha uno."""
    if set_result and pd.isna(h.at[i, "result"]):
        h.at[i, "hg"], h.at[i, "ag"] = int(ev["hg"]), int(ev["ag"])
        h.at[i, "result"] = "H" if ev["hg"] > ev["ag"] else ("D" if ev["hg"] == ev["ag"] else "A")
        h.at[i, "result_source"] = source
    for col, (a_, b_) in ESPN_REAL.items():
        va, vb = ev.get(a_), ev.get(b_)
        if pd.isna(h.at[i, col]) and va is not None and vb is not None and np.isfinite(va) and np.isfinite(vb):
            h.at[i, col] = float(va + vb)
    if pd.isna(h.at[i, "ht_goals_real"]) and ev.get("ht_goals") is not None:
        h.at[i, "ht_goals_real"] = float(ev["ht_goals"])
    if pd.isna(h.at[i, "stats_real_json"]):
        rj = real_json_from(lambda c: ev.get(c), REAL_JSON_ESPN)
        if rj:
            h.at[i, "stats_real_json"] = rj


def fill_from_espn(history: pd.DataFrame, today, fetch=None, now=None) -> int:
    """Per le partite di campionato gia' giocate e senza risultato (football-data.co.uk non ancora aggiornato) cerca risultato e statistiche su ESPN
    (predictions/espn.py). Valori provvisori: result_source = "espn", sostituiti dal CSV da `fill_results`. Una richiesta per (campionato, giorno)."""
    from predictions import espn
    fetch = fetch or espn.fetch_day
    h = history
    today = pd.Timestamp(today)
    n = 0
    todo = h[h["result"].isna() & h["league"].isin(LEAGUE_CODE)]
    todo = todo[pd.to_datetime(todo["match_date"]) <= today]
    for (lg, d), g in todo.groupby(["league", "match_date"]):
        events = fetch(espn.CODES[lg], str(d))
        if not events:
            continue
        for i, row in g.iterrows():
            ev = espn.match_event(row.to_dict(), events)
            if ev is not None:
                apply_espn(h, i, ev)
                n += 1
    if n:
        log.info("Storico: %d risultati provvisori da ESPN (in attesa del CSV di football-data.co.uk)", n)
    return n


# ── Log-loss mobile ────────────────────────────────────────────────────────────

def over25_calibration(history: pd.DataFrame) -> dict:
    """Calibrazione dell'Over 2,5 della versione corrente del modello (config.MODEL_VERSION): probabilita' media prevista (emessa prima del calcio
    d'inizio) contro frequenza reale, sulle partite di campionato giocate con p_o25 registrata. Scarto = previsto - reale."""
    played = history[history["result"].isin(["H", "D", "A"]) & history["p_o25"].notna() & history["hg"].notna() & history["ag"].notna()]

    def calc(h):
        n = int(len(h))
        out = {"n": n, "pred": None, "real": None, "diff_pp": None, "se_pp": None}
        if n:
            p = h["p_o25"].to_numpy(float)
            o = ((h["hg"] + h["ag"]) >= 3).to_numpy(float)
            out.update(pred=float(p.mean()), real=float(o.mean()), diff_pp=float(100 * (p.mean() - o.mean())),
                       se_pp=float(100 * np.sqrt(((p - o) ** 2).mean() / n)) if n > 1 else None, since=str(h["match_date"].min()), until=str(h["match_date"].max()))
        return out
    cur = calc(played[played["model_version"] == MODEL_VERSION])
    cur["all_versions"] = calc(played)                  # contesto: tutte le versioni registrate (le precedenti non sono la versione corrente)
    return cur


def rolling_logloss(history: pd.DataFrame, window: int = WINDOW, min_n: int = MIN_N) -> dict:
    """Log-loss delle ultime `window` partite giocate con with_xg, without_xg e mercato disponibili,
    solo tra le previsioni emesse dalla versione corrente del modello (config.MODEL_VERSION)."""
    h = history[history["model_version"] == MODEL_VERSION]
    played = h[h["result"].isin(["H", "D", "A"])]
    out = {"version": MODEL_VERSION, "window": window, "min_n": min_n, "tracked": int(len(h)),
           "with_result": int(len(played)), "tracked_all_versions": int(len(history)),
           "n": 0, "status": "in_raccolta", "since": None, "until": None}
    need = [f"{t}_{k}" for t in ("pw", "po", "mkt") for k in P3]
    full = played.dropna(subset=need).sort_values(["match_date", "league", "home"]).tail(window)
    out["n"] = int(len(full))
    out["over25"] = over25_calibration(history)
    if len(full) < min_n:
        return out

    y = full["result"].map({"H": 0, "D": 1, "A": 2}).to_numpy()
    out["since"], out["until"] = str(full.match_date.iloc[0]), str(full.match_date.iloc[-1])
    out["status"] = "ok"
    for name, tag in (("with_xg", "pw"), ("without_xg", "po"), ("market", "mkt")):
        P = full[[f"{tag}_{k}" for k in P3]].to_numpy(float)
        P = np.clip(P, 1e-12, 1)
        P = P / P.sum(1, keepdims=True)
        out[name] = float(-np.log(P[np.arange(len(y)), y]).mean())
    out["delta_with_xg_vs_market"] = out["with_xg"] - out["market"]
    out["delta_without_xg_vs_market"] = out["without_xg"] - out["market"]
    out["delta_with_xg_vs_without_xg"] = out["with_xg"] - out["without_xg"]
    return out
