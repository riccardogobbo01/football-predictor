# Round 14 (parte 1) — parate del portiere ed espulsioni (solo football-data, solo backtest)

**La produzione non è stata toccata** (nessun file di `predictions/`, `scripts/`, `models/`, `docs/`; la correzione del simulatore vive solo nel codice del round). Protocollo scritto prima dell'analisi (in fondo, con le aggiunte del 26/11/2026 scritte prima dei risultati). Rilancio, in quest'ordine: `python -I -X utf8 backtest/run_round14.py PREP`, `... REDS`, `python -I -X utf8 backtest/run_round14_saves.py SAVES 2022` (e 2023-2026), `... SAVES_REPORT`.

---

## Sintesi

| Domanda | Risposta |
|---|---|
| Lo scenario di MyCombo rispettava gol ≤ tiri in porta? | **No.** Senza correzione il 2,65 % degli scenari della casa e il 2,22 % dell'ospite (held-out) hanno più gol che tiri in porta, cioè parate negative; nei dati reali lo 0,24 % delle squadra-partite. Applicata la correzione minima approvata (`sot ← max(sot, gol)`, `tiri ← max(tiri, sot)`) |
| Le parate derivate dallo scenario battono la baseline lega-stagione? | **Sì.** Log-loss 2,0020 contro 2,0328: Δ **+0,0307 [+0,0253; +0,0359]**; casa +0,0296 [+0,0222; +0,0367], ospite +0,0318 [+0,0247; +0,0381]; positivo in tutte e 4 le stagioni dell'held-out (da +0,023 a +0,034) e in tutte le 5 leghe. Verdetto del prereg: «migliora». (La baseline non conosce le squadre: il guadagno è il valore dell'informazione sulle squadre.) |
| Controllo A5 (0, 1 e 2 parate per squadra) | **Fallito.** Lo scenario corretto prevede 0 parate al 10,16 % contro il 7,75 % osservato (+2,42 punti [+2,00; +2,83]) e sottostima 1 parata (−1,48 [−2,19; −0,82]) e 2 parate (−1,40 [−2,04; −0,75]): la correzione sposta massa sullo zero |
| Controllo A6 (tiri in porta già in produzione, con e senza correzione) | **Superato.** Spostamento massimo 0,79 punti su 14 linee (squadra 2,5-6,5 e totali 7,5-10,5); scarti da osservato prima 1,18 punti al massimo, dopo 1,42 (totale 10,5, già +1,10 prima) |
| Variante strutturale S (sot = gol + parate, NB con la stessa copula), valutata perché A5 è fallito | **Migliore della correzione minima sul log-loss delle parate** (Δ_S +0,0055 [+0,0029; +0,0080]) e **supera A5** (scarti +0,25, +0,68, +0,19 punti, IC che comprendono lo zero), ma **non supera A6**: sposta le linee dei tiri in porta fino a −5,1 punti (casa 2,5) e +2,9 (ospite 6,5). **Per la regola del prereg si resta alla correzione minima** |
| **Parate: verdetto** | **Stima indicativa.** Migliorano nettamente la baseline, ma con la correzione minima la probabilità di 0/1/2 parate è distorta di 1,4-2,4 punti; la 3,5 e la 4,5 sono sovrastimate di circa 1 punto (+1,12 [+0,32; +1,90], +1,03 [+0,36; +1,69]) e la 1,5 sottostimata di 0,94 [0,25; 1,65]; la 2,5 è calibrata (+0,47 [−0,40; +1,32]). Limite autogol non risolvibile con football-data |
| Espulsioni: quale configurazione sceglie la validazione? | **C2** = livello lega-stagione lento (H = 52 settimane, k = 400) × gialli attesi^β, con β ≈ +1,0…+1,2 (stabile tra le stagioni). In validazione Δ +0,0019 [+0,0003; +0,0036] contro la baseline lega-stagione |
| Il guadagno regge in held-out? | **Solo in parte.** Δ +0,0019 [−0,0002; +0,0039] → «non distinguibile dal rumore»; per squadra casa +0,0027 [+0,0014; +0,0041] (significativo) e ospite +0,0003 [−0,0016; +0,0019]. Calibrazione-in-grande: previsto 17,33 % contro 16,72 % osservato (+0,61 punti, entro 1) |
| C'è un effetto arbitro sui rossi? | **Non rilevabile.** Con shrinkage forte (k_r = 1000) R_arbitro sta tra 0,966 e 1,032 (5°-95° percentile); C1 contro C0: Δ validazione +0,0001 e held-out +0,0000 (nessuna differenza). Gli arbitri più «severi» hanno 49 rossi su 34 attesi (Maresca, 150 partite), ma il campione non basta a distinguerli dal caso |
| Il solo livello lega-stagione (C0) batte la baseline? | **No.** In held-out è peggio: Δ −0,0016 [−0,0032; −0,0000]. Il prior sulle tre stagioni precedenti reagisce più lentamente della media di stagione della baseline (il tasso di partite con rosso è sceso dal 22 % del 2012/13 al 16-17 %) — spiegazione plausibile, non verificata |
| **Espulsioni: verdetto** | **Stima indicativa** (C2). Il segno è quello atteso (più gialli attesi, più rossi) e la direzione è stabile, ma il guadagno è di 0,002 in log-loss con IC che include lo zero: non c'è evidenza per portarlo in produzione come previsione |

## Commento

**1. Le parate vengono dallo scenario, ma lo scenario aveva un difetto vero.** Prima della correzione circa 1 scenario su 40 aveva più gol che tiri in porta per una squadra (2,2-2,7 % per squadra; 4-5 % per almeno una delle due), contro 1 su 400 nei dati. La correzione minima lo elimina senza toccare la media dei tiri in porta in modo apprezzabile: sulle 14 linee il massimo spostamento è 0,79 punti (controllo A6 superato). Il prezzo è che lo zero diventa un po' troppo probabile: il controllo A5 fallisce perché `max(sot, gol)` impila sullo «zero parate» (sot = gol) gli scenari che prima avevano parate negative.

