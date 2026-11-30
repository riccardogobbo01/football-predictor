"""Round 14 parte 1 — parate del portiere ed espulsioni (solo football-data). Solo backtest: la produzione non si tocca.
Protocollo: backtest/round14_parts/prereg.md (con le aggiunte del 26/11/2026). Da lanciare (modalita' isolata, foreground, ogni passo in cache):
  python -I -X utf8 backtest/run_round14.py PREP            # dati, HR/AR, gialli attesi
  python -I -X utf8 backtest/run_round14.py REDS            # espulsioni -> round14_parts/R14_reds.md
  python -I -X utf8 backtest/run_round14.py SAVES 2022      # una stagione di scenari (2022..2026)
  python -I -X utf8 backtest/run_round14.py SAVES_REPORT    # parate -> round14_parts/R14_saves.md"""
import glob
import json
import os
import pickle
import sys
import time

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO_ROOT)
import numpy as np
import pandas as pd
from scipy.special import ndtr
from scipy.stats import nbinom

from backtest import models, refeffect, round3_ctx as C3, round6_lib as R6, round7_lib as L7, stats_v3
from backtest import run_mycombo as RM
from backtest.run_round7 import SPEC
from config import LEVEL_PARAMS, REFEREE_HALF_LIFE_DAYS, REFEREE_K
from predictions import mycombo as MC

P14 = os.path.join(REPO_ROOT, "backtest", "round14_parts")
CACHE = os.path.join(P14, "_cache")
os.makedirs(CACHE, exist_ok=True)
LGN = {"I1": "Serie A", "E0": "Premier League", "D1": "Bundesliga", "SP1": "La Liga", "F1": "Ligue 1"}
VAL, HELD, CUR = (2019, 2020, 2021), (2022, 2023, 2024, 2025), 2026
NB = 2000                      # ricampionamenti del bootstrap a blocchi
TIE = 0.0002
K_BASE = 100                   # shrinkage della baseline lega-stagione (partite)
GRID_H, GRID_K, GRID_KR = (13, 26, 52), (50, 150, 400), (100, 300, 1000)


# ───────────────────────────── utilita' ─────────────────────────────
def md(rows, head):
    return ["| " + " | ".join(head) + " |", "|" + "|".join(["---"] * len(head)) + "|"] + ["| " + " | ".join(map(str, r)) + " |" for r in rows]


def f3(x, d=4):
    return f"{x:.{d}f}"


def ci(t, d=4):
    return f"{t[0]:+.{d}f} [{t[1]:+.{d}f}; {t[2]:+.{d}f}]"


def pc(x, d=2):
    return f"{100 * x:.{d}f}%"


def ll_bin(p, y):
    p = np.clip(p, 1e-9, 1 - 1e-9)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def brier(p, y):
    return (p - y) ** 2


def prev_cum(lg, season, date, v):
    """(Σ v, n) delle partite PRECEDENTI (data strettamente minore) della stessa lega e stagione."""
    df = pd.DataFrame({"g": np.char.add(np.char.add(lg.astype(str), "|"), season.astype(str)), "d": pd.to_datetime(date)})
    valid = np.isfinite(v)
    df["v0"] = np.where(valid, v, 0.0)
    df["n0"] = valid.astype(float)
    agg = df.groupby(["g", "d"])[["v0", "n0"]].sum().reset_index().sort_values(["g", "d"])
    cs = agg.groupby("g")[["v0", "n0"]].cumsum()
    agg["pv"], agg["pn"] = cs.v0 - agg.v0, cs.n0 - agg.n0
    m = df[["g", "d"]].merge(agg[["g", "d", "pv", "pn"]], on=["g", "d"], how="left")
    return m.pv.to_numpy(), m.pn.to_numpy()


def prior_mean(lg, season, v, back=3):
    """Media di v della stessa lega nelle `back` stagioni complete precedenti (NaN se la stagione precedente manca del tutto)."""
    df = pd.DataFrame({"lg": lg, "s": season, "v": v})
    df = df[np.isfinite(df.v)]
    g = df.groupby(["lg", "s"]).v.agg(["sum", "count"])
    out = np.full(len(lg), np.nan)
    cache = {}
    for i, (l, s) in enumerate(zip(lg, season)):
        key = (l, s)
        if key not in cache:
            sm, ct = 0.0, 0
            for b in range(1, back + 1):
                if (l, s - b) in g.index:
                    sm += g.loc[(l, s - b), "sum"]
                    ct += g.loc[(l, s - b), "count"]
            cache[key] = sm / ct if ct >= 300 * 1 else np.nan
        out[i] = cache[key]
    return out


