"""Espulsioni (STATS_VERSION s7-parate-rossi): probabilità di almeno un cartellino rosso nella partita. Modello C2 del round 14 (backtest/results_round14.md):

  λ_lato = λ_prior(lega, lato, stagione) × R_livello(lega, lato, giorno) × g^β       lato = casa, ospite
  P(almeno un rosso) = 1 − exp(−(λ_casa + λ_ospite))

  λ_prior  = rossi per squadra-partita (lato) della lega nelle tre stagioni COMPLETE precedenti (almeno 300 partite)
  R_livello = (Σ w·y + k·m̄) / (Σ w·μ + k·m̄) sulle partite precedenti della lega (stessa formula del livello delle statistiche, stats_v3.level_multiplier),
              μ = λ_prior della loro stagione, peso w = 0,5^(giorni / (7·H)); H = 52 settimane, k = 400 partite equivalenti
  g         = gialli attesi totali della partita (previsione di produzione, con arbitro e livello) / media dei gialli attesi della lega (G, nel campione di stima)
  β         = coefficiente di una Poisson con offset sui rossi (un solo parametro, nessuna intercetta), stimato sulle stagioni 2016/17 … ultima completa

Costanti stimate (β, G) in models/reds.json (backtest/fit_reds_cfg.py). Il livello e i prior si ricalcolano a ogni esecuzione dalle partite dei CSV di
football-data.co.uk (colonne HR/AR); le partite non ancora nel CSV non entrano (ritardo di qualche giorno su un livello con emivita di un anno: trascurabile).
Nessun effetto arbitro: nel backtest (round 14) non era distinguibile dal caso. Stima indicativa: evento raro, guadagno di 0,002 di log-loss sulla baseline."""
import json
import os

import numpy as np
import pandas as pd

from backtest import stats_v3

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CFG_PATH = os.path.join(REPO_ROOT, "models", "reds.json")
EPOCH = pd.Timestamp("2000-01-01")
FIRST_SEASON = 2016           # il livello usa le partite dal 2016/17 (prima non c'e' un prior su tre stagioni)
PRIOR_BACK = 3
MIN_PRIOR_N = 300


def load_cfg(path: str = CFG_PATH) -> dict | None:
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


def season_of(date) -> int:
    d = pd.Timestamp(date)
    return int(d.year if d.month >= 7 else d.year - 1)


class RedsModel:
    """results: DataFrame con Division, date, season, HR, AR (partite giocate); cfg: {"H", "k", "beta", "G": {lega: media gialli attesi}}."""

    def __init__(self, results: pd.DataFrame, cfg: dict):
        self.cfg = cfg
        self.H, self.k = float(cfg["H"]), float(cfg["k"])
        self.beta = float(cfg.get("beta", 0.0))
        self.G = dict(cfg.get("G", {}))
        r = results[results["HR"].notna() & results["AR"].notna()]
        agg = r.groupby(["Division", "season"]).agg(n=("HR", "size"), sh=("HR", "sum"), sa=("AR", "sum"))
        self._agg = {k_: (float(v.n), float(v.sh), float(v.sa)) for k_, v in agg.iterrows()}
        self._prior_cache = {}
        self.ledger = {}                                    # lega -> dict di array giornalieri {d, yh, mh, ya, ma, n}
        for div, g in r.groupby("Division"):
            rows = []
            for s, gs in g.groupby("season"):
                if s < FIRST_SEASON:
                    continue
                pr = self.prior(div, int(s))
                if pr is None:
                    continue
                rows.append(pd.DataFrame({"d": (gs["date"] - EPOCH).dt.days.astype(float), "yh": gs["HR"].astype(float), "ya": gs["AR"].astype(float), "mh": pr[0], "ma": pr[1], "n": 1.0}))
            if rows:
                a = pd.concat(rows).groupby("d")[["yh", "mh", "ya", "ma", "n"]].sum().reset_index().sort_values("d")
                self.ledger[div] = {c: a[c].to_numpy(float) for c in ("d", "yh", "mh", "ya", "ma", "n")}

    def prior(self, div: str, season: int):
        """(λ casa, λ ospite) per squadra-partita della lega nelle PRIOR_BACK stagioni complete precedenti; None se meno di MIN_PRIOR_N partite."""
        key = (div, season)
        if key not in self._prior_cache:
            n = sh = sa = 0.0
            for b in range(1, PRIOR_BACK + 1):
                v = self._agg.get((div, season - b))
                if v:
                    n, sh, sa = n + v[0], sh + v[1], sa + v[2]
            self._prior_cache[key] = (sh / n, sa / n) if n >= MIN_PRIOR_N else None
        return self._prior_cache[key]

    def lam0(self, div: str, date, season: int | None = None):
        """(λ casa, λ ospite) con prior e livello, senza il fattore dei gialli; None se manca il prior."""
        s = season if season is not None else season_of(date)
        pr = self.prior(div, s)
        if pr is None:
            return None
        L = self.ledger.get(div)
        day = (pd.Timestamp(date) - EPOCH).days
        if L is None:
            return pr
        rh = stats_v3.level_multiplier(L["d"], L["yh"], L["mh"], L["n"], day, self.H, self.k)
        ra = stats_v3.level_multiplier(L["d"], L["ya"], L["ma"], L["n"], day, self.H, self.k)
        return pr[0] * rh, pr[1] * ra

    def lambdas(self, div: str, date, yellows_total: float | None = None, season: int | None = None):
        """(λ casa, λ ospite, dettagli) della partita; None se non c'e' il prior. yellows_total = gialli attesi totali di produzione (None: g = 1)."""
        base = self.lam0(div, date, season)
        if base is None:
            return None
        g = 1.0
        G = self.G.get(div)
        if yellows_total is not None and G and np.isfinite(yellows_total) and yellows_total > 0:
            g = float((yellows_total / G) ** self.beta)
        return base[0] * g, base[1] * g, {"lam0": [round(base[0], 5), round(base[1], 5)], "g": round(g, 4)}


def p_red(lam_h: float, lam_a: float) -> float:
    return float(1.0 - np.exp(-(lam_h + lam_a)))


def p_red_side(lam: float) -> float:
    return float(1.0 - np.exp(-lam))


def fit_beta(x, lam0, y, iters: int = 30) -> float:
    """Poisson con offset log(lam0) e un solo coefficiente su x = ln(g), nessuna intercetta (Newton unidimensionale)."""
    b = 0.0
    for _ in range(iters):
        mu = lam0 * np.exp(b * x)
        g_ = float((x * (y - mu)).sum())
        h_ = float((x * x * mu).sum())
        if h_ <= 0:
            break
        step = g_ / h_
        b += step
        if abs(step) < 1e-9:
            break
    return float(b)
