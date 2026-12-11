#!/usr/bin/env python3
"""
Resoconto settimanale: confronta le previsioni EMESSE PRIMA DEL CALCIO D'INIZIO (righe congelate di docs/history.csv) con i risultati reali e
pubblica docs/resoconto.html (+ docs/resoconto.json). Si rigenera a ogni esecuzione del job giornaliero da tutto lo storico (idempotente), quindi
non dipende dal fatto che il lunedì sia andato in porto: mostra l'ultima settimana completa (lunedì-domenica), la settimana in corso (parziale), le
settimane precedenti e il totale dall'inizio del monitoraggio.

Per ogni insieme di partite di campionato con risultato:
  1X2          log-loss e RPS del modello (probabilità emesse) e del mercato, sulle stesse partite
  gol          media attesa contro reale, rapporto reale/atteso; Over 1,5 / 2,5 / 3,5 e BTTS: probabilità media prevista contro frequenza reale
  statistiche  (tiri, tiri in porta, corner, gialli, falli) copertura degli intervalli (probabilità dichiarata contro frequenza reale, per squadra e totale),
               correlazione e errore medio assoluto del totale; per lega
I risultati vengono da football-data.co.uk e, finché non e' aggiornato, da ESPN (provvisori: `result_source` = espn).

Uso:  python scripts/weekly_report.py [docs/history.csv] [docs/]   (data di riferimento: oggi, UTC)
"""
import html
import json
import os
import sys
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO_ROOT)
from predictions import monitor, mycombo, odds_secondary, paper_monitor  # noqa: E402

LEAGUES = list(monitor.LEAGUE_CODE)
LEAGUE_NAME = {"serie_a": "Serie A", "premier_league": "Premier League", "bundesliga": "Bundesliga", "la_liga": "La Liga", "ligue_1": "Ligue 1"}
STATS = [("tiri", "Tiri"), ("sot", "Tiri in porta"), ("corner", "Corner"), ("gialli", "Gialli"), ("falli", "Falli")]
P3 = ["home", "draw", "away"]
MARKETS = [("p_o15", 2, "Over 1,5"), ("p_o25", 3, "Over 2,5"), ("p_o35", 4, "Over 3,5")]


# ───────────────────────────── calcolo ─────────────────────────────
def _loads(s):
    try:
        return json.loads(s) if isinstance(s, str) and s else None
    except ValueError:
        return None


def _y(res):
    return {"H": 0, "D": 1, "A": 2}.get(res)


def one_x_two(df: pd.DataFrame) -> dict:
    """Log-loss e RPS di modello e mercato sulle stesse partite (probabilità emesse e del mercato entrambe presenti)."""
    d = df.dropna(subset=[f"p_{k}" for k in P3] + [f"mkt_{k}" for k in P3])
    out = {"n": int(len(d)), "ll_model": None, "ll_market": None, "rps_model": None, "rps_market": None}
    if not len(d):
        return out
    y = d["result"].map(_y).to_numpy(int)
    for tag, cols in (("model", [f"p_{k}" for k in P3]), ("market", [f"mkt_{k}" for k in P3])):
        P = np.clip(d[cols].to_numpy(float), 1e-12, 1)
        P = P / P.sum(1, keepdims=True)
        out[f"ll_{tag}"] = float(-np.log(P[np.arange(len(y)), y]).mean())
        Y = np.eye(3)[y]
        out[f"rps_{tag}"] = float((((np.cumsum(P, 1)[:, :2] - np.cumsum(Y, 1)[:, :2]) ** 2).sum(1) / 2).mean())
    return out


def goals(df: pd.DataFrame) -> dict:
    d = df.dropna(subset=["hg", "ag"])
    out = {"n": int(len(d)), "exp": None, "real": None, "ratio": None, "markets": {}}
    tot = (d["hg"] + d["ag"]).to_numpy(float)
    de = d.dropna(subset=["exp_h", "exp_a"])
    if len(de):
        e = (de["exp_h"] + de["exp_a"]).to_numpy(float)
        r = (de["hg"] + de["ag"]).to_numpy(float)
        out.update(n_exp=int(len(de)), exp=float(e.mean()), real=float(r.mean()), ratio=float(r.sum() / e.sum()))
    for col, thr, lab in MARKETS:
        x = d.dropna(subset=[col])
        if len(x):
            o = ((x["hg"] + x["ag"]) >= thr).to_numpy(float)
            out["markets"][lab] = {"n": int(len(x)), "pred": float(x[col].mean()), "real": float(o.mean())}
    x = d.dropna(subset=["p_btts"])
    if len(x):
        o = ((x["hg"] >= 1) & (x["ag"] >= 1)).to_numpy(float)
        out["markets"]["BTTS"] = {"n": int(len(x)), "pred": float(x["p_btts"].mean()), "real": float(o.mean())}
    return out


def stat_rows(df: pd.DataFrame, stat: str):
    """Elenco di (casa/ospite/totale, previsto, intervallo, reale) per una statistica: righe con stats_json e stats_real_json."""
    out = []
    for _, r in df.iterrows():
        sj, rj = _loads(r.get("stats_json")), _loads(r.get("stats_real_json"))
        if not sj or not rj or stat not in sj or stat not in rj:
            continue
        s, (yh, ya) = sj[stat], rj[stat]
        out.append({"league": r["league"], "ph": s["h"], "pa": s["a"], "pt": s["t"], "ih": s["ih"], "ia": s["ia"], "it": s["it"], "yh": yh, "ya": ya, "yt": yh + ya})
    return out


