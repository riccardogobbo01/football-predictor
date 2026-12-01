# Rilascio s7 (parate T2 + espulsioni C2) — rivalidazione con il codice di produzione

**Tutto in locale, nessun push.** Protocollo scritto prima dei risultati: `backtest/release_s7_parts/protocollo.md` (in fondo). Codice sotto test: `predictions/mycombo.py`, `predictions/reds.py`, `models/reds.json`, `models/mycombo_corr.json["red"]`.
Rilancio: `python -I -X utf8 backtest/revalidate_release.py CONTROLS | REDS | COMBOS <w> <n> | REPORT | K6W <w> <n> | K6WREPORT`.

## Esito delle soglie di arresto

| Soglia | Esito | Valore |
|---|---|---|
| 5 controlli del 14b, bersaglio analitico (1 frequenze 0/1/2 parate; 2 linee dei tiri in porta; 3 log-loss non peggiore di M; 4 linee delle parate 1,5-4,5; 5 combo) | **Superati** | 1: scarti −0,17 / +0,16 / +0,25 punti; 2: spostamento massimo 0,22 punti; 3: Δ_M +0,0031 [+0,0007; +0,0054]; 4: massimo 0,48 punti; 5: vedi sotto |
| a) complessiva, 21.243 combo complete | **Superata** | previsto 36,7 %, osservato 36,5 %, scarto +0,20 [−0,53; +0,94] |
| b) 4 giocate entro 1 punto | **Superata** | +0,05 [−1,33; +1,45] (5.046 combo; nel sottocampione era +1,00) |
| b) 2, 3, 5 giocate | **Superate** | −0,48 [−1,06; +0,12]; +0,26 [−0,48; +0,99]; −0,16 [−6,73; +6,05] (233 combo, IC comprende lo zero) |
| **b) 6 giocate** | **Superata per la regola del prereg** (decisione dell'utente, 1/12/2026) | solo **2 combo** su 7.081 partite (previsto 35,0 %, osservato 0 %): gruppo sotto le 2.000 combo, per cui la soglia chiede che l'IC comprenda lo zero. Con 2 casi il bootstrap a blocchi è degenere (il calcolo dà [+34,3; +35,6], che esclude lo zero solo per questo); l'IC esatto è quello di una prova su 2 casi: P(0 vinte su 2 \| p = 0,35) ≈ 0,42, quindi lo zero è compreso. Il gruppo non è misurabile con la quota equa 2,0-3,0 |
| c) combo con tiri in porta | **Superata** | +0,37 [−0,42; +1,14] (14.673 combo) |
| d) combo con parate | **Superata** | −0,17 [−0,84; +0,50] (21.243 combo, generate con una giocata sulle parate imposta) |
| e) combo con espulsione | **Superata** | −0,27 [−1,02; +0,48] (21.243 combo, con l'espulsione imposta); per numero di giocate: 3: −0,09; 4: −0,32; 5: −2,64 [−5,85; +0,27] (864 combo, IC comprende lo zero) |
| Espulsione da sola, totale entro 1 punto | **Superata** | previsto 17,33 %, osservato 16,72 %: +0,61 [−0,31; +1,50] |
| Espulsione, ogni lega entro 2,5 punti | **Superata** | Serie A +0,45, Premier League **+2,02** [+0,25; +3,65], Bundesliga −1,12, La Liga −0,29, Ligue 1 +1,85 |

**Nessuna soglia di arresto fallita** con la lettura del prereg appena descritta (decisione dell'utente del 1/12/2026: rilascio s7 approvato). Il **supplemento con quota equa 2,0-12,0 resta come conferma**, ed è **definito dopo aver visto i risultati** (non è una soglia del protocollo): su 21.243 combo da 6 giocate previsto 10,2 %, osservato 10,4 %, scarto −0,16 [−0,54; +0,24] (con parate −0,24 [−0,67; +0,19], con espulsione +0,23 [−0,40; +0,86]).

---

## A. I controlli del 14b con il codice di produzione (bersaglio analitico)

_Nota: in questo rapporto le colonne «T1» e «T2» sono entrambe lo scenario di produzione (T2 con bersaglio analitico); la sezione «6. combo» e il «Riepilogo» del rapporto del 14b sono sostituiti dalla sezione B (21.243 combo complete)._

## 1. Quanto spostano la marginale dei tiri in porta

Held-out (7081 partite). Media dei tiri in porta per squadra negli scenari, per variante; rapporto medio m'/m della ricalibrazione T2.

| variante | casa (media) | ospite (media) | casa vs produzione | ospite vs produzione |
|---|---|---|---|---|
| produzione (senza correzione) | 4.853 | 3.996 | +0.00% | +0.00% |
| M (correzione minima) | 4.880 | 4.027 | +0.56% | +0.79% |
| T1 troncamento | 4.854 | 3.996 | +0.01% | -0.00% |
| T2 troncamento + ricalibrazione | 4.854 | 3.996 | +0.01% | -0.00% |

Rapporto medio m'/m di T2: casa 0.9530, ospite 0.9421.

## 2. Soglia 2 — linee dei tiri in porta di produzione (held-out)

| linea | osservato | produzione | M | spost. M (punti) | T1 | spost. T1 | T2 | spost. T2 |
|---|---|---|---|---|---|---|---|---|
| casa 2.5 | 82.42% | 81.51% | 82.21% | +0.70 | 81.71% | +0.20 | 81.71% | +0.20 |
| casa 3.5 | 67.74% | 66.57% | 67.01% | +0.45 | 66.56% | -0.01 | 66.56% | -0.01 |
| casa 4.5 | 50.88% | 50.48% | 50.70% | +0.23 | 50.31% | -0.17 | 50.31% | -0.17 |
| casa 5.5 | 36.04% | 35.77% | 35.86% | +0.10 | 35.56% | -0.20 | 35.56% | -0.20 |
| casa 6.5 | 23.46% | 23.86% | 23.90% | +0.04 | 23.69% | -0.17 | 23.69% | -0.17 |
| ospite 2.5 | 71.18% | 71.74% | 72.50% | +0.76 | 71.82% | +0.08 | 71.82% | +0.08 |
| ospite 3.5 | 52.90% | 53.59% | 53.99% | +0.40 | 53.45% | -0.14 | 53.45% | -0.14 |
| ospite 4.5 | 35.87% | 36.69% | 36.86% | +0.17 | 36.47% | -0.22 | 36.47% | -0.22 |
| ospite 5.5 | 22.50% | 23.28% | 23.34% | +0.06 | 23.10% | -0.18 | 23.10% | -0.18 |
| ospite 6.5 | 13.63% | 13.85% | 13.87% | +0.02 | 13.74% | -0.11 | 13.74% | -0.11 |
| totale 7.5 | 64.48% | 63.85% | 64.65% | +0.79 | 63.79% | -0.06 | 63.79% | -0.06 |
| totale 8.5 | 51.43% | 51.32% | 51.96% | +0.64 | 51.19% | -0.14 | 51.19% | -0.14 |
| totale 9.5 | 38.71% | 39.23% | 39.69% | +0.46 | 39.06% | -0.17 | 39.06% | -0.17 |
| totale 10.5 | 27.44% | 28.54% | 28.86% | +0.31 | 28.40% | -0.14 | 28.40% | -0.14 |

Spostamento massimo (punti): M 0.79, T1 0.22, T2 0.22, S 5.10. Soglia ≤ 1: **M sì, T1 sì, T2 sì**.

## 3. Soglia 3 — log-loss delle parate (held-out)

| modello | log-loss (media delle due squadre) | Δ baseline − modello [IC 95%] | Δ_M = log-loss(M) − log-loss(modello) [IC 95%] |
|---|---|---|---|
| Baseline | 2.0328 |  |  |
| M | 2.0020 | +0.0307 [+0.0253; +0.0359] |  |
| S | 1.9966 | +0.0362 [+0.0307; +0.0412] | +0.0055 [+0.0029; +0.0080] |
| T1 | 1.9990 | +0.0338 [+0.0280; +0.0392] | +0.0031 [+0.0007; +0.0054] |
| T2 | 1.9990 | +0.0338 [+0.0280; +0.0392] | +0.0031 [+0.0007; +0.0054] |

T1 contro T2: log-loss(T1) − log-loss(T2) = +0.0000 [+0.0000; +0.0000]. Soglia: non peggiore di M ( fallisce se Δ_M < 0 con IC interamente sotto zero): **T1 supera, T2 supera**.

## 4. Soglia 1 — frequenza di 0, 1 e 2 parate per squadra (held-out; scarti in punti)

| parate | osservato | M prev. | scarto M [IC] | S prev. | scarto S [IC] | T1 prev. | scarto T1 [IC] | T2 prev. | scarto T2 [IC] |
|---|---|---|---|---|---|---|---|---|---|
| 0 | 7.75% | 10.16% | +2.42 [+2.00; +2.83] | 7.99% | +0.25 [-0.17; +0.66] | 7.58% | -0.17 [-0.59; +0.25] | 7.58% | -0.17 [-0.59; +0.25] |
| 1 | 16.72% | 15.24% | -1.48 [-2.19; -0.82] | 17.40% | +0.68 [-0.03; +1.34] | 16.88% | +0.16 [-0.54; +0.82] | 16.88% | +0.16 [-0.54; +0.82] |
| 2 | 20.92% | 19.52% | -1.40 [-2.04; -0.75] | 21.11% | +0.19 [-0.44; +0.84] | 21.18% | +0.25 [-0.38; +0.90] | 21.18% | +0.25 [-0.38; +0.90] |

Esito (regola: fallisce se |scarto| > 1 punto con IC che esclude lo zero): **M FALLITO**, **S superato**, **T1 superato**, **T2 superato**. Esito severo (IC interamente in ±1 punto): M no, S no, T1 sì, T2 sì.

## 5. Soglia 4 — calibrazione delle linee delle parate 1,5 / 2,5 / 3,5 / 4,5 (held-out; scarti in punti)

| linea | osservato | scarto baseline | M prev. | scarto M [IC] | S prev. | scarto S [IC] | T1 prev. | scarto T1 [IC] | T2 prev. | scarto T2 [IC] |
|---|---|---|---|---|---|---|---|---|---|---|
| 1.5 | 75.53% | -0.60 | 74.60% | -0.94 [-1.65; -0.25] | 74.61% | -0.92 [-1.63; -0.23] | 75.54% | +0.01 [-0.70; +0.70] | 75.54% | +0.01 [-0.70; +0.70] |
| 2.5 | 54.61% | -0.58 | 55.08% | +0.47 [-0.40; +1.32] | 53.49% | -1.12 [-1.98; -0.27] | 54.36% | -0.25 [-1.11; +0.61] | 54.36% | -0.25 [-1.11; +0.61] |
| 3.5 | 35.26% | -0.14 | 36.38% | +1.12 [+0.32; +1.90] | 34.56% | -0.70 [-1.49; +0.07] | 34.87% | -0.38 [-1.18; +0.39] | 34.87% | -0.38 [-1.18; +0.39] |
| 4.5 | 20.76% | +0.18 | 21.79% | +1.03 [+0.36; +1.69] | 20.54% | -0.22 [-0.89; +0.43] | 20.28% | -0.48 [-1.16; +0.17] | 20.28% | -0.48 [-1.16; +0.17] |

Soglia |scarto| ≤ 1 punto su tutte e quattro le linee: **M no** (max 1.12), **S no** (max 1.12), **T1 sì** (max 0.48), **T2 sì** (max 0.48).

---

## B. Combo held-out (algoritmo di produzione, 20.000 scenari per partita)

Lotti completati: 145 (partite coperte dalle combo proposte: 7081 su 7081).

| gruppo | N combo | previsto | osservato | scarto (punti) [IC 95%] | entro soglia |
|---|---|---|---|---|---|
| a) complessiva (combo proposte, 3-5 giocate) | 21243 | 36.7% | 36.5% | +0.20 [-0.53; +0.94] | sì |
| b) 2 giocate (generazione aggiuntiva) | 21243 | 37.7% | 38.2% | -0.48 [-1.06; +0.12] | sì |
| b) 3 giocate (proposte) | 15964 | 36.9% | 36.7% | +0.26 [-0.48; +0.99] | sì |
| b) 4 giocate (proposte) | 5046 | 36.0% | 35.9% | +0.05 [-1.33; +1.45] | sì |
| b) 5 giocate (proposte) | 233 | 35.9% | 36.1% | -0.16 [-6.73; +6.05] | sì |
| b) 6 giocate (generazione aggiuntiva) | 2 | 35.0% | 0.0% | +34.98 [+34.34; +35.62] | sì (gruppo < 2.000 combo; bootstrap degenere con 2 casi, decisione del 1/12: passa) |
| c) con tiri in porta (proposte) | 14673 | 36.2% | 35.9% | +0.37 [-0.42; +1.14] | sì |
| d) con parate (generate con parate imposte) | 21243 | 37.0% | 37.1% | -0.17 [-0.84; +0.50] | sì |
| e) con espulsione (generate con espulsione imposta) | 21243 | 36.1% | 36.3% | -0.27 [-1.02; +0.48] | sì |

