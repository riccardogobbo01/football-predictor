# ⚽ Football Predictor

Sistema predittivo per le partite delle top 5 leghe europee basato su:
- **Dixon-Coles** (modello Poisson con correzione per punteggi bassi)
- **ELO ratings** (ClubElo, aggiornamento giornaliero)

Tutte le fonti dati sono **gratuite**: football-data.org, Football-Data.co.uk CSV, ClubElo, Understat, Open-Meteo.

## Modello in produzione (pagina statica su GitHub Pages)

La pagina `docs/index.html` e `docs/predictions.json` sono generate da `scripts/generate_static.py` (workflow
**Daily predictions**, ogni giorno alle 07:00 UTC) con un **Poisson-stack**: due regressioni di Poisson (gol casa,
gol trasferta) su queste feature, tutte calcolate solo con partite precedenti:

| Feature | Cosa è |
|---|---|
| `dc_lmu`, `dc_lnu` | Dixon-Coles sui gol (xi=0.0018, finestra 5 anni) |
| `sot_lmu`, `sot_lnu` | Poisson attacco/difesa sui tiri in porta |
| `pi_gd`, `pi_diff` | pi-ratings |
| `xg_lmu`, `xg_lnu` | Dixon-Coles sugli xG Understat (ridge=2); solo nel modello `with_xg` |
| `eo_diff` | **Elo-Odds**: differenza di rating Elo casa − ospite prima della partita |

**Elo-Odds** (`backtest/eloodds.py`, K=200): un Elo per campionato in cui il «risultato» di ogni partita è la
probabilità implicita del mercato, `S = P(1) + 0.5·P(X)`, dalle quote di **chiusura** di football-data.co.uk
(colonne `AvgCH/AvgCD/AvgCA`, prima del 2019/20 Pinnacle in chiusura) senza margine (metodo power). I rating si
ricostruiscono ogni giorno da tutto lo storico (dal 2012/13) usando solo partite già giocate: le quote della partita da
prevedere non entrano mai. Squadra nuova = media dei 3 rating più bassi del campionato. Dove la chiusura di una partita
manca si usano le quote medie pre-partita (4 partite su 25.538 nello storico, tutte 2012-2018); senza nemmeno
quelle la partita non aggiorna i rating. Nel pannello di dettaglio il rating compare nel «Contesto».

Backtest walk-forward 2019/20 → oggi (12.751 partite, `python -m backtest.run_backtest`, risultati in
`backtest/results.md`): log-loss dello stack con xG da 0.9831 a **0.9798** con Elo-Odds (Δ +0.0033, IC 95% a blocchi per
settimana [+0.0018, +0.0048]; quote di chiusura 0.9701). Il guadagno è concentrato dal 2021/22 in poi. Gli esperimenti
del round 2 (porte chiuse, forze implicite DC, ricalibrazione 1X2) sono in `backtest/results_round2.md`: non portati in produzione.

**Allenamento**: workflow **Weekly stack training** (`scripts/train_stack.py`, lunedì 05:00 UTC) salva
`models/stack.json`. Se Understat non risponde **oppure** le quote storiche di chiusura non si scaricano o sono troppo
incomplete (file di stagione mancanti, meno del 95% di partite con quote in una stagione, assenti nelle partite recenti)
l'allenamento esce con errore senza toccare `models/stack.json`. Il job giornaliero si ferma (senza riscrivere `docs/`)
se nelle partite degli ultimi 60 giorni mancano le quote per più della metà.

**Statistiche attese e arbitro**: tiri, corner e gialli hanno un loro modello (Poisson attacco/difesa + regressioni di Poisson +
Binomiale Negativa sul totale, `backtest/stats_model.py`). Il modello dei **gialli** ha in più l'**effetto arbitro** (round 5,
`backtest/refeffect.py`): `log R`, con R = (Σ gialli osservati + k·m̄) / (Σ gialli attesi + k·m̄) sulle partite passate dell'arbitro
(k = 20 partite equivalenti di shrinkage, m̄ = media della lega), come regressore. Arbitro non ancora designato, sconosciuto o senza
storico = effetto zero. Backtest walk-forward (`python -m backtest.run_referee_backtest`): log-loss del totale gialli da 2.1186 a
2.1082, Δ +0.0104, IC 95% a blocchi per settimana [+0.0080, +0.0128]. L'arbitro designato viene dal campo `referees` di
football-data.org (lo stesso della chiave già usata per le partite); lo storico degli arbitri è in `data/referees/matches.csv`
(Transfermarkt 2016/17-2025/26 + football-data.org 2026/27, creato da `scripts/build_referee_history.py`) e prosegue nella colonna
`referee` di `docs/history.csv`. L'abbinamento dei nomi arbitro tra le fonti è la tabella esplicita `backtest/referee_aliases.py`.
Il training settimanale ricalcola gli effetti con le sole partite passate e li salva in `models/stack.json["referees"]`.
`history.csv` registra anche arbitro, data/ora della prima comparsa, gialli, tiri, tiri in porta e falli (totali) previsti e reali, i gol
del primo tempo previsti e reali, e `stats_version` (`config.STATS_VERSION`, separata da `MODEL_VERSION`, che riguarda solo il modello 1X2).