def stats_metrics(df: pd.DataFrame) -> dict:
    """Per statistica: n, copertura (dichiarata contro reale) per squadra e totale, correlazione e MAE del totale."""
    res = {}
    for stat, _ in STATS:
        rows = stat_rows(df, stat)
        m = {"n": len(rows)}
        if rows:
            hit_t = np.array([r["it"][0] <= r["yt"] <= r["it"][1] for r in rows], float)
            m["total"] = {"declared": float(np.mean([r["it"][2] for r in rows])), "real": float(hit_t.mean())}
            hit_s = np.array([r["ih"][0] <= r["yh"] <= r["ih"][1] for r in rows] + [r["ia"][0] <= r["ya"] <= r["ia"][1] for r in rows], float)
            dec_s = np.array([r["ih"][2] for r in rows] + [r["ia"][2] for r in rows], float)
            m["team"] = {"declared": float(dec_s.mean()), "real": float(hit_s.mean())}
            pt = np.array([r["pt"] for r in rows], float)
            yt = np.array([r["yt"] for r in rows], float)
            m["mae"] = float(np.abs(pt - yt).mean())
            m["bias"] = float((yt - pt).mean())                     # reale - previsto
            m["corr"] = float(np.corrcoef(pt, yt)[0, 1]) if len(rows) >= 8 and pt.std() > 0 and yt.std() > 0 else None
        res[stat] = m
    return res


SV_LINES = [("15", 1.5), ("25", 2.5), ("35", 3.5), ("45", 4.5)]
RED_ALERT_N, RED_ALERT_GAP = 60, 0.02          # espulsioni: segnalazione in evidenza se |previsto - reale| > 2 punti dopo almeno 60 partite della lega


def rare_metrics(df: pd.DataFrame) -> dict:
    """Parate ed espulsione (s7-parate-rossi): parate attese contro reali per squadra; per ogni linea 1,5-4,5 probabilita' Over prevista contro frequenza reale (casa e ospite insieme);
    espulsione (almeno un rosso): probabilita' prevista contro frequenza reale. Solo righe con previsione e risultato."""
    out = {"saves": {"n": 0}, "red": {"n": 0}}
    if "saves_pred_h" in df.columns:
        d = df[df["saves_pred_h"].notna() & df["saves_real_h"].notna()]
        if len(d):
            lines = {}
            for ln, v in SV_LINES:
                pp = np.concatenate([d[f"sv_h_o{ln}"].to_numpy(float), d[f"sv_a_o{ln}"].to_numpy(float)])
                yy = np.concatenate([(d["saves_real_h"] > v).to_numpy(float), (d["saves_real_a"] > v).to_numpy(float)])
                ok = np.isfinite(pp)
                if ok.any():
                    lines[ln] = {"n": int(ok.sum()), "pred": float(pp[ok].mean()), "real": float(yy[ok].mean())}
            out["saves"] = {"n": int(len(d)), "pred_h": float(d["saves_pred_h"].mean()), "real_h": float(d["saves_real_h"].mean()), "pred_a": float(d["saves_pred_a"].mean()),
                            "real_a": float(d["saves_real_a"].mean()), "lines": lines}
        d = df[df["red_p"].notna() & df["red_real"].notna()]
        if len(d):
            out["red"] = {"n": int(len(d)), "pred": float(d["red_p"].mean()), "real": float((d["red_real"] > 0).mean())}
    return out


def summarize(df: pd.DataFrame) -> dict:
    return {"n": int(len(df)), "x12": one_x_two(df), "goals": goals(df), "stats": stats_metrics(df), "rare": rare_metrics(df),
            "by_league": {lg: {"x12": one_x_two(g), "goals": goals(g), "stats": stats_metrics(g), "rare": rare_metrics(g)} for lg, g in df.groupby("league")}}


def played_rows(history: pd.DataFrame) -> pd.DataFrame:
    """Partite di campionato giocate con la previsione emessa dalla versione corrente del modello 1X2 (prima del calcio d'inizio: righe congelate)."""
    h = history[history["league"].isin(LEAGUES) & history["result"].isin(["H", "D", "A"])].copy()
    h["_d"] = pd.to_datetime(h["match_date"])
    return h


def week_bounds(day: pd.Timestamp):
    """(lunedì, domenica) della settimana che contiene `day`."""
    mon = (day - pd.Timedelta(days=day.weekday())).normalize()
    return mon, mon + pd.Timedelta(days=6)


