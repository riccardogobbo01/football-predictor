"""Round 14 parte 1 — parate del portiere (scenari di MyCombo con correzione minima e variante S). Solo backtest. Protocollo: backtest/round14_parts/prereg.md.
  python -I -X utf8 backtest/run_round14_saves.py SAVES 2022      # una stagione di scenari (2022..2026), in cache
  python -I -X utf8 backtest/run_round14_saves.py SAVES_REPORT    # -> round14_parts/R14_saves.md"""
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

from backtest import models, round3_ctx as C3, run_mycombo as RM
from backtest.run_round14 import CACHE, CUR, HELD, LGN, NB, P14, K_BASE, ci, f3, ll_bin, brier, md, pc, prev_cum, prior_mean
from predictions import mycombo as MC

KS = 40                                  # le parate si valutano sui valori 0..40
N_SC = 5000                              # scenari per partita
SMOOTH = 10                              # pseudo-scenari della lisciatura verso la baseline
TEAM_LINES = (2.5, 3.5, 4.5, 5.5, 6.5)   # linee dei tiri in porta di squadra (controllo A6)
TOT_LINES = (7.5, 8.5, 9.5, 10.5)        # linee di produzione dei tiri in porta totali (stats_v3.STATS3['sot'])
SAVE_LINES = (1.5, 2.5, 3.5, 4.5)
VARS = ("raw", "min", "S")


def expected_goals(U, rows):
    M = models.score_matrix(U["mu"][rows], U["nu"][rows], U["rho"][rows], MC.G)
    M = M / M.sum((1, 2), keepdims=True)
    k = np.arange(MC.G + 1)
    return (M.sum(2) * k).sum(1), (M.sum(1) * k).sum(1)


def alpha_q(U, season):
    """Dispersione della NB di q = tiri in porta - gol (momenti sulle righe valide delle stagioni precedenti): somma((q - m)^2 - m) / somma m^2, casa e ospite insieme."""
    rows = np.where(U["ok"] & (U["season"] < season))[0]
    eh, ea = expected_goals(U, rows)
    mh = np.maximum(U["stats"]["sot"][0][rows] - eh, 0.05)
    ma = np.maximum(U["stats"]["sot"][1][rows] - ea, 0.05)
    qh = np.maximum(U["act"]["sot"][0][rows] - U["hg"][rows], 0)
    qa = np.maximum(U["act"]["sot"][1][rows] - U["ag"][rows], 0)
    a = (((qh - mh) ** 2 - mh).sum() + ((qa - ma) ** 2 - ma).sum()) / ((mh ** 2).sum() + (ma ** 2).sum())
    return float(max(a, 0.01))


def sim_sot(p, cc, n, seed, mq, aq):
    """Stesso scenario di MC.simulate (stessi gol, stessi punteggi normali) per gol e tiri in porta; tre varianti:
    raw (produzione), min (correzione minima sot = max(sot, gol)), S (struttura: sot = gol + q, q ~ NB con la stessa copula)."""
    rng = np.random.default_rng(seed)
    M = models.score_matrix(np.array([p["mu"]], float), np.array([p["nu"]], float), np.array([p["rho"]], float), MC.G)[0]
    c = np.cumsum(M.ravel())
    idx = np.minimum(np.searchsorted(c, rng.random(n) * c[-1]), M.size - 1)
    hg, ag = idx // (MC.G + 1), idx % (MC.G + 1)
    zg = MC.goal_latents(hg, ag, M, rng)
    Z = zg @ cc["A"].T + rng.standard_normal((n, 10)) @ cc["L"].T
    Uu = ndtr(Z)
    K = MC.KMAX["sot"]
    out = {"hg": hg, "ag": ag}
    st = p["stats"]["sot"]
    sc = np.minimum(np.searchsorted(MC.nb_table(float(st[0]), float(st[2]), K), Uu[:, 2], side="left"), K)
    so = np.minimum(np.searchsorted(MC.nb_table(float(st[1]), float(st[3]), K), Uu[:, 3], side="left"), K)
    out["raw"] = (sc, so)
    out["min"] = (np.maximum(sc, hg), np.maximum(so, ag))
    qc = np.minimum(np.searchsorted(MC.nb_table(mq[0], aq, K), Uu[:, 2], side="left"), K)
    qo = np.minimum(np.searchsorted(MC.nb_table(mq[1], aq, K), Uu[:, 3], side="left"), K)
    out["S"] = (hg + qc, ag + qo)
    return out