**2. La variante strutturale S è meglio sulle parate e peggio sui tiri in porta.** S ha un log-loss delle parate migliore (+0,0055 sulla minima) e distribuisce correttamente 0/1/2 parate, ma cambia la distribuzione dei tiri in porta di produzione: la linea casa 2,5 passa dall'82 % osservato al 76,4 % previsto. Il criterio A6 era scritto apposta per questo: S non può sostituire la correzione minima senza toccare le linee dei tiri in porta già pubblicate. La causa plausibile (non verificata) è che la copula e la dispersione stimate sui tiri in porta, applicate a q = tiri in porta − gol, non riproducono la distribuzione dei tiri in porta; una S ricalibrata (copula ristimata sui residui di q) è una strada possibile ma è un nuovo esperimento, fuori da questo prereg.

**3. Cosa significa «stima indicativa» per le parate.** Se le parate entrassero in MyCombo come nuova giocata, lo farebbero con la correzione minima, quindi con le linee 2,5 (calibrata), 1,5 (sottostimata di 0,9 punti) e 3,5-4,5 (sovrastimate di circa 1 punto) e senza esporre probabilità di parate esatte (0, 1, 2). La correzione minima modifica anche le linee dei tiri in porta già pubblicate (fino a +0,8 punti): è una decisione di produzione, non presa qui. Il limite degli autogol resta: un autogol conta come gol dell'avversario ma non come suo tiro in porta, quindi le parate osservate sono sottostimate di 1 in quelle partite; si misurerà e si correggerà con Understat quando tornerà online.

**4. Espulsioni: il segnale c'è, è piccolo.** L'unica cosa che aiuta è la predizione dei gialli attesi (β ≈ +1,1: i rossi crescono grosso modo in proporzione ai gialli attesi), e solo per la squadra di casa il guadagno è statisticamente chiaro. L'effetto arbitro, con shrinkage forte, non si distingue dal caso; il livello lega-stagione non batte la media di stagione walk-forward. Previsto e osservato nei decili sono ragionevolmente allineati (decili da 9 % a 26 %), con una sovrastima media di 0,6 punti; entrambi i modelli (baseline e C2) sovrastimano di 0,1-1,1 punti per stagione perché il tasso è in calo.

**5. Limiti da tenere presenti.** (a) Per le parate la **validazione 2019/20-2021/22 non è valutabile fuori campione** (la matrice di correlazione esiste dal 2019/20): il verdetto è solo sull'held-out, come nel protocollo di MyCombo. (b) I gialli attesi del round sono ricalcolati con il modello di produzione (arbitro a decadimento, livello H = 4, k = 15) per avere la serie dal 2016/17; differiscono in media di 0,16 gialli totali dalla serie dell'universo di MyCombo (che usa un effetto arbitro senza decadimento). (c) k_r = 1000 è il bordo della griglia, scelto per la regola di parità (k_r = 300 dà lo stesso Δ di validazione). (d) La baseline delle parate è una NB con la sola media di lega-stagione: batterla è la soglia minima, non una prova che le parate dello scenario siano «giuste» squadra per squadra. (e) 2026/27 (447 partite, dati fino al 1/11) è solo descrittivo: parate Δ +0,037, rossi Δ +0,008 [+0,001; +0,015].

**6. Cosa non ho fatto.** Nessun file di produzione è stato modificato; nessuna soglia è stata toccata dopo aver visto i dati; la variante S è stata calcolata insieme alle altre ma riportata e usata solo perché A5 è fallito, come da prereg.

---

## Parte A - parate del portiere

Held-out 2022/23-2025/26: 7081 partite (14162 squadra-partite); 2026/27 (dati fino al 1/11): 447 partite (solo descrittivo). Scenari: 5000 per partita, matrice di correlazione stimata sulle stagioni precedenti (2019/20 ... test - 1); **la validazione 2019/20-2021/22 non è valutabile fuori campione** (la matrice di correlazione dei punteggi normali esiste dal 2019/20: come nel protocollo di MyCombo le stagioni di test partono dal 2022/23). Il verdetto è sull'held-out.

### A1. Diagnostica del simulatore (held-out)

Quota media di scenari con parate < 0 (gol > tiri in porta) **senza correzione**: casa 2.65%, ospite 2.22%. Con la correzione minima e con S: 0 per costruzione. Nei dati reali (squadra-partite con tiri in porta - gol < 0: autogol e dati incoerenti): 0.24%. Parametro α_q della variante S per stagione: 2022: 0.077, 2023: 0.079, 2024: 0.077, 2025: 0.074, 2026: 0.074.

### A4. Log-loss della distribuzione delle parate (held-out; Δ = baseline - scenario; positivo = lo scenario migliora)

|  | log-loss (media delle due squadre) | casa | ospite | Δ totale [IC 95%] | Δ casa | Δ ospite |
|---|---|---|---|---|---|---|
| Baseline (NB lega-stagione) | 2.0328 | 1.9742 | 2.0913 |  |  |  |
| Scenario, correzione minima | 2.0020 | 1.9446 | 2.0595 | +0.0307 [+0.0253; +0.0359] | +0.0296 [+0.0222; +0.0367] | +0.0318 [+0.0247; +0.0381] |

Verdetto con la regola del prereg: **migliora**.

### A5. Controllo secondario: frequenza di 0, 1 e 2 parate per squadra (held-out; scarti in punti percentuali)

| parate | osservato | baseline prev. | scarto baseline [IC 95%] | scenario prev. | scarto scenario [IC 95%] | oss. casa / ospite | scenario casa / ospite |
|---|---|---|---|---|---|---|---|
| 0 | 7.75% | 7.92% | +0.18 [-0.24; +0.59] | 10.16% | +2.42 [+2.00; +2.83] | 9.67% / 5.82% | 11.61% / 8.71% |
| 1 | 16.72% | 17.14% | +0.42 [-0.28; +1.07] | 15.24% | -1.48 [-2.19; -0.82] | 20.05% / 13.39% | 17.25% / 13.23% |
| 2 | 20.92% | 20.90% | -0.02 [-0.66; +0.64] | 19.52% | -1.40 [-2.04; -0.75] | 22.12% / 19.73% | 21.03% / 18.01% |