Dettaglio per numero di giocate nei gruppi d) ed e) (descrittivo):

| gruppo | giocate | N | previsto | osservato | scarto (punti) [IC] |
|---|---|---|---|---|---|
| parate | 3 | 13407 | 37.4% | 37.7% | -0.23 [-1.08; +0.63] |
| parate | 4 | 7040 | 36.2% | 36.3% | -0.10 [-1.13; +0.96] |
| parate | 5 | 796 | 35.8% | 35.6% | +0.26 [-3.11; +3.57] |
| espulsione | 3 | 13637 | 36.0% | 36.1% | -0.09 [-0.99; +0.80] |
| espulsione | 4 | 6742 | 36.2% | 36.5% | -0.32 [-1.52; +0.82] |
| espulsione | 5 | 864 | 36.0% | 38.7% | -2.64 [-5.85; +0.27] |

Per lega, combo proposte (descrittivo):

| lega | N | previsto | osservato | scarto [IC] |
|---|---|---|---|---|
| Serie A | 4560 | 36.4% | 34.6% | +1.78 [+0.48; +3.07] |
| Premier League | 4560 | 36.9% | 36.7% | +0.25 [-1.41; +1.87] |
| Bundesliga | 3669 | 37.0% | 38.8% | -1.84 [-3.82; +0.17] |
| La Liga | 4560 | 36.5% | 36.9% | -0.42 [-1.66; +0.83] |
| Ligue 1 | 3894 | 36.7% | 35.7% | +0.95 [-0.78; +2.61] |

