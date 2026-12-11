"""Round 16a — statistiche condizionate allo scarto finale dello scenario (V0 produzione, V1 scarto in 5 classi, V2 con il favorito). Solo backtest. Protocollo: backtest/round16a_parts/prereg.md.
  python -I -X utf8 backtest/run_round16a.py PREP                 # stima (2019/20-2021/22): moltiplicatori, copule; verifica di equivalenza
  python -I -X utf8 backtest/run_round16a.py CHUNKS <w> <n> [s]   # lavoratore w di n: lotti di 100 partite dell'held-out (riprendibile), si ferma dopo ~s secondi
  python -I -X utf8 backtest/run_round16a.py REPORT               # -> backtest/round16a_parts/R16a.md"""
import json
import os
import pickle
import sys
import time

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO_ROOT)
import numpy as np
import pandas as pd
from scipy.special import ndtr, ndtri
from scipy.stats import nbinom

from backtest import models, round3_ctx as C3, run_mycombo as RM, stats_v3
from backtest.run_round14 import LGN, NB, ci, f3, md, pc
from predictions import mycombo as MC

P16 = os.path.join(REPO_ROOT, "backtest", "round16a_parts")
CACHE = os.path.join(P16, "_cache")
os.makedirs(CACHE, exist_ok=True)
EST, HELD = (2019, 2020, 2021), (2022, 2023, 2024, 2025)
K_SHR = 30
CHUNK = 100
N_COMBO = 12
G = MC.G
STATS = MC.STATS                                   # ("tiri", "sot", "corner", "gialli", "falli")
VARS = ("V0", "V0w", "V1", "V2")
_I = np.arange(G + 1)
CLS_MAT = np.clip(_I[:, None] - _I[None, :], -2, 2) + 2          # classe dello scarto della CASA (0 = <= -2 ... 4 = >= +2) per (gol casa, gol ospite)


def cls_of(d):
    return (np.clip(d, -2, 2) + 2).astype(int)


# ───────────────────────────── matrici dei punteggi ─────────────────────────────
def score_info(U, rows):
    """(P(classe scarto casa) (n, 5), P(vince casa), P(vince ospite)) dalla matrice dei punteggi di ogni partita."""
    M = models.score_matrix(U["mu"][rows], U["nu"][rows], U["rho"][rows], G)
    M = M / M.sum((1, 2), keepdims=True)
    pc_home = np.stack([(M * (CLS_MAT == c)[None]).sum((1, 2)) for c in range(5)], 1)
    ph = (M * (_I[:, None] > _I[None, :])[None]).sum((1, 2))
    pa = (M * (_I[:, None] < _I[None, :])[None]).sum((1, 2))
    return pc_home, ph, pa


# ───────────────────────────── stima ─────────────────────────────
def fit(U):
    est = np.where(U["ok"] & np.isin(U["season"], EST))[0]
    pc_h, ph, pa = score_info(U, est)
    fav_c = ph >= pa
    d = U["hg"][est] - U["ag"][est]
    res = {"m1": {}, "m2": {}, "n_est": int(len(est))}
    for s in STATS:
        mu = {"c": U["stats"][s][0][est], "o": U["stats"][s][1][est]}
        y = {"c": U["act"][s][0][est], "o": U["act"][s][1][est]}
        own = {"c": cls_of(d), "o": cls_of(-d)}
        role = {"c": np.where(fav_c, 0, 1), "o": np.where(fav_c, 1, 0)}              # 0 = favorita, 1 = sfavorita
        res["m1"][s], res["m2"][s] = {}, {}
        for side in ("c", "o"):
            mb = float(mu[side].mean())
            m1 = np.zeros(5)
            for c in range(5):
                k = own[side] == c
                m1[c] = (y[side][k].sum() + K_SHR * mb) / (mu[side][k].sum() + K_SHR * mb)
            m2 = np.zeros((2, 5))
            for r in range(2):
                for c in range(5):
                    k = (own[side] == c) & (role[side] == r)
                    mbc = float(mu[side][k].mean()) if k.any() else mb
                    m2[r, c] = (y[side][k].sum() + K_SHR * m1[c] * mbc) / (mu[side][k].sum() + K_SHR * mbc)
            res["m1"][s][side], res["m2"][s][side] = m1, m2
    return res


