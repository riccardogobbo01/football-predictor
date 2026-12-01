"""Rivalidazione del rilascio s7 (parate T2 + espulsioni C2) con il CODICE DI PRODUZIONE. Protocollo: backtest/release_s7_parts/protocollo.md (scritto prima dei risultati).
  python -I -X utf8 backtest/revalidate_release.py CONTROLS            # i 5 controlli del 14b (1-4) sulle parate dello scenario di produzione -> R_controls.md
  python -I -X utf8 backtest/revalidate_release.py REDS                # calibrazione dell'espulsione da sola -> R_reds.md
  python -I -X utf8 backtest/revalidate_release.py COMBOS <w> <n> [s]  # lavoratore w di n: lotti di 50 partite (riprendibile), si ferma dopo ~s secondi (default 500)
  python -I -X utf8 backtest/revalidate_release.py REPORT              # combo: tabelle e soglie di arresto -> R_combos.md"""
import json
import os
import pickle
import sys
import time

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO_ROOT)
import numpy as np
import pandas as pd

from backtest import fit_reds_cfg as F, round3_ctx as C3, run_mycombo as RM, run_round14b as B
from backtest.run_round14 import LGN, NB, ci, f3, md, pc
from predictions import mycombo as MC, reds as RD

PD = os.path.join(REPO_ROOT, "backtest", "release_s7_parts")
CACHE = os.path.join(PD, "_cache")
os.makedirs(CACHE, exist_ok=True)
HELD = (2022, 2023, 2024, 2025)
CHUNK = 50
N_SAVES = 5000


# ───────────────────────────── contesto ─────────────────────────────
def load_ctx():
    U = RM.get_universe()
    D = pickle.load(open(F.INPUTS, "rb"))
    res = F.results_frame(D)
    ey = D["eyh"] + D["eya"]
    fp = os.path.join(CACHE, "red_p.npy")
    if os.path.exists(fp):
        rp = np.load(fp)
    else:
        rp = np.full(len(res), np.nan)
        for s in (*HELD, 2026):
            m = RD.RedsModel(res, F.cfg_for_season(res, ey, s))
            for i in np.where((res["season"] == s).to_numpy())[0]:
                r = res.iloc[i]
                o = m.lambdas(r["Division"], r["date"], float(ey[i]), season=int(r["season"]))
                if o:
                    rp[i] = RD.p_red(o[0], o[1])
        np.save(fp, rp)
    C = json.load(open(os.path.join(REPO_ROOT, "models", "mycombo_corr.json"), encoding="utf-8"))
    return U, D, rp, C


def cc_for(U, C, season):
    return MC.prepare_corr(RM.corr_matrix(U, season)[0], C["red"])


def params(U, i, season, rp):
    p = {"mu": U["mu"][i], "nu": U["nu"][i], "rho": U["rho"][i], "share": U["share"][season].get(U["lg"][i], 0.44), "stats": {s: tuple(float(x[i]) for x in U["stats"][s]) for s in MC.STATS}}
    if np.isfinite(rp[i]):
        p["red"] = float(rp[i])
    return p


def actual(U, D, i):
    a = {"hg": U["hg"][i], "ag": U["ag"][i], "hth": U["hth"][i], "ath": U["ath"][i]}
    for s in MC.STATS:
        a[f"{s}_c"], a[f"{s}_o"] = U["act"][s][0][i], U["act"][s][1][i]
    a["par_c"], a["par_o"] = max(U["act"]["sot"][1][i] - U["ag"][i], 0.0), max(U["act"]["sot"][0][i] - U["hg"][i], 0.0)
    a["rosso"] = D["HR"][i] + D["AR"][i]
    return a


# ───────────────────────────── combo: un lotto ─────────────────────────────
def par_specs(sim):
    sp = []
    for side in ("c", "o"):
        for L in MC._lines(float(sim[f"par_{side}"].mean())):
            sp += [("team", "par", side, "over", L), ("team", "par", side, "under", L)]
    return sp