Per stagione, combo proposte (descrittivo):

| stagione | N | previsto | osservato | scarto [IC] |
|---|---|---|---|---|
| 2022/23 | 5478 | 36.6% | 36.6% | -0.02 [-1.38; +1.31] |
| 2023/24 | 5256 | 36.7% | 36.9% | -0.18 [-1.87; +1.50] |
| 2024/25 | 5253 | 36.8% | 36.3% | +0.49 [-1.01; +2.03] |
| 2025/26 | 5256 | 36.7% | 36.2% | +0.53 [-0.75; +1.65] |

Probabilità sotto indipendenza delle combo proposte: 25.2% (riferimento della produzione precedente: 25,7 %). Riferimento della validazione precedente su 21.243 combo: previsto 36,7 %, osservato 36,9 %.

## Supplemento (FUORI protocollo, definito dopo aver visto il risultato): 6 giocate con quota equa 2,0-12,0

Con la quota equa 2,0-3,0 del protocollo, 6 giocate di famiglie diverse non danno praticamente mai una combo valida (2 combo su 7.081 partite): il gruppo b) 6 giocate non e' misurabile cosi'. Qui lo stesso algoritmo con quota equa tra 2,0 e 12,0 (probabilità congiunta 8-50 %), catalogo di produzione piu' giocate nuove, 3 combo per partita.