def factors(U, rows, fit_res, variant):
    """Fattori normalizzati per partita: {stat: {lato: (n, 5)}}; la media sui punteggi della matrice di ogni partita e' 1."""
    pc_h, ph, pa = score_info(U, rows)
    pc_a = pc_h[:, ::-1]
    fav_c = ph >= pa
    out = {}
    for s in STATS:
        out[s] = {}
        for side, pcs, role in (("c", pc_h, np.where(fav_c, 0, 1)), ("o", pc_a, np.where(fav_c, 1, 0))):
            if variant == "V1":
                m = np.broadcast_to(fit_res["m1"][s][side], (len(rows), 5))
            else:
                m2 = fit_res["m2"][s][side]
                m = m2[role]
            out[s][side] = m / (pcs * m).sum(1, keepdims=True)
    return out


def residual_corr(U, fit_res, variant):
    """Matrice 12x12 sui punti normali dei residui sotto la marginale condizionata allo scarto REALE (partite 2019/20-2021/22); i punti normali dei gol sono quelli in uso."""
    est = np.where(U["ok"] & np.isin(U["season"], EST))[0]
    fac = factors(U, est, fit_res, variant)
    d = U["hg"][est] - U["ag"][est]
    rng = np.random.default_rng(2016)
    Z = np.zeros((len(est), 12))
    Z[:, :2] = U["Z"][est][:, :2]
    for j, s in enumerate(STATS):
        for side, col, dd in (("c", 2 + 2 * j, d), ("o", 3 + 2 * j, -d)):
            m = U["stats"][s][0 if side == "c" else 1][est] * fac[s][side][np.arange(len(est)), cls_of(dd)]
            a = U["stats"][s][2 if side == "c" else 3][est]
            y = U["act"][s][0 if side == "c" else 1][est].astype(int)
            n_ = 1.0 / a
            p_ = n_ / (n_ + m)
            lo, hi = nbinom.cdf(y - 1, n_, p_), nbinom.cdf(y, n_, p_)
            Z[:, col] = ndtri(np.clip(lo + rng.random(len(est)) * (hi - lo), 1e-9, 1 - 1e-9))
    return np.corrcoef(Z.T)


def prep():
    t0 = time.time()
    U = RM.get_universe()
    fr = fit(U)
    est = U["ok"] & np.isin(U["season"], EST)
    C0 = np.corrcoef(U["Z"][est].T)
    out = {"fit": fr, "C": {"V0": C0, "V1": residual_corr(U, fr, "V1"), "V2": residual_corr(U, fr, "V2")}}
    pickle.dump(out, open(os.path.join(CACHE, "prep.pkl"), "wb"))
    L = [f"stima su {fr['n_est']} partite 2019/20-2021/22, k = {K_SHR}"]
    for s in STATS:
        for side in ("c", "o"):
            L.append(f"  {s:7s} {'casa' if side == 'c' else 'ospite':6s} m1 (<=-2,-1,0,+1,>=+2): " + " ".join(f"{x:.3f}" for x in fr["m1"][s][side]))
    print("\n".join(L))
    for v in ("V1", "V2"):
        dc = np.abs(out["C"][v] - C0)
        print(f"{v}: massimo scarto della correlazione contro V0 {dc.max():.3f}, medio {dc[np.triu_indices(12, 1)].mean():.4f}")
    check_equivalence(U, out)
    print(f"PREP {time.time() - t0:.0f}s")


# ───────────────────────────── simulatore condizionato ─────────────────────────────
def nb_cls_tables(m, a, K, f):
    return [MC.nb_table(float(m) * float(f[c]), float(a), K) for c in range(5)]


def stat_cond(u, cls, m, a, K, f):
    out = np.zeros(len(u), dtype=np.int64)
    for c, tab in enumerate(nb_cls_tables(m, a, K, f)):
        k = cls == c
        if k.any():
            out[k] = np.minimum(np.searchsorted(tab, u[k], side="left"), K)
    return out


