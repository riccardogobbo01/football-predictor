# Round 14b — parate con tiri in porta condizionati ai gol (solo backtest)

**La produzione non si tocca**: nessun file di `predictions/`, `scripts/`, `models/`, `docs/`. Protocollo scritto il 30/11/2026 PRIMA di qualsiasi risultato. Decisioni dell'utente alla chiusura del Round 14 parte 1: la correzione minima M (`sot ← max(sot, gol)`) non entra (il controllo sulle frequenze di 0/1/2 parate falliva); le espulsioni (C2) entrano nel prossimo rilascio; le parate entrano solo se questo round va bene.

Regole di sempre: verdetto **solo sull'held-out 2022/23-2025/26** (2026/27, dati fino al 1/11, descrittivo); IC 95 % con bootstrap a blocchi per settimana ISO (`C3.ci_block`, 2000 ricampionamenti); Δ = riferimento − candidata (positivo = la candidata migliora). Stesse partite, stessi scenari (seme = indice di riga, 5.000 scenari per partita per le parate), stessa baseline (NB lega-stagione), stessa definizione delle parate (`sot − gol` della squadra avversaria, troncate a 0) e stessa lisciatura del Round 14 (`p_k = (n_k + 10·q_k)/(5000 + 10)`, q = baseline). Non si cambia nulla del resto dello scenario: i gol restano quelli della matrice di Dixon-Coles, la copula e le altre statistiche restano di produzione.

## Idea
Nella produzione i tiri in porta di ogni squadra sono estratti dalla marginale Binomiale Negativa (NB, media e dispersione di produzione) tramite il quantile della copula `u`, senza alcun vincolo con i gol dello scenario (nel 2,2-2,7 % degli scenari per squadra i gol superano i tiri in porta). Qui i tiri in porta mantengono la marginale di produzione ma si **estraggono condizionati a `sot ≥ gol`** dello scenario, usando il rango della copula.

## Candidate (elenco chiuso)
Per ogni squadra c, con F = CDF della NB di produzione dei tiri in porta di c (media m, dispersione α come in produzione, valori 0…35), `g` = gol dello scenario della stessa squadra e `u` = quantile della copula (identico a quello di produzione per lo stesso scenario):
- **T1 — troncamento condizionato puro:** `u' = F(g − 1) + u · (1 − F(g − 1))` (con F(−1) = 0), `sot = F⁻¹(u')`, tetto 35. Il rango della copula si conserva (monotono in u); non si riscala la media dopo.
- **T2 — troncamento più ricalibrazione della media:** come T1 ma con una media della NB ricalibrata `m' ≤ m`, **per partita e per squadra**, tale che la media (sugli scenari) dei tiri in porta di T1(m') coincida con la media dei tiri in porta di produzione (non condizionati) **sugli stessi scenari** (numeri casuali comuni: così non c'è rumore di campionamento); `m'` si trova per bisezione su [0,3·m; m] con 14 iterazioni; α invariata. T2 si usa solo come candidata (elenco chiuso), non è condizionata alla misura sulla marginale di T1: si riporta comunque di quanto T1 sposta la marginale (media e linee).
In tutte le candidate e in M `tiri ← max(tiri, sot)` (coerenza tiri ≥ tiri in porta; non tocca le parate). Parate della casa = `sot_ospite − gol_ospite`; parate dell'ospite = `sot_casa − gol_casa`: ≥ 0 per costruzione.
**Confronti:** M (correzione minima, round 14), S (variante strutturale del round 14, dalla cache degli scenari) e la produzione senza correzione (per le linee dei tiri in porta e le combo).

## Soglie (tutte da superare, tutte sull'held-out; le stesse del round 14)
1. **Frequenze di 0, 1 e 2 parate per squadra** (insieme di casa e ospite): scarto previsto − osservato; *fallisce* se per almeno un k |scarto| > 1 punto con IC 95 % che esclude lo zero (regola del round 14). Si riporta anche l'esito più severo (IC interamente in ±1 punto).
2. **Linee dei tiri in porta di produzione** (squadra casa e ospite 2,5-6,5; totali 7,5-10,5): P(Over) della candidata contro P(Over) di produzione senza correzione: |spostamento| ≤ 1 punto per ognuna delle 14 linee.
3. **Log-loss delle parate non peggiore di M**: Δ_M = log-loss(M) − log-loss(candidata) con IC 95 %; *fallisce* se Δ_M < 0 con IC interamente sotto lo zero. Si riporta anche contro la baseline e contro S.
4. **Calibrazione delle linee delle parate 1,5 / 2,5 / 3,5 / 4,5**: |previsto − osservato| ≤ 1 punto per ciascuna delle quattro linee (stima puntuale; si riporta l'IC).
5. **Combo (MyCombo) non peggiorano.** Riferimento: 21.243 combo held-out della produzione, probabilità prevista media 36,7 % contro 36,9 % osservata (scarto +0,2 punti). Le combo si ricalcolano con la candidata con l'algoritmo di produzione (20.000 scenari, 12.000 candidate, stesse regole di generazione); per **limiti di tempo** (una stagione di 1.752 partite richiede ~15 minuti per variante) si usa un **sottocampione deterministico: una partita ogni 4 delle righe valide di ciascuna stagione 2022/23-2025/26** (circa 1.770 partite, circa 5.300 combo), confrontando la produzione (dalla cache del round MyCombo, stesse partite) con M, T1 e T2 sugli stessi incontri. La soglia: per tutte le combo e per le sole combo che contengono almeno una giocata sui tiri in porta, **|scarto previsto − osservato| ≤ 1 punto** e scarto della candidata che non si discosta da quello della produzione sullo stesso sottocampione di più di 0,5 punti. Si riportano anche la probabilità prevista media e la frequenza reale per numero di giocate e il confronto con la probabilità sotto indipendenza.

## Verdetto (solo sull'held-out)
- **entra (T1 o T2)**: una candidata supera **tutte e cinque** le soglie; se le superano entrambe si sceglie T1 (la più semplice), salvo che T2 sia migliore di T1 sul log-loss con IC che esclude lo zero;
- **stima indicativa**: nessuna le supera tutte ma la migliore (a) batte la baseline sul log-loss con IC che esclude lo zero, (b) supera le soglie 2, 3 e 5, e (c) fallisce le soglie 1 o 4 di non più di 0,5 punti oltre il limite (cioè |scarto| ≤ 1,5);
- **non entra**: tutti gli altri casi.
Nessuna soglia, definizione o candidata viene toccata dopo aver visto i dati.

## Limiti dichiarati prima
- Le parate di football-data restano sottostimate di 1 nelle partite con autogol (non separabili; si corregge con Understat).
- Le combo sono valutate su un sottocampione 1/4 (confronto appaiato con la produzione sulle stesse partite), non sulle 21.243 complete; la riproduzione dell'intero set richiederebbe circa 3 ore per variante.
- T2 uguaglia la **media** dei tiri in porta di produzione, non l'intera marginale: la forma può differire (si misura con le linee, soglia 2).
- La validazione 2019/20-2021/22 non è valutabile fuori campione (la matrice di correlazione esiste dal 2019/20), come nel round 14.

## Esecuzione
`backtest/run_round14b.py` (modi `SAVES <stagione>`, `COMBOS <stagione> <variante>`, `REPORT`), rapporto `backtest/results_round14b.md`.