Regola del prereg: il controllo fallisce se per almeno un k l'insieme delle squadre ha |scarto| > 1 punto con IC che esclude lo zero. **Esito: FALLITO.**

### A4b. Copertura delle linee 1,5 / 2,5 / 3,5 / 4,5 (held-out; Over previsto contro osservato, casa e ospite insieme)

| linea | modello | previsto | osservato | scarto previsto - osservato (punti) [IC 95%] | log-loss binaria | Brier |
|---|---|---|---|---|---|---|
| 1.5 | baseline | 74.94% | 75.53% | -0.60 [-1.29; +0.10] | 0.5489 | 0.18203 |
| 1.5 | scenario | 74.60% | 75.53% | -0.94 [-1.65; -0.25] | 0.5356 | 0.17721 |
| 2.5 | baseline | 54.03% | 54.61% | -0.58 [-1.44; +0.28] | 0.6809 | 0.24394 |
| 2.5 | scenario | 55.08% | 54.61% | +0.47 [-0.40; +1.32] | 0.6594 | 0.23370 |
| 3.5 | baseline | 35.11% | 35.26% | -0.14 [-0.99; +0.62] | 0.6418 | 0.22499 |
| 3.5 | scenario | 36.38% | 35.26% | +1.12 [+0.32; +1.90] | 0.6177 | 0.21410 |
| 4.5 | baseline | 20.94% | 20.76% | +0.18 [-0.48; +0.82] | 0.5040 | 0.16234 |
| 4.5 | scenario | 21.79% | 20.76% | +1.03 [+0.36; +1.69] | 0.4806 | 0.15449 |

### A4c. Calibrazione per decili dello scenario (previsto / osservato; ~1416 squadra-partite per decile)

| decile | Over 1.5 | Over 2.5 | Over 3.5 | Over 4.5 |
|---|---|---|---|---|
| 1 | 57.1% / 60.2% | 32.6% / 35.8% | 15.5% / 17.7% | 6.3% / 6.8% |
| 2 | 65.0% / 65.8% | 41.3% / 42.3% | 22.1% / 23.9% | 10.2% / 10.9% |
| 3 | 68.9% / 68.2% | 46.2% / 44.0% | 26.4% / 25.2% | 13.1% / 13.3% |
| 4 | 71.8% / 72.0% | 50.1% / 48.4% | 30.1% / 29.4% | 15.8% / 15.3% |
| 5 | 74.3% / 76.4% | 53.6% / 54.2% | 33.6% / 33.3% | 18.5% / 20.3% |
| 6 | 76.6% / 77.8% | 57.0% / 56.3% | 37.2% / 34.2% | 21.4% / 17.9% |
| 7 | 78.9% / 79.6% | 60.5% / 60.0% | 41.0% / 38.6% | 24.7% / 23.4% |
| 8 | 81.2% / 81.0% | 64.3% / 61.4% | 45.4% / 42.7% | 28.7% / 26.7% |
| 9 | 83.9% / 84.5% | 68.8% / 65.7% | 50.9% / 47.8% | 34.0% / 30.9% |
| 10 | 88.3% / 89.8% | 76.5% / 78.0% | 61.4% / 59.7% | 45.4% / 42.0% |

### A4d. Per lega (held-out, descrittivo)

| Lega | N | log-loss baseline | log-loss scenario | Δ | parate osservate (media per squadra) | previste scenario | previste baseline |
|---|---|---|---|---|---|---|---|
| Serie A | 1520 | 1.9911 | 1.9610 | +0.0301 | 2.81 | 2.86 | 2.95 |
| Premier League | 1520 | 2.0362 | 2.0011 | +0.0352 | 3.04 | 3.06 | 3.03 |
| Bundesliga | 1223 | 2.0668 | 2.0291 | +0.0378 | 3.19 | 3.25 | 3.20 |
| La Liga | 1520 | 2.0198 | 1.9968 | +0.0230 | 2.92 | 2.87 | 2.85 |
| Ligue 1 | 1298 | 2.0604 | 2.0319 | +0.0286 | 3.11 | 3.08 | 3.05 |

### A4e. Per stagione (descrittivo)

| stagione | N | log-loss baseline | log-loss scenario | Δ | osservate | previste scenario |
|---|---|---|---|---|---|---|
| 2022/23 | 1826 | 2.0409 | 2.0071 | +0.0338 | 3.01 | 3.00 |
| 2023/24 | 1752 | 2.0628 | 2.0289 | +0.0339 | 3.13 | 3.13 |
| 2024/25 | 1751 | 2.0177 | 1.9858 | +0.0319 | 2.95 | 3.01 |
| 2025/26 | 1752 | 2.0093 | 1.9862 | +0.0231 | 2.93 | 2.92 |
| 2026/27 | 447 | 2.0859 | 2.0491 | +0.0368 | 3.22 | 3.19 |

### A6. Controllo sui tiri in porta: calibrazione delle linee di produzione con e senza correzione (held-out; scarti in punti)

