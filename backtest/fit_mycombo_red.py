"""Correlazioni dell'espulsione (almeno un rosso nella partita) con le 12 variabili della copula di MyCombo, stimate SOLO sulle stagioni fino al 2021/22 (2019/20-2021/22, fuori campione
per i modelli: previsioni walk-forward). Punteggio normale dell'espulsione = PIT randomizzata della probabilita' del modello delle espulsioni (predictions/reds.py, costanti ristimate a ogni stagione);
punteggi normali delle altre 12 variabili = quelli gia' usati per models/mycombo_corr.json (backtest/mycombo_parts/_cache/universe.pkl).
  python -I -X utf8 backtest/fit_mycombo_red.py     # aggiunge il blocco "red" a models/mycombo_corr.json (la matrice "corr" 12x12 non cambia)"""
import json
import os
import pickle
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO_ROOT)
import numpy as np
import pandas as pd
from scipy.special import ndtri

from backtest import fit_reds_cfg as F, run_mycombo as RM
from predictions import mycombo as MC, reds as RD

OUT = os.path.join(REPO_ROOT, "models", "mycombo_corr.json")
EST_SEASONS = (2019, 2020, 2021)
CHECK_SEASONS = (2022, 2023, 2024, 2025)


def red_probs(D, res, ey, seasons):
    p = np.full(len(res), np.nan)
    for s in seasons:
        m = RD.RedsModel(res, F.cfg_for_season(res, ey, s))
        for i in np.where((res["season"] == s).to_numpy())[0]:
            r = res.iloc[i]
            o = m.lambdas(r["Division"], r["date"], float(ey[i]), season=int(r["season"]))
            if o:
                p[i] = RD.p_red(o[0], o[1])
    return p


def pit_scores(p, y, rng):
    u = np.where(y > 0, (1 - p) + p * rng.random(len(p)), (1 - p) * rng.random(len(p)))
    return ndtri(np.clip(u, 1e-9, 1 - 1e-9))


def main():
    D = pickle.load(open(F.INPUTS, "rb"))
    res = F.results_frame(D)
    ey = D["eyh"] + D["eya"]
    U = RM.get_universe()
    Z = U["Z"]
    p = red_probs(D, res, ey, EST_SEASONS + CHECK_SEASONS)
    y = ((res["HR"] + res["AR"]) >= 1).to_numpy(float)
    ok = U["ok"] & np.isfinite(p) & np.isfinite(y)
    rng = np.random.default_rng(2026)
    zr = pit_scores(p[ok], y[ok], rng)
    sea = U["season"][ok]
    Zok = Z[ok]
    est = np.isin(sea, EST_SEASONS)
    chk = np.isin(sea, CHECK_SEASONS)
    c = np.array([np.corrcoef(zr[est], Zok[est][:, k])[0, 1] for k in range(12)])
    c_chk = np.array([np.corrcoef(zr[chk], Zok[chk][:, k])[0, 1] for k in range(12)])
    gd = Zok[:, 0] - Zok[:, 1]
    ys = Zok[:, 8] + Zok[:, 9]
    extra = {"gol_casa_meno_gol_ospite": float(np.corrcoef(zr[est], gd[est])[0, 1]), "gialli_totali": float(np.corrcoef(zr[est], ys[est])[0, 1])}
    C = json.load(open(OUT, encoding="utf-8"))
    cc = MC.prepare_corr(C["corr"], {"corr_with": c})
    ev = np.linalg.eigvalsh(np.block([[np.array(C["corr"]), c[:, None]], [c[None, :], np.ones((1, 1))]]))
    C["red"] = {"vars": MC.VARS if hasattr(MC, "VARS") else None, "corr_with": [round(float(x), 5) for x in c], "n": int(est.sum()), "seasons": "2019/20-2021/22",
                "p_mean": round(float(p[ok][est].mean()), 5), "yes_rate": round(float(y[ok][est].mean()), 5),
                "residual_sd": round(float(cc["red_sd"]), 5), "min_eigenvalue_13x13": round(float(ev.min()), 5),
                "check_2022_2025": [round(float(x), 5) for x in c_chk], "check_n": int(chk.sum()), "extra": {k: round(v, 5) for k, v in extra.items()},
                "note": "Correlazioni dell'espulsione (punteggio normale da PIT randomizzata della probabilita' del modello delle espulsioni) con le 12 variabili, stimate sulle sole stagioni 2019/20-2021/22; "
                        "check_2022_2025 = stesse correlazioni sull'held-out (solo descrittivo, non usato). La matrice 12x12 'corr' non cambia. backtest/fit_mycombo_red.py"}
    json.dump(C, open(OUT, "w", encoding="utf-8"), indent=1)
    open(OUT, "a").write("\n")
    names = MC.VARS
    print("n stima", int(est.sum()), "tasso sì", round(float(y[ok][est].mean()), 4), "p medio", round(float(p[ok][est].mean()), 4))
    for nme, a, b in zip(names, c, c_chk):
        print(f"  {nme:10s} stima {a:+.3f}   held-out {b:+.3f}")
    print("extra", extra, "sd residua", round(cc["red_sd"], 4), "autovalore minimo 13x13", round(float(ev.min()), 4))


if __name__ == "__main__":
    main()