def sot_cond(g, u, cls, m, a, K, f, iters=MC.BISECT_IT):
    """Tiri in porta T2 con la media della NB moltiplicata per il fattore della classe dello scenario; la ricalibrazione T2 (bisezione su una scala globale) porta la media sugli
    scenari alla media analitica di produzione."""
    target = MC.nb_mean_capped(MC.nb_table(float(m), float(a), K))

    def t1(scale):
        out = np.zeros(len(u), dtype=np.int64)
        for c in range(5):
            k = cls == c
            if not k.any():
                continue
            tab = MC.nb_table(float(m) * float(f[c]) * scale, float(a), K)
            gg = g[k]
            lo = np.where(gg > 0, tab[np.maximum(gg - 1, 0)], 0.0)
            out[k] = np.minimum(np.searchsorted(tab, lo + u[k] * (1.0 - lo), side="left"), K)
        return out

    s0 = t1(1.0)
    if s0.mean() <= target + 1e-9:
        return s0
    lo_, hi_ = 0.3, 1.0
    for _ in range(iters):
        mid = 0.5 * (lo_ + hi_)
        if t1(mid).mean() > target:
            hi_ = mid
        else:
            lo_ = mid
    return t1(0.5 * (lo_ + hi_))


def simulate_cond(p, cc, n, seed, fac=None):
    """Come predictions.mycombo.simulate (senza espulsione) ma, con `fac` = {stat: {lato: (5,)}}, la media di ogni statistica dipende dalla classe dello scarto finale dello scenario."""
    rng = np.random.default_rng(seed)
    M = models.score_matrix(np.array([p["mu"]], float), np.array([p["nu"]], float), np.array([p["rho"]], float), G)[0]
    c = np.cumsum(M.ravel())
    idx = np.minimum(np.searchsorted(c, rng.random(n) * c[-1]), M.size - 1)
    hg, ag = idx // (G + 1), idx % (G + 1)
    zg = MC.goal_latents(hg, ag, M, rng)
    Z = zg @ cc["A"].T + rng.standard_normal((n, 10)) @ cc["L"].T
    U = ndtr(Z)
    cls_c, cls_o = cls_of(hg - ag), cls_of(ag - hg)
    out = {"hg": hg.astype(np.int16), "ag": ag.astype(np.int16)}
    for j, stat in enumerate(STATS):
        mh, ma, ah, aa = p["stats"][stat]
        K = MC.KMAX[stat]
        for side, m, a, col, g, cl in (("c", mh, ah, 2 * j, hg, cls_c), ("o", ma, aa, 2 * j + 1, ag, cls_o)):
            if fac is None:
                if stat == "sot":
                    y = MC.sot_t2(g, U[:, col], float(m), float(a), K)[0]
                else:
                    y = np.minimum(np.searchsorted(MC.nb_table(float(m), float(a), K), U[:, col], side="left"), K)
            else:
                f = fac[stat][side]
                y = sot_cond(g, U[:, col], cl, m, a, K, f) if stat == "sot" else stat_cond(U[:, col], cl, m, a, K, f)
            out[f"{stat}_{side}"] = y.astype(np.int16)
    for side in ("c", "o"):
        out[f"tiri_{side}"] = np.maximum(out[f"tiri_{side}"], out[f"sot_{side}"])
    out["par_c"] = (out["sot_o"] - out["ag"]).astype(np.int16)
    out["par_o"] = (out["sot_c"] - out["hg"]).astype(np.int16)
    out["hth"] = rng.binomial(hg, p["share"]).astype(np.int16)
    out["ath"] = rng.binomial(ag, p["share"]).astype(np.int16)
    return out


def match_p(U, i, season):
    return {"mu": U["mu"][i], "nu": U["nu"][i], "rho": U["rho"][i], "share": U["share"][season].get(U["lg"][i], 0.44),
            "stats": {s: tuple(float(x[i]) for x in U["stats"][s]) for s in STATS}}


