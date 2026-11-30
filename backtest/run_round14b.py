"""Round 14b — parate con tiri in porta condizionati ai gol (T1 troncamento, T2 troncamento + ricalibrazione della media). Solo backtest. Protocollo: backtest/round14b_parts/prereg.md.
  python -I -X utf8 backtest/run_round14b.py SAVES 2022            # scenari T1/T2 per le parate di una stagione (2022..2026), in cache
  python -I -X utf8 backtest/run_round14b.py COMBOS 2022 T1        # combo di MyCombo con la variante (M, T1, T2) su 1 partita ogni 4; in cache
  python -I -X utf8 backtest/run_round14b.py REPORT                # -> backtest/results_round14b.md"""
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

from backtest import models, round3_ctx as C3, run_mycombo as RM
from backtest import run_round14 as R14
from backtest import run_round14_saves as S14
from backtest.run_round14 import CACHE as CACHE14, CUR, HELD, LGN, NB, ci, f3, ll_bin, brier, md, pc
from predictions import mycombo as MC

P14B = os.path.join(REPO_ROOT, "backtest", "round14b_parts")
CACHE = os.path.join(P14B, "_cache")
os.makedirs(CACHE, exist_ok=True)
KS, N_SC, SMOOTH = S14.KS, S14.N_SC, S14.SMOOTH
TEAM_LINES, TOT_LINES, SAVE_LINES = S14.TEAM_LINES, S14.TOT_LINES, S14.SAVE_LINES
STRIDE = 4
BISECT_IT = 14


# ───────────────────────────── scenario con varianti dei tiri in porta ─────────────────────────────
def draw_core(p, cc, n, seed):
    """Stessi numeri casuali di MC.simulate: gol, punteggi normali (n, 10) e generatore (per la parte restante)."""
    rng = np.random.default_rng(seed)
    M = models.score_matrix(np.array([p["mu"]], float), np.array([p["nu"]], float), np.array([p["rho"]], float), MC.G)[0]
    c = np.cumsum(M.ravel())
    idx = np.minimum(np.searchsorted(c, rng.random(n) * c[-1]), M.size - 1)
    hg, ag = idx // (MC.G + 1), idx % (MC.G + 1)
    zg = MC.goal_latents(hg, ag, M, rng)
    Z = zg @ cc["A"].T + rng.standard_normal((n, 10)) @ cc["L"].T
    return hg, ag, ndtr(Z), rng


def sot_variant(variant, g, u, m, a, K):
    """Tiri in porta di una squadra: g = gol dello scenario, u = quantile della copula, (m, a) = media e dispersione di produzione.
    raw = produzione; M = max(sot, gol); T1 = troncamento condizionato a sot >= gol (rango della copula); T2 = T1 con media ricalibrata. Restituisce (sot, rapporto m'/m)."""
    cdf = MC.nb_table(float(m), float(a), K)
    raw = np.minimum(np.searchsorted(cdf, u, side="left"), K)
    if variant == "raw":
        return raw, 1.0
    if variant == "M":
        return np.maximum(raw, g), 1.0

    def t1(mm):
        c = MC.nb_table(float(mm), float(a), K)
        lo = np.where(g > 0, c[np.maximum(g - 1, 0)], 0.0)
        return np.minimum(np.searchsorted(c, lo + u * (1 - lo), side="left"), K)

    s = t1(m)
    if variant == "T1":
        return s, 1.0
    target = raw.mean()
    if s.mean() <= target + 1e-9:
        return s, 1.0
    lo_, hi_ = 0.3 * m, float(m)
    for _ in range(BISECT_IT):
        mid = 0.5 * (lo_ + hi_)
        if t1(mid).mean() > target:
            hi_ = mid
        else:
            lo_ = mid
    mm = 0.5 * (lo_ + hi_)
    return t1(mm), mm / m


