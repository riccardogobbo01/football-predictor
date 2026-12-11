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

## Risultati (held-out 2022/23-2025/26; 7081 partite, 84946 combo trasversali appaiate)

### Metrica primaria: log-loss delle combo trasversali (Δ = V0 − candidata; positivo = migliora)

| variante | log-loss | Δ log-loss [IC 95%] | Δ Brier [IC 95%] |
|---|---|---|---|
| V0 (produzione, copula 2019/20-2021/22) | 0.36210 |  |  |
| V0w | 0.36212 | -0.00001 [-0.00006; +0.00003] | -0.00000 [-0.00001; +0.00001] |
| V1 | 0.36199 | +0.00011 [+0.00001; +0.00021] | +0.00003 [+0.00000; +0.00005] |
| V2 | 0.36198 | +0.00012 [-0.00000; +0.00024] | +0.00004 [+0.00001; +0.00007] |

### Calibrazione (previsto − osservato, punti, IC a blocchi; soglie del rilascio s7: complessiva ≤ 1, gruppi ≤ 1,5 o IC con lo zero se < 2.000 combo, 4 giocate ≤ 1)

| gruppo | N combo | osservato | V0 | V1 | V2 |
|---|---|---|---|---|---|
| complessiva | 84946 | 14.3% | +0.06 [-0.15; +0.27] | +0.06 [-0.15; +0.27] | +0.06 [-0.15; +0.27] |
| 2 giocate | 21330 | 25.9% | -0.10 [-0.63; +0.39] | -0.11 [-0.64; +0.39] | -0.11 [-0.64; +0.39] |
| 3 giocate | 32627 | 13.3% | +0.10 [-0.22; +0.43] | +0.10 [-0.22; +0.42] | +0.10 [-0.22; +0.43] |
| 4 giocate | 25754 | 7.7% | +0.15 [-0.17; +0.44] | +0.15 [-0.17; +0.44] | +0.14 [-0.18; +0.44] |
| 5 giocate | 5235 | 5.5% | +0.07 [-0.50; +0.63] | +0.08 [-0.49; +0.63] | +0.08 [-0.49; +0.63] |
| risultato × corner | 27543 | 11.4% | +0.04 [-0.32; +0.40] | +0.04 [-0.32; +0.40] | +0.04 [-0.32; +0.40] |
| risultato × gialli | 26552 | 11.5% | -0.07 [-0.42; +0.25] | -0.07 [-0.42; +0.25] | -0.07 [-0.42; +0.25] |
| risultato × falli | 27795 | 11.3% | +0.01 [-0.33; +0.35] | +0.00 [-0.34; +0.34] | +0.00 [-0.34; +0.34] |

### Conservazione delle marginali: scarto massimo delle linee di produzione contro V0 (punti, media sull'held-out; soglia < 0,3)

| variante | scarto massimo (punti) | < 0,3 |
|---|---|---|
| V1 | 1.726 | **NO** |
| V2 | 1.925 | **NO** |

### Verdetto

| candidata | log-loss migliora con IC > 0 | nessuna soglia di calibrazione peggiora | marginali < 0,3 punti | esito |
|---|---|---|---|---|
| V1 | sì | sì | no | non entra |
| V2 | no | sì | no | non entra |

V1 contro V2: Δ log-loss (V1 − V2) +0.00001 [-0.00007; +0.00009]. **Verdetto: non entra.**

### Δ log-loss per famiglia (descrittivo)

| famiglia | N | Δ V1 | Δ V2 |
|---|---|---|---|
| risultato × corner | 27543 | +0.00023 [+0.00006; +0.00041] | +0.00022 [+0.00000; +0.00043] |
| risultato × gialli | 26552 | +0.00030 [+0.00013; +0.00048] | +0.00032 [+0.00008; +0.00055] |
| risultato × falli | 27795 | +0.00020 [+0.00003; +0.00037] | +0.00023 [+0.00001; +0.00044] |
| solo gol × statistiche | 40174 | +0.00000 [-0.00013; +0.00013] | +0.00001 [-0.00013; +0.00015] |

### Moltiplicatori V1 stimati su 5377 partite 2019/20-2021/22 (classi dello scarto finale della squadra: ≤ −2, −1, 0, +1, ≥ +2; k = 30)

| statistica | lato | ≤ −2 | −1 | 0 | +1 | ≥ +2 |
|---|---|---|---|---|---|---|
| tiri | casa | 0.957 | 1.007 | 1.006 | 0.967 | 1.038 |
| tiri | ospite | 0.953 | 1.020 | 0.982 | 1.001 | 1.075 |
| sot | casa | 0.816 | 0.869 | 0.918 | 1.003 | 1.244 |
| sot | ospite | 0.837 | 0.899 | 0.924 | 1.071 | 1.309 |
| corner | casa | 1.044 | 1.094 | 1.046 | 0.931 | 0.914 |
| corner | ospite | 1.020 | 1.078 | 0.980 | 0.959 | 0.909 |
| gialli | casa | 0.964 | 1.042 | 1.054 | 1.057 | 0.866 |
| gialli | ospite | 0.918 | 1.037 | 1.037 | 1.076 | 0.897 |
| falli | casa | 0.962 | 0.999 | 1.011 | 1.018 | 0.988 |
| falli | ospite | 0.955 | 1.011 | 1.017 | 1.013 | 0.977 |