def check_equivalence(U, prep_):
    season = 2022
    i = int(np.where(U["ok"] & (U["season"] == season))[0][7])
    p = match_p(U, i, season)
    cc = MC.prepare_corr(prep_["C"]["V0"])
    a = MC.simulate(p, cc, 4000, i)
    b = simulate_cond(p, cc, 4000, i, None)
    print("simulate_cond(V0) identico a MC.simulate:", all((a[k] == b[k]).all() for k in a))
    fac = factors(U, np.array([i]), prep_["fit"], "V1")
    fc = {s: {side: fac[s][side][0] for side in ("c", "o")} for s in STATS}
    sc = simulate_cond(p, cc, 40000, i, fc)
    s0 = simulate_cond(p, cc, 40000, i, None)
    print("medie V1 contro V0 (una partita, 40.000 scenari):", {k: (round(float(sc[k].mean()), 3), round(float(s0[k].mean()), 3)) for k in ("corner_c", "falli_o", "gialli_c", "sot_c")})


# ───────────────────────────── combo e righe ─────────────────────────────
A_SPECS = [("res", (0,)), ("res", (1,)), ("res", (2,)), ("res", (0, 1)), ("res", (1, 2)), ("res", (0, 2))] + \
          [("gtot", d, L) for L in (1.5, 2.5, 3.5) for d in ("over", "under")] + [("btts", True), ("btts", False)]
S_DOMAINS = ("corner", "falli", "gialli")
STRUCTS = [(1, 1), (1, 2), (2, 1), (1, 3), (2, 2), (2, 3)]
DOM_LABEL = {"corner": "corner", "falli": "falli", "gialli": "gialli"}


def s_specs(p, dom):
    mh, ma = p["stats"][dom][:2]
    out = []
    for dr in ("over", "under"):
        for L in MC._lines(mh + ma):
            out.append(("tot", dom, dr, L))
        for side, m in (("c", mh), ("o", ma)):
            for L in MC._lines(m):
                out.append(("team", dom, side, dr, L))
    return out


def fam_a(spec):
    return {"res": "res", "gtot": "gtot", "btts": "btts"}[spec[0]]


def prod_lines(p):
    """Linee di produzione per statistica: totali di STATS3 e tre linee di squadra attorno alla media; ordine fisso, NaN dove mancano."""
    specs = []
    for s in STATS:
        tl = list(stats_v3.STATS3[s]["lines"])
        specs += [("tot", s, "over", L) for L in tl] + [None] * (4 - len(tl))
        for side in ("c", "o"):
            m = p["stats"][s][0 if side == "c" else 1]
            ls = MC._lines(m)[:3]
            specs += [("team", s, side, "over", L) for L in ls] + [None] * (3 - len(ls))
    return specs