**Versioni `s3-gap` e `s4-intervalli` delle statistiche** (round 6, `backtest/stats_v3.py`, risultati in `backtest/results_round6.md`):
- **Tiri e tiri in porta**: i rating di attacco/difesa sono sostituiti dai **GAP ratings** di Wheatcroft (`backtest/gap.py`, quattro rating
  per squadra aggiornati partita dopo partita; parametri scelti sulle sole stagioni di validazione, `config.GAP_PARAMS`: tiri η=0.10, γ=1.0,
  tiri in porta η=0.05, γ=1.0). Per tiri, tiri in porta e totale il pannello mostra valore atteso e intervallo all'80%, più le linee Over/Under del totale.
  Lo stato dei GAP viene ricostruito ogni giorno dallo storico.
- **Falli**: blocco nuovo con effetto arbitro (stessa formula dei gialli, `models/stack.json["referees_fouls"]`). **Gialli**: solo il totale, con la riga dell'arbitro.
- **«Chi ne fa di più»** (più tiri, più gialli, più corner) e **handicap corner ±1,5** dalla copula gaussiana con marginali Binomiali Negative,
  integrazione numerica (nessuna simulazione); ρ stimato in training (tiri per campionato, corner e gialli unico).
- **Primo tempo**: quota dei gol del primo tempo per campionato stimata in training × gol attesi del modello 1X2; 1X2 al riposo e Over 0,5 / 1,5.
- Il pannello è diviso in sezioni richiudibili: Gol e risultati → Primo tempo → Tiri → Corner → Cartellini e falli → Contesto (le prime due aperte).
- **Intervalli** (`s4-intervalli`): per ogni statistica (tiri, tiri in porta, corner, gialli, falli), per squadra e totale, il pannello mostra l'intervallo di valori
  interi consecutivi centrato sui più probabili la cui probabilità reale è la più vicina all'80% (a parità la maggiore), con la probabilità accanto, ad es. «1–3 (78%)»
  (`stats_v3.nb_interval`). Verifica walk-forward in `backtest/results_intervals.md` (`python -I -X utf8 backtest/run_intervals.py`): scarto massimo tra probabilità
  dichiarata e frequenza reale 2,3 punti. I tiri hanno la dispersione (alpha) separata per casa e ospite (`alpha_home`/`alpha_away` in `models/stack.json`);
  con un solo alpha l'ospite era fuori dal criterio dei 3 punti. `python -I -X utf8 backtest/run_intervals_alpha.py` verifica che non peggiori le log-loss.
- **Livello stagionale** (`s5-livello`, round 7 fase 2, `backtest/results_round7.md`): per ogni lega, statistica e lato (casa/ospite) un moltiplicatore sulle medie
  attese, R = (Σ w·y + k·m̄)/(Σ w·μ + k·m̄) sulle partite precedenti della lega (w = 0,5^(giorni/(7·H)), μ = previsione fuori campione del modello), (H, k) per
  statistica in `config.LEVEL_PARAMS`, scelti sulle sole stagioni di validazione. Il registro delle somme giornaliere sta in `models/stack.json["stats_v3"]["level"]`
  (costruito dal training); ogni giorno le partite giocate dopo l'ultimo allenamento si aggiungono dallo storico (`bm_<statistica>_h/_a` = medie di base salvate
  al momento dell'emissione, `predictions/levels.py`). Nel pannello compare «Livello stagionale <statistica> <lega>: +X%» solo se il totale cambia di più del 5%.
