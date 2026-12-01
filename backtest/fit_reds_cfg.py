"""Stima delle costanti del modello delle espulsioni (predictions/reds.py): β dei gialli attesi e medie G dei gialli attesi per lega, sulle stagioni 2016/17 … ultima completa.
Usa gli input del round 14 (backtest/run_round14.py PREP → backtest/round14_parts/_cache/inputs.pkl: partite, HR/AR, gialli attesi di produzione).
  python -I -X utf8 backtest/fit_reds_cfg.py            # scrive models/reds.json (stagione corrente = 2026: stima su 2016/17-2025/26)
Anche come libreria: cfg_for_season(results, ey, s) → costanti per una stagione di test s (stima sulle stagioni < s), per la rivalidazione."""
import json
import os
import pickle
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO_ROOT)
import numpy as np
import pandas as pd

from predictions import reds as RD

H_WEEKS, K_LEVEL = 52, 400
OUT = os.path.join(REPO_ROOT, "models", "reds.json")
INPUTS = os.path.join(REPO_ROOT, "backtest", "round14_parts", "_cache", "inputs.pkl")


def results_frame(D) -> pd.DataFrame:
    return pd.DataFrame({"Division": D["lg"], "date": pd.to_datetime(D["date"]), "season": D["season"], "HR": D["HR"], "AR": D["AR"]})


def cfg_for_season(results: pd.DataFrame, ey: np.ndarray, season: int) -> dict:
    """β e G stimati sulle stagioni FIRST_SEASON … season − 1 (come il round 14: ristimati a ogni stagione di test)."""
    m0 = RD.RedsModel(results, {"H": H_WEEKS, "k": K_LEVEL, "beta": 0.0, "G": {}})
    tr = np.where((results["season"].to_numpy() >= RD.FIRST_SEASON) & (results["season"].to_numpy() < season) & results["HR"].notna().to_numpy() & results["AR"].notna().to_numpy() & np.isfinite(ey))[0]
    lam, keep = [], []
    for i in tr:
        r = results.iloc[i]
        b = m0.lam0(r["Division"], r["date"], int(r["season"]))
        if b is None:
            continue
        lam.append(b)
        keep.append(i)
    keep = np.array(keep)
    if len(keep) < 2000:
        return {"H": H_WEEKS, "k": K_LEVEL, "beta": 0.0, "G": {}, "n_fit": int(len(keep))}
    lam = np.array(lam)
    lg = results["Division"].to_numpy()[keep]
    G = pd.Series(ey[keep]).groupby(lg).mean()
    x = np.log(ey[keep] / pd.Series(lg).map(G).to_numpy(float))
    HR, AR = results["HR"].to_numpy(float)[keep], results["AR"].to_numpy(float)[keep]
    beta = RD.fit_beta(np.concatenate([x, x]), np.concatenate([lam[:, 0], lam[:, 1]]), np.concatenate([HR, AR]))
    return {"H": H_WEEKS, "k": K_LEVEL, "beta": round(float(beta), 5), "G": {k: round(float(v), 5) for k, v in G.items()}, "n_fit": int(len(keep)), "fit_seasons": [RD.FIRST_SEASON, int(season) - 1]}


def main():
    D = pickle.load(open(INPUTS, "rb"))
    res = results_frame(D)
    ey = D["eyh"] + D["eya"]
    cur = int(res["season"].max())
    cfg = cfg_for_season(res, ey, cur)
    cfg.update(version="s7-parate-rossi", note="Costanti del modello delle espulsioni C2 (round 14): β = esponente dei gialli attesi (Poisson con offset, un coefficiente); G = media dei gialli attesi di produzione per lega nel campione di stima. "
                                                "Livello (H, k) e prior (tre stagioni complete) si ricalcolano dai CSV; nessun effetto arbitro. Rigenerare con backtest/fit_reds_cfg.py dopo `run_round14.py PREP`.",
               first_season=RD.FIRST_SEASON, prior_back=RD.PRIOR_BACK, min_prior_n=RD.MIN_PRIOR_N, asof=str(pd.to_datetime(D["date"]).max().date()))
    json.dump(cfg, open(OUT, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    open(OUT, "a").write("\n")
    print("scritto", OUT, {k: cfg[k] for k in ("beta", "G", "n_fit", "fit_seasons")})


if __name__ == "__main__":
    main()