def sim_full(p, cc, n, seed, variant):
    """Come MC.simulate, ma con la variante dei tiri in porta (e tiri >= tiri in porta per le varianti diverse da raw)."""
    hg, ag, Uu, rng = draw_core(p, cc, n, seed)
    out = {"hg": hg.astype(np.int16), "ag": ag.astype(np.int16)}
    for j, stat in enumerate(MC.STATS):
        mh, ma, ah, aa = p["stats"][stat]
        K = MC.KMAX[stat]
        for side, m, a, col, g in (("c", mh, ah, 2 * j, hg), ("o", ma, aa, 2 * j + 1, ag)):
            if stat == "sot":
                out[f"{stat}_{side}"] = sot_variant(variant, g, Uu[:, col], m, a, K)[0].astype(np.int16)
            else:
                cdf = MC.nb_table(float(m), float(a), K)
                out[f"{stat}_{side}"] = np.minimum(np.searchsorted(cdf, Uu[:, col], side="left"), K).astype(np.int16)
    if variant != "raw":
        for side in ("c", "o"):
            out[f"tiri_{side}"] = np.maximum(out[f"tiri_{side}"], out[f"sot_{side}"])
    out["hth"] = rng.binomial(hg, p["share"]).astype(np.int16)
    out["ath"] = rng.binomial(ag, p["share"]).astype(np.int16)
    return out


def match_params(U, i, season):
    return {"mu": U["mu"][i], "nu": U["nu"][i], "rho": U["rho"][i], "share": U["share"][season].get(U["lg"][i], 0.44),
            "stats": {s: tuple(float(x[i]) for x in U["stats"][s]) for s in MC.STATS}}


# ───────────────────────────── parate: scenari T1 e T2 ─────────────────────────────
def saves_season(U, season):
    t0 = time.time()
    Cm, _ = RM.corr_matrix(U, season)
    cc = MC.prepare_corr(Cm)
    rows = np.where(U["ok"] & (U["season"] == season))[0]
    old = pickle.load(open(os.path.join(CACHE14, f"saves_{season}.pkl"), "rb"))
    assert (old["rows"] == rows).all()
    V = ("T1", "T2")
    pm = {v: np.zeros((len(rows), 2, KS + 1), np.float32) for v in V}
    lines = {v: np.zeros((len(rows), 2 * len(TEAM_LINES) + len(TOT_LINES))) for v in V}
    means = {v: np.zeros((len(rows), 2)) for v in ("raw", "M") + V}
    ratio = np.zeros((len(rows), 2))
    K = MC.KMAX["sot"]
    for r, i in enumerate(rows):
        st = tuple(float(x[i]) for x in U["stats"]["sot"])
        hg, ag, Uu, _ = draw_core({"mu": U["mu"][i], "nu": U["nu"][i], "rho": U["rho"][i]}, cc, N_SC, int(i))
        sc, so = {}, {}
        for v in ("raw", "M", "T1", "T2"):
            sc[v], rc = sot_variant(v, hg, Uu[:, 2], st[0], st[2], K)
            so[v], ro = sot_variant(v, ag, Uu[:, 3], st[1], st[3], K)
            means[v][r] = (sc[v].mean(), so[v].mean())
            if v == "T2":
                ratio[r] = (rc, ro)
        for v in V:
            sv_h, sv_a = so[v] - ag, sc[v] - hg
            pm[v][r, 0] = np.bincount(np.clip(sv_h, 0, KS), minlength=KS + 1) / N_SC
            pm[v][r, 1] = np.bincount(np.clip(sv_a, 0, KS), minlength=KS + 1) / N_SC
            tot = sc[v] + so[v]
            lines[v][r] = [*(float((sc[v] > L).mean()) for L in TEAM_LINES), *(float((so[v] > L).mean()) for L in TEAM_LINES), *(float((tot > L).mean()) for L in TOT_LINES)]
        if (r + 1) % 500 == 0:
            print(f"  {season}: {r + 1}/{len(rows)} ({time.time() - t0:.0f}s)", flush=True)
    pickle.dump(dict(rows=rows, pm=pm, lines=lines, means=means, ratio=ratio), open(os.path.join(CACHE, f"saves_{season}.pkl"), "wb"))
    print(f"SAVES {season}: {len(rows)} partite, rapporto medio m'/m {ratio.mean():.3f}; {time.time() - t0:.0f}s")