def one_run(sim, specs, act, seed, meta, run, must=None, mink=None, maxk=None, ncand=None):
    saved = (MC.MIN_LEGS, MC.MAX_LEGS)
    if mink is not None:
        MC.MIN_LEGS, MC.MAX_LEGS = mink, maxk
    try:
        gen = MC.generate(sim, specs, seed=seed, n_cand=ncand, must_family=must)
    finally:
        MC.MIN_LEGS, MC.MAX_LEGS = saved
    hits = [bool(MC.eval_spec(sp, act)) for sp in specs]
    out = []
    for c in gen["combos"]:
        out.append(meta + (run, c["k"], [MC.family(specs[j]) for j in c["legs"]], c["p"], c["p_indep"], all(hits[j] for j in c["legs"])))
    return out


def run_chunk(U, D, rp, C, season, ch):
    fp = os.path.join(CACHE, f"combos_{season}_{ch:03d}.pkl")
    if os.path.exists(fp):
        return False
    cc = cc_for(U, C, season)
    rows = np.where(U["ok"] & (U["season"] == season))[0][ch * CHUNK:(ch + 1) * CHUNK]
    out = []
    t0 = time.time()
    for i in rows:
        p = params(U, i, season, rp)
        act = actual(U, D, i)
        sim = MC.simulate(p, cc, MC.N_SIM, int(i))
        base = MC.catalog(p)
        meta = (int(i), season, U["lg"][i], U["week"][i])
        seed = int(i)
        out += one_run(sim, base, act, seed, meta, "prop")
        out += one_run(sim, base, act, seed, meta, "k2", mink=2, maxk=2, ncand={2: 1000})
        out += one_run(sim, base, act, seed, meta, "k6", mink=6, maxk=6, ncand={6: 8000})
        sp = base + par_specs(sim)
        out += one_run(sim, sp, act, seed, meta, "par", must="par_c" if i % 2 == 0 else "par_o")
        if "rosso" in sim and np.isfinite(act["rosso"]):
            out += one_run(sim, base + [("red", True), ("red", False)], act, seed, meta, "red", must="red")
    df = pd.DataFrame(out, columns=["row", "season", "lg", "week", "run", "k", "fams", "p", "p_indep", "hit"])
    pickle.dump(df, open(fp, "wb"))
    print(f"  lotto {season}-{ch:03d}: {len(rows)} partite, {len(df)} combo, {time.time() - t0:.0f}s", flush=True)
    return True