# ───────────────────────────── PREP ─────────────────────────────
def load_reds(feat):
    fr = []
    for f in glob.glob(os.path.join(REPO_ROOT, "data", "cache", "[12][0-9][0-9][0-9]_*.csv")):
        d = pd.read_csv(f, encoding="latin-1", on_bad_lines="skip")
        d = d[d["HomeTeam"].notna()]
        b = os.path.basename(f)
        d["Division"] = b[5:b.index(".")]
        d["date"] = pd.to_datetime(d["Date"], dayfirst=True, errors="coerce")
        fr.append(d[["Division", "date", "HomeTeam", "AwayTeam", "HR", "AR"]])
    r = pd.concat(fr).drop_duplicates(["Division", "date", "HomeTeam", "AwayTeam"])
    m = feat[["Division", "date", "HomeTeam", "AwayTeam"]].reset_index(drop=True).merge(r, on=["Division", "date", "HomeTeam", "AwayTeam"], how="left")
    return m.HR.to_numpy(float), m.AR.to_numpy(float)


def yellows_expected(feat, keys):
    """Gialli attesi di produzione (modello con arbitro a decadimento e livello H = 4, k = 15): fuori campione dal 2019/20, in campione per il 2016/17-2018/19."""
    f = feat.copy()
    f["ref_d"], _ = refeffect.compute(feat, keys, REFEREE_K, REFEREE_HALF_LIFE_DAYS["gialli"])
    f["ref_logR"] = f["ref_d"]
    X = stats_v3.design(f, "gialli", True, referee=True)
    run = R6.run_model(f, SPEC["gialli"], X)
    for sea, fo in run.folds.items():
        if sea == L7.FIRST_TEST:
            run.mh[fo["idx"]] = fo["mh"]
            run.ma[fo["idx"]] = fo["ma"]
    mh, ma = run.mh.to_numpy(float), run.ma.to_numpy(float)
    H0, K0 = LEVEL_PARAMS["gialli"]
    dates = f.date.dt.strftime("%Y-%m-%d").to_numpy()
    lg = f.Division.to_numpy()
    rh = L7.dynamic_level(dates, lg, mh, f.HY.to_numpy(float), H0, K0)
    ra = L7.dynamic_level(dates, lg, ma, f.AY.to_numpy(float), H0, K0)
    return mh * rh, ma * ra


def prep():
    t0 = time.time()
    feat = L7.build_ctx7()
    keys = refeffect.load_history_keys(feat)
    HR, AR = load_reds(feat)
    eyh, eya = yellows_expected(feat, keys)
    U = RM.get_universe()
    ok = U["ok"]
    gm = (U["stats"]["gialli"][0] + U["stats"]["gialli"][1])
    mine = eyh + eya
    sel = ok & np.isfinite(mine)
    diff = np.abs(mine[sel] - gm[sel])
    D = dict(date=feat.date.to_numpy(), season=feat.season.to_numpy(), lg=feat.Division.to_numpy(), week=U["week"], home=feat.HomeTeam.to_numpy(), away=feat.AwayTeam.to_numpy(),
             HR=HR, AR=AR, keys=keys.to_numpy(dtype=object), eyh=eyh, eya=eya, ok=ok, hg=U["hg"], ag=U["ag"], HST=U["act"]["sot"][0], AST=U["act"]["sot"][1])
    pickle.dump(D, open(os.path.join(CACHE, "inputs.pkl"), "wb"))
    print(f"PREP: {len(feat)} righe; HR noti {int(np.isfinite(HR).sum())}; gialli attesi 2016+: {int(np.isfinite(mine).sum())}; "
          f"confronto con i gialli attesi dell'universo MyCombo ({int(sel.sum())} righe): scarto medio assoluto {diff.mean():.3f}, massimo {diff.max():.3f}; {time.time() - t0:.0f}s")