def xg_status(history: pd.DataFrame, today) -> dict:
    """Previsioni emesse con il ripiego senza xG (Understat non disponibile): righe di campionato con model_used = without_xg, per settimana di partita,
    primo e ultimo giorno di emissione, e se l'ultima emissione e' recente (ultimi 3 giorni)."""
    h = history[history["league"].isin(LEAGUES) & (history["model_used"] == "without_xg")]
    out = {"n": int(len(h)), "first": None, "last": None, "active": False, "by_week": {}, "reason": None}
    if not len(h):
        return out
    out["first"], out["last"] = str(h["issued_on"].min()), str(h["issued_on"].max())
    out["active"] = (pd.Timestamp(today) - pd.Timestamp(out["last"])).days <= 3
    for mon, g in h.groupby(pd.to_datetime(h["match_date"]).map(lambda d: week_bounds(d)[0])):
        out["by_week"][str(mon.date())] = int(len(g))
    r = h["fallback_reason"].dropna()
    if len(r):
        out["reason"] = str(r.iloc[-1]).split("(")[0].split(":")[0].strip()[:120]
    return out


def trained_status(stack_path, today) -> dict:
    """Data dell'ultimo riallenamento (models/stack.json) e giorni trascorsi; il riallenamento e' settimanale."""
    out = {"trained_at": None, "age_days": None, "late": False, "xg": None}
    try:
        with open(stack_path, encoding="utf-8") as fh:
            meta = json.load(fh)["meta"]
        t = meta["trained_at"]
        d = pd.Timestamp(str(t).replace(" UTC", ""))
        out.update(trained_at=str(t), age_days=int((pd.Timestamp(today) - d.normalize()).days), xg=meta.get("xg"))
        out["late"] = out["age_days"] > 9
    except Exception:
        pass
    return out


def paper_status(matches, history=None) -> dict | None:
    """Monitoraggio a carta (predictions/paper_monitor.py): solo resoconto. None se mancano le partite di football-data o se il calcolo fallisce.
    history: storico emesso per il ripiego (partite non ancora nel CSV stagionale)."""
    if matches is None:
        return None
    try:
        return paper_monitor.compute(matches, history=history)
    except Exception as e:                                   # mai bloccare il resoconto
        return {"error": f"{type(e).__name__}: {e}", "rules": {}}


def build(history: pd.DataFrame, today, stack_path=None, matches=None) -> dict:
    today = pd.Timestamp(today).normalize()
    h = played_rows(history)
    cur_mon, _ = week_bounds(today)
    last_mon = cur_mon - pd.Timedelta(days=7)
    weeks = {}
    for mon, g in h.groupby(h["_d"].map(lambda d: week_bounds(d)[0])):
        weeks[mon] = summarize(g)
    return {"generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), "today": str(today.date()),
            "last_week": {"start": str(last_mon.date()), "end": str((last_mon + pd.Timedelta(days=6)).date()), **(weeks.get(last_mon) or summarize(h.iloc[0:0]))},
            "current_week": {"start": str(cur_mon.date()), **(weeks.get(cur_mon) or summarize(h.iloc[0:0]))},
            "weeks": {str(k.date()): {"n": v["n"], "x12": v["x12"], "goals": {kk: vv for kk, vv in v["goals"].items() if kk != "markets"}} for k, v in sorted(weeks.items())},
            "total": summarize(h), "since": str(h["_d"].min().date()) if len(h) else None,
            "provisional": int((h["result_source"] == "espn").sum()),
            "xg": xg_status(history, today), "model": trained_status(stack_path or os.path.join(REPO_ROOT, "models", "stack.json"), today),
            "paper": paper_status(matches, history)}


# ───────────────────────────── pagina ─────────────────────────────
def _pct(x, d=1):
    return "–" if x is None or (isinstance(x, float) and np.isnan(x)) else f"{100 * x:.{d}f}%"


def _num(x, d=3):
    return "–" if x is None or (isinstance(x, float) and np.isnan(x)) else f"{x:.{d}f}".replace(".", ",")


def _gap(decl, real):
    return "–" if decl is None else f"{100 * (real - decl):+.1f}".replace(".", ",") + " pp"


def _table(head, rows, cls=""):
    th = "".join(f"<th>{html.escape(h)}</th>" for h in head)
    tr = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return f'<div class="tw"><table class="{cls}"><thead><tr>{th}</tr></thead><tbody>{tr}</tbody></table></div>'