def worker(w, n, max_s):
    t0 = time.time()
    U, D, rp, C = load_ctx()
    tasks = []
    for s in HELD:
        nrows = int((U["ok"] & (U["season"] == s)).sum())
        tasks += [(s, c) for c in range((nrows + CHUNK - 1) // CHUNK)]
    mine = [t for k, t in enumerate(tasks) if k % n == w]
    done = 0
    for s, c in mine:
        if time.time() - t0 + 170 > max_s:
            break
        done += run_chunk(U, D, rp, C, s, c)
    left = sum(1 for s, c in mine if not os.path.exists(os.path.join(CACHE, f"combos_{s}_{c:03d}.pkl")))
    print(f"lavoratore {w}/{n}: {done} lotti fatti, {left} ancora da fare ({time.time() - t0:.0f}s)")


# ───────────────────────────── controlli del 14b con il codice di produzione ─────────────────────────────
def controls():
    t0 = time.time()
    U, D, rp, C = load_ctx()
    for s in (*HELD, 2026):
        cc = cc_for(U, C, s)
        rows = np.where(U["ok"] & (U["season"] == s))[0]
        old = pickle.load(open(os.path.join(B.CACHE, f"saves_{s}.pkl"), "rb"))
        assert (old["rows"] == rows).all()
        pm = np.zeros((len(rows), 2, B.KS + 1), np.float32)
        lines = np.zeros((len(rows), 2 * len(B.TEAM_LINES) + len(B.TOT_LINES)))
        means = np.zeros((len(rows), 2))
        ratio = np.zeros((len(rows), 2))
        for r, i in enumerate(rows):
            p = params(U, i, s, rp)
            info = {}
            sim = MC.simulate(p, cc, N_SAVES, int(i), info=info)
            sc, so = sim["sot_c"].astype(int), sim["sot_o"].astype(int)
            pm[r, 0] = np.bincount(np.clip(sim["par_c"], 0, B.KS), minlength=B.KS + 1) / N_SAVES
            pm[r, 1] = np.bincount(np.clip(sim["par_o"], 0, B.KS), minlength=B.KS + 1) / N_SAVES
            tot = sc + so
            lines[r] = [*(float((sc > L).mean()) for L in B.TEAM_LINES), *(float((so > L).mean()) for L in B.TEAM_LINES), *(float((tot > L).mean()) for L in B.TOT_LINES)]
            means[r] = (sc.mean(), so.mean())
            ratio[r] = (info["t2_ratio_c"], info["t2_ratio_o"])
        oldm = pickle.load(open(os.path.join(B.CACHE, f"saves_{s}.pkl"), "rb"))
        pickle.dump(dict(rows=rows, pm={"T1": pm, "T2": pm}, lines={"T1": lines, "T2": lines}, ratio=ratio,
                         means={"raw": oldm["means"]["raw"], "M": oldm["means"]["M"], "T1": means, "T2": means}), open(os.path.join(CACHE, f"saves_{s}.pkl"), "wb"))
        print(f"  controlli {s}: {len(rows)} partite ({time.time() - t0:.0f}s)", flush=True)
    # il rapporto del 14b usa la cache di round14b; qui si ripunta cache e uscita al rilascio
    B.CACHE, B.P14B = CACHE, PD
    B.report()
    print("scritto", os.path.join(PD, "R14b.md"))


# ───────────────────────────── espulsione da sola ─────────────────────────────
def reds_report():
    U, D, rp, C = load_ctx()
    ok = U["ok"] & np.isfinite(rp) & np.isfinite(D["HR"]) & np.isfinite(D["AR"])
    y = ((D["HR"] + D["AR"]) >= 1).astype(float)
    season, lg, week = U["season"], U["lg"], U["week"]
    held = ok & np.isin(season, HELD)
    cur = ok & (season == 2026)
    L = ["## C. Espulsione da sola (probabilità del modello C2 contro frequenza osservata)", ""]

    def row(nm, m):
        g = C3.ci_block((rp - y)[m], week[m], n_boot=NB)
        return [nm, int(m.sum()), pc(rp[m].mean(), 2), pc(y[m].mean(), 2), f"{100 * g[0]:+.2f} [{100 * g[1]:+.2f}; {100 * g[2]:+.2f}]", g]

    rows = [row("Totale held-out", held)]
    for l_, nm in LGN.items():
        rows.append(row(nm, held & (lg == l_)))
    for s in HELD:
        rows.append(row(f"{s}/{str(s + 1)[2:]}", held & (season == s)))
    rows.append(row("2026/27 (descrittivo)", cur))
    L += md([r[:5] for r in rows], ["gruppo", "N", "previsto", "osservato", "scarto (punti) [IC 95%]"]) + [""]
    tot = rows[0][5][0]
    lg_gaps = {nm: r[5][0] for nm, r in zip(LGN.values(), rows[1:6])}
    ok_tot = abs(tot) <= 0.01
    ok_lg = all(abs(v) <= 0.025 for v in lg_gaps.values())
    idx = np.where(held)[0]
    o = idx[np.argsort(rp[idx], kind="stable")]
    dec = [(rp[b].mean(), y[b].mean(), len(b)) for b in np.array_split(o, 10)]
    L += ["Calibrazione per decili (held-out):", ""] + md([[i + 1, pc(a, 1), pc(b, 1), c] for i, (a, b, c) in enumerate(dec)], ["decile", "previsto", "osservato", "n"]) + [""]
    # coerenza della simulazione: frequenza dell'evento negli scenari contro la probabilita' del modello
    cc = cc_for(U, C, 2023)
    rows_s = np.where(held)[0][::14][:500]
    diffs = []
    for i in rows_s:
        sim = MC.simulate(params(U, i, int(season[i]), rp), cc, 20000, int(i))
        diffs.append(sim["rosso"].mean() - rp[i])
    L += [f"Coerenza dello scenario: su {len(rows_s)} partite la frequenza dell'espulsione negli scenari (20.000) meno la probabilità del modello ha media {100 * np.mean(diffs):+.3f} punti e scarto massimo {100 * np.max(np.abs(diffs)):.2f} punti.", ""]
    L += [f"**Soglie:** totale entro 1 punto → {'superata' if ok_tot else 'FALLITA'} ({100 * tot:+.2f}); ogni lega entro 2,5 punti → {'superata' if ok_lg else 'FALLITA'} (massimo {100 * max(abs(v) for v in lg_gaps.values()):.2f}).", ""]
    open(os.path.join(PD, "R_reds.md"), "w", encoding="utf-8").write("\n".join(L))
    json.dump({"ok_total": bool(ok_tot), "ok_leagues": bool(ok_lg), "total": float(tot), "leagues": {k: float(v) for k, v in lg_gaps.items()}}, open(os.path.join(CACHE, "reds_summary.json"), "w"), indent=1)
    print("\n".join(L[:14]))
    print("totale", round(100 * tot, 2), "leghe", {k: round(100 * v, 2) for k, v in lg_gaps.items()}, "->", ok_tot and ok_lg)


# ───────────────────────────── combo: rapporto e soglie ─────────────────────────────
def combos_report():
    files = sorted(f for f in os.listdir(CACHE) if f.startswith("combos_") and f.endswith(".pkl"))
    df = pd.concat([pickle.load(open(os.path.join(CACHE, f), "rb")) for f in files], ignore_index=True)
    U = RM.get_universe()
    nm_total = int(sum((U["ok"] & (U["season"] == s)).sum() for s in HELD))
    n_matches = df.row.nunique()
    L = ["## B. Combo held-out (algoritmo di produzione, 20.000 scenari per partita)", "",
         f"Lotti completati: {len(files)} (partite coperte dalle combo proposte: {df[df.run == 'prop'].row.nunique()} su {nm_total}).", ""]
    df["gap"] = df.p - df.hit.astype(float)
    wk = df.week.to_numpy()

    def grp(mask):
        x = df[mask]
        if not len(x):
            return None
        g = C3.ci_block(x.gap.to_numpy(), x.week.to_numpy(), n_boot=NB)
        return dict(n=int(len(x)), p=float(x.p.mean()), hit=float(x.hit.mean()), g=g, indep=float(x.p_indep.mean()))

    def fam_has(prefix):
        return df.fams.apply(lambda f: any(z.startswith(prefix) for z in f)).to_numpy()

    prop = (df.run == "prop").to_numpy()
    rows, summary = [], {}

    def add(label, mask, thr, key, thr_kind="1.5"):
        r = grp(mask)
        if r is None:
            rows.append([label, 0, "", "", "", ""])
            summary[key] = dict(n=0, ok=False, note="nessuna combo")
            return
        gap = r["g"][0]
        lo, hi = r["g"][1], r["g"][2]
        if thr_kind == "abs":
            ok = abs(gap) <= thr
        else:
            ok = abs(gap) <= thr or (r["n"] < 2000 and lo <= 0 <= hi)
        rows.append([label, r["n"], pc(r["p"], 1), pc(r["hit"], 1), f"{100 * gap:+.2f} [{100 * lo:+.2f}; {100 * hi:+.2f}]", "sì" if ok else "**NO**"])
        summary[key] = dict(n=r["n"], p=r["p"], hit=r["hit"], gap=float(gap), ci=[float(lo), float(hi)], ok=bool(ok))

    add("a) complessiva (combo proposte, 3-5 giocate)", prop, 0.01, "a", "abs")
    for k in (2, 3, 4, 5, 6):
        run = {2: "k2", 6: "k6"}.get(k, "prop")
        m = (df.run == run).to_numpy() & (df.k == k).to_numpy()
        add(f"b) {k} giocate" + (" (generazione aggiuntiva)" if k in (2, 6) else " (proposte)"), m, 0.01 if k == 4 else 0.015, f"b{k}", "abs" if k == 4 else "1.5")
    add("c) con tiri in porta (proposte)", prop & fam_has("sot"), 0.015, "c")
    add("d) con parate (generate con parate imposte)", (df.run == "par").to_numpy() & fam_has("par"), 0.015, "d")
    add("e) con espulsione (generate con espulsione imposta)", (df.run == "red").to_numpy() & fam_has("red"), 0.015, "e")
    L += md(rows, ["gruppo", "N combo", "previsto", "osservato", "scarto (punti) [IC 95%]", "entro soglia"]) + [""]
    # dettagli per k dentro d) ed e) e per lega
    det = []
    for lab, run, pre in (("parate", "par", "par"), ("espulsione", "red", "red")):
        for k in (3, 4, 5):
            m = (df.run == run).to_numpy() & fam_has(pre) & (df.k == k).to_numpy()
            r = grp(m)
            if r:
                det.append([lab, k, r["n"], pc(r["p"], 1), pc(r["hit"], 1), f"{100 * r['g'][0]:+.2f} [{100 * r['g'][1]:+.2f}; {100 * r['g'][2]:+.2f}]"])
    L += ["Dettaglio per numero di giocate nei gruppi d) ed e) (descrittivo):", ""] + md(det, ["gruppo", "giocate", "N", "previsto", "osservato", "scarto (punti) [IC]"]) + [""]
    det = []
    for lg_, nm in LGN.items():
        r = grp(prop & (df.lg == lg_).to_numpy())
        if r:
            det.append([nm, r["n"], pc(r["p"], 1), pc(r["hit"], 1), f"{100 * r['g'][0]:+.2f} [{100 * r['g'][1]:+.2f}; {100 * r['g'][2]:+.2f}]"])
    L += ["Per lega, combo proposte (descrittivo):", ""] + md(det, ["lega", "N", "previsto", "osservato", "scarto [IC]"]) + [""]
    det = []
    for s in HELD:
        r = grp(prop & (df.season == s).to_numpy())
        if r:
            det.append([f"{s}/{str(s + 1)[2:]}", r["n"], pc(r["p"], 1), pc(r["hit"], 1), f"{100 * r['g'][0]:+.2f} [{100 * r['g'][1]:+.2f}; {100 * r['g'][2]:+.2f}]"])
    L += ["Per stagione, combo proposte (descrittivo):", ""] + md(det, ["stagione", "N", "previsto", "osservato", "scarto [IC]"]) + [""]
    L += [f"Probabilità sotto indipendenza delle combo proposte: {pc(df[prop].p_indep.mean(), 1)} (riferimento della produzione precedente: 25,7 %). Riferimento della validazione precedente su 21.243 combo: previsto 36,7 %, osservato 36,9 %.", ""]
    summary["all_ok"] = bool(all(v.get("ok") for k, v in summary.items() if isinstance(v, dict) and "ok" in v))
    open(os.path.join(PD, "R_combos.md"), "w", encoding="utf-8").write("\n".join(L))
    json.dump(summary, open(os.path.join(CACHE, "combos_summary.json"), "w"), indent=1)
    print("\n".join(L[:30]))
    print("tutte le soglie dei combo:", summary["all_ok"])


# ───────────────────────────── supplemento (fuori protocollo): 6 giocate con quota equa piu' ampia ─────────────────────────────
def k6wide_chunk(U, D, rp, C, season, ch):
    fp = os.path.join(CACHE, f"k6w_{season}_{ch:03d}.pkl")
    if os.path.exists(fp):
        return False
    cc = cc_for(U, C, season)
    rows = np.where(U["ok"] & (U["season"] == season))[0][ch * CHUNK:(ch + 1) * CHUNK]
    out = []
    saved = (MC.ODDS_MIN, MC.ODDS_MAX)
    MC.ODDS_MIN, MC.ODDS_MAX = 2.0, 12.0
    try:
        for i in rows:
            p = params(U, i, season, rp)
            act = actual(U, D, i)
            sim = MC.simulate(p, cc, MC.N_SIM, int(i))
            base = MC.catalog(p)
            meta = (int(i), season, U["lg"][i], U["week"][i])
            out += one_run(sim, base + par_specs(sim) + [("red", True), ("red", False)] if np.isfinite(act["rosso"]) and "rosso" in sim else base + par_specs(sim), act, int(i), meta, "k6w", mink=6, maxk=6, ncand={6: 8000})
    finally:
        MC.ODDS_MIN, MC.ODDS_MAX = saved
    pickle.dump(pd.DataFrame(out, columns=["row", "season", "lg", "week", "run", "k", "fams", "p", "p_indep", "hit"]), open(fp, "wb"))
    return True


def k6wide_worker(w, n, max_s):
    t0 = time.time()
    U, D, rp, C = load_ctx()
    tasks = []
    for s in HELD:
        tasks += [(s, c) for c in range((int((U["ok"] & (U["season"] == s)).sum()) + CHUNK - 1) // CHUNK)]
    for k, (s, c) in enumerate(tasks):
        if k % n == w:
            if time.time() - t0 + 60 > max_s:
                break
            k6wide_chunk(U, D, rp, C, s, c)
    print(f"k6w {w}/{n}: {sum(1 for s, c in tasks if os.path.exists(os.path.join(CACHE, f'k6w_{s}_{c:03d}.pkl')))}/{len(tasks)} lotti presenti ({time.time() - t0:.0f}s)")


def k6wide_report():
    files = sorted(f for f in os.listdir(CACHE) if f.startswith("k6w_") and f.endswith(".pkl"))
    df = pd.concat([pickle.load(open(os.path.join(CACHE, f), "rb")) for f in files], ignore_index=True)
    df["gap"] = df.p - df.hit.astype(float)
    g = C3.ci_block(df.gap.to_numpy(), df.week.to_numpy(), n_boot=NB)
    L = ["## Supplemento (FUORI protocollo, definito dopo aver visto il risultato): 6 giocate con quota equa 2,0-12,0", "",
         "Con la quota equa 2,0-3,0 del protocollo, 6 giocate di famiglie diverse non danno praticamente mai una combo valida (2 combo su 7.081 partite): il gruppo b) 6 giocate non e' misurabile cosi'. "
         "Qui lo stesso algoritmo con quota equa tra 2,0 e 12,0 (probabilità congiunta 8-50 %), catalogo di produzione piu' giocate nuove, 3 combo per partita.", ""]
    L += md([[len(df), pc(df.p.mean(), 1), pc(df.hit.mean(), 1), f"{100 * g[0]:+.2f} [{100 * g[1]:+.2f}; {100 * g[2]:+.2f}]"]], ["N combo", "previsto", "osservato", "scarto (punti) [IC 95%]"]) + [""]
    for lab, pre in (("con parate", "par"), ("con espulsione", "red")):
        m = df.fams.apply(lambda f: any(z.startswith(pre) for z in f)).to_numpy()
        if m.sum():
            x = df[m]
            gg = C3.ci_block(x.gap.to_numpy(), x.week.to_numpy(), n_boot=NB)
            L += [f"- {lab}: N {int(m.sum())}, previsto {pc(x.p.mean(), 1)}, osservato {pc(x.hit.mean(), 1)}, scarto {100 * gg[0]:+.2f} [{100 * gg[1]:+.2f}; {100 * gg[2]:+.2f}]"]
    open(os.path.join(PD, "R_k6wide.md"), "w", encoding="utf-8").write("\n".join(L))
    print("\n".join(L))


if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "CONTROLS":
        controls()
    elif mode == "REDS":
        reds_report()
    elif mode == "K6W":
        k6wide_worker(int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]) if len(sys.argv) > 4 else 500)
    elif mode == "K6WREPORT":
        k6wide_report()
    elif mode == "COMBOS":
        worker(int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]) if len(sys.argv) > 4 else 500)
    else:
        combos_report()