| linea | osservato | senza correzione (produzione) | scarto vs osservato | correzione minima | scarto vs osservato | spostamento min - produzione | variante S | spostamento S - produzione |
|---|---|---|---|---|---|---|---|---|
| casa 2.5 | 82.42% | 81.51% | -0.91 | 82.21% | -0.21 | +0.70 | 76.41% | -5.10 |
| casa 3.5 | 67.74% | 66.57% | -1.18 | 67.01% | -0.73 | +0.45 | 62.75% | -3.82 |
| casa 4.5 | 50.88% | 50.48% | -0.40 | 50.70% | -0.18 | +0.23 | 48.95% | -1.53 |
| casa 5.5 | 36.04% | 35.77% | -0.27 | 35.86% | -0.18 | +0.10 | 36.46% | +0.70 |
| casa 6.5 | 23.46% | 23.86% | +0.40 | 23.90% | +0.44 | +0.04 | 26.06% | +2.20 |
| ospite 2.5 | 71.18% | 71.74% | +0.56 | 72.50% | +1.32 | +0.76 | 67.09% | -4.65 |
| ospite 3.5 | 52.90% | 53.59% | +0.68 | 53.99% | +1.09 | +0.40 | 51.39% | -2.20 |
| ospite 4.5 | 35.87% | 36.69% | +0.82 | 36.86% | +0.99 | +0.17 | 37.12% | +0.43 |
| ospite 5.5 | 22.50% | 23.28% | +0.78 | 23.34% | +0.85 | +0.06 | 25.49% | +2.21 |
| ospite 6.5 | 13.63% | 13.85% | +0.22 | 13.87% | +0.24 | +0.02 | 16.74% | +2.89 |
| totale 7.5 | 64.48% | 63.85% | -0.63 | 64.65% | +0.16 | +0.79 | 60.57% | -3.28 |
| totale 8.5 | 51.43% | 51.32% | -0.11 | 51.96% | +0.53 | +0.64 | 50.02% | -1.30 |
| totale 9.5 | 38.71% | 39.23% | +0.52 | 39.69% | +0.98 | +0.46 | 39.94% | +0.71 |
| totale 10.5 | 27.44% | 28.54% | +1.10 | 28.86% | +1.42 | +0.31 | 30.87% | +2.33 |

Criterio del prereg: spostamento ≤ 1 punto per ogni linea. **Correzione minima: superato** (spostamento massimo 0.79 punti).

### A7. Variante strutturale S (valutata perché A5 è fallito con la correzione minima)

| misura | held-out [IC 95%] |
|---|---|
| Δ_S = log-loss(minima) - log-loss(S) | +0.0055 [+0.0029; +0.0080] |
| Δ baseline - S | +0.0362 [+0.0307; +0.0412] |

Frequenza di 0/1/2 parate (held-out):

| parate | osservato | minima prev. | S prev. | scarto S [IC 95%] (punti) |
|---|---|---|---|---|
| 0 | 7.75% | 10.16% | 7.99% | +0.25 [-0.17; +0.66] |
| 1 | 16.72% | 15.24% | 17.40% | +0.68 [-0.03; +1.34] |
| 2 | 20.92% | 19.52% | 21.11% | +0.19 [-0.44; +0.84] |

Linee delle parate, minima contro S:

| linea | modello | previsto | osservato | scarto (punti) [IC 95%] | log-loss binaria |
|---|---|---|---|---|---|
| 1.5 | minima | 74.60% | 75.53% | -0.94 [-1.65; -0.25] | 0.5356 |
| 1.5 | S | 74.61% | 75.53% | -0.92 [-1.63; -0.23] | 0.5344 |
| 2.5 | minima | 55.08% | 54.61% | +0.47 [-0.40; +1.32] | 0.6594 |
| 2.5 | S | 53.49% | 54.61% | -1.12 [-1.98; -0.27] | 0.6596 |
| 3.5 | minima | 36.38% | 35.26% | +1.12 [+0.32; +1.90] | 0.6177 |
| 3.5 | S | 34.56% | 35.26% | -0.70 [-1.49; +0.07] | 0.6180 |
| 4.5 | minima | 21.79% | 20.76% | +1.03 [+0.36; +1.69] | 0.4806 |
| 4.5 | S | 20.54% | 20.76% | -0.22 [-0.89; +0.43] | 0.4810 |

A5 con S: **superato**; A6 con S: **NON superato**. Regola: S sostituisce la minima solo se Δ_S > 0 con IC che esclude lo zero e supera A5 e A6 → **si resta alla correzione minima**.

**Classe per le parate: stima indicativa.**

---

## Parte B — espulsioni (sì/no)

Universo: partite valide dell'universo MyCombo con HR/AR noti. Validazione 2019/20-2021/22: 5377 partite, 899 con almeno un rosso (16.7%); held-out 2022/23-2025/26: 7081 partite, 1184 con rosso (16.7%); 2026/27 (dati fino al 1/11): 447 partite, 71 con rosso (15.9%).

Baseline lega-stagione walk-forward (k = 100): log-loss validazione 0.4450, held-out 0.4458.

### B1. Scelta del livello di C0 (validazione, log-loss del sì/no della partita)

| H (settimane) | k (partite) | log-loss | Δ contro la baseline |
|---|---|---|---|
| 13 | 50 | 0.4451 | -0.0001 |
| 13 | 150 | 0.4447 | 0.0003 |
| 13 | 400 | 0.4446 | 0.0004 |
| 26 | 50 | 0.4449 | 0.0001 |
| 26 | 150 | 0.4447 | 0.0003 |
| 26 | 400 | 0.4446 | 0.0004 |
| 52 | 50 | 0.4449 | 0.0001 |
| 52 | 150 | 0.4448 | 0.0002 |
| 52 | 400 | 0.4447 | 0.0003 |

Scelta: **H = 52, k = 400** (Δ validazione +0.00029; regola di parità entro 0.0002: k più alto, poi H più alto).

### B2. Scelta di k_r per C1 (validazione; H, k di C0 fissati)

| k_r | log-loss | Δ contro la baseline |
|---|---|---|
| 100 | 0.4448 | 0.0001 |
| 300 | 0.4445 | 0.0004 |
| 1000 | 0.4446 | 0.0004 |

Scelta: **k_r = 1000**.

### B3. β dei gialli attesi (Poisson a un coefficiente, allenato sulle stagioni precedenti)

| stagione di test | β |
|---|---|
| 2019 | +1.025 |
| 2020 | +1.096 |
| 2021 | +1.120 |
| 2022 | +1.050 |
| 2023 | +1.103 |
| 2024 | +1.191 |
| 2025 | +1.206 |
| 2026 | +1.153 |

### B4. Candidate contro la baseline (Δ = log-loss baseline − candidata; positivo = migliora)