| N combo | previsto | osservato | scarto (punti) [IC 95%] |
|---|---|---|---|
| 21243 | 10.2% | 10.4% | -0.16 [-0.54; +0.24] |

- con parate: N 18351, previsto 10.3%, osservato 10.5%, scarto -0.24 [-0.67; +0.19]
- con espulsione: N 7119, previsto 10.3%, osservato 10.0%, scarto +0.23 [-0.40; +0.86]

---

## C. Espulsione da sola (probabilità del modello C2 contro frequenza osservata)

| gruppo | N | previsto | osservato | scarto (punti) [IC 95%] |
|---|---|---|---|---|
| Totale held-out | 7081 | 17.33% | 16.72% | +0.61 [-0.31; +1.50] |
| Serie A | 1520 | 15.78% | 15.33% | +0.45 [-1.30; +2.19] |
| Premier League | 1520 | 12.55% | 10.53% | +2.02 [+0.25; +3.65] |
| Bundesliga | 1223 | 14.09% | 15.21% | -1.12 [-3.10; +0.87] |
| La Liga | 1520 | 22.08% | 22.37% | -0.29 [-2.40; +1.93] |
| Ligue 1 | 1298 | 22.27% | 20.42% | +1.85 [-0.48; +4.12] |
| 2022/23 | 1826 | 17.61% | 17.31% | +0.30 [-1.43; +1.96] |
| 2023/24 | 1752 | 17.69% | 16.55% | +1.14 [-0.80; +2.95] |
| 2024/25 | 1751 | 17.36% | 16.39% | +0.97 [-0.71; +2.53] |
| 2025/26 | 1752 | 16.67% | 16.61% | +0.06 [-1.54; +1.85] |
| 2026/27 (descrittivo) | 447 | 15.71% | 15.88% | -0.17 [-4.53; +2.94] |

