"""«Caccia al valore»: lista corta di combo da controllare a mano su Sisal MyCombo. Nessun accesso a siti di bookmaker, nessuna quota reale: tutto e' probabilita' del modello.

Per ogni partita di campionato dei prossimi WINDOW_DAYS giorni si cercano, negli scenari simulati (gli stessi 20.000 delle combo del sito), tutte le combo da 2 e 3 giocate
fatte solo con mercati presenti su Sisal MyCombo: esito 1X2 e doppia chance, gol Over/Under, Gol/No Gol, corner (squadra e totali), cartellini = gialli (squadra e totali),
tiri in porta (squadra e totali). Regole:
  - ogni giocata ha probabilita' >= 1/3; quota equa della combo (1 / probabilita' congiunta) tra 2,00 e 5,00;
  - due giocate dello stesso mercato (es. 1X2 e doppia chance, due linee dei gol, stesso mercato della stessa squadra) non stanno nella stessa combo;
  - niente giocate ridondanti: una che implica (quasi) l'altra (P(B | A) >= REDUNDANT, come nelle combo proposte) esclude la combo;
  - punteggio = PREMIO DI CORRELAZIONE = P(congiunta) / prodotto delle P singole, per (1 + bonus); bonus: +10% se una giocata sui gialli dipende dall'arbitro designato
    (effetto arbitro sui gialli >= ±0,5) e +5% se una giocata sui gialli ha un livello stagionale dei gialli di lega che si scosta di almeno 5% dalla media (stessa soglia con cui
    il pannello mostra la riga del livello). Il premio mostrato e' quello puro, senza bonus;
  - al massimo 2 combo per partita (senza giocate in comune), prime 10 della lista;
  - QUOTA SOGLIA = quota equa x 1,05 (2 giocate) o x 1,08 (3 giocate): sotto soglia, non giocare.
La lista di ogni emissione si salva in docs/caccia_valore.csv, con l'esito a partita giocata, per misurare se queste combo sono calibrate come le altre."""
import json
import os

import numpy as np
import pandas as pd

from predictions import mycombo as MC

CV_VERSION = "cv1"
WINDOW_DAYS = 3
LEG_P_MIN = 1.0 / 3.0
ODDS_MIN, ODDS_MAX = 2.0, 5.0
THRESHOLD = {2: 1.05, 3: 1.08}
BONUS_REF, BONUS_LEVEL = 0.10, 0.05
REF_MIN_DELTA = 0.5              # effetto arbitro minimo (gialli, in valore assoluto)
LEVEL_MIN_PCT = 5.0              # scarto minimo del livello stagionale dei gialli (%)
PER_MATCH, TOP_N = 2, 10
CSV_NAME = "caccia_valore.csv"
COLS = MC.REG_COLS + ["premium", "score", "threshold", "bonus", "cv_version"]


# ───────────────────────────── catalogo Sisal ─────────────────────────────
def sisal_catalog(p: dict) -> list:
    """[(giocata, gruppo di mercato)]: nello stesso gruppo non si prende piu' di una giocata per combo."""
    out = []
    for r in ((0,), (1,), (2,), (0, 1), (0, 2), (1, 2)):
        out.append((("res", r), "esito"))
    for line in (1.5, 2.5, 3.5):
        for d in ("over", "under"):
            out.append((("gtot", d, line), "gol"))
    for v in (True, False):
        out.append((("btts", v), "btts"))
    for stat in ("corner", "gialli", "sot"):
        mh, ma = p["stats"][stat][:2]
        for side, m in (("c", mh), ("o", ma)):
            for line in MC._lines(m):
                for d in ("over", "under"):
                    out.append((("team", stat, side, d, line), f"{stat}_{side}"))
        for line in MC._lines(mh + ma):
            for d in ("over", "under"):
                out.append((("tot", stat, d, line), f"{stat}_t"))
    return out


def _team_total(a, b) -> bool:
    """True se una giocata e' di squadra e l'altra e' sul totale della stessa statistica: il totale e' la somma delle squadre, la sovrapposizione e' aritmetica (non e' correlazione)."""
    return a[0] in ("team", "tot") and b[0] in ("team", "tot") and a[1] == b[1] and a[0] != b[0]


def _bonus(fix: dict, specs: list):
    """(bonus, arbitro?, livello?) per le giocate sui gialli della combo."""
    if not any(s[1] == "gialli" for s in specs if s[0] in ("team", "tot")):
        return 0.0, False, False
    ys = ((fix.get("expected_stats") or {}).get("yellows")) or {}
    ref = ys.get("referee") or {}
    is_ref = ref.get("delta") is not None and abs(float(ref["delta"])) >= REF_MIN_DELTA
    lvl = (ys.get("level") or {}).get("pct")
    is_lvl = lvl is not None and abs(float(lvl)) >= LEVEL_MIN_PCT
    return BONUS_REF * is_ref + BONUS_LEVEL * is_lvl, bool(is_ref), bool(is_lvl)