# ───────────────────────────── ESPULSIONI ─────────────────────────────
def fit_beta(x, lam0, y, iters=30):
    """Poisson con offset log(lam0) e un solo coefficiente su x (nessuna intercetta); Newton unidimensionale."""
    b = 0.0
    for _ in range(iters):
        mu = lam0 * np.exp(b * x)
        g = float((x * (y - mu)).sum())
        h = float((x * x * mu).sum())
        if h <= 0:
            break
        step = g / h
        b += step
        if abs(step) < 1e-9:
            break
    return b


class Reds:
    def __init__(self, D):
        self.D = D
        self.lg, self.season = D["lg"], D["season"]
        self.date = pd.to_datetime(D["date"])
        self.dstr = self.date.strftime("%Y-%m-%d").to_numpy()
        self.HR, self.AR = D["HR"], D["AR"]
        self.Y = ((self.HR + self.AR) >= 1).astype(float)
        self.Yh, self.Ya = (self.HR >= 1).astype(float), (self.AR >= 1).astype(float)
        bad = ~(np.isfinite(self.HR) & np.isfinite(self.AR))
        self.Y[bad] = self.Yh[bad] = self.Ya[bad] = np.nan
        self.F = pd.DataFrame({"date": self.date, "Division": self.lg, "season": self.season})
        self.keys = pd.Series(D["keys"], index=self.F.index, dtype=object)
        self.ey = D["eyh"] + D["eya"]
        # prior per lega e lato (tre stagioni complete precedenti)
        self.lam_h0 = prior_mean(self.lg, self.season, self.HR)
        self.lam_a0 = prior_mean(self.lg, self.season, self.AR)
        self.py0 = prior_mean(self.lg, self.season, self.Y)
        self.pyh0 = prior_mean(self.lg, self.season, self.Yh)
        self.pya0 = prior_mean(self.lg, self.season, self.Ya)
        has = (self.season >= 2016) & np.isfinite(self.lam_h0)
        for a in ("lam_h0", "lam_a0", "py0", "pyh0", "pya0"):
            getattr(self, a)[~has] = np.nan
        self.has = has
        self.ev = D["ok"] & np.isfinite(self.Y) & (self.season >= 2019)
        # baseline lega-stagione walk-forward
        self.pB, self.pBh, self.pBa = [], [], []
        out = []
        for v, p0 in ((self.Y, self.py0), (self.Yh, self.pyh0), (self.Ya, self.pya0)):
            sv, n = prev_cum(self.lg, self.season, self.date, v)
            out.append((sv + K_BASE * p0) / (n + K_BASE))
        self.pB, self.pBh, self.pBa = out

    # candidate
    def c0(self, H, k):
        rh = L7.dynamic_level(self.dstr, self.lg, self.lam_h0, self.HR, H, k)
        ra = L7.dynamic_level(self.dstr, self.lg, self.lam_a0, self.AR, H, k)
        return self.lam_h0 * rh, self.lam_a0 * ra

    def referee(self, lam_h, lam_a, kr):
        m = pd.Series(lam_h + lam_a, index=self.F.index)
        y = pd.Series(self.HR + self.AR, index=self.F.index)
        mbar = refeffect.mbar_by_league(self.F, m)
        R, sums = refeffect.referee_ratio(self.F, y, m, self.keys, kr, mbar, None)
        return R.to_numpy(float), sums, mbar

    def yellow_term(self, lam_h, lam_a):
        """λ · g^β con β stimato per stagione di test sulle stagioni 2016/17 … test − 1 (lega per lega, G = media dei gialli attesi nel campione di allenamento)."""
        lh, la = lam_h.copy(), lam_a.copy()
        betas = {}
        seasons = sorted(set(self.season[self.season >= 2016]))
        for s in seasons:
            tr = (self.season >= 2016) & (self.season < s) & np.isfinite(self.HR) & np.isfinite(self.AR) & np.isfinite(self.ey) & np.isfinite(lam_h)
            te = self.season == s
            if tr.sum() < 2000:
                betas[int(s)] = 0.0
                continue
            G = pd.Series(self.ey[tr]).groupby(self.lg[tr]).mean()
            x = np.log(self.ey / pd.Series(self.lg).map(G).to_numpy(float))
            b = fit_beta(np.concatenate([x[tr], x[tr]]), np.concatenate([lam_h[tr], lam_a[tr]]), np.concatenate([self.HR[tr], self.AR[tr]]))
            betas[int(s)] = float(b)
            f = np.exp(b * x)
            lh[te], la[te] = lam_h[te] * f[te], lam_a[te] * f[te]
        return lh, la, betas

    # metriche
    def probs(self, lh, la):
        return 1 - np.exp(-(lh + la)), 1 - np.exp(-lh), 1 - np.exp(-la)

    def metrics(self, p, mask):
        y = self.Y[mask]
        return float(ll_bin(p[mask], y).mean()), float(brier(p[mask], y).mean())

    def delta(self, p, pb, mask, y=None, n_boot=NB):
        y = self.Y if y is None else y
        d = (ll_bin(pb, y) - ll_bin(p, y))[mask]
        return C3.ci_block(d, self.D["week"][mask], n_boot=n_boot)