- **Arbitri della Serie A** (`predictions/referee_sources.py`): AIA (`aia-figc.it/designazioni/can/`, 2 richieste per run, designazioni di solito il mercoledì per
  le partite da venerdì a lunedì) → fantacalcio.it (solo se l'AIA non e' utilizzabile) → football-data.org. Un cambio di struttura della pagina AIA non blocca il
  job: avviso nel log e ripiego. `history.csv` registra la fonte (`referee_source`); un arbitro nuovo ha effetto zero (alias in `AIA_ALIASES` per i cognomi ambigui,
  es. Colombo). Se football-data.org indica un arbitro diverso da quello AIA (cambio dell'ultimo momento) prevale football-data.org e il conflitto e' nel log.
- **Risultati da ESPN** (`predictions/espn.py`): quando football-data.co.uk non e' ancora aggiornato i risultati e le statistiche (gol dei 90 minuti, primo tempo, tiri, tiri in porta,
  corner, falli, gialli) delle partite di campionato vengono presi dallo scoreboard pubblico di ESPN (provvisori: `result_source` = `espn`, sostituiti dal CSV appena disponibile);
  per l'Europa League / Conference League (football-data.org: 403) e per le statistiche di tutte le coppe ESPN e' l'unica fonte. Confronto con il CSV su 346 partite 2026/27 (`backtest/round8_parts/ESPN.md`):
  gol e gol del primo tempo identici, tiri in porta 99-100%, falli 98-100%, corner 98%, tiri 97-98%, gialli di una squadra 93% (±1 nel resto).