def run_chunk(U, prep_, season, ch):
    fp = os.path.join(CACHE, f"chunk_{season}_{ch:03d}.pkl")
    if os.path.exists(fp):
        return False
    cc = {"V0": MC.prepare_corr(prep_["C"]["V0"]), "V1": MC.prepare_corr(prep_["C"]["V1"]), "V2": MC.prepare_corr(prep_["C"]["V2"]), "V0w": MC.prepare_corr(RM.corr_matrix(U, season)[0])}
    rows = np.where(U["ok"] & (U["season"] == season))[0][ch * CHUNK:(ch + 1) * CHUNK]
    fac = {v: factors(U, rows, prep_["fit"], v) for v in ("V1", "V2")}
    recs, lines_out = [], []
    t0 = time.time()
    for r, i in enumerate(rows):
        p = match_p(U, i, season)
        act = {"hg": U["hg"][i], "ag": U["ag"][i], "hth": U["hth"][i], "ath": U["ath"][i]}
        for s in STATS:
            act[f"{s}_c"], act[f"{s}_o"] = U["act"][s][0][i], U["act"][s][1][i]
        sims = {"V0": simulate_cond(p, cc["V0"], MC.N_SIM, int(i)), "V0w": simulate_cond(p, cc["V0w"], MC.N_SIM, int(i))}
        for v in ("V1", "V2"):
            sims[v] = simulate_cond(p, cc[v], MC.N_SIM, int(i), {s: {side: fac[v][s][side][r] for side in ("c", "o")} for s in STATS})
        # linee di produzione (marginali) per variante
        pl = prod_lines(p)
        lines_out.append({v: np.array([float((MC.eval_spec(sp, sims[v])).mean()) if sp else np.nan for sp in pl]) for v in ("V0", "V1", "V2")})
        # combo casuali, uguali per tutte le candidate
        rng = np.random.default_rng(1000003 + int(i))
        cache_leg = {}

        def leg(v, sp):
            k = (v, sp)
            if k not in cache_leg:
                cache_leg[k] = MC.eval_spec(sp, sims[v])
            return cache_leg[k]

        seen, tries = set(), 0
        while len(seen) < N_COMBO and tries < 60:
            tries += 1
            nA, nS = STRUCTS[rng.integers(len(STRUCTS))]
            alegs = []
            fams = set()
            for _ in range(nA):
                sp = A_SPECS[rng.integers(len(A_SPECS))]
                if fam_a(sp) in fams:
                    continue
                fams.add(fam_a(sp))
                alegs.append(sp)
            if len(alegs) != nA:
                continue
            doms = list(rng.permutation(S_DOMAINS))[:nS]
            slegs = []
            for dm in doms:
                pool = s_specs(p, dm)
                slegs.append(pool[rng.integers(len(pool))])
            legs = alegs + slegs
            key = tuple(sorted(map(str, legs)))
            if key in seen:
                continue
            marg = [float(leg("V0", sp).mean()) for sp in legs]
            if any(not (0.15 <= m <= 0.9) for m in marg[:nA]) or any(not (0.2 <= m <= 0.85) for m in marg[nA:]) or np.prod(marg) < 0.03:
                continue
            seen.add(key)
            hit = all(bool(MC.eval_spec(sp, act)) for sp in legs)
            rec = {"row": int(i), "season": season, "lg": U["lg"][i], "week": U["week"][i], "k": len(legs), "hit": hit,
                   "has_res": any(sp[0] == "res" for sp in legs), "has_gol": any(sp[0] in ("gtot", "btts") for sp in legs),
                   "doms": "+".join(sorted({sp[1] for sp in slegs})), "legs": " + ".join(map(str, legs)), "p_indep": float(np.prod(marg))}
            for v in VARS:
                b = leg(v, legs[0]).copy()
                for sp in legs[1:]:
                    b &= leg(v, sp)
                rec[f"p_{v}"] = float(b.mean())
            recs.append(rec)
    pickle.dump({"combos": pd.DataFrame(recs), "lines": lines_out, "rows": rows}, open(fp, "wb"))
    print(f"  lotto {season}-{ch:03d}: {len(rows)} partite, {len(recs)} combo, {time.time() - t0:.0f}s", flush=True)
    return True