# ───────────────────────────── ricerca ─────────────────────────────
def candidates(sim: dict, p: dict, fix: dict, per_match: int = PER_MATCH) -> list:
    """Le migliori `per_match` combo della partita (senza giocate in comune), per punteggio decrescente. Ogni voce: {specs, k, p, fair, p_indep, premium, score, bonus, ref, lvl}."""
    cat = sisal_catalog(p)
    B = np.stack([MC.eval_spec(s, sim) for s, _ in cat])
    N = B.shape[1]
    pl = B.mean(1)
    keep = np.where(pl >= LEG_P_MIN)[0]
    if len(keep) < 2:
        return []
    cat = [cat[i] for i in keep]
    B, pl = B[keep], pl[keep]
    L = len(cat)
    groups = [g for _, g in cat]
    Bf = B.astype(np.float32)
    J = (Bf @ Bf.T) / N
    with np.errstate(divide="ignore", invalid="ignore"):
        cond = np.where(pl[:, None] > 0, J / pl[:, None], 0.0)
    red = (cond >= MC.REDUNDANT) & (pl[:, None] <= pl[None, :] + 1e-12)
    red = red | red.T
    ok = np.ones((L, L), bool)
    for i in range(L):
        for j in range(L):
            if i == j or groups[i] == groups[j] or red[i, j] or J[i, j] < 1.0 / ODDS_MAX - 1e-12 or _team_total(cat[i][0], cat[j][0]):
                ok[i, j] = False
    Bp = np.packbits(B, axis=1)
    pmin, pmax = 1.0 / ODDS_MAX, 1.0 / ODDS_MIN
    out = []

    def add(idx, pj):
        specs = [cat[i][0] for i in idx]
        bonus, is_ref, is_lvl = _bonus(fix, specs)
        pind = float(np.prod(pl[list(idx)]))
        prem = pj / pind
        out.append({"specs": [list(s) for s in specs], "k": len(idx), "p": float(pj), "fair": 1.0 / pj, "p_indep": pind, "premium": float(prem),
                    "score": float(prem * (1 + bonus)), "bonus": float(bonus), "ref": is_ref, "lvl": is_lvl})

    for i in range(L):
        for j in range(i + 1, L):
            if not ok[i, j]:
                continue
            if pmin <= J[i, j] <= pmax:
                add((i, j), float(J[i, j]))
            for k in range(j + 1, L):
                if not (ok[i, k] and ok[j, k]):
                    continue
                pj = float(MC._POP[Bp[i] & Bp[j] & Bp[k]].sum()) / N
                if pmin <= pj <= pmax:
                    add((i, j, k), pj)
    out.sort(key=lambda c: -c["score"])
    chosen = []
    for c in out:
        if len(chosen) >= per_match:
            break
        if any({json.dumps(s) for s in c["specs"]} & {json.dumps(s) for s in x["specs"]} for x in chosen):
            continue
        chosen.append(c)
    for c in chosen:
        c["threshold"] = c["fair"] * THRESHOLD[c["k"]]
    return chosen


def select(items: list, now, window_days: int = WINDOW_DAYS, top_n: int = TOP_N) -> list:
    """items: [(league, fix, [candidati])] -> lista finale [(league, fix, candidato)] (partite non ancora iniziate nei prossimi `window_days` giorni, max PER_MATCH per partita)."""
    now = pd.Timestamp(now)
    now = now.tz_localize("UTC") if now.tzinfo is None else now.tz_convert("UTC")
    pool = []
    for league, fix, cands in items:
        ko = pd.Timestamp(f"{fix['date']} {fix['time']}", tz="UTC")
        if ko <= now or (ko - now) > pd.Timedelta(days=window_days):
            continue
        for c in cands[:PER_MATCH]:
            pool.append((league, fix, c))
    pool.sort(key=lambda x: -x[2]["score"])
    return pool[:top_n]


# ───────────────────────────── testo semplice ─────────────────────────────
def _num(x):
    return f"{x:.1f}".replace(".", ",")


def _nm(n, k=2):
    if n == "gialli":
        return "cartellino giallo" if k == 1 else "cartellini gialli"
    return {"corner": "corner", "sot": "tiri in porta"}[n]