Calibrazione per decili (held-out):

| decile | previsto | osservato | n |
|---|---|---|---|
| 1 | 10.1% | 10.7% | 709 |
| 2 | 11.8% | 9.6% | 708 |
| 3 | 13.0% | 12.9% | 708 |
| 4 | 14.4% | 15.4% | 708 |
| 5 | 15.9% | 14.8% | 708 |
| 6 | 17.6% | 18.4% | 708 |
| 7 | 19.6% | 19.2% | 708 |
| 8 | 21.4% | 20.1% | 708 |
| 9 | 23.2% | 21.0% | 708 |
| 10 | 26.4% | 25.1% | 708 |

Coerenza dello scenario: su 500 partite la frequenza dell'espulsione negli scenari (20.000) meno la probabilità del modello ha media +0.009 punti e scarto massimo 0.95 punti.

**Soglie:** totale entro 1 punto → superata (+0.61); ogni lega entro 2,5 punti → superata (massimo 2.02).

---

## Protocollo (scritto prima dei risultati)

# Rivalidazione del rilascio s7 (parate T2 + espulsioni C2) con il codice di produzione — protocollo

Scritto il 30/11/2026 PRIMA dei risultati. **Nessun push**: tutto in locale; se una soglia di arresto fallisce ci si ferma e si mostrano i numeri.
Codice sotto test: `predictions/mycombo.py` (`simulate` con T2 a bersaglio analitico, `tiri ← max(tiri, sot)`, parate, variabile espulsione), `predictions/reds.py` (modello C2), `models/reds.json`,
`models/mycombo_corr.json["red"]` (correlazioni dell'espulsione stimate sulle sole stagioni fino al 2021/22). Held-out 2022/23-2025/26 (7.081 partite valide); 2026/27 solo descrittivo.
Matrice di correlazione delle 12 variabili storiche: walk-forward (stagioni precedenti) come nella validazione di MyCombo; blocco dell'espulsione: quello del file (stimato fino al 2021/22).
La probabilità dell'espulsione è quella di `RedsModel` con le costanti (β, G) ristimate sulle sole stagioni precedenti a quella di test (come nel round 14) e i gialli attesi di produzione.

## A. I 5 controlli del 14b (bersaglio analitico)
Stessi controlli, stesse regole e stesse definizioni di `backtest/round14b_parts/prereg.md`, sulle parate dello scenario di produzione (5.000 scenari per partita, seme = riga, come nel 14b):
1 frequenze di 0/1/2 parate; 2 linee dei tiri in porta di produzione (|spostamento| ≤ 1 punto rispetto allo scenario senza correzione, riferimento dalla cache del round 14); 3 log-loss non peggiore di M;
4 linee delle parate 1,5-4,5 entro 1 punto; 5 combo (qui sulle 21.243 complete, vedi B). **Superati tutti**, altrimenti arresto.

## B. Combo held-out COMPLETE (a lotti riprendibili da 100 partite; 20.000 scenari, algoritmo di produzione)
Calibrazione = previsto − osservato (punti percentuali), IC 95 % a blocchi per settimana ISO (2000 ricampionamenti).
- **a) complessiva**: le combo che il sito propone (catalogo di sempre, 3-5 giocate, quota equa 2,0-3,0), 3 per partita (~21.243).
- **b) per numero di giocate (2, 3, 4, 5, 6)**: 3, 4 e 5 dalle combo proposte; **2 e 6** da due generazioni aggiuntive con lo stesso algoritmo (catalogo di produzione, 2 e 6 giocate, 3 combo per partita, quota equa 2,0-3,0; 1.000 candidate per le 2 giocate e 8.000 per le 6).
- **c) combo con almeno una giocata sui tiri in porta** (di squadra): tra le proposte.
- **d) combo con almeno una giocata sulle parate di squadra** e **e) con l'espulsione**: il sito NON le propone (solo «componi tu»). Per validarle l'algoritmo di produzione genera, per ogni partita, 3 combo con il catalogo di sempre più le giocate nuove, **imponendo** una giocata della famiglia nuova in ogni candidata (`must_family`: parate della casa o dell'ospite alternando per riga; espulsione sì/no). La selezione per |ln(p/p_indep)| porta alle combo in cui la dipendenza conta di più: è una prova severa, non un campione di quelle che sceglierà un utente.
  Giocate parate: linee di squadra Over/Under a metà intero più vicino alla media attesa (±1); espulsione: sì e no.
Esito reale delle parate = max(0, tiri in porta avversari − gol avversari) (football-data; limite autogol); espulsione = HR + AR ≥ 1.
**Soglie di arresto:**
- a) |scarto| ≤ 1 punto;
- ogni gruppo b)-e): |scarto| ≤ 1,5 punti **oppure** IC 95 % che comprende lo zero se il gruppo ha meno di 2.000 combo;
- **4 giocate**: |scarto| ≤ 1 punto (nel sottocampione del 14b era +1,00);
- i 5 controlli del 14b superati (A).

## C. Espulsione da sola
Probabilità prevista (media di P(≥ 1 rosso)) contro frequenza osservata sull'held-out, totale e per lega, con IC a blocchi. Soglie: **totale entro 1 punto, ogni lega entro 2,5 punti**. Descrittivo: calibrazione per decili, e coerenza tra la frequenza dell'evento negli scenari e la probabilità del modello.

## Regole generali
Nessuna soglia si cambia dopo aver visto i dati. Se una soglia fallisce: arresto, numeri in chiaro, nessuna pubblicazione. Il registro a carta e il sito non vengono toccati da questo passo (solo codice e file locali).
