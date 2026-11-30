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