def saves_season(U, season):
    t0 = time.time()
    Cm, n_train = RM.corr_matrix(U, season)
    cc = MC.prepare_corr(Cm)
    aq = alpha_q(U, season)
    rows = np.where(U["ok"] & (U["season"] == season))[0]
    eh, ea = expected_goals(U, rows)
    pm = {v: np.zeros((len(rows), 2, KS + 1), np.float32) for v in VARS}
    neg = np.zeros((len(rows), 3, 2))                       # quota di scenari con parate < 0 (raw, min, S) per casa / ospite
    lines = {v: np.zeros((len(rows), 2 * len(TEAM_LINES) + len(TOT_LINES))) for v in VARS}
    for r, i in enumerate(rows):
        p = {"mu": U["mu"][i], "nu": U["nu"][i], "rho": U["rho"][i], "stats": {"sot": tuple(float(x[i]) for x in U["stats"]["sot"])}}
        mq = (max(p["stats"]["sot"][0] - eh[r], 0.05), max(p["stats"]["sot"][1] - ea[r], 0.05))
        sc = sim_sot(p, cc, N_SC, int(i), mq, aq)
        for vi, v in enumerate(VARS):
            sot_c, sot_o = sc[v]
            sv_h, sv_a = sot_o - sc["ag"], sot_c - sc["hg"]          # parate della casa (tiri in porta ospite - gol ospite) e dell'ospite
            neg[r, vi] = ((sv_h < 0).mean(), (sv_a < 0).mean())
            pm[v][r, 0] = np.bincount(np.clip(sv_h, 0, KS), minlength=KS + 1) / N_SC
            pm[v][r, 1] = np.bincount(np.clip(sv_a, 0, KS), minlength=KS + 1) / N_SC
            tot = sot_c + sot_o
            lines[v][r] = [*(float((sot_c > L).mean()) for L in TEAM_LINES), *(float((sot_o > L).mean()) for L in TEAM_LINES), *(float((tot > L).mean()) for L in TOT_LINES)]
        if (r + 1) % 400 == 0:
            print(f"  {season}: {r + 1}/{len(rows)} ({time.time() - t0:.0f}s)", flush=True)
    res = dict(rows=rows, pm=pm, neg=neg, lines=lines, alpha_q=aq, n_train=n_train)
    pickle.dump(res, open(os.path.join(CACHE, f"saves_{season}.pkl"), "wb"))
    print(f"SAVES {season}: {len(rows)} partite, alpha_q {aq:.3f}, parate<0 senza correzione: casa {neg[:, 0, 0].mean():.3f}, ospite {neg[:, 0, 1].mean():.3f}; {time.time() - t0:.0f}s")


def nb_pmf(m, a, K=KS):
    n = 1.0 / a
    k = np.arange(K + 1)
    pm_ = nbinom.pmf(k[None, :], n[:, None], (n / (n + m))[:, None])
    return pm_ / pm_.sum(1, keepdims=True)


def saves_baseline(U, rows, sv_h_all, sv_a_all):
    """NB con media lega-stagione walk-forward (k = 100; prior = media della lega e della posizione nelle tre stagioni complete precedenti) e dispersione per lega
    con i momenti sulle tre stagioni precedenti. Restituisce (pmf (n, 2, KS + 1), medie (n, 2))."""
    lg, ss = np.asarray(U["lg"]), np.asarray(U["season"])
    date = pd.to_datetime(U["date"])
    means = np.zeros((len(rows), 2))
    for side, sv in enumerate((sv_h_all, sv_a_all)):
        pv, pn = prev_cum(lg, ss, date, sv)
        pri = prior_mean(lg, ss, sv)
        means[:, side] = ((pv + K_BASE * pri) / (pn + K_BASE))[rows]
    al = np.zeros(len(rows))
    for l, s in set(zip(lg[rows], ss[rows])):
        sel = (lg == l) & (ss >= s - 3) & (ss < s) & np.isfinite(sv_h_all) & np.isfinite(sv_a_all)
        x = np.concatenate([sv_h_all[sel], sv_a_all[sel]])
        mu_, var = x.mean(), x.var()
        al[(lg[rows] == l) & (ss[rows] == s)] = max((var - mu_) / mu_ ** 2, 0.01)
    out = np.zeros((len(rows), 2, KS + 1))
    for side in (0, 1):
        out[:, side] = nb_pmf(np.maximum(means[:, side], 0.05), al)
    return out, means