def reds_main():
    t0 = time.time()
    D = pickle.load(open(os.path.join(CACHE, "inputs.pkl"), "rb"))
    R = Reds(D)
    v, h, c = [np.isin(R.season, s) & R.ev for s in (VAL, HELD, (CUR,))]
    wk = D["week"]
    L = ["## Parte B — espulsioni (sì/no)", "",
         f"Universo: partite valide dell'universo MyCombo con HR/AR noti. Validazione 2019/20-2021/22: {int(v.sum())} partite, {int(R.Y[v].sum())} con almeno un rosso ({pc(R.Y[v].mean(), 1)}); "
         f"held-out 2022/23-2025/26: {int(h.sum())} partite, {int(R.Y[h].sum())} con rosso ({pc(R.Y[h].mean(), 1)}); 2026/27 (dati fino al 1/11): {int(c.sum())} partite, {int(R.Y[c].sum())} con rosso ({pc(R.Y[c].mean(), 1)}).", ""]
    # baseline
    base = {k: R.metrics(R.pB, m) for k, m in (("val", v), ("held", h), ("cur", c))}
    L += [f"Baseline lega-stagione walk-forward (k = {K_BASE}): log-loss validazione {f3(base['val'][0])}, held-out {f3(base['held'][0])}.", ""]
    # ── scelta di (H, k) per C0 sulla validazione
    rows, res0 = [], {}
    for H in GRID_H:
        for k in GRID_K:
            lh, la = R.c0(H, k)
            p, _, _ = R.probs(lh, la)
            ll, br = R.metrics(p, v)
            res0[(H, k)] = (lh, la, p, base["val"][0] - ll)
            rows.append([H, k, f3(ll), f3(base["val"][0] - ll)])
    best = max(res0.values(), key=lambda t: t[3])[3]
    near = [hk for hk, t in res0.items() if best - t[3] <= TIE]
    H0, K0 = max(near, key=lambda hk: (hk[1], hk[0]))                       # parità: k più alto, poi H più alto
    L += ["### B1. Scelta del livello di C0 (validazione, log-loss del sì/no della partita)", ""] + md(rows, ["H (settimane)", "k (partite)", "log-loss", "Δ contro la baseline"]) + ["",
          f"Scelta: **H = {H0}, k = {K0}** (Δ validazione {res0[(H0, K0)][3]:+.5f}; regola di parità entro {TIE}: k più alto, poi H più alto).", ""]
    lh0, la0, p0, _ = res0[(H0, K0)]
    # ── C1: k_r
    rows, res1 = [], {}
    for kr in GRID_KR:
        Rr, sums, mbar = R.referee(lh0, la0, kr)
        lh, la = lh0 * Rr, la0 * Rr
        p, _, _ = R.probs(lh, la)
        ll, br = R.metrics(p, v)
        res1[kr] = (lh, la, p, base["val"][0] - ll, Rr, sums, mbar)
        rows.append([kr, f3(ll), f3(base["val"][0] - ll)])
    best1 = max(t[3] for t in res1.values())
    near = [kr for kr, t in res1.items() if best1 - t[3] <= TIE]
    KR = max(near)
    L += ["### B2. Scelta di k_r per C1 (validazione; H, k di C0 fissati)", ""] + md(rows, ["k_r", "log-loss", "Δ contro la baseline"]) + ["", f"Scelta: **k_r = {KR}**.", ""]
    lh1, la1, p1, _, Rr1, sums1, mbar1 = res1[KR]
    # ── C2 e C3
    lh2, la2, betas = R.yellow_term(lh0, la0)
    p2, _, _ = R.probs(lh2, la2)
    Rr3, sums3, mbar3 = R.referee(lh2, la2, KR)
    lh3, la3 = lh2 * Rr3, la2 * Rr3
    p3, _, _ = R.probs(lh3, la3)
    cands = {"C0 solo livello": (lh0, la0), "C1 + arbitro": (lh1, la1), "C2 + gialli attesi": (lh2, la2), "C3 entrambi": (lh3, la3)}
    L += ["### B3. β dei gialli attesi (Poisson a un coefficiente, allenato sulle stagioni precedenti)", ""] + md([[s, f"{b:+.3f}"] for s, b in betas.items() if s >= 2019], ["stagione di test", "β"]) + [""]
    # ── tabella candidate
    rows, chosen = [], {}
    for nm, (lh, la) in cands.items():
        p, ph, pa = R.probs(lh, la)
        r = [nm]
        for mk in (v, h):
            ll, br = R.metrics(p, mk)
            r += [f3(ll), f3(br, 5), ci(R.delta(p, R.pB, mk))]
        dh = R.delta(ph, R.pBh, h, R.Yh)
        da = R.delta(pa, R.pBa, h, R.Ya)
        dv = R.delta(p, R.pB, v)[0]
        chosen[nm] = dict(p=p, ph=ph, pa=pa, dv=dv, dh=R.delta(p, R.pB, h), dhome=dh, daway=da, lh=lh, la=la)
        r += [ci(dh), ci(da)]
        rows.append(r)
    L += ["### B4. Candidate contro la baseline (Δ = log-loss baseline − candidata; positivo = migliora)", ""] + md(rows, [
        "Candidata", "log-loss val", "Brier val", "Δ val [IC 95%]", "log-loss held-out", "Brier held-out", "Δ held-out [IC 95%]", "Δ held-out casa (sì/no squadra)", "Δ held-out ospite"]) + [""]
    # ── selezione
    order = ["C0 solo livello", "C1 + arbitro", "C2 + gialli attesi", "C3 entrambi"]
    bestv = max(chosen[n]["dv"] for n in order)
    near = [n for n in order if bestv - chosen[n]["dv"] <= TIE]
    sel = near[0]                                                          # ordine di semplicità C0 < C1 < C2 < C3
    s = chosen[sel]
    dh = s["dh"]
    verdict_rule = "migliora" if (dh[0] > 0 and dh[1] > 0 and s["dhome"][0] >= 0 and s["daway"][0] >= 0) else ("peggiora" if (dh[0] < 0 and dh[2] < 0) else "non distinguibile dal rumore")
    gap = float(s["p"][h].mean() - R.Y[h].mean())
    if s["dv"] <= 0 or dh[0] <= 0:
        cls = "non entra"
    elif verdict_rule == "migliora" and abs(gap) <= 0.01:
        cls = "entra in produzione"
    else:
        cls = "stima indicativa"
    L += [f"**Scelta in validazione: {sel}** (Δ validazione {s['dv']:+.5f}). Held-out: Δ {ci(dh)}; casa {ci(s['dhome'])}; ospite {ci(s['daway'])}. Verdetto con la regola del prereg: **{verdict_rule}**. "
          f"Calibrazione-in-grande sull'held-out: previsto {pc(s['p'][h].mean())} contro osservato {pc(R.Y[h].mean())} (scarto {100 * gap:+.2f} punti). **Classe: {cls}.**", ""]
    # ── calibrazione per decili
    def deciles(p, mask):
        idx = np.where(mask)[0]
        o = idx[np.argsort(p[idx], kind="stable")]
        return [(float(p[b].mean()), float(R.Y[b].mean()), len(b)) for b in np.array_split(o, 10)]

    db, ds = deciles(R.pB, h), deciles(s["p"], h)
    L += ["### B5. Calibrazione per decili (held-out; previsto medio / osservato / n)", ""] + md(
        [[i + 1, pc(a[0]), pc(a[1]), a[2], pc(b[0]), pc(b[1]), b[2]] for i, (a, b) in enumerate(zip(db, ds))],
        ["decile", "baseline prev.", "baseline oss.", "n", f"{sel} prev.", f"{sel} oss.", "n"]) + [""]
    # ── per lega e stagione (selezionata, held-out + 2026)
    rows = []
    for lgc in LGN:
        for nm, mk in (("held-out", h), ("2026/27", c)):
            m = mk & (R.lg == lgc)
            if m.sum():
                rows.append([LGN[lgc], nm, int(m.sum()), pc(R.Y[m].mean(), 1), pc(s["p"][m].mean(), 1), pc(R.pB[m].mean(), 1), f"{R.Y[m].sum() / s['p'][m].sum():.2f}"])
    L += ["### B6. Per lega (osservato, previsto dalla scelta, previsto dalla baseline, rapporto osservato/previsto)", ""] + md(rows, ["Lega", "periodo", "N", "osservato", f"previsto {sel}", "previsto baseline", "oss/prev"]) + [""]
    rows = []
    for ss in list(HELD) + [CUR]:
        m = R.ev & (R.season == ss)
        rows.append([f"{ss}/{str(ss + 1)[2:]}", int(m.sum()), pc(R.Y[m].mean(), 1), pc(s["p"][m].mean(), 1), pc(R.pB[m].mean(), 1), ci(R.delta(s["p"], R.pB, m, n_boot=500))])
    L += ["### B7. Per stagione", ""] + md(rows, ["stagione", "N", "osservato", f"previsto {sel}", "previsto baseline", "Δ [IC 95%]"]) + [""]
    # ── effetto arbitro
    Rr = Rr1[R.ev & np.isin(R.season, HELD)]
    q = np.percentile(Rr, [5, 25, 50, 75, 95])
    L += ["### B8. Effetto arbitro sui rossi (C1)", "", f"Distribuzione di R_arbitro sulle partite dell'held-out (k_r = {KR}): 5° {q[0]:.3f}, 25° {q[1]:.3f}, mediana {q[2]:.3f}, 75° {q[3]:.3f}, 95° {q[4]:.3f}; "
          f"quota di partite con R fuori da [0,9; 1,1]: {pc(np.mean((Rr < 0.9) | (Rr > 1.1)), 1)}.", ""]
    ref = []
    for kk, sm in sums1.items():
        if sm[2] > 100:
            div = kk.split("|")[0]
            mb = mbar1.get(div, np.mean(list(mbar1.values())))
            ref.append((kk, sm[2], sm[0], sm[1], (sm[0] + KR * mb) / (sm[1] + KR * mb)))
    ref.sort(key=lambda t: t[4])
    L += [f"Arbitri con più di 100 partite: {len(ref)}. Valori di R_arbitro a fine storico (più bassi e più alti):", ""] + md(
        [[t[0], int(t[1]), int(t[2]), f"{t[3]:.1f}", f"{t[4]:.3f}"] for t in ref[:4] + ref[-4:]], ["arbitro (lega|chiave)", "partite", "rossi", "rossi attesi (C0)", "R"]) + [""]
    L += ["_Soglie del prereg usate: Δ per squadra ≥ 0; parità entro 0,0002; classe «entra in produzione» richiede «migliora» e scarto in grande ≤ 1 punto._", ""]
    open(os.path.join(P14, "R14_reds.md"), "w", encoding="utf-8").write("\n".join(L))
    summ = dict(sel=sel, H=H0, k=K0, kr=KR, cls=cls, verdict=verdict_rule, dv=s["dv"], dh=list(dh), dhome=list(s["dhome"]), daway=list(s["daway"]), gap=gap, base=base, betas=betas,
                all={n: dict(dv=chosen[n]["dv"], dh=list(chosen[n]["dh"])) for n in order})
    json.dump(summ, open(os.path.join(CACHE, "reds_summary.json"), "w"), indent=1)
    print(json.dumps({k: v_ for k, v_ in summ.items() if k != "betas"}, indent=1)[:1800])
    print(f"REDS fatto in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "PREP"
    if mode == "PREP":
        prep()
    elif mode == "REDS":
        reds_main()