- **Resoconto settimanale** (`scripts/weekly_report.py`, pagina `docs/resoconto.html` collegata dall'intestazione): ricalcolato a ogni esecuzione dallo storico; confronta le previsioni
  emesse prima del calcio d'inizio con i risultati reali (1X2 modello contro mercato, gol, Over/Under e BTTS, copertura degli intervalli e correlazione per statistica e per lega).
  `history.csv` conserva per questo `exp_h/exp_a`, `p_o15/p_o25/p_o35/p_btts`, `stats_json` (previsioni e intervalli emessi) e `stats_real_json` (valori reali per squadra);
  `scripts/backfill_issued.py` ricostruisce le colonne emesse dalle copie di `predictions.json` in git per le righe precedenti.
- **MyCombo** (`predictions/mycombo.py`, `predictions/mycombo_js.py`; solo campionati, nessun collegamento a bookmaker): per ogni partita 20.000 scenari coerenti con il modello (punteggio dalla
  matrice dei gol, primo tempo dalla quota di lega, tiri, tiri in porta, corner, gialli e falli con la copula gaussiana a 12 variabili `models/mycombo_corr.json`, stimata sui residui fuori campione;
  l'effetto arbitro e il livello stagionale sono nelle medie). Il pannello della partita propone 2-3 combo da 3-5 giocate con quota equa (1/probabilita' congiunta) tra 2,0 e 3,0, senza giocate
  ridondanti e senza combo quasi identiche, con la probabilita' «come se fossero indipendenti»; un campo per la quota Sisal calcola nel browser valore atteso e margine implicito (nulla viene
  salvato). La modalita' «componi tu» (2-6 giocate, linea a scelta, quota totale) usa 4.000 scenari della partita (`docs/mycombo/*.bin`, solo per le partite dei prossimi 4 giorni) e avverte
  se le giocate sono incompatibili (probabilita' zero). I **mercati totali** (tiri, tiri in porta, corner, falli, gialli, parate; Over/Under) sono la somma casa + ospite in ogni scenario salvato (il `.bin` ha 14 colonne: l'ultima sono i falli totali), nessun modello nuovo; linee = quelle del pannello partita piu' tutte le x,5 tra media attesa - 2 e + 2. Sui totali il pannello usa una Binomiale Negativa del totale, gli scenari la somma di due squadre correlate: con 20.000 scenari lo scarto e' sotto 1 punto per tiri, tiri in porta, corner e falli, fino a 2,8 punti per i gialli (totale piu' disperso nella simulazione); con i 4.000 scenari del sito si aggiunge il rumore di campionamento (errore standard fino a 0,8 punti). Le combo proposte non cambiano. Validazione walk-forward 2022/23-2025/26 su 21.243 combo (`backtest/results_mycombo.md`, protocollo in `backtest/mycombo_parts/prereg.md`):
  probabilita' prevista 36,7 %, frequenza reale 36,9 % (rifatta con il simulatore s7, `backtest/release_s7_parts/`: 36,7 % contro 36,5 %). Registro a carta in `docs/mycombo_history.csv` (combo proposte e, a partita finita, esito dal CSV di football-data) e sezione
  «MyCombo (registro a carta)» del resoconto. Se `models/mycombo_corr.json` manca la funzione si spegne e il resto del sito non cambia. Rifare la validazione: `backtest/run_mycombo.py`
  (PREP, SEASON, poi `run_mycombo_report.py`).
- **Parate ed espulsioni** (versione `s7-parate-rossi`, MyCombo `mc2-t2-rossi`; round 14/14b, `backtest/results_round14.md`, `results_round14b.md`, rivalidazione del rilascio in `backtest/release_s7_parts/`):
  (1) i tiri in porta dello scenario di MyCombo sono estratti **condizionati ai gol** (T2: troncamento a `sot >= gol` con il rango della copula e media NB ricalibrata in modo che la marginale resti quella
  del modello; `tiri >= tiri in porta`); parate della squadra = tiri in porta dell'avversario − gol dell'avversario (football-data.co.uk: gli autogol non sono separabili), mostrate nel pannello «Tiri»
  (media e linee 1,5-4,5 per squadra) e come giocate «componi tu»; (2) **espulsioni** (`predictions/reds.py`, costanti in `models/reds.json` da `backtest/fit_reds_cfg.py`): probabilita' di almeno un
  rosso = 1 − exp(−(λ casa + λ ospite)), λ = tasso di lega (tre stagioni complete) × livello recente (H = 52 settimane, k = 400) × (gialli attesi / media di lega)^β; **stima indicativa** (guadagno sul tasso
  medio di lega di 0,002 di log-loss, non significativo); sezione «Eventi rari» del pannello e giocata «Espulsione» in «componi tu» (variabile della copula, correlazioni in
  `models/mycombo_corr.json["red"]`, stimate fino al 2021/22 da `backtest/fit_mycombo_red.py`). **β e G di `models/reds.json` si ristimano a mano con `python -I -X utf8 backtest/fit_reds_cfg.py` (dopo `backtest/run_round14.py PREP`) a ogni inizio stagione: nessuna automazione per ora; il training settimanale non le aggiorna.** Le combo proposte dal sito usano il catalogo di sempre. `history.csv` ha le colonne `saves_pred_h/_a`,
  `sv_h_o15 … sv_a_o45`, `red_p` (congelate al calcio d'inizio) e `saves_real_h/_a`, `red_real` (dal CSV); il resoconto mostra la calibrazione settimanale. Nella sezione espulsioni del resoconto una lega e' segnalata in evidenza se il previsto si scosta dal reale di piu' di 2 punti dopo almeno 60 partite con previsione s7. Il registro a carta di MyCombo ha la colonna
  `mc_version` (righe precedenti = `mc1`); le combo «componi tu» si calcolano solo nel browser e non sono nel registro.
- **Monitoraggio a carta** (`predictions/paper_monitor.py`, sezione del resoconto; solo resoconto, nessun effetto sul modello): tre anomalie del round 11 con regole fissate l'11/11/2026 e
  solo partite giocate da quella data, dalle quote medie pre-partita di football-data.co.uk senza margine: (a) Serie A, ospite con probabilita' >= 45 %; (b) La Liga, favorita in casa >= 60 %;
  (c) pareggi tra squadre equilibrate (|p casa − p ospite| <= 10 punti, 5 campionati). Per ciascuna: partite, frequenza reale contro implicita, rendimento teorico a quota media, IC a blocchi
  per settimana da 30 partite in su. Il backtest di riferimento (round 11, V5-V6) e' nella tabella. **Ripiego**: il CSV stagionale di football-data.co.uk si aggiorna con 1-3 giorni di ritardo (e dopo le pause per le nazionali anche piu'); le partite che il CSV non ha ancora usano il risultato provvisorio ESPN e le quote medie pre-partita di fixtures.csv registrate all'emissione in `history.csv` (`odds_avg_h/d/a`, congelate dopo il calcio d'inizio come il resto dello storico); il CSV ha sempre la precedenza e il resoconto segna quante partite usano il ripiego. `scripts/backfill_odds.py` riempie a ritroso le quote delle partite dall'11/11/2026 (solo dove mancano).