def block_html(title: str, s: dict, sub: str = "") -> str:
    if not s["n"]:
        return f'<section><h2>{html.escape(title)}</h2><p class="note">{html.escape(sub)} Nessuna partita giocata.</p></section>'
    x, g = s["x12"], s["goals"]
    out = [f'<section><h2>{html.escape(title)}</h2><p class="note">{html.escape(sub)} {s["n"]} partite di campionato giocate.</p>']
    # 1X2
    rows = [["Tutte", x["n"], _num(x["ll_model"], 4), _num(x["ll_market"], 4), _num(x["rps_model"], 4), _num(x["rps_market"], 4)]]
    for lg in LEAGUES:
        b = s["by_league"].get(lg)
        if b and b["x12"]["n"]:
            y = b["x12"]
            rows.append([LEAGUE_NAME[lg], y["n"], _num(y["ll_model"], 4), _num(y["ll_market"], 4), _num(y["rps_model"], 4), _num(y["rps_market"], 4)])
    out.append("<h3>1X2: modello contro mercato</h3>" + _table(["Insieme", "Partite", "Log-loss modello", "Log-loss mercato", "RPS modello", "RPS mercato"], rows)
               + '<p class="note">Più basso = meglio. Il mercato è la probabilità senza margine delle quote.</p>')
    # gol e mercati
    rows = [["Tutte", g.get("n_exp", 0), _num(g["exp"], 2), _num(g["real"], 2), _num(g["ratio"], 2)]]
    for lg in LEAGUES:
        b = s["by_league"].get(lg)
        if b and b["goals"].get("n_exp"):
            q = b["goals"]
            rows.append([LEAGUE_NAME[lg], q["n_exp"], _num(q["exp"], 2), _num(q["real"], 2), _num(q["ratio"], 2)])
    out.append("<h3>Gol</h3>" + _table(["Insieme", "Partite", "Gol attesi a partita", "Gol reali a partita", "Reali / attesi"], rows))
    rows = []
    for lab in ("Over 1,5", "Over 2,5", "Over 3,5", "BTTS"):
        m = g["markets"].get(lab)
        if m:
            rows.append([lab, m["n"], _pct(m["pred"]), _pct(m["real"]), f"{100 * (m['pred'] - m['real']):+.1f}".replace(".", ",") + " pp"])
    if rows:
        out.append("<h3>Over/Under e BTTS</h3>" + _table(["Mercato", "Partite", "Previsto", "Reale", "Previsto − reale"], rows))
    # statistiche
    rows = []
    for stat, lab in STATS:
        m = s["stats"].get(stat) or {"n": 0}
        if not m["n"]:
            rows.append([lab, 0, "–", "–", "–", "–", "–", "–"])
            continue
        rows.append([lab, m["n"], f'{_pct(m["team"]["declared"])} → {_pct(m["team"]["real"])}', _gap(m["team"]["declared"], m["team"]["real"]),
                     f'{_pct(m["total"]["declared"])} → {_pct(m["total"]["real"])}', _gap(m["total"]["declared"], m["total"]["real"]),
                     _num(m["corr"], 2), _num(m["mae"], 2)])
    out.append("<h3>Statistiche: intervalli, correlazione, errore</h3>" + _table(
        ["Statistica", "Partite", "Intervallo per squadra (dichiarata → reale)", "Scarto", "Intervallo del totale (dichiarata → reale)", "Scarto", "Correlazione del totale", "Errore medio assoluto del totale"], rows)
        + '<p class="note">La probabilità dichiarata è quella stampata accanto a ogni intervallo nel pannello; la frequenza reale è quante volte il valore cade dentro. '
          'Con poche partite i numeri sono rumorosi (correlazione solo da 8 partite).</p>')
    # per lega: copertura del totale e per squadra
    rows = []
    for stat, lab in STATS:
        cells = []
        for lg in LEAGUES:
            m = ((s["by_league"].get(lg) or {}).get("stats") or {}).get(stat) or {"n": 0}
            cells.append("–" if not m["n"] else f'{_pct(m["team"]["real"], 0)} / {_pct(m["total"]["real"], 0)} <span class="n">({m["n"]})</span>')
        rows.append([lab] + cells)
    out.append("<h3>Copertura reale degli intervalli per lega (squadra / totale, tra parentesi le partite)</h3>" + _table(["Statistica"] + [LEAGUE_NAME[lg] for lg in LEAGUES], rows))
    out.append(rare_html(s))
    out.append("</section>")
    return "".join(out)


