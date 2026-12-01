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