- **Mercati secondari** (`predictions/odds_secondary.py`, The Odds API piano gratuito, 500 crediti/mese): raccoglie UNA istantanea per partita delle quote Over/Under di cartellini
  (`alternate_totals_cards`) e corner (`alternate_totals_corners`), regione `eu`, tra 40 e 3 ore prima del calcio d'inizio (di norma il giorno prima; Serie A: si attende l'arbitro fino a 16 ore prima).
  Costo: 1 credito per mercato che restituisce quote (risposta vuota = 0), al massimo 2 a partita; sopra il 90 % dei crediti mensili nessuna chiamata (scritto nel log e in
  `docs/odds_secondary_status.json`). Chiave mancante o non valida, rete o risposte anomale non fanno mai fallire la generazione. La chiave e' `ODDS_API_KEY` (secret di GitHub; in locale variabile
  d'ambiente o `.env`, mai nel codice o nei log). Dati in `docs/odds_secondary.csv` (una riga per partita, mercato, linea e bookmaker: quote Over/Under, probabilita' del mercato senza margine,
  probabilita' del modello sulla stessa linea al momento dell'istantanea, risultato reale a partita giocata); sezione «Mercati secondari (in raccolta)» del resoconto: partite registrate e, dalla
  200ª con risultato per mercato, log-loss del modello contro le quote senza margine (linea principale, IC a blocchi) e calibrazione. Prova della chiamata: `python scripts/odds_probe.py`.
  **Dal 12/12/2026 la raccolta e' vicino al calcio d'inizio** e non e' piu' nel giro giornaliero (`predict.yml` non ha piu' `ODDS_API_KEY`): `scripts/odds_snapshot.py`, avviato da `.github/workflows/odds.yml`
  (`workflow_dispatch`, gruppo di concorrenza `odds-snapshot`, secret `ODDS_API_KEY`), legge le partite da `docs/predictions.json` e registra UNA volta per partita le quote Over/Under di cartellini e corner
  nella finestra tra 30 e 150 minuti prima del calcio d'inizio (`snapshot_type` = near; le righe della raccolta precedente, 3-40 ore prima, sono `early`). Stesso costo in crediti (mercati che restituiscono quote
  × 1 regione); un giro senza partite nella finestra non fa nessuna chiamata; da 400 crediti usati solo Serie A, Premier League e Bundesliga, a 450 stop. Fa commit solo se `docs/odds_secondary.csv` cambia
  (righe nuove o risultati completati) e prima del push fa `git pull --rebase` (3 tentativi, pausa casuale; nessun push forzato; se fallisce il CSV del giro resta come artefatto per 7 giorni). Resoconto: sezione
  «Modello contro Pinnacle (vicino alla chiusura)» (solo righe near e Pinnacle, nessun verdetto prima di 300 partite con risultato per mercato) e, separata, la sezione della raccolta `early`.
  **Job cron-job.org `odds-orario`** (un solo job): URL `https://api.github.com/repos/riccardogobbo01/football-predictor/actions/workflows/odds.yml/dispatches`, POST, corpo `{"ref":"main"}`, stessi header e stesso token
  del job `predict`, **fuso Europe/Rome**, tutti i giorni, ore 10-20 al minuto 45 (11 giri al giorno; ogni calcio d'inizio degli ultimi 500 ha almeno due giri utili nella finestra 30-150 minuti).
- **Avviso di previsioni vecchie**: la pagina mostra un avviso rosso se `generated_at` ha piu' di 30 ore (calcolato nel browser).
- **Trigger esterno del job giornaliero** (opzionale: i cron di GitHub possono ritardare di ore o saltare). Procedura:
  1. Token: GitHub → Settings → Developer settings → Personal access tokens → *Fine-grained tokens* → Generate. Resource owner: il proprietario del repository; *Only select
     repositories* → `riccardogobbo01/football-predictor`; *Repository permissions* → **Actions: Read and write** (il resto «No access»; *Metadata: Read* si aggiunge da solo); scadenza
     massima 1 anno (segnarsi la data). Il token non puo' leggere il codice ne' fare push: puo' solo avviare i workflow di questo repository.
  2. cron-job.org → *Create cronjob*. Title: `predict`. URL: `https://api.github.com/repos/riccardogobbo01/football-predictor/actions/workflows/predict.yml/dispatches`.
     *Advanced*: Request method **POST**; Request body `{"ref":"main"}`; Headers: `Accept: application/vnd.github+json`, `Authorization: Bearer <TOKEN>`,
     `X-GitHub-Api-Version: 2022-11-28`, `Content-Type: application/json`, `User-Agent: cron-job.org`. Timezone UTC.
  3. Orari (UTC): 04:17 ogni giorno; secondo job 09:17 (o 09:07, piu' margine sulle domeniche con calcio d'inizio alle 10:30) venerdi-lunedi. Risposta attesa: HTTP 204; attivare
     «Notify on failure» (e «after N failures»).
  4. I cron di GitHub restano come ripiego: un doppio avvio e' innocuo (i job si accodano per `concurrency`, le righe gia' iniziate non si riscrivono).
  Il token si puo' provare con `curl -X POST -H "Authorization: Bearer <TOKEN>" -H "Accept: application/vnd.github+json" -d '{"ref":"main"}' <URL>` (204 = avviato).