def rare_html(s: dict) -> str:
    """Calibrazione di parate ed espulsione (previsto contro reale), solo con le partite che hanno le colonne s7-parate-rossi."""
    r = s.get("rare") or {}
    sv, rd = r.get("saves") or {"n": 0}, r.get("red") or {"n": 0}
    if not sv["n"] and not rd["n"]:
        return "<h3>Parate ed espulsione</h3><p class=\"note\">Nessuna partita giocata con le previsioni di parate ed espulsione (versione s7-parate-rossi): si raccolgono dalle partite emesse dopo il rilascio.</p>"
    out = ["<h3>Parate ed espulsione (versione s7-parate-rossi)</h3>"]
    if sv["n"]:
        rows = [["Parate attese per squadra (casa / ospite)", sv["n"], f'{_num(sv["pred_h"], 2)} / {_num(sv["pred_a"], 2)}', f'{_num(sv["real_h"], 2)} / {_num(sv["real_a"], 2)}', "–"]]
        for ln, v in SV_LINES:
            m = sv["lines"].get(ln)
            if m:
                rows.append([f'Over {str(v).replace(".", ",")} parate (casa e ospite)', m["n"], _pct(m["pred"]), _pct(m["real"]), f'{100 * (m["pred"] - m["real"]):+.1f}'.replace(".", ",") + " pp"])
        out.append(_table(["Parate", "Partite", "Previsto", "Reale", "Previsto − reale"], rows)
                   + '<p class="note">Parate = tiri in porta dell\'avversario meno gol dell\'avversario (football-data.co.uk; gli autogol non sono separabili). Calibrazione validata nel backtest: linee entro 1 punto.</p>')
    if rd["n"]:
        out.append(_table(["Espulsione (stima indicativa)", "Partite", "Probabilità prevista di almeno un rosso", "Frequenza reale", "Previsto − reale"],
                          [["Almeno un rosso nella partita", rd["n"], _pct(rd["pred"]), _pct(rd["real"]), f'{100 * (rd["pred"] - rd["real"]):+.1f}'.replace(".", ",") + " pp"]])
                   + '<p class="note">Evento raro: con poche partite la frequenza reale è molto rumorosa (errore standard di circa 4 punti su 100 partite).</p>')
        rows, flagged = [], []
        for lg in LEAGUES:
            m = (((s.get("by_league") or {}).get(lg) or {}).get("rare") or {}).get("red") or {"n": 0}
            if not m["n"]:
                continue
            gap = m["pred"] - m["real"]
            alert = m["n"] >= RED_ALERT_N and abs(gap) > RED_ALERT_GAP
            if alert:
                flagged.append(f'{LEAGUE_NAME[lg]} ({100 * gap:+.1f} pp su {m["n"]} partite)'.replace(".", ","))
            cell = f'<b style="color:var(--red)">{100 * gap:+.1f} pp</b>'.replace(".", ",") if alert else f'{100 * gap:+.1f} pp'.replace(".", ",")
            rows.append([LEAGUE_NAME[lg], m["n"], _pct(m["pred"]), _pct(m["real"]), cell, "<b>da verificare</b>" if alert else ""])
        if flagged:
            out.append('<div class="warn"><b>Espulsioni: scarto oltre 2 punti</b> (dopo almeno ' + str(RED_ALERT_N) + ' partite): ' + "; ".join(flagged)
                       + '. La probabilità di espulsione prevista per queste leghe si discosta dalla frequenza reale di più di 2 punti: da verificare.</div>')
        if rows:
            out.append(_table(["Espulsione per lega", "Partite", "Prevista", "Reale", "Previsto − reale", "Segnalazione"], rows)
                       + f'<p class="note">Segnalazione se lo scarto supera {int(RED_ALERT_GAP * 100)} punti dopo almeno {RED_ALERT_N} partite della lega con previsione s7. Nel backtest 2022/23-2025/26 la Premier League era a +2,0 punti e la Ligue 1 a +1,9 (previsto sopra il reale).</p>')
    return "".join(out)


CSS = """
:root{--bg:#f6f7f9;--card:#fff;--text:#1a1d21;--muted:#5d6672;--border:#dde1e6;--accent:#2f6fed;--green:#1f9d55;--red:#d64545}
@media (prefers-color-scheme: dark){:root:not([data-theme="light"]){--bg:#0d1117;--card:#161b22;--text:#e6edf3;--muted:#8b949e;--border:#2b323b;--accent:#58a6ff;--green:#4ade80;--red:#f87171}}
:root[data-theme="dark"]{--bg:#0d1117;--card:#161b22;--text:#e6edf3;--muted:#8b949e;--border:#2b323b;--accent:#58a6ff;--green:#4ade80;--red:#f87171}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);font:15px/1.5 system-ui,-apple-system,Segoe UI,Roboto,sans-serif;padding:16px}
main{max-width:980px;margin:0 auto}a{color:var(--accent)}h1{font-size:1.4rem;margin:.2rem 0 .4rem}h2{font-size:1.1rem;margin:0 0 .3rem}h3{font-size:.85rem;text-transform:uppercase;letter-spacing:.05em;color:var(--muted);margin:1rem 0 .4rem}
section{background:var(--card);border:1px solid var(--border);border-radius:12px;padding:14px 16px;margin:14px 0}
.note{color:var(--muted);font-size:.8rem;margin:.3rem 0}.tw{overflow-x:auto}table{border-collapse:collapse;width:100%;font-size:.82rem;font-variant-numeric:tabular-nums}
th,td{text-align:left;padding:5px 8px;border-bottom:1px solid var(--border);white-space:nowrap}th{color:var(--muted);font-weight:600}.n{color:var(--muted);font-size:.72rem}
.warn{border-left:4px solid var(--red);padding:8px 12px;background:var(--card);border-radius:8px;margin:12px 0;font-size:.85rem}
"""


