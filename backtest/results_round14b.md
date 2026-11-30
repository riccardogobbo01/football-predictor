# Round 14b — parate con tiri in porta condizionati ai gol (solo backtest)

**La produzione non è stata toccata** (nessun file di `predictions/`, `scripts/`, `models/`, `docs/`). Protocollo scritto il 30/11/2026 prima dei risultati (in fondo). Rilancio, in quest'ordine: `python -I -X utf8 backtest/run_round14b.py SAVES <stagione>` (2022…2026), `COMBOS <stagione> <M|T1|T2>` (2022…2025), `REPORT`.

---

## Sintesi

| Domanda | Risposta |
|---|---|
| T1 (troncamento condizionato puro) | **Non passa.** Tiene sot ≥ gol ma sposta la marginale dei tiri in porta di +4,0 % (casa) e +4,9 % (ospite): le linee di produzione si spostano fino a +4,67 punti (soglia 1) e le linee delle parate risultano sovrastimate di 2,5-3,7 punti (soglia 4); 0 e 1 parata sono sottostimate di 1,4-1,6 punti (soglia 1 fallita). Supera solo log-loss e combo: 2 soglie su 5 |
| T2 (troncamento + ricalibrazione della media) | **Passa tutte e 5 le soglie.** La media NB ricalibrata vale circa 0,95 × la media di produzione (casa 0,953, ospite 0,942) e riporta la marginale a quella di produzione (+0,00 %) |
| Soglia 1 — frequenze di 0, 1, 2 parate | T2: scarti −0,17 [−0,59; +0,25], +0,17 [−0,54; +0,82], +0,25 [−0,38; +0,91] punti: **superata, anche nella versione severa** (IC interamente in ±1 punto). (M: +2,42, −1,48, −1,40) |
| Soglia 2 — linee dei tiri in porta di produzione | T2: spostamento massimo **0,22 punti** su 14 linee (M: 0,79; T1: 4,67; S: 5,10) → superata |
| Soglia 3 — log-loss non peggiore di M | T2: Δ_M **+0,0025 [+0,0001; +0,0049]** (meglio di M); contro la baseline +0,0333 [+0,0274; +0,0387]. T1: +0,0020 [−0,0003; +0,0042]. S resta migliore sul log-loss (1,9966 contro 1,9995) ma aveva fallito il controllo sui tiri in porta → superata |
| Soglia 4 — linee delle parate 1,5 / 2,5 / 3,5 / 4,5 | T2: scarti +0,00, −0,25, −0,39, −0,48 punti (massimo 0,48; IC tutti compatibili con zero) → superata. (M: massimo 1,12; T1: 3,73) |
| Soglia 5 — combo di MyCombo | Sottocampione di 1.771 partite (5.313 combo; una partita ogni 4): produzione −0,53 punti, **T2 −0,44 [−1,84; +0,95]** (previsto 36,6 % contro 37,1 % osservato); combo con tiri in porta: produzione −0,62, T2 −0,29. Scostamento dalla produzione ≤ 0,33 punti → superata |
| **Verdetto** | **ENTRA (T2).** Tutte e cinque le soglie sull'held-out; T1 non passa |

## Commento

**1. Perché T1 non basta e T2 sì.** Troncare la NB a sot ≥ gol, tenendo il rango della copula, elimina le parate negative ma sposta massa verso l'alto: i tiri in porta medi salgono del 4-5 % (la correzione minima M era a +0,6-0,8 %). Quel 4-5 % si vede ovunque: nelle linee dei tiri in porta di produzione, nelle linee delle parate (sovrastima di 2,5-3,7 punti) e nello zero (6,4 % previsto contro 7,75 % osservato). T2 toglie lo spostamento rimettendo la media al valore di produzione con una NB leggermente più bassa (≈ 0,95 × m): con la media riportata a casa la distribuzione condizionata coincide con quella osservata entro 0,5 punti su tutte le linee delle parate e entro 0,22 su quelle dei tiri in porta.