- **Training con Understat giu'** (`backtest/understat.py: load_xg_cached`): gli xG necessari (1,4 MB, ordinati per data) sono in `data/understat/xg.csv`, riscritti a ogni
  allenamento in cui Understat risponde. Se non risponde il training usa la cache, lo scrive nel log («xG FERMI AL <data>»), in `models/stack.json` (`meta.xg`: sorgente, data,
  giorni, modalita') e nel resoconto; il modello con xG si allena solo con partite fino alla data della cache (nessun xG successivo). Con la cache piu' vecchia di 30 giorni si
  allena solo il modello `without_xg` (`models` senza `with_xg`; il sito usa `without_xg` per tutte le partite con il motivo «xG fermi al ...»). Senza cache il training fallisce come prima.
  Perche' la cache si aggiorni in CI il passo «Commit and push» di `train.yml` deve aggiungere anche il file: `git add models/stack.json data/understat/xg.csv`.
  Test con Understat simulato giu': `UNDERSTAT_SIMULATE_DOWN=1` (e `XG_CACHE_TODAY=AAAA-MM-GG` per simulare la data), `STACK_OUT_PATH` per non toccare `models/stack.json`.
- **Storico congelato al calcio d'inizio**: `history.csv` ha la colonna `kickoff` (UTC); dopo quell'istante una riga non si riscrive piu' e una partita gia' iniziata
  senza previsione non viene aggiunta. `p_o25` = probabilita' di Over 2,5 emessa, usata dal riquadro di monitoraggio (calibrazione dell'Over 2,5: previsto medio
  contro reale); `scripts/backfill_issued.py` la ricostruisce dalle copie di `predictions.json` in git per le righe precedenti.
- `python -I -X utf8 backtest/run_round6_prod.py` riproduce con il codice di produzione i risultati della fase 1 del round 6.

- **Caccia al valore** (`predictions/caccia.py`, sezione del sito sotto il monitoraggio e archivio `docs/caccia_valore.csv`; nessun accesso a bookmaker, solo da controllare a mano su Sisal MyCombo): per le partite di campionato dei prossimi 3 giorni cerca, negli stessi 20.000 scenari delle combo del sito, tutte le combo da 2 e 3 giocate con soli mercati Sisal (1X2, doppia chance, gol O/U, Gol/No Gol, corner, gialli, tiri in porta; squadra e totali), ogni giocata con probabilita' >= 1/3 e quota equa della combo tra 2,00 e 5,00. Punteggio = premio di correlazione (P congiunta / prodotto delle P singole) x (1 + bonus: +10 % se c'e' una giocata sui gialli e l'arbitro designato sposta i gialli di almeno 0,5; +5 % se il livello stagionale dei gialli di lega si scosta di almeno 5 %). Non si combinano due giocate dello stesso mercato, ne' una giocata di squadra con il totale della stessa statistica (sovrapposizione aritmetica), ne' giocate ridondanti (P(B|A) >= 0,97). Lista: prime 10, al massimo 2 per partita (senza giocate in comune), con **QUOTA SOGLIA** = quota equa x 1,05 (2 giocate) o x 1,08 (3). Ogni emissione sostituisce, fino al calcio d'inizio, la lista della partita nel CSV (come `docs/mycombo_history.csv`) e a partita finita si chiude con l'esito dal CSV di football-data. Il premio piu' alto tende a premiare anche gli errori di stima: lo storico serve a misurare se queste combo si realizzano con la frequenza prevista.
- **Archivio quote MyCombo** (round 20, `backtest/round20_parts/prereg.md`; solo locale, nessuno scraping dei bookmaker, la produzione non cambia): in «componi tu» il pulsante **Copia per archivio** copia negli appunti una riga JSON
  (id partita `lega|data|casa|ospite`, gambe come codici del catalogo, probabilita' del modello, quota equa, `mc_version`, `STATS_VERSION`, data/ora dell'emissione; nessun dato personale, nessuna chiamata di rete).
  `python scripts/quotes.py add` (incolla la riga; bookmaker, quota, giocata s/n, puntata facoltativa; piu' bookmaker sulla stessa combo; rifiuta partite gia' iniziate e avvisa se la riga non viene dalle previsioni
  correnti; backup datato a ogni add), `settle` (chiude con `docs/history.csv` + statistiche reali, stessa `eval_spec` del registro a carta), `report` (data/private/report_quotes.html: margine implicito, EV, vinte contro attese
  con IC a blocchi settimanali e P&L a carta per famiglia, bookmaker e numero di giocate, verdetto per famiglia solo da 200 combo chiuse, elenco delle combo con EV > 0). Dati in `data/private/` (in `.gitignore`).