def plain(spec, home: str, away: str) -> str:
    """Giocata in parole semplici, con tra parentesi il nome che ha su Sisal."""
    spec = MC.canon(spec)
    k = spec[0]
    if k == "res":
        r = tuple(spec[1])
        return {(0,): f"Vince {home} (1)", (1,): "Pareggio (X)", (2,): f"Vince {away} (2)", (0, 1): f"{home} non perde (1X)",
                (1, 2): f"{away} non perde (X2)", (0, 2): "Non finisce in pareggio (12)"}[r]
    if k == "gtot":
        n = int(spec[2] + 0.5)
        return (f"Almeno {n} gol nella partita (Over {_num(spec[2])})" if spec[1] == "over" else f"Al massimo {n - 1} gol nella partita (Under {_num(spec[2])})")
    if k == "btts":
        return "Segnano entrambe le squadre (Gol)" if spec[1] else "Almeno una squadra non segna (No Gol)"
    if k == "team":
        who = home if spec[2] == "c" else away
        n = int(spec[4] + 0.5)
        return (f"{who}: almeno {n} {_nm(spec[1], n)} (Over {_num(spec[4])})" if spec[3] == "over" else f"{who}: al massimo {n - 1} {_nm(spec[1], n - 1)} (Under {_num(spec[4])})")
    if k == "tot":
        n = int(spec[3] + 0.5)
        return (f"Totale: almeno {n} {_nm(spec[1], n)} (Over {_num(spec[3])})" if spec[2] == "over" else f"Totale: al massimo {n - 1} {_nm(spec[1], n - 1)} (Under {_num(spec[3])})")
    raise ValueError(spec)


# ───────────────────────────── archivio (docs/caccia_valore.csv) ─────────────────────────────
def load(path: str) -> pd.DataFrame:
    if not os.path.exists(path):
        return pd.DataFrame(columns=COLS)
    df = pd.read_csv(path, dtype={c: str for c in ("issued_on", "league", "match_date", "kickoff_utc", "home", "away", "home_dc", "away_dc", "legs", "specs", "leg_hits", "settled_on", "cv_version", "mc_version")})
    for c in COLS:
        if c not in df:
            df[c] = np.nan
    return df[COLS]


def save(df: pd.DataFrame, path: str):
    out = df.copy()
    for c in ("p_joint", "p_indep", "premium", "score", "bonus"):
        out[c] = out[c].astype(float).round(5)
    for c in ("fair_odds", "threshold"):
        out[c] = out[c].astype(float).round(3)
    out.to_csv(path, index=False)


def update(df: pd.DataFrame, selected: list, matches: list, now) -> pd.DataFrame:
    """selected: lista finale di select(); matches: [(league, fix)] di tutte le partite valutate in questa emissione. Fino al calcio d'inizio la lista di una partita si
    sostituisce a ogni emissione (resta l'ultima prima della partita, come nel registro delle combo proposte); dopo il calcio d'inizio le righe sono congelate."""
    now = pd.Timestamp(now)
    now = now.tz_localize("UTC") if now.tzinfo is None else now.tz_convert("UTC")
    for league, fix in matches:
        ko = pd.Timestamp(f"{fix['date']} {fix['time']}", tz="UTC")
        if ko <= now or not len(df):
            continue
        same = (df["league"] == league) & (df["match_date"] == fix["date"]) & (df["home"] == fix["home"]) & (df["away"] == fix["away"])
        df = df[~(same & (df["settled"].fillna(0).astype(int) == 0))]
    rows = []
    for rank, (league, fix, c) in enumerate(selected, 1):
        labels = [MC.label(MC.canon(s)) for s in c["specs"]]
        rows.append({"issued_on": now.strftime("%Y-%m-%d"), "league": league, "match_date": fix["date"], "kickoff_utc": f"{fix['date']} {fix['time']}",
                     "home": fix["home"], "away": fix["away"], "home_dc": fix.get("home_dc"), "away_dc": fix.get("away_dc"), "idx": rank, "k": c["k"],
                     "legs": " + ".join(labels), "specs": json.dumps(c["specs"], separators=(",", ":")), "p_joint": c["p"], "fair_odds": c["fair"], "p_indep": c["p_indep"],
                     "settled": 0, "hit": np.nan, "leg_hits": np.nan, "settled_on": np.nan, "mc_version": MC.VERSION,
                     "premium": c["premium"], "score": c["score"], "threshold": c["threshold"], "bonus": c["bonus"], "cv_version": CV_VERSION})
    if rows:
        df = pd.concat([df, pd.DataFrame(rows, columns=COLS)], ignore_index=True)
    return df