| Candidata | log-loss val | Brier val | Δ val [IC 95%] | log-loss held-out | Brier held-out | Δ held-out [IC 95%] | Δ held-out casa (sì/no squadra) | Δ held-out ospite |
|---|---|---|---|---|---|---|---|---|
| C0 solo livello | 0.4447 | 0.13744 | +0.0003 [-0.0006; +0.0012] | 0.4474 | 0.13814 | -0.0016 [-0.0032; -0.0000] | +0.0004 [-0.0006; +0.0014] | -0.0012 [-0.0026; +0.0002] |
| C1 + arbitro | 0.4446 | 0.13741 | +0.0004 [-0.0005; +0.0013] | 0.4474 | 0.13814 | -0.0016 [-0.0032; +0.0000] | +0.0003 [-0.0007; +0.0013] | -0.0011 [-0.0025; +0.0002] |
| C2 + gialli attesi | 0.4431 | 0.13702 | +0.0019 [+0.0003; +0.0036] | 0.4439 | 0.13718 | +0.0019 [-0.0002; +0.0039] | +0.0027 [+0.0014; +0.0041] | +0.0003 [-0.0016; +0.0019] |
| C3 entrambi | 0.4430 | 0.13700 | +0.0020 [+0.0003; +0.0037] | 0.4439 | 0.13718 | +0.0019 [-0.0001; +0.0038] | +0.0026 [+0.0013; +0.0040] | +0.0003 [-0.0015; +0.0020] |

**Scelta in validazione: C2 + gialli attesi** (Δ validazione +0.00190). Held-out: Δ +0.0019 [-0.0002; +0.0039]; casa +0.0027 [+0.0014; +0.0041]; ospite +0.0003 [-0.0016; +0.0019]. Verdetto con la regola del prereg: **non distinguibile dal rumore**. Calibrazione-in-grande sull'held-out: previsto 17.33% contro osservato 16.72% (scarto +0.61 punti). **Classe: stima indicativa.**

### B5. Calibrazione per decili (held-out; previsto medio / osservato / n)

| decile | baseline prev. | baseline oss. | n | C2 + gialli attesi prev. | C2 + gialli attesi oss. | n |
|---|---|---|---|---|---|---|
| 1 | 9.35% | 8.74% | 709 | 10.11% | 10.72% | 709 |
| 2 | 11.89% | 14.83% | 708 | 11.82% | 9.60% | 708 |
| 3 | 13.56% | 14.12% | 708 | 13.01% | 12.85% | 708 |
| 4 | 14.67% | 14.83% | 708 | 14.37% | 15.40% | 708 |
| 5 | 15.66% | 14.12% | 708 | 15.89% | 14.83% | 708 |
| 6 | 17.28% | 15.54% | 708 | 17.63% | 18.36% | 708 |
| 7 | 20.01% | 20.20% | 708 | 19.56% | 19.21% | 708 |
| 8 | 21.67% | 21.05% | 708 | 21.36% | 20.06% | 708 |
| 9 | 22.86% | 19.49% | 708 | 23.19% | 21.05% | 708 |
| 10 | 25.74% | 24.29% | 708 | 26.43% | 25.14% | 708 |

### B6. Per lega (osservato, previsto dalla scelta, previsto dalla baseline, rapporto osservato/previsto)

| Lega | periodo | N | osservato | previsto C2 + gialli attesi | previsto baseline | oss/prev |
|---|---|---|---|---|---|---|
| Serie A | held-out | 1520 | 15.3% | 15.8% | 16.0% | 0.97 |
| Serie A | 2026/27 | 98 | 9.2% | 12.7% | 12.6% | 0.72 |
| Premier League | held-out | 1520 | 10.5% | 12.5% | 11.3% | 0.84 |
| Premier League | 2026/27 | 89 | 18.0% | 13.4% | 12.1% | 1.34 |
| Bundesliga | held-out | 1223 | 15.2% | 14.1% | 14.2% | 1.08 |
| Bundesliga | 2026/27 | 72 | 11.1% | 15.7% | 14.5% | 0.71 |
| La Liga | held-out | 1520 | 22.4% | 22.1% | 22.9% | 1.01 |
| La Liga | 2026/27 | 108 | 24.1% | 18.5% | 21.4% | 1.30 |
| Ligue 1 | held-out | 1298 | 20.4% | 22.3% | 22.1% | 0.92 |
| Ligue 1 | 2026/27 | 80 | 15.0% | 18.3% | 18.9% | 0.82 |

### B7. Per stagione

| stagione | N | osservato | previsto C2 + gialli attesi | previsto baseline | Δ [IC 95%] |
|---|---|---|---|---|---|
| 2022/23 | 1826 | 17.3% | 17.6% | 18.0% | -0.0008 [-0.0044; +0.0025] |
| 2023/24 | 1752 | 16.6% | 17.7% | 16.9% | +0.0004 [-0.0042; +0.0044] |
| 2024/25 | 1751 | 16.4% | 17.4% | 17.1% | +0.0049 [+0.0010; +0.0088] |
| 2025/26 | 1752 | 16.6% | 16.7% | 17.1% | +0.0032 [-0.0013; +0.0076] |
| 2026/27 | 447 | 15.9% | 15.7% | 16.1% | +0.0078 [+0.0012; +0.0149] |

### B8. Effetto arbitro sui rossi (C1)

Distribuzione di R_arbitro sulle partite dell'held-out (k_r = 1000): 5° 0.966, 25° 0.987, mediana 0.998, 75° 1.012, 95° 1.032; quota di partite con R fuori da [0,9; 1,1]: 0.0%.

Arbitri con più di 100 partite: 79. Valori di R_arbitro a fine storico (più bassi e più alti):

| arbitro (lega|chiave) | partite | rossi | rossi attesi (C0) | R |
|---|---|---|---|---|
| D1|sven jablonski | 129 | 8 | 18.8 | 0.939 |
| SP1|mario melero lopez | 162 | 24 | 38.2 | 0.949 |
| I1|daniele orsato | 128 | 16 | 30.0 | 0.953 |
| D1|felix zwayer | 160 | 16 | 23.9 | 0.957 |
| D1|deniz aytekin | 140 | 29 | 20.3 | 1.048 |
| I1|fabio maresca | 150 | 49 | 33.8 | 1.051 |
| D1|tobias stieler | 156 | 33 | 23.3 | 1.053 |
| E0|mike dean | 161 | 29 | 19.5 | 1.064 |

