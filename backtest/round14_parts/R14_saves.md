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