- **Raccolta ESPN in avanti** (`scripts/espn_collect.py`, round 13, `backtest/round13_parts/ESPN.md`; nessun effetto su modello e sito): dopo la generazione, il workflow giornaliero scarica il riepilogo ESPN delle partite di campionato giocate dal 1/12/2026 e non ancora raccolte
  (tetto 60 per giro, pausa >= 2 s, un solo nuovo tentativo; se ESPN fallisce il workflow continua) e salva in `data/espn/` (con commit) eventi (gol, autogol, rigori, gialli, rossi con `second_yellow`, cambi), giocatori, statistiche di squadra e una riga per partita con i controlli
  (gol degli eventi = risultato, somma dei giocatori = squadra) e il confronto con football-data. Niente raccolta storica (termini d'uso); i JSON grezzi restano in `data/cache/` (ignorata).

## Regole di sviluppo
- **The Odds API non va mai chiamata da copie di prova, anteprime locali o script di backtest** (ogni chiamata consuma i 500 crediti mensili del piano gratuito). Prima di lanciare `scripts/generate_static.py` o qualsiasi codice che importi
  `predictions.odds_secondary` fuori da GitHub Actions imposta `ODDS_API_DISABLED=1` (PowerShell: `$env:ODDS_API_DISABLED = "1"`): `odds_secondary.load_key()` restituisce chiave vuota anche se `ODDS_API_KEY` e' nell'ambiente
  o nel file `.env`, e `run()` non fa nessuna chiamata di rete (stato «raccolta saltata»). In alternativa lavora in una copia senza `.env`. Solo `scripts/odds_probe.py` senza il flag chiama l'API, e solo su richiesta esplicita.
- Nessuna chiave (The Odds API, football-data.org, API-Football) nel codice, nei log o in chat: variabile d'ambiente o `.env` (ignorato da git).
- Gli script di `backtest/` non toccano `docs/`, `models/` e `predictions/` se non e' scritto nel protocollo del round; le correzioni al simulatore si provano nel codice del round prima di entrare in produzione.
- Commit e push solo su richiesta esplicita; modifiche ai workflow le fa l'utente.

## Avvio locale

```bash
pip install -r requirements.txt
cp .env.example .env   # compila le API keys
python app.py          # apri http://localhost:5000
```

## Struttura

```
app.py            — Dashboard web (Flask)
main.py           — CLI
config.py         — Configurazione e API keys
collectors/       — Download dati (fdo, csv, elo, xg, meteo)
db/               — Schema SQLite
features/         — Feature engineering
predictions/      — Modello Dixon-Coles
scripts/          — Utility: init, aggiornamento giornaliero, prossimo turno
```

## Deploy su Railway

1. Crea un nuovo progetto su [railway.app](https://railway.app)
2. Connetti questo repo GitHub
3. Aggiungi un **volume** montato su `/data`
4. Imposta le variabili d'ambiente (vedi `.env.example`):
   - `FOOTBALL_DATA_ORG_KEY`
   - `DB_PATH=/data/football.db`
5. Al primo avvio esegui: `python scripts/init_railway.py`

Il cron giornaliero (`0 6 * * *`) esegue `scripts/daily_update.py` automaticamente.

## Licenza

MIT