**2. Cosa si guadagna rispetto a M.** Rispetto alla correzione minima (che fallisce 0/1/2 parate e le linee 3,5 e 4,5) T2 ha un log-loss delle parate migliore (+0,0025 [+0,0001; +0,0049]) e il guadagno rispetto alla baseline lega-stagione sale da +0,0307 a +0,0333 [+0,0274; +0,0387]. Il guadagno rispetto a M è piccolo (l'IC tocca lo zero), ma M non è più il riferimento: la sua distorsione sulle linee basse era il motivo del no.

**3. Le combo non peggiorano.** Sul sottocampione appaiato il previsto medio è 36,6 % in tutte le varianti e lo scarto da osservato di T2 (−0,44) non si distingue da quello della produzione (−0,53) né da quello di M (−0,43); sulle sole combo con una giocata sui tiri in porta T2 (−0,29) è addirittura più vicino a zero della produzione (−0,62). La probabilità media sotto indipendenza delle combo proposte è 25,2 % per T2 contro 25,7 % della produzione (26,4 % contro 25,7 % sulle combo con tiri in porta): l'algoritmo sceglie combo leggermente diverse, senza effetti sulla calibrazione. Per numero di giocate T2 ha +1,00 punti sulle 4 giocate (1.281 combo; produzione +0,19) e −4,3 sulle 5 giocate (60 combo, non interpretabile): la soglia del prereg era su tutte le combo e su quelle con tiri in porta, e va riletta alla luce della segnalazione sulle 4 giocate.

**4. Cose che il report non prova.** (a) Le combo sono su 1/4 delle partite (il sottocampione ha scarto della produzione −0,53 contro +0,2 sulle 21.243 complete: rumore di campionamento, non un problema del round); il rilancio completo richiederebbe circa 3 ore per variante. (b) T2 è stata validata ricalibrando la media sul **campione dello stesso scenario** (numeri casuali comuni: media dei tiri in porta di produzione sugli stessi scenari). Nell'uso reale il bersaglio sarebbe la media analitica della NB di produzione (con il tetto a 35): equivalente in media, ma l'implementazione va rivalidata (stessi controlli) prima di sostituire il simulatore. (c) La validazione 2019/20-2021/22 non è valutabile fuori campione (la matrice di correlazione esiste dal 2019/20): il verdetto è solo sull'held-out, come nel round 14. (d) Il limite degli autogol di football-data resta: le parate osservate sono sottostimate di 1 nelle partite con un autogol; si corregge con Understat. (e) Il 2026/27 (447 partite) è solo descrittivo.

**5. Effetto sul resto dello scenario (controllo non previsto dal prereg, descrittivo).** Con T2 `tiri ← max(tiri, sot)` sposta le medie dei tiri di +0,004 (casa) e +0,005 (ospite) e le linee dei tiri totali (22,5 / 24,5 / 26,5) di non più di 0,06 punti su 584 partite del 2023/24 e 2024/25: trascurabile.

**6. Cosa cambierebbe in produzione (non fatto, decisione tua).** Sostituire in `predictions/mycombo.simulate` l'estrazione dei tiri in porta con T2 (troncamento condizionato ai gol più una bisezione per partita e per squadra, circa 14 valutazioni di CDF), aggiungere `tiri ← max(tiri, sot)`, e introdurre le giocate sulle parate (linee 1,5-4,5 per squadra) nel catalogo. Le linee dei tiri in porta già pubblicate cambierebbero al massimo di 0,22 punti (misurato); le combo proposte cambiano leggermente (sono scelte dall'algoritmo sulla nuova simulazione).

---

## 1. Quanto spostano la marginale dei tiri in porta

Held-out (7081 partite). Media dei tiri in porta per squadra negli scenari, per variante; rapporto medio m'/m della ricalibrazione T2.

| variante | casa (media) | ospite (media) | casa vs produzione | ospite vs produzione |
|---|---|---|---|---|
| produzione (senza correzione) | 4.853 | 3.996 | +0.00% | +0.00% |
| M (correzione minima) | 4.880 | 4.027 | +0.56% | +0.79% |
| T1 troncamento | 5.046 | 4.192 | +3.98% | +4.93% |
| T2 troncamento + ricalibrazione | 4.853 | 3.996 | +0.00% | +0.00% |

Rapporto medio m'/m di T2: casa 0.9529, ospite 0.9421.

## 2. Soglia 2 — linee dei tiri in porta di produzione (held-out)