_Soglie del prereg usate: Δ per squadra ≥ 0; parità entro 0,0002; classe «entra in produzione» richiede «migliora» e scarto in grande ≤ 1 punto._

---

## Protocollo (scritto prima dell'analisi)

# Round 14 — parte 1: parate del portiere ed espulsioni (solo football-data.co.uk)

**Solo backtest: la produzione non si tocca** (nessun file di `predictions/`, `scripts/`, `models/`, `docs/` viene modificato; le correzioni al simulatore si applicano solo nel codice del round). Criteri scritti PRIMA di eseguire qualsiasi esperimento.
Regole di sempre: scelte solo sulla **validazione 2019/20-2021/22**; **held-out 2022/23-2025/26**; il 2026/27 in corso a parte, descrittivo e mai usato per scegliere; IC al 95 % con bootstrap a blocchi per settimana ISO (`C3.ci_block`, 2000 ricampionamenti, seme fisso); Δ = baseline − variante (positivo = la variante migliora). Verdetto «migliora» se Δ del totale in held-out > 0 con IC che esclude lo zero **e** Δ per squadra (casa e ospite) ≥ 0; «peggiora» se < 0 con IC sotto zero; altrimenti «non distinguibile dal rumore».
Dati: football-data.co.uk (`data/cache/{stagione}_{lega}.csv`), 5 campionati. `HST/AST` (tiri in porta), `FTHG/FTAG` (gol), `HR/AR` (rossi) sono presenti in tutte le 25.738 partite 2012/13-2026/27 con `HST`. Le previsioni fuori campione di gol, tiri in porta, gialli e falli sono quelle già in cache dell'universo di MyCombo (`backtest/run_mycombo.build_universe()`: stack walk-forward per i gol, `stats_v3` con livello e arbitro per le statistiche), stagioni dal 2019/20.

---
## Parte A — Parate del portiere

### A0. Definizione e limite documentato
**Parate della squadra X = tiri in porta dell'avversario − gol dell'avversario** (casa: `AST − FTAG`; ospite: `HST − FTHG`).
**Limite dichiarato (autogol):** il punteggio ufficiale contiene gli autogol, che non sono tiri in porta dell'avversario. In una partita con un autogol della squadra X le parate di X sono sottostimate di 1 (e possono risultare −1 se l'avversario non ha tiri in porta). Gli autogol non si possono separare con football-data; si corregge con Understat (campo `OwnGoal`) quando tornerà online. Si riporta, per lega e stagione, il numero di squadra-partite con parate negative (valore reale < 0, troncato a 0 nella valutazione); la dimensione esatta del bias per gli autogol si misurerà solo con Understat (non ho una stima verificata). In più le parate di football-data non coincidono con le «parate» di un fornitore di dati per giocatore (la sonda di API-Football mostra scarti di 1-2 tra tiri in porta e gol subiti più parate).
Misura osservata nello storico: gol > tiri in porta per una squadra nello 0,23 % delle squadra-partite (0,46 % delle partite) e mai gol > tiri totali: sono i casi di autogol e di dati non coerenti.

### A1. Verifica preliminare del simulatore (fatta il 26/11/2026, prima di scrivere il resto)
Nello scenario di MyCombo i gol vengono dalla matrice dei punteggi e i tiri in porta dalle marginali Binomiali Negative legate ai gol solo dalla copula: **non c'è alcun vincolo gol ≤ tiri in porta**. Misura su 200.000 scenari con parametri tipici di partita: **gol > tiri in porta per una squadra nel 2,9-4,3 % degli scenari (6-8 % per almeno una delle due squadre)**, contro lo 0,23 % per squadra nei dati reali; gol > tiri totali nello 0,2-1,5 %. Senza correzione le «parate» (tiri in porta − gol) dello scenario sarebbero negative nel 3-4 % dei casi.
**Correzione minima proposta (in attesa di ok):** dopo il campionamento, senza nuove estrazioni:
`sot_c ← max(sot_c, gol_c)`, `sot_o ← max(sot_o, gol_o)`, poi `tiri_c ← max(tiri_c, sot_c)`, `tiri_o ← max(tiri_o, sot_o)`.
Effetto: la media dei tiri in porta sale di circa 0,035-0,06 (≈ +1 %), le correlazioni non cambiano. La correzione non è in nessun file di produzione: nel round vive in una funzione del round (`clip_scenarios`). **Gli esperimenti sulle parate partono solo dopo l'ok a questa correzione**; si riportano comunque, come diagnostica, la quota di scenari con parate negative senza correzione.

### A2. Parate dentro lo scenario (nessun modello separato)
Per ogni partita 5.000 scenari (seme fisso per partita), con la correzione A1; parate della casa = `sot_o − gol_o`, parate dell'ospite = `sot_c − gol_c`. La distribuzione prevista è la frequenza degli scenari, **lisciata** per evitare probabilità nulle: `p_k = (n_k + 10·q_k) / (5000 + 10)` con q = distribuzione della baseline.

### A3. Baseline
Distribuzione Binomiale Negativa con media = **media lega-stagione walk-forward** delle parate della stessa posizione (casa/ospite): `(Σ parate nella stessa lega e stagione prima della partita + k·prior)/(n + k)` con k = 100 partite, prior = media della lega e della posizione nelle tre stagioni complete precedenti; dispersione α stimata con i momenti sulle stesse tre stagioni. Nessun parametro tarato.