# ───────────────────────────── pagina ─────────────────────────────
def section_html(selected: list, generated_at: str, flags: dict, summary: dict | None = None) -> str:
    import html as H
    esc = H.escape

    def od(v):
        return f"{v:.2f}".replace(".", ",")

    def pc(v):
        return f"{100 * v:.1f}".replace(".", ",") + "%"
    head = ('<section class="hunt"><h2>🎯 Caccia al valore</h2>'
            f'<p class="mon-sub">Prossimi {WINDOW_DAYS} giorni · lista del {esc(generated_at)} · da controllare a mano su Sisal MyCombo: il sito non contatta nessun bookmaker</p>')
    if not selected:
        return head + '<p class="mon-note">Nessuna combo supera i filtri per le partite dei prossimi giorni.</p></section>'
    cards = []
    for n, (league, fix, c) in enumerate(selected, 1):
        legs = "".join(f"<li>{esc(plain(s, fix['home'], fix['away']))}</li>" for s in c["specs"])
        tags = ""
        if c["ref"]:
            tags += '<span class="hunt-tag">arbitro</span>'
        if c["lvl"]:
            tags += '<span class="hunt-tag">livello gialli</span>'
        cards.append(
            f'<div class="hunt-card"><div class="hunt-top"><span class="hunt-n">{n}</span><span class="hunt-match">{flags.get(league, "")} {esc(fix["home"])} – {esc(fix["away"])}</span>'
            f'<span class="hunt-when">{esc(fix["date"])} {esc(fix["time"])} UTC</span></div>'
            f'<ul class="hunt-legs">{legs}</ul>'
            f'<div class="hunt-nums"><div><span>Probabilità</span><b>{pc(c["p"])}</b></div><div><span>Quota equa</span><b>{od(c["fair"])}</b></div>'
            f'<div><span>Premio di correlazione</span><b>×{od(c["premium"])}</b></div>'
            f'<div class="hunt-soglia"><span>QUOTA SOGLIA</span><b>{od(c["threshold"])}</b><small>gioca solo se Sisal paga di più</small></div></div>{tags}</div>')
    note = ('<p class="mon-note">Premio di correlazione = probabilità della combo / prodotto delle probabilità delle singole giocate (quanto le giocate si aiutano a vicenda secondo il modello). '
            'Quota soglia = quota equa × 1,05 con 2 giocate, × 1,08 con 3. Ogni giocata ha probabilità almeno 1/3 e la quota equa della combo è tra 2,00 e 5,00; al massimo 2 combo per partita. '
            'Corner e cartellini sono stime indicative. Selezionare le combo con il premio più alto tende a premiare anche gli errori di stima del modello: la lista non è una raccomandazione, '
            'e il suo storico (<code>docs/caccia_valore.csv</code>) serve proprio a misurare se queste combo si realizzano con la frequenza prevista.</p>')
    summ = ""
    if summary and summary.get("settled"):
        summ = (f'<p class="mon-note"><b>Storico</b>: {summary["proposed"]} combo emesse, {summary["settled"]} chiuse, {summary["won"]} vinte · '
                f'probabilità prevista media {pc(summary["p_mean"])}, frequenza reale {pc(summary["real"])}.</p>')
    elif summary:
        summ = f'<p class="mon-note"><b>Storico</b>: {summary["proposed"]} combo emesse, nessuna ancora chiusa.</p>'
    return head + '<div class="hunt-grid">' + "".join(cards) + '</div>' + note + summ + '</section>'


CSS = r'''
.hunt { background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 14px 16px; margin: 14px 0; }
.hunt h2 { margin: 0 0 4px; font-size: 1.05rem; }
.hunt-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(300px, 1fr)); gap: 10px; margin: 10px 0; }
.hunt-card { background: var(--bg); border: 1px solid var(--border); border-radius: 10px; padding: 10px 12px; }
.hunt-top { display: flex; flex-wrap: wrap; align-items: baseline; gap: 6px 10px; }
.hunt-n { background: var(--accent); color: #0d1117; border-radius: 50%; width: 1.5em; height: 1.5em; display: inline-flex; align-items: center; justify-content: center; font-weight: 700; font-size: .78rem; }
.hunt-match { font-weight: 700; font-size: .88rem; }
.hunt-when { color: var(--muted); font-size: .72rem; margin-left: auto; }
.hunt-legs { margin: 6px 0 8px 18px; padding: 0; font-size: .82rem; line-height: 1.5; }
.hunt-nums { display: grid; grid-template-columns: repeat(3, 1fr); gap: 6px; }
.hunt-nums > div { background: var(--card); border-radius: 8px; padding: 6px 8px; display: flex; flex-direction: column; min-width: 0; }
.hunt-nums span { font-size: .6rem; color: var(--muted); text-transform: uppercase; letter-spacing: .03em; }
.hunt-nums b { font-size: .95rem; font-variant-numeric: tabular-nums; }
.hunt-nums small { color: var(--muted); font-size: .62rem; }
.hunt-soglia { grid-column: 1 / -1; border: 2px solid var(--accent); }
.hunt-soglia span { color: var(--accent); font-weight: 700; }
.hunt-soglia b { font-size: 1.5rem; }
.hunt-tag { display: inline-block; margin: 6px 6px 0 0; font-size: .64rem; padding: 1px 8px; border-radius: 10px; border: 1px solid var(--border); color: var(--muted); }
'''