# ───────────────────────────── combo ─────────────────────────────
def combos_season(U, season, variant):
    t0 = time.time()
    Cm, _ = RM.corr_matrix(U, season)
    cc = MC.prepare_corr(Cm)
    rows = np.where(U["ok"] & (U["season"] == season))[0][::STRIDE]
    combos = []
    for k, i in enumerate(rows):
        p = match_params(U, i, season)
        act = {"hg": U["hg"][i], "ag": U["ag"][i], "hth": U["hth"][i], "ath": U["ath"][i]}
        for s in MC.STATS:
            act[f"{s}_c"], act[f"{s}_o"] = U["act"][s][0][i], U["act"][s][1][i]
        sim = sim_full(p, cc, MC.N_SIM, int(i), variant)
        specs = MC.catalog(p)
        gen = MC.generate(sim, specs, seed=int(i))
        hits = [bool(MC.eval_spec(sp, act)) for sp in specs]
        for c in gen["combos"]:
            lh = [hits[j] for j in c["legs"]]
            combos.append((int(i), season, U["lg"][i], U["week"][i], c["k"], [MC.family(specs[j]) for j in c["legs"]], c["p"], c["p_indep"], all(lh)))
        if (k + 1) % 100 == 0:
            print(f"  {variant} {season}: {k + 1}/{len(rows)} ({time.time() - t0:.0f}s)", flush=True)
    df = pd.DataFrame(combos, columns=["row", "season", "lg", "week", "k", "fams", "p", "p_indep", "hit"])
    pickle.dump(df, open(os.path.join(CACHE, f"combos_{variant}_{season}.pkl"), "wb"))
    print(f"COMBOS {variant} {season}: {len(rows)} partite, {len(df)} combo, p medio {df.p.mean():.4f}, hit {df.hit.mean():.4f}; {time.time() - t0:.0f}s")


def check_equivalence(U):
    """sim_full('raw') deve coincidere con MC.simulate (stessi numeri casuali)."""
    season = 2022
    Cm, _ = RM.corr_matrix(U, season)
    cc = MC.prepare_corr(Cm)
    i = int(np.where(U["ok"] & (U["season"] == season))[0][5])
    p = match_params(U, i, season)
    a = MC.simulate(p, cc, 3000, seed=i)
    b = sim_full(p, cc, 3000, i, "raw")
    ok = all((a[k] == b[k]).all() for k in a)
    print("sim_full('raw') identico a MC.simulate:", ok)
    return ok