def paper_html(p) -> str:
    """Sezione «Monitoraggio a carta»: tre regole fissate l'11/11/2026, solo partite da quella data."""
    if not p:
        return ""
    if p.get("error"):
        return f'<section><h2>Monitoraggio a carta</h2><p class="note">Non calcolato ({html.escape(p["error"])}).</p></section>'
    rows = []
    for r in p["rules"].values():
        if not r["n"]:
            rows.append([html.escape(r["label"]), 0, "–", "–", "–", "–", html.escape(r["ref"])])
            continue
        if r["ci"]:
            e, ro = r["excess_ci"], r["roi_ci"]
            ex = f'{100 * r["excess"]:+.1f} pp [{100 * e[1]:+.1f}; {100 * e[2]:+.1f}]'.replace(".", ",")
            rd = f'{100 * r["roi"]:+.1f}% [{100 * ro[1]:+.1f}; {100 * ro[2]:+.1f}]'.replace(".", ",")
        else:
            ex = f'{100 * r["excess"]:+.1f} pp (in raccolta: IC dopo {p["min_n"]} partite)'.replace(".", ",")
            rd = f'{100 * r["roi"]:+.1f}% (in raccolta)'.replace(".", ",")
        fb = f', di cui {r["n_fallback"]} da ripiego' if r.get("n_fallback") else ""
        rows.append([html.escape(r["label"]), f'{r["n"]} ({r["wins"]} esiti{fb})', _pct(r["implied"]), _pct(r["real"]), ex, rd, html.escape(r["ref"])])
    fbn = p.get("fallback") or 0
    fbnote = ('<p class="note"><b>Partite con ripiego: ' + str(fbn) + '.</b> Le partite non ancora nel CSV stagionale di football-data.co.uk (che si aggiorna con 1-3 giorni di ritardo) '
              'usano il risultato provvisorio ESPN e le quote medie pre-partita di fixtures.csv registrate all’emissione; passano al CSV appena è aggiornato.</p>')
    return ('<section><h2>Monitoraggio a carta (in raccolta)</h2><p class="note">Tre anomalie trovate nel backtest (round 11), regole fissate l’11/11/2026 e mai cambiate: '
            f'si contano solo le partite giocate dal {html.escape(p["start"])}. Probabilità implicite dalle quote medie pre-partita di football-data.co.uk senza margine; '
            'rendimento teorico = 1 unità alla quota media su ogni partita della regola. Intervalli al 95 % a blocchi per settimana, calcolati da '
            f'{p["min_n"]} partite in su. Non influisce in alcun modo sul modello.</p>'
            + fbnote + _table(["Regola", "Partite", "% implicita", "% reale", "Eccesso reale − implicita", "Rendimento teorico (quota media)", "Riferimento (non usato per decidere)"], rows)
            + '</section>')


def mycombo_html(mc) -> str:
    """Sezione «MyCombo (registro a carta)»: combo proposte dal sito (docs/mycombo_history.csv), chiuse e vinte, probabilita' prevista contro frequenza reale."""
    if not mc:
        return ""
    if mc.get("error"):
        return f'<section><h2>MyCombo (registro a carta)</h2><p class="note">Non calcolato ({html.escape(str(mc["error"]))}).</p></section>'
    intro = ('<p class="note">Ogni combo proposta nel pannello di una partita di campionato viene registrata prima del calcio d’inizio (ultima proposta emessa) e chiusa a partita finita con i dati di football-data.co.uk. '
             'Nessuna quota: si confronta la probabilità congiunta prevista dal modello con la frequenza reale. Validazione walk-forward 2022/23-2025/26 su 21.243 combo: prevista 36,7%, reale 36,9% (backtest/results_mycombo.md).</p>')
    if not mc.get("proposed"):
        return '<section><h2>MyCombo (registro a carta)</h2>' + intro + '<p class="note">Nessuna combo ancora registrata.</p></section>'
    if not mc.get("settled"):
        return ('<section><h2>MyCombo (registro a carta)</h2>' + intro + f'<p class="note">{mc["proposed"]} combo proposte su {mc["matches"]} partite, nessuna ancora chiusa.</p></section>')
    ci = mc.get("gap_ci")
    gap = (f'{100 * ci[0]:+.1f} pp [{100 * ci[1]:+.1f}; {100 * ci[2]:+.1f}]' if ci else f'{100 * (mc["real"] - mc["p_mean"]):+.1f} pp (IC dalle 100 combo chiuse)').replace(".", ",")
    rows = [[mc["proposed"], mc["matches"], mc["settled"], mc["won"], _pct(mc["p_mean"]), _pct(mc["real"]), gap, _pct(mc["p_indep"]), _num(mc["fair_mean"], 2)]]
    body = ('<section><h2>MyCombo (registro a carta)</h2>' + intro +
            _table(["Combo proposte", "Partite", "Chiuse", "Vinte", "Probabilità prevista media", "Frequenza reale", "Scarto reale − prevista", "Prevista «come se indipendenti»", "Quota equa media"], rows))
    if mc.get("by_k"):
        body += _table(["Giocate", "Combo chiuse", "Prevista", "Reale"], [[k, v["n"], _pct(v["p"]), _pct(v["real"])] for k, v in sorted(mc["by_k"].items())])
    return body + '</section>'


