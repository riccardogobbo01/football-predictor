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