### A4. Metriche e verdetto
- **Primaria:** log-loss della distribuzione delle parate osservate (casa e ospite, n = 2 per partita), Δ = baseline − scenario.
- **Copertura delle linee 1,5 / 2,5 / 3,5 / 4,5:** per ogni linea P(parate > linea) prevista contro frequenza osservata (media e scarto, con IC a blocchi), log-loss e Brier binari, **calibrazione per decili** della probabilità prevista (decili sulle squadra-partite, tabella previsto/osservato/n).
- Per lega e stagione (descrittivo); casa e ospite separati. Si riporta anche lo scarto medio parate previste − osservate (bias atteso positivo per gli autogol, vedi A0).
- Nessuna scelta di configurazione: una sola candidata. La validazione 2019/20-2021/22 è riportata per stabilità; il verdetto è sull'held-out.

---
## Parte B — Espulsioni (sì/no)

### B0. Bersaglio
Evento raro: **almeno un rosso nella partita** `Y = 1{HR + AR ≥ 1}` (nello storico 18,0 % delle partite; 15,6-17,3 % nelle ultime stagioni; per lega 11,8 % Premier League, 14,1 % Bundesliga, 20-22 % Serie A, Ligue 1, La Liga). Secondari: sì/no per squadra (`HR ≥ 1`, `AR ≥ 1`; casa 8,8 %, ospite 10,7 %). Per costruire la probabilità si modella il numero atteso di rossi per squadra-partita con un'intensità λ e si usa P(sì) = 1 − exp(−λ) (per squadra) e 1 − exp(−(λ_casa + λ_ospite)) (partita), cioè Poisson (la dipendenza tra le due squadre e la sovradispersione sono ignorate; la calibrazione dirà se pesa).

### B1. Baseline
`p_B` = **media lega-stagione walk-forward** del sì/no (per la partita; analoga per squadra e posizione): `(Σ Y nella stessa lega e stagione prima della partita + k·p_prior)/(n + k)`, k = 100, `p_prior` = tasso della lega nelle tre stagioni complete precedenti. Nessun parametro tarato.

### B2. Candidate (4 configurazioni, tutte con la stessa struttura λ_lato = λ_prior,lato × R_livello × R_arbitro × g^β)
- **C0 base (solo livello)**: λ_prior = media dei rossi per squadra-partita della lega e della posizione nelle tre stagioni complete precedenti; R_livello = `stats_v3.level_multiplier` (stessa formula dei gialli: `(Σ w·y + k·m̄)/(Σ w·m + k·m̄)`, pesi a decadimento di emivita H settimane) con m = λ_prior. Parametri (H, k) scelti **sulla sola validazione** nella griglia H ∈ {13, 26, 52} settimane × k ∈ {50, 150, 400} partite equivalenti (i rossi sono eventi rari: la scala dei gialli, H = 4 e k = 15, è troppo rumorosa).
- **C1 base + arbitro**: C0 più R_arbitro = `(Σ y_j + k_r·m̄)/(Σ m_j + k_r·m̄)` sulle partite precedenti dello stesso arbitro (chiave = lega + arbitro, stesso abbinamento e stessi alias di produzione, `backtest/refeffect.py`), con y_j = rossi totali della partita e m_j = rossi attesi da C0; **shrinkage forte**: k_r ∈ {100, 300, 1000} (scelto in validazione), senza decadimento (i rossi per arbitro sono pochissimi: perdere dati col decadimento peggiora il rumore; è la sola deviazione dalla logica dei gialli e si dichiara). Arbitro sconosciuto o senza storico: R_arbitro = 1.
- **C2 base + gialli attesi**: C0 più il fattore g^β con g = gialli attesi totali della partita (previsione fuori campione di `stats_v3`, con livello e arbitro) / media dei gialli attesi della lega nella stagione fino a quel momento (stessa finestra di C0); β stimato con una regressione di Poisson sui rossi con offset log(λ C0), **solo sulle stagioni precedenti la stagione di test** (rifatta a ogni stagione), un coefficiente solo. Non si sceglie nulla: β è una stima.
- **C3 entrambi** (C0 + arbitro + gialli attesi), con i parametri di C0 e C1 già scelti e β ristimato.
(H, k) si scelgono con C0; k_r si sceglie poi con (H, k) già fissati; un solo passaggio, niente riscelta incrociata.

