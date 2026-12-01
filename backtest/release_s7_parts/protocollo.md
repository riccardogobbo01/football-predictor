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