### Correlazione (copula 12×12) stimata fino al 2021/22: scarto massimo e medio delle candidate contro V0

| candidata | massimo | medio |
|---|---|---|
| V1 | 0.161 | 0.0261 |
| V2 | 0.185 | 0.0291 |

### Dettaglio dello scostamento delle marginali: le 8 linee con lo scarto maggiore (V1, V2 contro V0, punti)

| linea | V0 | V1 | V2 |
|---|---|---|---|
| tiri in porta casa, linea bassa | 63,8 % | −1,73 | −1,93 |
| tiri in porta ospite, linea bassa | 65,6 % | −1,56 | −1,72 |
| tiri in porta totali, linea 1 | 63,8 % | −1,31 | −1,39 |
| tiri in porta ospite, linea 2 | 45,8 % | −0,93 | −1,05 |
| tiri in porta casa, linea 2 | 46,1 % | −0,87 | −1,03 |
| tiri in porta totali, linea 4 | 28,4 % | +0,87 | +0,91 |
| tiri in porta totali, linea 2 | 51,2 % | −0,55 | −0,59 |
| corner casa, linea 1 | 60,6 % | −0,22 | −0,25 |

Massimo per statistica (V1): tiri 0,14, tiri in porta 1,73, corner 0,22, gialli 0,20, falli 0,07.

---

## Protocollo (scritto prima dei risultati)

# Round 16a — statistiche condizionate allo scarto finale dello scenario (solo backtest)

**La produzione non si tocca** (nessun file di `predictions/`, `scripts/`, `models/`, `docs/`; il simulatore condizionato vive nel codice del round). Protocollo scritto l'11/12/2026 PRIMA di qualsiasi risultato.

## Ipotesi
Nel simulatore di MyCombo tiri, tiri in porta, corner, falli e gialli sono legati ai gol da una copula gaussiana a correlazioni medie. Ipotesi: dipendono dallo **scarto finale** dello scenario in modo non lineare (chi perde batte più corner, chi vince commette meno falli…) e una correlazione media lo appiattisce.
**Limite dichiarato**: con i totali di football-data.co.uk si stima il condizionamento sullo scarto **finale**, non minuto per minuto (lo stato di gara durante la partita non è osservabile: una squadra che ha vinto 1-0 all'85' dopo aver pareggiato per 80' non si distingue da una che è sempre stata avanti).

## Dati e stime (solo stagioni fino al 2021/22)
Universo e previsioni fuori campione come in MyCombo (`backtest/run_mycombo.get_universe`): righe valide 2019/20-2021/22 per la stima (5.377 partite), **held-out 2022/23-2025/26** (7.081 partite) per la valutazione; 2026/27 non usato. Medie di produzione (livello e arbitro compresi), dispersioni per squadra e matrice dei gol dello stack come in produzione (rilascio s7: tiri in porta con T2).

### Moltiplicatori (V1)
Per statistica s ∈ {tiri, tiri in porta, corner, falli, gialli}, lato L ∈ {casa, ospite} e classe dello scarto finale **della squadra** d ∈ {≤ −2, −1, 0, +1, ≥ +2}: `m(s, L, d) = (Σ y + k·μ̄) / (Σ μ + k·μ̄)`, somme sulle partite di stima in cui la squadra di lato L ha chiuso con scarto in quella classe, y = valore reale, μ = media di produzione della squadra, μ̄ = media di μ su tutte le partite di stima (stessa statistica e lato); **k = 30 partite** (shrinkage verso 1; fissato ora, non tarato: non c'è una validazione indipendente).
### Interazione con il favorito (V2)
Favorito pre-partita = la squadra con la maggiore probabilità di vittoria nella matrice dei punteggi della partita (a parità, la casa). Cella (s, L, d, ruolo ∈ {favorita, sfavorita}): `m2 = (Σ y + k·m1(s, L, d)·μ̄_cella) / (Σ μ + k·μ̄_cella)` con lo stesso k = 30, cioè con shrinkage verso il moltiplicatore V1 della stessa classe. Le tre situazioni «vince il favorito / vince lo sfavorito / pari» sono le celle con d > 0 per la favorita, d > 0 per la sfavorita e d = 0.

### Conservazione delle marginali, partita per partita
Per ogni partita, statistica e lato il fattore applicato in uno scenario con scarto finale d è **m_d / Σ_d' P(d')·m_d'**, con P(d') = probabilità della classe d' nella matrice dei punteggi di **quella partita** (V2: stessi moltiplicatori della cella del ruolo di quella partita). La media di ogni statistica per partita resta quella di produzione per costruzione. Per i tiri in porta il fattore moltiplica la media della NB prima del troncamento T2 (la ricalibrazione T2 riporta comunque la media al valore analitico di produzione). **Verifica**: probabilità Over delle linee di produzione (totali di `stats_v3.STATS3` e linee di squadra attorno alla media, per le 5 statistiche) mediate sull'held-out; **scarto massimo contro V0 < 0,3 punti**. Se non è rispettato il candidato non entra.