| linea | osservato | produzione | M | spost. M (punti) | T1 | spost. T1 | T2 | spost. T2 |
|---|---|---|---|---|---|---|---|---|
| casa 2.5 | 82.42% | 81.51% | 82.21% | +0.70 | 83.64% | +2.13 | 81.71% | +0.20 |
| casa 3.5 | 67.74% | 66.57% | 67.01% | +0.45 | 69.28% | +2.72 | 66.55% | -0.02 |
| casa 4.5 | 50.88% | 50.48% | 50.70% | +0.23 | 53.36% | +2.88 | 50.30% | -0.18 |
| casa 5.5 | 36.04% | 35.77% | 35.86% | +0.10 | 38.43% | +2.66 | 35.55% | -0.21 |
| casa 6.5 | 23.46% | 23.86% | 23.90% | +0.04 | 26.08% | +2.22 | 23.68% | -0.18 |
| ospite 2.5 | 71.18% | 71.74% | 72.50% | +0.76 | 74.62% | +2.88 | 71.81% | +0.08 |
| ospite 3.5 | 52.90% | 53.59% | 53.99% | +0.40 | 56.88% | +3.29 | 53.45% | -0.14 |
| ospite 4.5 | 35.87% | 36.69% | 36.86% | +0.17 | 39.81% | +3.12 | 36.47% | -0.22 |
| ospite 5.5 | 22.50% | 23.28% | 23.34% | +0.06 | 25.86% | +2.58 | 23.10% | -0.18 |
| ospite 6.5 | 13.63% | 13.85% | 13.87% | +0.02 | 15.76% | +1.92 | 13.74% | -0.11 |
| totale 7.5 | 64.48% | 63.85% | 64.65% | +0.79 | 68.19% | +4.34 | 63.78% | -0.07 |
| totale 8.5 | 51.43% | 51.32% | 51.96% | +0.64 | 56.00% | +4.67 | 51.18% | -0.15 |
| totale 9.5 | 38.71% | 39.23% | 39.69% | +0.46 | 43.81% | +4.57 | 39.06% | -0.17 |
| totale 10.5 | 27.44% | 28.54% | 28.86% | +0.31 | 32.68% | +4.13 | 28.40% | -0.14 |

Spostamento massimo (punti): M 0.79, T1 4.67, T2 0.22, S 5.10. Soglia ≤ 1: **M sì, T1 no, T2 sì**.

## 3. Soglia 3 — log-loss delle parate (held-out)

| modello | log-loss (media delle due squadre) | Δ baseline − modello [IC 95%] | Δ_M = log-loss(M) − log-loss(modello) [IC 95%] |
|---|---|---|---|
| Baseline | 2.0328 |  |  |
| M | 2.0020 | +0.0307 [+0.0253; +0.0359] |  |
| S | 1.9966 | +0.0362 [+0.0307; +0.0412] | +0.0055 [+0.0029; +0.0080] |
| T1 | 2.0000 | +0.0327 [+0.0270; +0.0380] | +0.0020 [-0.0003; +0.0042] |
| T2 | 1.9995 | +0.0333 [+0.0274; +0.0387] | +0.0025 [+0.0001; +0.0049] |

T1 contro T2: log-loss(T1) − log-loss(T2) = +0.0006 [-0.0020; +0.0028]. Soglia: non peggiore di M ( fallisce se Δ_M < 0 con IC interamente sotto zero): **T1 supera, T2 supera**.

## 4. Soglia 1 — frequenza di 0, 1 e 2 parate per squadra (held-out; scarti in punti)

| parate | osservato | M prev. | scarto M [IC] | S prev. | scarto S [IC] | T1 prev. | scarto T1 [IC] | T2 prev. | scarto T2 [IC] |
|---|---|---|---|---|---|---|---|---|---|
| 0 | 7.75% | 10.16% | +2.42 [+2.00; +2.83] | 7.99% | +0.25 [-0.17; +0.66] | 6.37% | -1.38 [-1.79; -0.97] | 7.58% | -0.17 [-0.59; +0.25] |
| 1 | 16.72% | 15.24% | -1.48 [-2.19; -0.82] | 17.40% | +0.68 [-0.03; +1.34] | 15.13% | -1.59 [-2.30; -0.94] | 16.89% | +0.17 [-0.54; +0.82] |
| 2 | 20.92% | 19.52% | -1.40 [-2.04; -0.75] | 21.11% | +0.19 [-0.44; +0.84] | 20.17% | -0.76 [-1.39; -0.10] | 21.18% | +0.25 [-0.38; +0.91] |

Esito (regola: fallisce se |scarto| > 1 punto con IC che esclude lo zero): **M FALLITO**, **S superato**, **T1 FALLITO**, **T2 superato**. Esito severo (IC interamente in ±1 punto): M no, S no, T1 no, T2 sì.

## 5. Soglia 4 — calibrazione delle linee delle parate 1,5 / 2,5 / 3,5 / 4,5 (held-out; scarti in punti)