### B3. Metriche
- **Primaria: log-loss del sì/no della partita**; Brier; per ogni candidata Δ contro la baseline con IC a blocchi, sulla validazione e sull'held-out.
- **Calibrazione per decili** (previsto medio / frequenza osservata / n) per baseline e candidate (data la rarità dell'evento le classi sono larghe: ~700 partite per decile in held-out); calibrazione-in-grande per lega e stagione.
- Secondarie: log-loss sì/no per squadra (casa e ospite separati), rapporto reale/previsto per lega e stagione, effetto arbitro stimato (distribuzione dei R_arbitro e arbitri con più di 100 partite).
- **Selezione:** tra le candidate si sceglie, **in validazione**, quella con Δ maggiore sul log-loss del sì/no; parità entro 0,0002 → la più semplice (C0 < C1 ≈ C2 < C3). Sull'held-out si riportano tutte, ma il verdetto è quello della scelta in validazione. Nessuna candidata che non superi la baseline in validazione viene proposta.
- Aspettativa onesta (non vincolante): C0 differisce poco dalla baseline lega-stagione; un vantaggio vero può venire solo dall'arbitro o dai gialli attesi, e la rarità dell'evento (circa 1.150 sì in tutto l'held-out, 7.000 partite) rende gli IC larghi.

---
## Esecuzione
Script `backtest/run_round14.py` (parti in cache per stagione; foreground, una stagione per volta), rapporto in `backtest/results_round14.md`. Prima di lanciare qualcosa: **ok dell'utente a questo documento e alla correzione A1**.
Fuori da questa parte (Parte 2, con Understat): separare gli autogol dalle parate; rigori; falli per giocatore.

---
## Aggiunte del 26/11/2026 (richieste dell'utente, scritte PRIMA di qualsiasi risultato)
Approvati dall'utente: il prereg, le due deviazioni sui rossi (griglia di livello più lenta; effetto arbitro senza decadimento) e la **correzione minima** A1 (`sot ← max(sot, gol)`, `tiri ← max(tiri, sot)`). API-Football chiusa (vedi `FONTI.md`).

### A5. Controllo secondario: 0, 1 e 2 parate per squadra (held-out 2022/23-2025/26)
Le linee basse sono a rischio perché la correzione porta a 0 le parate nel 3-4 % degli scenari. Per k ∈ {0, 1, 2}: frequenza prevista (media delle probabilità dello scenario con la correzione) contro frequenza osservata, per casa, ospite e insieme; scarto = previsto − osservato in punti percentuali, IC 95 % a blocchi per settimana ISO. Si riporta anche la baseline. **Il controllo «fallisce» se per almeno un k ∈ {0, 1, 2} l'insieme delle squadre ha |scarto| > 1 punto con IC che esclude lo zero.** Con ~14.000 squadra-partite in held-out l'errore standard di una frequenza è ~0,4 punti.

### A6. Controllo sui tiri in porta già in produzione, con e senza correzione
Calibrazione delle linee dei tiri in porta nello scenario, held-out: **totali** 7,5 / 8,5 / 9,5 / 10,5 (le linee di produzione di `stats_v3.STATS3['sot']`) e **squadra** (casa e ospite separate) 2,5 / 3,5 / 4,5 / 5,5 / 6,5. Per ogni linea: P(Over) prevista senza correzione, con la correzione, e frequenza osservata. **Interpretazione fissata ora di «deve restare entro 1 punto»: per ogni linea la correzione sposta la probabilità prevista di non più di 1 punto percentuale rispetto allo scenario senza correzione** (|P_corretta − P_non corretta| ≤ 1 punto). Si riportano anche gli scarti assoluti previsto − osservato di entrambe le versioni. Il controllo vale per la correzione minima e, se valutata, per la variante S (S confrontata con lo scenario di produzione senza correzione).

### A7. Variante strutturale S (valutata solo se A5 fallisce con la correzione minima)
Per ciascuna squadra c, sia q_c = tiri in porta non-gol = tiri in porta − gol (sono anche le parate del portiere avversario). Nello scenario: q_c ~ Binomiale Negativa con **media = tiri in porta attesi − gol attesi della squadra c** (medie dei modelli di produzione; i gol attesi sono la media della marginale della matrice dei punteggi) e dispersione α_q **stimata con i momenti sulle stagioni precedenti** (`α_q = Σ((q − m)² − m) / Σ m²` sulle partite precedenti la stagione di test, un solo α per casa/ospite insieme); estratta con la **stessa copula** (stessa matrice di correlazione, colonna dei tiri in porta, quantile del latente sulla CDF della NB di q_c); poi `sot_c = gol_c + q_c` e `tiri_c ← max(tiri_c, sot_c)`. Rischio noto, dichiarato prima: la matrice è stata stimata sui residui dei tiri in porta, che già contengono la correlazione con i gol; usata per q_c la sovrastima. Si valuta così com'è (come chiesto).
Confronto S contro la correzione minima sulle stesse metriche (A4, A5, A6): Δ_S = log-loss(minima) − log-loss(S) sull'held-out con IC a blocchi. **S sostituisce la minima solo se Δ_S > 0 con IC che esclude lo zero e S supera A5 e A6**; altrimenti si resta alla minima (parità → la più semplice).

### Precisazioni di implementazione (fissate prima di eseguire)
1. **Universo di valutazione**: le righe valide dell'universo di MyCombo (`ok`) con `HR/AR` noti, stagioni 2019/20-2025/26; validazione 2019/20-2021/22, held-out 2022/23-2025/26, 2026/27 descrittivo (dati fino al 1/11/2026 nella cache dell'universo).
2. **Livello**: implementato con `round7_lib.dynamic_level` (stessa formula di `stats_v3.level_multiplier`, vettorizzata) per lega e per lato, con m = λ_prior della lega, lato e stagione (media dei rossi per squadra-partita nelle tre stagioni complete precedenti); il livello usa le partite dal 2016/17 (prima non c'è prior).
3. **C3**: R_arbitro si calcola con m_j = rossi attesi di **C2** (livello × gialli attesi) e k_r di C1; i gialli attesi già contengono l'effetto arbitro sui gialli, quindi l'effetto arbitro dei rossi è quello residuo.
4. **Gialli attesi (C2/C3)**: previsione fuori campione di produzione dei gialli totali (modello `stats_v3` con arbitro a decadimento e livello H = 4, k = 15); per il 2016/17-2018/19 la previsione è in campione (primo fold, come negli altri round) e serve solo ad allenare β. g = gialli attesi / media dei gialli attesi della lega nel campione di allenamento di β (fissata all'allenamento); β è stimato per stagione di test con la Poisson a un coefficiente descritta in B2 (casa e ospite insieme, nessuna intercetta), sulle stagioni 2016/17 … test − 1.
3b. **Probabilità**: λ_casa e λ_ospite (rossi attesi per lato); P(sì partita) = 1 − exp(−(λ_casa + λ_ospite)); P(sì squadra) = 1 − exp(−λ_lato).
4. **Scelta in validazione (rossi)**: C0 sul log-loss del sì/no della partita (9 combinazioni (H, k)); poi k_r con (H, k) fissati (3 valori); poi tra C0-C3. Parità entro 0,0002: la più semplice (k più alto, poi H più alto; poi C0 < C1 ≈ C2 < C3, a parità C1 prima di C2). Ci si propone solo se Δ in validazione > 0.
5. **Parate**: scenari 5.000 per partita, seme = indice della riga; distribuzione sui valori 0…40; verità = max(0, tiri in porta avversari − gol avversari); partite senza `HST/AST` escluse.
6. **Verdetto finale per parate e rossi** (in tre classi): **entra in produzione** = «migliora» secondo la regola del prereg sull'held-out e, per le parate, A5 e A6 superati (con la correzione minima o con S) e, per i rossi, calibrazione-in-grande della partita entro 1 punto sull'held-out; **stima indicativa** = Δ > 0 sull'held-out ma IC che include lo zero, oppure un controllo non superato; **non entra** = Δ ≤ 0 sull'held-out, o (rossi) nessuna candidata batte la baseline in validazione.