def near_html(sec) -> str:
    """Sezione «Modello contro Pinnacle (vicino alla chiusura)»: log-loss del modello e di Pinnacle senza margine su cartellini e corner, una lettura 30-150 minuti prima del calcio d'inizio
    (solo righe near, solo Pinnacle), con IC a blocchi settimanali e numero di partite. Nessun verdetto prima di 300 partite con risultato per mercato."""
    if not sec:
        return ""
    if sec.get("error"):
        return f'<section><h2>Modello contro Pinnacle (vicino alla chiusura)</h2><p class="note">Non calcolato ({html.escape(str(sec["error"]))}).</p></section>'
    st = sec.get("status") or {}
    state = ""
    if st.get("mode") == "near" and st.get("used") is not None:
        state = f' Ultimo giro con crediti: {html.escape(str(st.get("at")))}, usati {st.get("used")} su {st.get("used") + st.get("remaining", 0)} nel mese.'
        if st.get("priority_skipped"):
            state += " <b>Crediti oltre l'80 %: solo Serie A, Premier League e Bundesliga.</b>"
        if st.get("budget_stop"):
            state += " <b>Soglia del 90 % raggiunta: chiamate sospese fino al nuovo mese.</b>"
    names = {"cards": "Cartellini (gialli totali)", "corners": "Corner totali"}
    rows = []
    for k, label in names.items():
        r = (sec.get("markets") or {}).get(k) or {}
        e = r.get("eval")
        n = r.get("with_result", 0)
        if e:
            d = e["delta"]
            cells = [e["n"], _num(e["ll_model"], 4), _num(e["ll_market"], 4), f'{d[0]:+.4f} [{d[1]:+.4f}; {d[2]:+.4f}]'.replace(".", ","),
                     html.escape(r.get("verdict") or f'nessun verdetto (n = {e["n"]} < {sec.get("min_eval")})')]
        else:
            cells = [0, "–", "–", "–", f'nessun verdetto (n = 0 < {sec.get("min_eval")})']
        rows.append([label, r.get("registered", 0), n] + cells)
    body = ('<section><h2>Modello contro Pinnacle (vicino alla chiusura)</h2><p class="note">Una lettura per partita tra 30 e 150 minuti prima del calcio d’inizio (solo righe <i>near</i>, solo Pinnacle), '
            'confrontata con la probabilità del modello sulla stessa linea; si valuta la linea principale (più vicina al 50 % del mercato) con le quote senza margine, rimborsi esclusi. '
            f'Nessun verdetto prima di {sec.get("min_eval")} partite con risultato per mercato (i numeri sotto soglia sono solo indicativi).{state}</p>'
            + _table(["Mercato", "Partite registrate", "Con risultato", "Partite valutate", "Log-loss modello", "Log-loss Pinnacle senza margine", "Differenza (Pinnacle − modello; > 0 = modello migliore) [IC 95 % a blocchi]", "Verdetto"], rows))
    return body + "</section>"


def secondary_html(sec) -> str:
    """Sezione «Mercati secondari (in raccolta)»: quote di cartellini e corner (The Odds API, piano gratuito) contro le previsioni del modello."""
    if not sec:
        return ""
    if sec.get("error"):
        return f'<section><h2>Mercati secondari (in raccolta)</h2><p class="note">Non calcolato ({html.escape(str(sec["error"]))}).</p></section>'
    st = sec.get("status") or {}
    if st.get("enabled"):
        cred = (f' Crediti del mese: usati {st.get("used")}, rimasti {st.get("remaining")}.' if st.get("used") is not None else "")
        state = f'Ultima raccolta {html.escape(str(st.get("at")))}: {st.get("recorded", 0)} partite registrate.{cred}'
        if st.get("budget_stop"):
            state += " <b>Soglia del 90 % dei crediti raggiunta: chiamate sospese fino al nuovo mese.</b>"
    elif st:
        state = f'Raccolta non attiva: {html.escape(str(st.get("reason")))}.'
    else:
        state = "Raccolta non ancora eseguita."
    names = {"cards": "Cartellini (gialli totali)", "corners": "Corner totali"}
    rows = []
    for k, label in names.items():
        r = (sec.get("markets") or {}).get(k) or {}
        e = r.get("eval")
        if e:
            d = e["delta"]
            cells = [_num(e["ll_model"], 4), _num(e["ll_market"], 4), f'{d[0]:+.4f} [{d[1]:+.4f}; {d[2]:+.4f}]'.replace(".", ",")]
        else:
            cells = ["–", "–", f'dopo {sec.get("min_eval")} partite con risultato']
        rows.append([label, r.get("registered", 0), r.get("with_result", 0), ", ".join(r.get("bookmakers") or []) or "–"] + cells)
    body = ('<section><h2>Mercati secondari (raccolta precedente, 3-40 ore prima)</h2><p class="note">Righe <i>early</i> (raccolta chiusa, sostituita da quella vicino al calcio d’inizio): una istantanea per partita, il giorno prima del calcio d’inizio (Serie A: dopo la designazione dell’arbitro, se possibile), '
            'delle quote Over/Under di cartellini e corner (The Odds API, piano gratuito), confrontate con la probabilità del modello sulla stessa linea. '
            'Si valuta la linea principale (la più vicina al 50 % del mercato) con le quote senza margine; i rimborsi sulle linee intere sono esclusi. '
            f'Log-loss e calibrazione compaiono dalla {sec.get("min_eval")}ª partita con risultato per mercato. {state}</p>'
            + _table(["Mercato", "Partite registrate", "Con risultato", "Bookmaker", "Log-loss modello", "Log-loss quote senza margine", "Differenza (quote − modello; > 0 = modello migliore) [IC 95 % a blocchi]"], rows))
    for k, label in names.items():
        e = ((sec.get("markets") or {}).get(k) or {}).get("eval")
        if not e:
            continue
        cal = []
        for (b1, n1, p1, o1), (b2, n2, p2, o2) in zip(e["cal_model"], e["cal_market"]):
            cal.append([b1, n1, _pct(p1), _pct(o1), n2, _pct(p2), _pct(o2)])
        body += (f'<h3>Calibrazione: {html.escape(label)} (Over della linea principale, {e["n"]} partite)</h3>'
                 + _table(["Fascia di probabilità", "N modello", "Prevista dal modello", "Frequenza reale", "N quote", "Prevista dalle quote", "Frequenza reale"], cal))
    return body + "</section>"


