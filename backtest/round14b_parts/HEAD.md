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

