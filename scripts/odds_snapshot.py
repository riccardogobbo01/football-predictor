#!/usr/bin/env python3
"""Giro leggero delle quote di cartellini e corner (The Odds API) vicino al calcio d'inizio: legge le partite dalle previsioni gia' pubblicate (docs/predictions.json, aggiornato dal giro
giornaliero), considera solo quelle con calcio d'inizio tra 30 e 150 minuti da ora e non ancora lette, e aggiunge le righe a docs/odds_secondary.csv (snapshot_type = near).
Un giro senza partite nella finestra non fa NESSUNA chiamata di rete. Completa anche real_total delle partite giocate (da docs/history.csv). Priorita' ai crediti: da 400 usati solo Serie A,
Premier League e Bundesliga; da 450 stop (vedi predictions/odds_secondary.py).
Avviato da .github/workflows/odds.yml (workflow_dispatch, di norma da cron-job.org ogni ora alle hh:45). Esce sempre con 0; in locale usare ODDS_API_DISABLED=1.

  python scripts/odds_snapshot.py [--now 'AAAA-MM-GG HH:MM']   (--now solo per prove: ora UTC simulata)"""
import argparse
import json
import logging
import os
import sys
from datetime import datetime, timezone

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO_ROOT)
os.chdir(REPO_ROOT)

import pandas as pd

from predictions import monitor, odds_secondary

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("odds_snapshot")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--now")
    ap.add_argument("--docs", default="docs")
    a = ap.parse_args(argv)
    now = datetime.strptime(a.now, "%Y-%m-%d %H:%M").replace(tzinfo=timezone.utc) if a.now else datetime.now(timezone.utc)
    try:
        with open(os.path.join(a.docs, "predictions.json"), encoding="utf-8") as fh:
            all_data = json.load(fh)["leagues"]
        history = monitor.load_history(os.path.join(a.docs, "history.csv"))
        st = odds_secondary.run(all_data, history, pd.Timestamp(now.date()), a.docs, log, now=now, mode="near")
        print(json.dumps({k: st.get(k) for k in ("at", "mode", "enabled", "reason", "due", "calls", "recorded", "no_data", "credits_spent", "used", "remaining", "priority_skipped", "budget_stop")}, ensure_ascii=False))
    except Exception as e:                           # mai un errore verso il workflow: al massimo un giro senza dati
        log.warning("Giro delle quote interrotto (%s: %s)", type(e).__name__, str(e)[:150])
    return 0


if __name__ == "__main__":
    sys.exit(main())