def gap_ci(pred, obs_, mask, wk):
    return C3.ci_block((pred - obs_)[mask].mean(1), wk[mask], n_boot=NB)


def fmt_gap(g):
    return f"{100 * g[0]:+.2f} [{100 * g[1]:+.2f}; {100 * g[2]:+.2f}]"


def saves_report():
    t0 = time.time()
    U = RM.get_universe()
    sv_h = np.where(np.isfinite(U["act"]["sot"][1]), np.maximum(U["act"]["sot"][1] - U["ag"], 0.0), np.nan)      # parate della casa = tiri in porta dell'ospite - gol dell'ospite
    sv_a = np.where(np.isfinite(U["act"]["sot"][0]), np.maximum(U["act"]["sot"][0] - U["hg"], 0.0), np.nan)
    raw_h, raw_a = U["act"]["sot"][1] - U["ag"], U["act"]["sot"][0] - U["hg"]
    seasons = [s for s in (*HELD, CUR) if os.path.exists(os.path.join(CACHE, f"saves_{s}.pkl"))]
    R = {s: pickle.load(open(os.path.join(CACHE, f"saves_{s}.pkl"), "rb")) for s in seasons}
    rows = np.concatenate([R[s]["rows"] for s in seasons])
    ss, lgr, wk = U["season"][rows], U["lg"][rows], U["week"][rows]
    held, cur = np.isin(ss, HELD), ss == CUR
    var = {v: np.concatenate([R[s]["pm"][v] for s in seasons]).astype(float) for v in VARS}
    neg = np.concatenate([R[s]["neg"] for s in seasons])
    lines = {v: np.concatenate([R[s]["lines"][v] for s in seasons]) for v in VARS}
    base_pmf, base_mean = saves_baseline(U, rows, sv_h, sv_a)
    obs = np.stack([np.clip(np.nan_to_num(sv_h[rows]), 0, KS), np.clip(np.nan_to_num(sv_a[rows]), 0, KS)], 1).astype(int)
    valid = np.isfinite(U["act"]["sot"][0][rows]) & np.isfinite(U["act"]["sot"][1][rows])

    def smooth(pm, q):
        return (pm * N_SC + SMOOTH * q) / (N_SC + SMOOTH)

    def per_row_ll(pm):
        pr = np.take_along_axis(pm, obs[:, :, None], 2)[:, :, 0]
        return -np.log(np.clip(pr, 1e-12, 1))            # (n, 2)

    ll_b = per_row_ll(base_pmf)
    cand = {v: smooth(var[v], base_pmf) for v in ("min", "S")}
    ll = {v: per_row_ll(cand[v]) for v in cand}
    kk = np.arange(KS + 1)
    L = ["## Parte A - parate del portiere", ""]
    m = held & valid
    n_h = int(m.sum())
    L += [f"Held-out 2022/23-2025/26: {n_h} partite ({2 * n_h} squadra-partite); 2026/27 (dati fino al 1/11): {int((cur & valid).sum())} partite (solo descrittivo). Scenari: {N_SC} per partita, matrice di correlazione stimata sulle stagioni precedenti (2019/20 ... test - 1); "
          "**la validazione 2019/20-2021/22 non è valutabile fuori campione** (la matrice di correlazione dei punteggi normali esiste dal 2019/20: come nel protocollo di MyCombo le stagioni di test partono dal 2022/23). Il verdetto è sull'held-out.", ""]
    negs = neg[m]
    obs_neg = float(((raw_h[rows][m] < 0).mean() + (raw_a[rows][m] < 0).mean()) / 2)
    L += ["### A1. Diagnostica del simulatore (held-out)", "",
          f"Quota media di scenari con parate < 0 (gol > tiri in porta) **senza correzione**: casa {pc(negs[:, 0, 0].mean())}, ospite {pc(negs[:, 0, 1].mean())}. Con la correzione minima e con S: 0 per costruzione. "
          f"Nei dati reali (squadra-partite con tiri in porta - gol < 0: autogol e dati incoerenti): {pc(obs_neg)}. Parametro α_q della variante S per stagione: " + ", ".join(f"{s}: {R[s]['alpha_q']:.3f}" for s in seasons) + ".", ""]
    # A4 primaria
    dd = ll_b - ll["min"]
    dtot = C3.ci_block(dd.mean(1)[m], wk[m], n_boot=NB)
    dh_ = C3.ci_block(dd[m, 0], wk[m], n_boot=NB)
    da_ = C3.ci_block(dd[m, 1], wk[m], n_boot=NB)
    verdict = "migliora" if (dtot[0] > 0 and dtot[1] > 0 and dh_[0] >= 0 and da_[0] >= 0) else ("peggiora" if (dtot[0] < 0 and dtot[2] < 0) else "non distinguibile dal rumore")
    L += ["### A4. Log-loss della distribuzione delle parate (held-out; Δ = baseline - scenario; positivo = lo scenario migliora)", "",
          *md([["Baseline (NB lega-stagione)", f3(ll_b[m].mean()), f3(ll_b[m, 0].mean()), f3(ll_b[m, 1].mean()), "", "", ""],
               ["Scenario, correzione minima", f3(ll["min"][m].mean()), f3(ll["min"][m, 0].mean()), f3(ll["min"][m, 1].mean()), ci(dtot), ci(dh_), ci(da_)]],
              ["", "log-loss (media delle due squadre)", "casa", "ospite", "Δ totale [IC 95%]", "Δ casa", "Δ ospite"]), "", f"Verdetto con la regola del prereg: **{verdict}**.", ""]
    # A5
    fail = False
    rows5 = []
    for k in (0, 1, 2):
        o = (obs == k).astype(float)
        pk = cand["min"][:, :, k]
        pb = base_pmf[:, :, k]
        gap = gap_ci(pk, o, m, wk)
        gapb = gap_ci(pb, o, m, wk)
        if abs(gap[0]) > 0.01 and (gap[1] > 0 or gap[2] < 0):
            fail = True
        rows5.append([k, pc(o[m].mean()), pc(pb[m].mean()), fmt_gap(gapb), pc(pk[m].mean()), fmt_gap(gap), pc(o[m, 0].mean()) + " / " + pc(o[m, 1].mean()), pc(pk[m, 0].mean()) + " / " + pc(pk[m, 1].mean())])
    L += ["### A5. Controllo secondario: frequenza di 0, 1 e 2 parate per squadra (held-out; scarti in punti percentuali)", "",
          *md(rows5, ["parate", "osservato", "baseline prev.", "scarto baseline [IC 95%]", "scenario prev.", "scarto scenario [IC 95%]", "oss. casa / ospite", "scenario casa / ospite"]), "",
          f"Regola del prereg: il controllo fallisce se per almeno un k l'insieme delle squadre ha |scarto| > 1 punto con IC che esclude lo zero. **Esito: {'FALLITO' if fail else 'superato'}.**", ""]
    # A4b linee
    rows_l, dec = [], {}
    for Ln in SAVE_LINES:
        o = (obs > Ln).astype(float)
        for nm, pm_ in (("baseline", base_pmf), ("scenario", cand["min"])):
            pov = pm_[:, :, int(Ln) + 1:].sum(2)
            gap = gap_ci(pov, o, m, wk)
            rows_l.append([Ln, nm, pc(pov[m].mean()), pc(o[m].mean()), fmt_gap(gap), f3(ll_bin(pov[m], o[m]).mean()), f3(brier(pov[m], o[m]).mean(), 5)])
            if nm == "scenario":
                dec[Ln] = (pov[m].ravel(), o[m].ravel())
    L += ["### A4b. Copertura delle linee 1,5 / 2,5 / 3,5 / 4,5 (held-out; Over previsto contro osservato, casa e ospite insieme)", "",
          *md(rows_l, ["linea", "modello", "previsto", "osservato", "scarto previsto - osservato (punti) [IC 95%]", "log-loss binaria", "Brier"]), ""]
    cols = {}
    for Ln, (pv_, ov_) in dec.items():
        o_ = np.argsort(pv_, kind="stable")
        cols[Ln] = [(pv_[b].mean(), ov_[b].mean(), len(b)) for b in np.array_split(o_, 10)]
    tab = [[i + 1] + [f"{pc(cols[Ln][i][0], 1)} / {pc(cols[Ln][i][1], 1)}" for Ln in SAVE_LINES] for i in range(10)]
    L += [f"### A4c. Calibrazione per decili dello scenario (previsto / osservato; ~{len(dec[1.5][0]) // 10} squadra-partite per decile)", "", *md(tab, ["decile"] + [f"Over {Ln}" for Ln in SAVE_LINES]), ""]
    rows_g = []
    for lgc in LGN:
        mm = m & (lgr == lgc)
        rows_g.append([LGN[lgc], int(mm.sum()), f3(ll_b[mm].mean()), f3(ll["min"][mm].mean()), f"{dd.mean(1)[mm].mean():+.4f}", f"{obs[mm].mean():.2f}", f"{(var['min'][mm] * kk).sum(2).mean():.2f}", f"{(base_pmf[mm] * kk).sum(2).mean():.2f}"])
    L += ["### A4d. Per lega (held-out, descrittivo)", "", *md(rows_g, ["Lega", "N", "log-loss baseline", "log-loss scenario", "Δ", "parate osservate (media per squadra)", "previste scenario", "previste baseline"]), ""]
    rows_s = []
    for s_ in seasons:
        mm = (ss == s_) & valid
        rows_s.append([f"{s_}/{str(s_ + 1)[2:]}", int(mm.sum()), f3(ll_b[mm].mean()), f3(ll["min"][mm].mean()), f"{dd.mean(1)[mm].mean():+.4f}", f"{obs[mm].mean():.2f}", f"{(var['min'][mm] * kk).sum(2).mean():.2f}"])
    L += ["### A4e. Per stagione (descrittivo)", "", *md(rows_s, ["stagione", "N", "log-loss baseline", "log-loss scenario", "Δ", "osservate", "previste scenario"]), ""]
    # A6
    names = [f"casa {L_}" for L_ in TEAM_LINES] + [f"ospite {L_}" for L_ in TEAM_LINES] + [f"totale {L_}" for L_ in TOT_LINES]
    sc_h, sc_a = U["act"]["sot"][0][rows], U["act"]["sot"][1][rows]
    obsl = np.column_stack([(sc_h > L_) for L_ in TEAM_LINES] + [(sc_a > L_) for L_ in TEAM_LINES] + [((sc_h + sc_a) > L_) for L_ in TOT_LINES]).astype(float)
    rows6, okA6, okA6_S, mx = [], True, True, 0.0
    for j, nm in enumerate(names):
        pr, pmn, pS, o = lines["raw"][m, j].mean(), lines["min"][m, j].mean(), lines["S"][m, j].mean(), obsl[m, j].mean()
        okA6 &= abs(pmn - pr) <= 0.01
        okA6_S &= abs(pS - pr) <= 0.01
        mx = max(mx, abs(pmn - pr))
        rows6.append([nm, pc(o), pc(pr), f"{100 * (pr - o):+.2f}", pc(pmn), f"{100 * (pmn - o):+.2f}", f"{100 * (pmn - pr):+.2f}", pc(pS), f"{100 * (pS - pr):+.2f}"])
    L += ["### A6. Controllo sui tiri in porta: calibrazione delle linee di produzione con e senza correzione (held-out; scarti in punti)", "",
          *md(rows6, ["linea", "osservato", "senza correzione (produzione)", "scarto vs osservato", "correzione minima", "scarto vs osservato", "spostamento min - produzione", "variante S", "spostamento S - produzione"]), "",
          f"Criterio del prereg: spostamento ≤ 1 punto per ogni linea. **Correzione minima: {'superato' if okA6 else 'NON superato'}** (spostamento massimo {100 * mx:.2f} punti).", ""]
    summ = dict(verdict=verdict, dtot=list(dtot), dh=list(dh_), da=list(da_), A5_fail=bool(fail), A6_min=bool(okA6), A6_S=bool(okA6_S), maxshift=float(mx), neg_raw_home=float(negs[:, 0, 0].mean()), neg_raw_away=float(negs[:, 0, 1].mean()))
    if fail:
        dS_ci = C3.ci_block((ll["min"] - ll["S"]).mean(1)[m], wk[m], n_boot=NB)
        dSb = C3.ci_block((ll_b - ll["S"]).mean(1)[m], wk[m], n_boot=NB)
        rows5S, failS = [], False
        for k in (0, 1, 2):
            o = (obs == k).astype(float)
            pk = cand["S"][:, :, k]
            gap = gap_ci(pk, o, m, wk)
            failS |= abs(gap[0]) > 0.01 and (gap[1] > 0 or gap[2] < 0)
            rows5S.append([k, pc(o[m].mean()), pc(cand["min"][:, :, k][m].mean()), pc(pk[m].mean()), fmt_gap(gap)])
        rows_lS = []
        for Ln in SAVE_LINES:
            o = (obs > Ln).astype(float)
            for nm, pm_ in (("minima", cand["min"]), ("S", cand["S"])):
                pov = pm_[:, :, int(Ln) + 1:].sum(2)
                rows_lS.append([Ln, nm, pc(pov[m].mean()), pc(o[m].mean()), fmt_gap(gap_ci(pov, o, m, wk)), f3(ll_bin(pov[m], o[m]).mean())])
        S_wins = bool(dS_ci[1] > 0 and not failS and okA6_S)
        summ.update(S=dict(dS=list(dS_ci), dSb=list(dSb), failS=bool(failS), wins=S_wins))
        L += ["### A7. Variante strutturale S (valutata perché A5 è fallito con la correzione minima)", "",
              *md([["Δ_S = log-loss(minima) - log-loss(S)", ci(dS_ci)], ["Δ baseline - S", ci(dSb)]], ["misura", "held-out [IC 95%]"]), "",
              "Frequenza di 0/1/2 parate (held-out):", "", *md(rows5S, ["parate", "osservato", "minima prev.", "S prev.", "scarto S [IC 95%] (punti)"]), "",
              "Linee delle parate, minima contro S:", "", *md(rows_lS, ["linea", "modello", "previsto", "osservato", "scarto (punti) [IC 95%]", "log-loss binaria"]), "",
              f"A5 con S: **{'FALLITO' if failS else 'superato'}**; A6 con S: **{'superato' if okA6_S else 'NON superato'}**. Regola: S sostituisce la minima solo se Δ_S > 0 con IC che esclude lo zero e supera A5 e A6 → **{'S sostituisce la minima' if S_wins else 'si resta alla correzione minima'}**.", ""]
    else:
        L += ["### A7. Variante strutturale S", "", "Non valutata: il controllo A5 con la correzione minima è stato superato (come da prereg, S si valuta solo se A5 fallisce).", ""]
    chosen_ok = (not fail and okA6) or (fail and summ.get("S", {}).get("wins", False) and okA6_S)
    cls = "non entra" if dtot[0] <= 0 else ("entra in produzione" if (verdict == "migliora" and chosen_ok and (okA6 or okA6_S)) else "stima indicativa")
    summ["cls"] = cls
    L += [f"**Classe per le parate: {cls}.**", ""]
    open(os.path.join(P14, "R14_saves.md"), "w", encoding="utf-8").write("\n".join(L))
    json.dump(summ, open(os.path.join(CACHE, "saves_summary.json"), "w"), indent=1)
    print(json.dumps(summ, indent=1)[:1800])
    print(f"SAVES_REPORT in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "SAVES_REPORT"
    if mode == "SAVES":
        saves_season(RM.get_universe(), int(sys.argv[2]))
    else:
        saves_report()