### Copula ristimata sui residui (sempre fino al 2021/22)
Per ogni candidato, punti normali (PIT randomizzata) dei valori reali sotto la marginale NB **condizionata allo scarto reale** (media = μ·fattore normalizzato della partita); i punti normali dei gol restano quelli già in uso. Matrice di correlazione 12×12 stimata sulle partite 2019/20-2021/22. **V0 = produzione attuale** (copula sui punti normali non condizionati) **con la copula stimata sulle stesse partite 2019/20-2021/22** (così il confronto è a parità di finestra di stima); come riferimento non candidato si riporta anche V0w = produzione con la copula walk-forward del rilascio s7.

## Candidate (elenco chiuso)
- **V0** produzione attuale;
- **V1** scarto finale, 5 classi;
- **V2** V1 più l'interazione con il favorito, stessa normalizzazione.

## Combo di valutazione (appaiate)
Per ogni partita dell'held-out si fissa, **senza usare la probabilità di nessuna candidata per scegliere**, un insieme di 12 combo casuali (seme = riga), uguale per tutte le candidate; ognuna si valuta con le probabilità di V0, V1 e V2 (e V0w) sugli stessi 20.000 scenari-per-candidata e con l'esito reale. Campione **completo** (7.081 partite): il costo è solo la simulazione (nessuna generazione di combo).
Costruzione: n_A ∈ {1, 2} giocate su **risultato o gol** (1/X/2, doppia chance, Over/Under 1,5-2,5-3,5, Gol/No Gol, famiglie distinte) più n_S ∈ {1, 2, 3} giocate su **statistiche** da domini distinti tra corner, falli e gialli (totali o di squadra, Over/Under su una delle tre linee attorno alla media di produzione); struttura estratta uniformemente tra (n_A, n_S) ∈ {(1,1), (1,2), (2,1), (1,3), (2,2), (2,3)}, cioè 2, 3, 3, 4, 4, 5 giocate. Filtro neutro: ogni giocata con probabilità marginale di V0 tra 0,2 e 0,85 (le marginali sono quelle di produzione per tutte), prodotto delle marginali ≥ 0,03. Sono tutte combo «trasversali» (risultato o gol + almeno una tra corner, falli e gialli).
Le giocate sui falli non sono nel catalogo di produzione: qui si usano solo per la validazione (nessun effetto sul sito).

## Metriche (held-out, appaiate)
- **Primaria: log-loss delle combo** (probabilità limitata a [1e-4, 1 − 1e-4]); Δ = log-loss(V0) − log-loss(V), positivo = la candidata migliora, **IC 95 % a blocchi per settimana ISO** (2000 ricampionamenti). Si riporta anche il Brier.
- **Calibrazione** (previsto − osservato, punti, IC a blocchi): complessiva; per numero di giocate (2, 3, 4, 5); per famiglia **risultato × corner, risultato × gialli, risultato × falli** (combo che contengono una giocata sul risultato 1X2/doppia chance e una sulla statistica indicata).
- **Soglie del rilascio s7**: complessiva |scarto| ≤ 1 punto; ogni gruppo (numero di giocate o famiglia) |scarto| ≤ 1,5 punti **oppure** IC che comprende lo zero se il gruppo ha meno di 2.000 combo; 4 giocate ≤ 1 punto. «Peggiora» = una soglia superata da V0 non lo è dalla candidata.
- Diagnostica: moltiplicatori stimati (V1) e confronto della matrice di correlazione; Δ per famiglia; Δ per lega (descrittivo).

## Verdetto (solo sull'held-out)
Una candidata **entra** solo se (1) la log-loss delle combo migliora con IC che esclude lo zero, (2) nessuna soglia di calibrazione peggiora, (3) lo scarto massimo delle linee di produzione contro V0 è < 0,3 punti. Se entrano sia V1 sia V2 si sceglie V1, salvo che V2 batta V1 con IC che esclude lo zero sulla stessa metrica. Altrimenti **non entra** (nessuna classe «indicativa»: è una modifica al simulatore che cambierebbe tutte le combo). Nessuna soglia o definizione cambia dopo aver visto i dati.

## Limiti dichiarati
Scarto finale e non per minuto; 3 stagioni di stima (5.377 partite) per 50 moltiplicatori (V1) e 100 (V2) con k = 30; le combo di valutazione sono casuali e non quelle scelte dal sito; le giocate sui falli non sono in catalogo; il confronto V0/V1/V2 usa la copula stimata sulla stessa finestra (V0w è solo un riferimento).