# ───────────────────────────── rapporto ─────────────────────────────
def report():
    t0 = time.time()
    U = RM.get_universe()
    sv_h = np.where(np.isfinite(U["act"]["sot"][1]), np.maximum(U["act"]["sot"][1] - U["ag"], 0.0), np.nan)
    sv_a = np.where(np.isfinite(U["act"]["sot"][0]), np.maximum(U["act"]["sot"][0] - U["hg"], 0.0), np.nan)
    seasons = [s for s in (*HELD, CUR) if os.path.exists(os.path.join(CACHE, f"saves_{s}.pkl"))]
    old = {s: pickle.load(open(os.path.join(CACHE14, f"saves_{s}.pkl"), "rb")) for s in seasons}
    new = {s: pickle.load(open(os.path.join(CACHE, f"saves_{s}.pkl"), "rb")) for s in seasons}
    rows = np.concatenate([old[s]["rows"] for s in seasons])
    ss, lgr, wk = U["season"][rows], U["lg"][rows], U["week"][rows]
    held, cur = np.isin(ss, HELD), ss == CUR
    pm = {"raw": np.concatenate([old[s]["pm"]["raw"] for s in seasons]).astype(float), "M": np.concatenate([old[s]["pm"]["min"] for s in seasons]).astype(float),
          "S": np.concatenate([old[s]["pm"]["S"] for s in seasons]).astype(float)}
    for v in ("T1", "T2"):
        pm[v] = np.concatenate([new[s]["pm"][v] for s in seasons]).astype(float)
    lines = {"raw": np.concatenate([old[s]["lines"]["raw"] for s in seasons]), "M": np.concatenate([old[s]["lines"]["min"] for s in seasons]), "S": np.concatenate([old[s]["lines"]["S"] for s in seasons])}
    for v in ("T1", "T2"):
        lines[v] = np.concatenate([new[s]["lines"][v] for s in seasons])
    means = {v: np.concatenate([new[s]["means"][v] for s in seasons]) for v in ("raw", "M", "T1", "T2")}
    ratio = np.concatenate([new[s]["ratio"] for s in seasons])
    base_pmf, _ = S14.saves_baseline(U, rows, sv_h, sv_a)
    obs = np.stack([np.clip(np.nan_to_num(sv_h[rows]), 0, KS), np.clip(np.nan_to_num(sv_a[rows]), 0, KS)], 1).astype(int)
    valid = np.isfinite(U["act"]["sot"][0][rows]) & np.isfinite(U["act"]["sot"][1][rows])
    m = held & valid
    cand = {v: (pm[v] * N_SC + SMOOTH * base_pmf) / (N_SC + SMOOTH) for v in ("M", "S", "T1", "T2")}

    def rll(p_):
        return -np.log(np.clip(np.take_along_axis(p_, obs[:, :, None], 2)[:, :, 0], 1e-12, 1))

    llb = rll(base_pmf)
    ll = {v: rll(cand[v]) for v in cand}
    CAN = ("T1", "T2")
    L = ["# Round 14b — parate con tiri in porta condizionati ai gol (solo backtest)", "",
         "**La produzione non è stata toccata** (nessun file di `predictions/`, `scripts/`, `models/`, `docs/`). Protocollo scritto prima dei risultati (in fondo). "
         "Rilancio: `python -I -X utf8 backtest/run_round14b.py SAVES <stagione>` (2022…2026), `COMBOS <stagione> <M|T1|T2>` (2022…2025), `REPORT`.", ""]
    n_h = int(m.sum())
    summ = {}
    # ── marginale dei tiri in porta
    L += ["## 1. Quanto spostano la marginale dei tiri in porta", "",
          f"Held-out ({n_h} partite). Media dei tiri in porta per squadra negli scenari, per variante; rapporto medio m'/m della ricalibrazione T2.", ""]
    mt = lambda v, side: means[v][m, side].mean()
    L += md([[nm, f"{mt(v, 0):.3f}", f"{mt(v, 1):.3f}", f"{100 * (mt(v, 0) / mt('raw', 0) - 1):+.2f}%", f"{100 * (mt(v, 1) / mt('raw', 1) - 1):+.2f}%"] for nm, v in (("produzione (senza correzione)", "raw"), ("M (correzione minima)", "M"), ("T1 troncamento", "T1"), ("T2 troncamento + ricalibrazione", "T2"))],
            ["variante", "casa (media)", "ospite (media)", "casa vs produzione", "ospite vs produzione"]) + ["", f"Rapporto medio m'/m di T2: casa {ratio[m, 0].mean():.4f}, ospite {ratio[m, 1].mean():.4f}.", ""]
    # ── soglia 2: linee dei tiri in porta
    names = [f"casa {x}" for x in TEAM_LINES] + [f"ospite {x}" for x in TEAM_LINES] + [f"totale {x}" for x in TOT_LINES]
    sc_h, sc_a = U["act"]["sot"][0][rows], U["act"]["sot"][1][rows]
    obsl = np.column_stack([(sc_h > x) for x in TEAM_LINES] + [(sc_a > x) for x in TEAM_LINES] + [((sc_h + sc_a) > x) for x in TOT_LINES]).astype(float)
    rows6, mx = [], {v: 0.0 for v in ("M", "S", "T1", "T2")}
    for j, nm in enumerate(names):
        pr, o = lines["raw"][m, j].mean(), obsl[m, j].mean()
        r_ = [nm, pc(o), pc(pr)]
        for v in ("M", "T1", "T2"):
            pv = lines[v][m, j].mean()
            mx[v] = max(mx[v], abs(pv - pr))
            r_ += [pc(pv), f"{100 * (pv - pr):+.2f}"]
        rows6.append(r_)
    mx["S"] = max(abs(lines["S"][m, j].mean() - lines["raw"][m, j].mean()) for j in range(len(names)))
    L += ["## 2. Soglia 2 — linee dei tiri in porta di produzione (held-out)", "",
          *md(rows6, ["linea", "osservato", "produzione", "M", "spost. M (punti)", "T1", "spost. T1", "T2", "spost. T2"]), "",
          "Spostamento massimo (punti): " + ", ".join(f"{v} {100 * mx[v]:.2f}" for v in ("M", "T1", "T2", "S")) + f". Soglia ≤ 1: **M {'sì' if mx['M'] <= .01 else 'no'}, T1 {'sì' if mx['T1'] <= .01 else 'no'}, T2 {'sì' if mx['T2'] <= .01 else 'no'}**.", ""]
    # ── log-loss
    dM = {v: C3.ci_block((ll["M"] - ll[v]).mean(1)[m], wk[m], n_boot=NB) for v in ("S", "T1", "T2")}
    dB = {v: C3.ci_block((llb - ll[v]).mean(1)[m], wk[m], n_boot=NB) for v in ("M", "S", "T1", "T2")}
    d12 = C3.ci_block((ll["T1"] - ll["T2"]).mean(1)[m], wk[m], n_boot=NB)
    rowsL = [["Baseline", f3(llb[m].mean()), "", ""]]
    for v in ("M", "S", "T1", "T2"):
        rowsL.append([v, f3(ll[v][m].mean()), ci(dB[v]), "" if v == "M" else ci(dM[v])])
    L += ["## 3. Soglia 3 — log-loss delle parate (held-out)", "", *md(rowsL, ["modello", "log-loss (media delle due squadre)", "Δ baseline − modello [IC 95%]", "Δ_M = log-loss(M) − log-loss(modello) [IC 95%]"]), "",
          f"T1 contro T2: log-loss(T1) − log-loss(T2) = {ci(d12)}. Soglia: non peggiore di M ( fallisce se Δ_M < 0 con IC interamente sotto zero): **T1 {'fallisce' if dM['T1'][2] < 0 else 'supera'}, T2 {'fallisce' if dM['T2'][2] < 0 else 'supera'}**.", ""]
    # ── soglia 1: 0,1,2 parate
    fail1, rows1 = {}, []
    for k in (0, 1, 2):
        o = (obs == k).astype(float)
        r_ = [k, pc(o[m].mean())]
        for v in ("M", "S", "T1", "T2"):
            pk = cand[v][:, :, k]
            g = S14.gap_ci(pk, o, m, wk)
            fail1[v] = fail1.get(v, False) or (abs(g[0]) > 0.01 and (g[1] > 0 or g[2] < 0))
            strict = g[1] >= -0.01 and g[2] <= 0.01
            fail1[v + "_strict"] = fail1.get(v + "_strict", True) and strict
            r_ += [pc(pk[m].mean()), S14.fmt_gap(g)]
        rows1.append(r_)
    L += ["## 4. Soglia 1 — frequenza di 0, 1 e 2 parate per squadra (held-out; scarti in punti)", "",
          *md(rows1, ["parate", "osservato", "M prev.", "scarto M [IC]", "S prev.", "scarto S [IC]", "T1 prev.", "scarto T1 [IC]", "T2 prev.", "scarto T2 [IC]"]), "",
          "Esito (regola: fallisce se |scarto| > 1 punto con IC che esclude lo zero): " + ", ".join(f"**{v} {'FALLITO' if fail1[v] else 'superato'}**" for v in ("M", "S", "T1", "T2"))
          + ". Esito severo (IC interamente in ±1 punto): " + ", ".join(f"{v} {'sì' if fail1[v + '_strict'] else 'no'}" for v in ("M", "S", "T1", "T2")) + ".", ""]
    # ── soglia 4: linee 1,5 .. 4,5
    pass4, rows4 = {}, []
    maxgap4 = {}
    for Ln in SAVE_LINES:
        o = (obs > Ln).astype(float)
        base_ov = base_pmf[:, :, int(Ln) + 1:].sum(2)
        r_ = [Ln, pc(o[m].mean()), f"{100 * (base_ov[m].mean() - o[m].mean()):+.2f}"]
        for v in ("M", "S", "T1", "T2"):
            pov = cand[v][:, :, int(Ln) + 1:].sum(2)
            g = S14.gap_ci(pov, o, m, wk)
            pass4[v] = pass4.get(v, True) and abs(g[0]) <= 0.01
            maxgap4[v] = max(maxgap4.get(v, 0), abs(g[0]))
            r_ += [pc(pov[m].mean()), S14.fmt_gap(g)]
        rows4.append(r_)
    L += ["## 5. Soglia 4 — calibrazione delle linee delle parate 1,5 / 2,5 / 3,5 / 4,5 (held-out; scarti in punti)", "",
          *md(rows4, ["linea", "osservato", "scarto baseline", "M prev.", "scarto M [IC]", "S prev.", "scarto S [IC]", "T1 prev.", "scarto T1 [IC]", "T2 prev.", "scarto T2 [IC]"]), "",
          "Soglia |scarto| ≤ 1 punto su tutte e quattro le linee: " + ", ".join(f"**{v} {'sì' if pass4[v] else 'no'}** (max {100 * maxgap4[v]:.2f})" for v in ("M", "S", "T1", "T2")) + ".", ""]
    # ── soglia 5: combo
    ccomb = {}
    prod = []
    for s_ in HELD:
        d = pickle.load(open(os.path.join(RM.CACHE, f"season_{s_}.pkl"), "rb"))["combos"]
        rr = np.where(U["ok"] & (U["season"] == s_))[0][::STRIDE]
        prod.append(d[d.row.isin(set(rr.tolist()))].assign(fams=lambda x: x.fams))
    prod = pd.concat(prod, ignore_index=True)
    prod = prod.rename(columns={"p_indep": "p_indep"})
    have = {v: [s_ for s_ in HELD if os.path.exists(os.path.join(CACHE, f"combos_{v}_{s_}.pkl"))] for v in ("M", "T1", "T2")}
    rowsC, rowsK, pass5 = [], [], {}

    def stat(df, label):
        sot = df.fams.apply(lambda f: any(x.startswith("sot") for x in f)).to_numpy()
        out = {}
        for nm, mk in (("tutte", np.ones(len(df), bool)), ("con tiri in porta", sot)):
            x = df[mk]
            if not len(x):
                continue
            g = C3.ci_block((x.p - x.hit.astype(float)).to_numpy(), x.week.to_numpy(), n_boot=NB)
            out[nm] = (len(x), x.p.mean(), x.hit.mean(), g, x.p_indep.mean())
        return out

    sp = stat(prod, "produzione")
    for nm, (n_, p_, h_, g, pi_) in sp.items():
        rowsC.append(["produzione (sottocampione)", nm, n_, pc(p_, 1), pc(h_, 1), S14.fmt_gap(g), pc(pi_, 1)])
    for v in ("M", "T1", "T2"):
        if len(have[v]) < len(HELD):
            rowsC.append([v, "non completato", "", "", "", "", ""])
            pass5[v] = False
            continue
        dv = pd.concat([pickle.load(open(os.path.join(CACHE, f"combos_{v}_{s_}.pkl"), "rb")) for s_ in HELD], ignore_index=True)
        sv = stat(dv, v)
        okv = True
        for nm, (n_, p_, h_, g, pi_) in sv.items():
            rowsC.append([v, nm, n_, pc(p_, 1), pc(h_, 1), S14.fmt_gap(g), pc(pi_, 1)])
            gp = sp[nm][3][0]
            okv &= abs(g[0]) <= 0.01 and abs(g[0] - gp) <= 0.005
        pass5[v] = bool(okv)
        for kk in (3, 4, 5):
            x, y = dv[dv.k == kk], prod[prod.k == kk]
            rowsK.append([v, kk, len(x), pc(x.p.mean(), 1), pc(x.hit.mean(), 1), f"{100 * (x.p.mean() - x.hit.mean()):+.2f}", len(y), f"{100 * (y.p.mean() - y.hit.mean()):+.2f}"])
    L += ["## 6. Soglia 5 — combo di MyCombo (held-out, sottocampione: una partita ogni 4)", "",
          f"Riferimento dichiarato: 21.243 combo della produzione, previsto 36,7 % contro osservato 36,9 % (scarto +0,2 punti). Qui produzione e candidate sugli stessi {int(len(prod.row.unique()))} incontri (appaiati). "
          "La soglia è |scarto| ≤ 1 punto e |scarto − scarto della produzione| ≤ 0,5 punti, sia per tutte le combo sia per quelle con una giocata sui tiri in porta.", "",
          *md(rowsC, ["scenario", "combo", "N", "previsto", "osservato", "scarto [IC 95%] (punti)", "previsto sotto indipendenza"]), "", "Per numero di giocate:", "",
          *md(rowsK, ["scenario", "giocate", "N", "previsto", "osservato", "scarto (punti)", "N produzione", "scarto produzione (punti)"]), "",
          "Soglia 5: " + ", ".join(f"**{v} {'sì' if pass5.get(v) else 'no'}**" for v in ("M", "T1", "T2")) + ".", ""]
    # ── riepilogo e verdetto
    thr = {}
    for v in CAN:
        thr[v] = {"1": not fail1[v], "2": mx[v] <= 0.01, "3": not dM[v][2] < 0, "4": pass4[v], "5": bool(pass5.get(v))}
    rows_t = [[v] + ["sì" if thr[v][k] else "no" for k in "12345"] + [str(sum(thr[v].values())) + "/5"] for v in CAN]
    L += ["## 7. Riepilogo delle soglie e verdetto", "", *md(rows_t, ["candidata", "1 frequenze 0/1/2", "2 linee tiri in porta", "3 log-loss ≥ M", "4 linee parate 1,5-4,5", "5 combo", "superate"]), ""]
    allp = [v for v in CAN if all(thr[v].values())]
    if allp:
        win = "T1" if "T1" in allp and not ("T2" in allp and d12[2] < 0) else ("T2" if "T2" in allp else "T1")
        verdict = f"entra ({win})"
    else:
        def near(v):
            beats = dB[v][1] > 0
            t = thr[v]
            f1 = fail1[v] and not t["1"]
            ok_core = t["2"] and t["3"] and t["5"]
            slack1 = True
            if not t["1"]:
                # scarto massimo sulle frequenze 0/1/2 entro 1,5 punti
                slack1 = max(abs(S14.gap_ci(cand[v][:, :, k], (obs == k).astype(float), m, wk)[0]) for k in (0, 1, 2)) <= 0.015
            slack4 = True if t["4"] else maxgap4[v] <= 0.015
            return beats and ok_core and slack1 and slack4
        nr = [v for v in CAN if near(v)]
        verdict = "stima indicativa" if nr else "non entra"
        win = nr[0] if nr else None
    summ = dict(thr=thr, verdict=verdict, winner=win if not allp else win, fail1={k: bool(v) for k, v in fail1.items()}, mx={k: float(v) for k, v in mx.items()}, dM={k: list(v) for k, v in dM.items()}, dB={k: list(v) for k, v in dB.items()}, pass5={k: bool(v) for k, v in pass5.items()})
    L += [f"**Verdetto: {verdict}.**", ""]
    json.dump(summ, open(os.path.join(CACHE, "summary.json"), "w"), indent=1, default=lambda o: bool(o) if isinstance(o, np.bool_) else float(o))
    open(os.path.join(P14B, "R14b.md"), "w", encoding="utf-8").write("\n".join(L))
    print(json.dumps(summ, indent=1, default=lambda o: bool(o) if isinstance(o, np.bool_) else float(o))[:2500])
    print(f"REPORT in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "SAVES":
        saves_season(RM.get_universe(), int(sys.argv[2]))
    elif mode == "COMBOS":
        combos_season(RM.get_universe(), int(sys.argv[2]), sys.argv[3])
    elif mode == "CHECK":
        check_equivalence(RM.get_universe())
    else:
        report()
