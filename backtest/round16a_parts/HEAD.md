# Round 16a — statistiche condizionate allo scarto finale dello scenario (solo backtest)

**La produzione non è stata toccata.** Protocollo scritto prima dei risultati (in fondo). Rilancio: `python -I -X utf8 backtest/run_round16a.py PREP`, `CHUNKS <w> <n>` (lotti riprendibili da 100 partite), `REPORT`.

---

## Sintesi

| Domanda | Risposta |
|---|---|
| Le statistiche dipendono dallo scarto finale in modo non lineare? | **Sì, per tiri in porta e corner; poco per gialli; quasi per niente per falli e tiri.** Moltiplicatori stimati sul 2019/20-2021/22: tiri in porta 0,82 (perdendo di 2+) → 1,24 (vincendo di 2+) per la casa; corner 1,09 (perdendo di 1) → 0,91 (vincendo di 2+); gialli 0,87 per chi vince di 2+; falli tra 0,96 e 1,02; tiri tra 0,95 e 1,08 |
| Conservazione delle marginali (scarto massimo delle linee di produzione < 0,3 punti) | **Non rispettata**: V1 1,73 punti, V2 1,93. Tutto per i **tiri in porta** (le linee basse, es. «casa Over 2,5»: −1,7 punti; le linee del totale: da −1,3 a +0,9); tiri, corner, falli e gialli restano sotto 0,22 punti. Il condizionamento rende la distribuzione dei tiri in porta più dispersa (mistura di medie diverse) pur con la media identica, e si somma al troncamento T2 già legato ai gol |
| Log-loss delle combo trasversali (84.946 combo su 7.081 partite, appaiate) | **V1: Δ = +0,00011 [+0,00001; +0,00021]** (IC esclude lo zero, ma l'effetto è 0,03 % della log-loss); **V2: +0,00012 [−0,00000; +0,00024]** (IC comprende lo zero); V1 contro V2 indistinguibili (Δ +0,00001 [−0,00007; +0,00009]). Gain per famiglia: risultato × corner +0,00023, × gialli +0,00030, × falli +0,00020 (V1); solo gol × statistiche 0,00000 |
| Calibrazione (soglie del rilascio s7) | **Nessuna soglia peggiora**, ma **non cambia nulla**: complessiva +0,06 punti per V0, V1 e V2; 4 giocate +0,15/+0,15/+0,14; risultato × corner/gialli/falli entro ±0,1 punti in tutte le varianti. V0 era già calibrato |
| Riferimento V0w (produzione con la copula walk-forward del rilascio) | Δ −0,00001 [−0,00006; +0,00003] contro V0: la finestra di stima della copula non conta |
| **Verdetto** | **Non entra** (né V1 né V2). La metrica primaria migliora con V1, ma per un guadagno irrilevante, e la condizione sulle marginali dei tiri in porta fallisce per costruzione del prereg. La copula a correlazione media non era un collo di bottiglia per queste combo |

## Commento

**1. L'ipotesi è vera nella direzione, ma conta poco sulle combo.** I moltiplicatori hanno la struttura attesa (corner e tiri in porta crescono per chi è dietro/avanti in modo opposto, i gialli calano per chi vince largamente), ma la copula media aveva già catturato la parte lineare: sulle 84.946 combo risultato/gol × corner/falli/gialli la log-loss cambia al quarto decimale (+0,0001) e la calibrazione di tutti i gruppi resta dentro lo 0,2 punti. Non c'è margine da recuperare sulle famiglie richieste.

**2. Il fallimento delle marginali è dei tiri in porta, non delle altre statistiche.** Con i moltiplicatori normalizzati partita per partita le medie sono conservate (verificato su una partita: 3,825 contro 3,817 corner), le linee di corner, falli, gialli e tiri si spostano di meno di 0,22 punti, ma i tiri in porta sono già condizionati ai gol (T2, troncamento a sot ≥ gol): sommare il moltiplicatore sullo scarto finale rende la distribuzione più larga e sposta fino a 1,7 punti le linee basse. Una variante senza i tiri in porta (solo tiri, corner, falli, gialli) rispetterebbe la soglia sulle marginali, ma **non è nell'elenco chiuso** di questo round e, per quanto sopra, il guadagno atteso resterebbe dell'ordine di 0,0001 di log-loss.

**3. Limiti.** Scarto finale e non per minuto; stima su 3 stagioni (5.377 partite) con k = 30 fissato; combo di valutazione casuali e non quelle del sito; giocate sui falli solo di validazione. La copula di V0 è stimata sulla stessa finestra di V1 e V2 (con la copula del rilascio s7 il risultato è identico: V0w).

---

