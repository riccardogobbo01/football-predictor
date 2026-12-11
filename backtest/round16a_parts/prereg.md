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