def worker(w, n, max_s):
    t0 = time.time()
    U = RM.get_universe()
    prep_ = pickle.load(open(os.path.join(CACHE, "prep.pkl"), "rb"))
    tasks = []
    for s in HELD:
        tasks += [(s, c) for c in range((int((U["ok"] & (U["season"] == s)).sum()) + CHUNK - 1) // CHUNK)]
    done = 0
    for k, (s, c) in enumerate(tasks):
        if k % n != w:
            continue
        if time.time() - t0 + 150 > max_s:
            break
        done += run_chunk(U, prep_, s, c)
    left = sum(1 for k, (s, c) in enumerate(tasks) if k % n == w and not os.path.exists(os.path.join(CACHE, f"chunk_{s}_{c:03d}.pkl")))
    print(f"lavoratore {w}/{n}: {done} lotti fatti, {left} ancora da fare ({time.time() - t0:.0f}s)")


# ───────────────────────────── rapporto ─────────────────────────────
def ll(p, y):
    p = np.clip(p, 1e-4, 1 - 1e-4)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def report():
    prep_ = pickle.load(open(os.path.join(CACHE, "prep.pkl"), "rb"))
    files = sorted(f for f in os.listdir(CACHE) if f.startswith("chunk_") and f.endswith(".pkl"))
    parts = [pickle.load(open(os.path.join(CACHE, f), "rb")) for f in files]
    df = pd.concat([x["combos"] for x in parts], ignore_index=True)
    y = df["hit"].to_numpy(float)
    wk = df["week"].to_numpy()
    n_match = sum(len(x["rows"]) for x in parts)
    L = [f"## Risultati (held-out 2022/23-2025/26; {n_match} partite, {len(df)} combo trasversali appaiate)", ""]
    summ = {}
    # ── primaria
    rows = []
    base = ll(df["p_V0"].to_numpy(), y)
    for v in ("V0w", "V1", "V2"):
        d = base - ll(df[f"p_{v}"].to_numpy(), y)
        dB = (df["p_V0"] - y) ** 2 - (df[f"p_{v}"] - y) ** 2
        t = C3.ci_block(d, wk, n_boot=NB)
        tb = C3.ci_block(dB.to_numpy(), wk, n_boot=NB)
        summ[v] = {"d": list(t)}
        rows.append([v, f3(ll(df[f"p_{v}"].to_numpy(), y).mean(), 5), ci(t, 5), ci(tb, 5)])
    L += ["### Metrica primaria: log-loss delle combo trasversali (Δ = V0 − candidata; positivo = migliora)", "",
          *md([["V0 (produzione, copula 2019/20-2021/22)", f3(base.mean(), 5), "", ""]] + rows, ["variante", "log-loss", "Δ log-loss [IC 95%]", "Δ Brier [IC 95%]"]), ""]
    # ── calibrazione
    thr = {}

    def gap_row(name, m, is_total=False, is_k4=False):
        x = df[m]
        if not len(x):
            return None, [name, 0] + [""] * 4
        out, cells = {}, [name, len(x), pc(x["hit"].mean(), 1)]
        for v in ("V0", "V1", "V2"):
            g = C3.ci_block((x[f"p_{v}"] - x["hit"].astype(float)).to_numpy(), x["week"].to_numpy(), n_boot=NB)
            lim = 0.01 if (is_total or is_k4) else 0.015
            ok = abs(g[0]) <= lim or ((not is_total and not is_k4) and len(x) < 2000 and g[1] <= 0 <= g[2])
            out[v] = bool(ok)
            cells.append(f"{100 * g[0]:+.2f} [{100 * g[1]:+.2f}; {100 * g[2]:+.2f}]" + ("" if ok else " **NO**"))
        return out, cells

    tbl = []
    groups = [("complessiva", np.ones(len(df), bool), True, False)]
    for k in (2, 3, 4, 5):
        groups.append((f"{k} giocate", (df["k"] == k).to_numpy(), False, k == 4))
    for lab, dom in (("risultato × corner", "corner"), ("risultato × gialli", "gialli"), ("risultato × falli", "falli")):
        groups.append((lab, (df["has_res"] & df["doms"].str.contains(dom)).to_numpy(), False, False))
    for nm, m, tot, k4 in groups:
        o, cells = gap_row(nm, m, tot, k4)
        tbl.append(cells)
        if o:
            thr[nm] = o
    L += ["### Calibrazione (previsto − osservato, punti, IC a blocchi; soglie del rilascio s7: complessiva ≤ 1, gruppi ≤ 1,5 o IC con lo zero se < 2.000 combo, 4 giocate ≤ 1)", "",
          *md(tbl, ["gruppo", "N combo", "osservato", "V0", "V1", "V2"]), ""]
    # ── linee di produzione
    lines = {v: np.vstack([x["lines"][i][v] for x in parts for i in range(len(x["lines"]))]) for v in ("V0", "V1", "V2")}
    mx = {}
    for v in ("V1", "V2"):
        dlt = np.nanmean(lines[v], 0) - np.nanmean(lines["V0"], 0)
        mx[v] = float(np.nanmax(np.abs(dlt)))
    L += ["### Conservazione delle marginali: scarto massimo delle linee di produzione contro V0 (punti, media sull'held-out; soglia < 0,3)", "",
          *md([[v, f"{100 * mx[v]:.3f}", "sì" if mx[v] < 0.003 else "**NO**"] for v in ("V1", "V2")], ["variante", "scarto massimo (punti)", "< 0,3"]), ""]
    # ── verdetto
    res = {}
    for v in ("V1", "V2"):
        d = summ[v]["d"]
        c1 = d[1] > 0
        c2 = all(thr[g]["V0"] <= thr[g][v] for g in thr)
        c3 = mx[v] < 0.003
        res[v] = {"primaria": bool(c1), "calibrazione": bool(c2), "marginali": bool(c3), "entra": bool(c1 and c2 and c3)}
    ent = [v for v in ("V1", "V2") if res[v]["entra"]]
    d12 = C3.ci_block(ll(df["p_V1"].to_numpy(), y) - ll(df["p_V2"].to_numpy(), y), wk, n_boot=NB)
    if ent == ["V1", "V2"]:
        win = "V2" if d12[1] > 0 else "V1"
    else:
        win = ent[0] if ent else None
    L += ["### Verdetto", "", *md([[v, "sì" if res[v]["primaria"] else "no", "sì" if res[v]["calibrazione"] else "no", "sì" if res[v]["marginali"] else "no", "**entra**" if res[v]["entra"] else "non entra"] for v in ("V1", "V2")],
                                  ["candidata", "log-loss migliora con IC > 0", "nessuna soglia di calibrazione peggiora", "marginali < 0,3 punti", "esito"]), "",
          f"V1 contro V2: Δ log-loss (V1 − V2) {ci(d12, 5)}. **Verdetto: {('entra ' + win) if win else 'non entra'}.**", ""]
    # ── diagnostica: Δ per famiglia, moltiplicatori
    rows = []
    for lab, m in (("risultato × corner", (df["has_res"] & df["doms"].str.contains("corner")).to_numpy()), ("risultato × gialli", (df["has_res"] & df["doms"].str.contains("gialli")).to_numpy()),
                   ("risultato × falli", (df["has_res"] & df["doms"].str.contains("falli")).to_numpy()), ("solo gol × statistiche", (~df["has_res"] & df["has_gol"]).to_numpy())):
        x = df[m]
        if len(x):
            yy = x["hit"].to_numpy(float)
            row = [lab, len(x)]
            for v in ("V1", "V2"):
                row.append(ci(C3.ci_block(ll(x["p_V0"].to_numpy(), yy) - ll(x[f"p_{v}"].to_numpy(), yy), x["week"].to_numpy(), n_boot=NB), 5))
            rows.append(row)
    L += ["### Δ log-loss per famiglia (descrittivo)", "", *md(rows, ["famiglia", "N", "Δ V1", "Δ V2"]), ""]
    fr = prep_["fit"]
    rows = []
    for s in STATS:
        for side in ("c", "o"):
            rows.append([s, "casa" if side == "c" else "ospite"] + [f"{x:.3f}" for x in fr["m1"][s][side]])
    L += [f"### Moltiplicatori V1 stimati su {fr['n_est']} partite 2019/20-2021/22 (classi dello scarto finale della squadra: ≤ −2, −1, 0, +1, ≥ +2; k = {K_SHR})", "",
          *md(rows, ["statistica", "lato", "≤ −2", "−1", "0", "+1", "≥ +2"]), ""]
    C = prep_["C"]
    L += ["### Correlazione (copula 12×12) stimata fino al 2021/22: scarto massimo e medio delle candidate contro V0", "",
          *md([[v, f"{np.abs(C[v] - C['V0']).max():.3f}", f"{np.abs(C[v] - C['V0'])[np.triu_indices(12, 1)].mean():.4f}"] for v in ("V1", "V2")], ["candidata", "massimo", "medio"]), ""]
    summ.update(res=res, mx=mx, win=win, d12=list(d12), n=len(df))
    open(os.path.join(P16, "R16a.md"), "w", encoding="utf-8").write("\n".join(L))
    json.dump(summ, open(os.path.join(CACHE, "summary.json"), "w"), indent=1, default=lambda o: bool(o) if isinstance(o, np.bool_) else float(o))
    print("\n".join(L[:60]))


if __name__ == "__main__":
    m = sys.argv[1]
    if m == "PREP":
        prep()
    elif m == "CHUNKS":
        worker(int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]) if len(sys.argv) > 4 else 500)
    else:
        report()