def render(rep: dict) -> str:
    lw, cw, tot = rep["last_week"], rep["current_week"], rep["total"]
    prov = (f'<div class="warn">{rep["provisional"]} partite hanno risultato e statistiche provvisori da ESPN (football-data.co.uk non è ancora aggiornato): '
            f'verranno sostituiti dal CSV.</div>') if rep["provisional"] else ""
    xg, mdl = rep.get("xg") or {}, rep.get("model") or {}
    if xg.get("active"):
        prov = (f'<div class="warn"><b>Modello senza xG in uso</b>: Understat non è disponibile ({html.escape(str(xg.get("reason") or ""))}); dal {xg["first"]} al {xg["last"]} '
                f'{xg["n"]} previsioni di campionato sono state emesse con il ripiego senza xG (partite per settimana: '
                + ", ".join(f"{k}: {v}" for k, v in xg["by_week"].items()) + ').</div>') + prov
    xgm = mdl.get("xg") or {}
    if xgm.get("source") == "cache":
        prov = (f'<div class="warn"><b>xG fermi al {html.escape(str(xgm.get("asof")))}</b>: al training ({html.escape(str(mdl.get("trained_at")))}) Understat non era raggiungibile e il modello è stato '
                f'allenato con la cache degli xG nel repository ({xgm.get("age_days")} giorni prima del training; modalità: {html.escape(str(xgm.get("mode")))}). '
                + ("Cache più vecchia di 30 giorni: allenato solo il modello senza xG. " if xgm.get("mode") == "without_xg_only" else "Il modello con xG non usa partite successive a quella data. ")
                + '</div>') + prov
    if mdl.get("late"):
        prov = (f'<div class="warn"><b>Riallenamento in ritardo</b>: ultimo allenamento del modello il {html.escape(str(mdl["trained_at"]))} ({mdl["age_days"]} giorni fa; '
                'è settimanale). Il riallenamento fallisce se Understat non risponde: il sito usa il modello precedente.</div>') + prov
    rows = []
    for wk, v in rep["weeks"].items():
        x, g = v["x12"], v["goals"]
        rows.append([wk, v["n"], _num(x["ll_model"], 4), _num(x["ll_market"], 4), _num(g.get("exp"), 2), _num(g.get("real"), 2), _num(g.get("ratio"), 2)])
    body = [f'<h1>Resoconto settimanale</h1><p class="note">Previsioni emesse prima del calcio d’inizio contro i risultati reali, campionati. '
            f'Dal {rep["since"]} · aggiornato il {rep["generated_at"]} · <a href="index.html">← Previsioni</a></p>', prov,
            block_html(f'Ultima settimana completa ({lw["start"]} → {lw["end"]})', lw),
            block_html(f'Settimana in corso dal {cw["start"]} (parziale)', cw),
            '<section><h2>Settimane</h2>' + _table(["Settimana dal", "Partite", "Log-loss modello", "Log-loss mercato", "Gol attesi", "Gol reali", "Reali / attesi"], rows) + "</section>",
            block_html("Totale dall'inizio del monitoraggio", tot), paper_html(rep.get("paper")), near_html(rep.get("near")), secondary_html(rep.get("secondary")), mycombo_html(rep.get("mycombo"))]
    return ('<!doctype html><html lang="it"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>Resoconto settimanale</title><style>' + CSS + '</style></head><body><main>' + "".join(body) + "</main></body></html>")


def main(history_path=None, out_dir=None, today=None, matches=None):
    history_path = history_path or os.path.join(REPO_ROOT, "docs", "history.csv")
    out_dir = out_dir or os.path.dirname(history_path)
    history = monitor.load_history(history_path)
    rep = build(history, today or datetime.now(timezone.utc).date(), matches=matches)
    try:                                                      # registro a carta di MyCombo (docs/mycombo_history.csv)
        rep["mycombo"] = mycombo.reg_summary(os.path.join(out_dir, "mycombo_history.csv"))
    except Exception as e:
        rep["mycombo"] = {"error": f"{type(e).__name__}: {e}"}
    try:                                                      # registro quote dei mercati secondari (docs/odds_secondary.csv)
        rep["secondary"] = odds_secondary.summary(out_dir)                   # raccolta precedente (early, 3-40 ore prima)
        rep["near"] = odds_secondary.summary(out_dir, "near")               # modello contro Pinnacle vicino alla chiusura (30-150 minuti prima)
    except Exception as e:                                    # mai bloccare il resoconto
        rep["secondary"] = {"error": f"{type(e).__name__}: {e}"}
    with open(os.path.join(out_dir, "resoconto.html"), "w", encoding="utf-8") as fh:
        fh.write(render(rep))
    with open(os.path.join(out_dir, "resoconto.json"), "w", encoding="utf-8") as fh:
        json.dump(rep, fh, ensure_ascii=False, indent=1, default=lambda o: None if o is None else float(o))
    return rep


if __name__ == "__main__":
    r = main(*sys.argv[1:3])
    print(f"Resoconto: {r['total']['n']} partite, ultima settimana {r['last_week']['n']}, in corso {r['current_week']['n']}")