| linea | osservato | scarto baseline | M prev. | scarto M [IC] | S prev. | scarto S [IC] | T1 prev. | scarto T1 [IC] | T2 prev. | scarto T2 [IC] |
|---|---|---|---|---|---|---|---|---|---|---|
| 1.5 | 75.53% | -0.60 | 74.60% | -0.94 [-1.65; -0.25] | 74.61% | -0.92 [-1.63; -0.23] | 78.50% | +2.97 [+2.27; +3.65] | 75.54% | +0.00 [-0.71; +0.69] |
| 2.5 | 54.61% | -0.58 | 55.08% | +0.47 [-0.40; +1.32] | 53.49% | -1.12 [-1.98; -0.27] | 58.34% | +3.73 [+2.86; +4.58] | 54.36% | -0.25 [-1.12; +0.61] |
| 3.5 | 35.26% | -0.14 | 36.38% | +1.12 [+0.32; +1.90] | 34.56% | -0.70 [-1.49; +0.07] | 38.71% | +3.46 [+2.66; +4.23] | 34.87% | -0.39 [-1.19; +0.39] |
| 4.5 | 20.76% | +0.18 | 21.79% | +1.03 [+0.36; +1.69] | 20.54% | -0.22 [-0.89; +0.43] | 23.28% | +2.52 [+1.85; +3.17] | 20.28% | -0.48 [-1.16; +0.17] |

Soglia |scarto| ≤ 1 punto su tutte e quattro le linee: **M no** (max 1.12), **S no** (max 1.12), **T1 no** (max 3.73), **T2 sì** (max 0.48).

## 6. Soglia 5 — combo di MyCombo (held-out, sottocampione: una partita ogni 4)

Riferimento dichiarato: 21.243 combo della produzione, previsto 36,7 % contro osservato 36,9 % (scarto +0,2 punti). Qui produzione e candidate sugli stessi 1771 incontri (appaiati). La soglia è |scarto| ≤ 1 punto e |scarto − scarto della produzione| ≤ 0,5 punti, sia per tutte le combo sia per quelle con una giocata sui tiri in porta.

| scenario | combo | N | previsto | osservato | scarto [IC 95%] (punti) | previsto sotto indipendenza |
|---|---|---|---|---|---|---|
| produzione (sottocampione) | tutte | 5313 | 36.6% | 37.2% | -0.53 [-1.94; +0.83] | 25.7% |
| produzione (sottocampione) | con tiri in porta | 3440 | 36.1% | 36.7% | -0.62 [-2.33; +0.92] | 26.4% |
| M | tutte | 5313 | 36.6% | 37.1% | -0.43 [-1.92; +1.01] | 25.6% |
| M | con tiri in porta | 3491 | 36.1% | 36.4% | -0.32 [-1.98; +1.21] | 26.3% |
| T1 | tutte | 5313 | 36.6% | 36.8% | -0.18 [-1.59; +1.21] | 25.1% |
| T1 | con tiri in porta | 3729 | 36.2% | 36.4% | -0.17 [-1.85; +1.43] | 25.7% |
| T2 | tutte | 5313 | 36.6% | 37.1% | -0.44 [-1.84; +0.95] | 25.2% |
| T2 | con tiri in porta | 3690 | 36.2% | 36.4% | -0.29 [-1.89; +1.14] | 25.7% |

Per numero di giocate:

| scenario | giocate | N | previsto | osservato | scarto (punti) | N produzione | scarto produzione (punti) |
|---|---|---|---|---|---|---|---|
| M | 3 | 4017 | 36.9% | 37.6% | -0.79 | 4069 | -0.64 |
| M | 4 | 1237 | 36.0% | 34.8% | +1.12 | 1192 | +0.19 |
| M | 5 | 59 | 35.6% | 44.1% | -8.49 | 52 | -8.37 |
| T1 | 3 | 3965 | 36.8% | 37.4% | -0.65 | 4069 | -0.64 |
| T1 | 4 | 1288 | 36.2% | 34.8% | +1.43 | 1192 | +0.19 |
| T1 | 5 | 60 | 36.1% | 40.0% | -3.89 | 52 | -8.37 |
| T2 | 3 | 3972 | 36.8% | 37.7% | -0.84 | 4069 | -0.64 |
| T2 | 4 | 1281 | 36.0% | 35.0% | +1.00 | 1192 | +0.19 |
| T2 | 5 | 60 | 35.7% | 40.0% | -4.29 | 52 | -8.37 |

Soglia 5: **M sì**, **T1 sì**, **T2 sì**.

## 7. Riepilogo delle soglie e verdetto

| candidata | 1 frequenze 0/1/2 | 2 linee tiri in porta | 3 log-loss ≥ M | 4 linee parate 1,5-4,5 | 5 combo | superate |
|---|---|---|---|---|---|---|
| T1 | no | no | sì | no | sì | 2/5 |
| T2 | sì | sì | sì | sì | sì | 5/5 |

**Verdetto: entra (T2).**

---

## Protocollo (scritto prima dei risultati)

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
