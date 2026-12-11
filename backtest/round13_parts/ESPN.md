# Round 13 — ESPN come seconda fonte per eventi e giocatori (sonda del 1/12/2026)

## Decisione (11/12/2026)
**Niente raccolta storica da ESPN**: i termini Disney/ESPN vietano l'estrazione automatizzata (non verificati direttamente da me, ma è la posizione adottata); stessa regola di FotMob (`FONTI.md`). Resta solo una **raccolta in avanti, a basso volume**, per le partite di campionato giocate dal 1/12/2026 (sezione 10), che è dello stesso ordine di grandezza dell'uso già in produzione (scoreboard giornaliero come ripiego dei risultati). Nessun download di stagioni passate.


Solo sonda: **46 richieste locali** (tetto 48; pausa 1,5 s; contatore in `data/cache/espn_probe/count.json`) più 3 da GitHub Actions; nessun download massivo, produzione non toccata. Strumenti: `scripts/espn_probe.py` (modi `board`, `summary`, `depth`, `ci`), `scripts/espn_probe_analysis.py` (analisi offline delle 10 partite), passo ESPN in `.github/workflows/probe_sources.yml`. Risposte grezze in `data/cache/espn_probe/` (ignorata da git). Richieste «sprecate»: 2 intervalli di date (HTTP 400: ESPN accetta una sola data per richiesta) e 2 per un rigore che non c'era (Pisa-Udinese del 14/9/2025: il rigore era nella partita del 10/1/2026).

## 1. Endpoint e accesso
- **Scoreboard** `site.api.espn.com/apis/site/v2/sports/soccer/{codice}/scoreboard?dates=AAAAMMGG` (già usato dal progetto come ripiego, `predictions/espn.py`): 30-85 KB per giornata di una lega; contiene gli eventi di ogni partita (`details`: gol, cartellini, flag `penaltyKick`, `ownGoal`, `redCard`, `yellowCard`, atleta con id) e le statistiche di squadra.
- **Summary** `.../{codice}/summary?event={id}`: 320-470 KB (mediana ~420 KB) per partita; contiene `keyEvents` (eventi con minuto e atleti con id, sostituzioni comprese), `rosters` (formazioni e statistiche per giocatore), `boxscore` (statistiche di squadra), `commentary` (cronaca azione per azione, con i tiri) e molto altro (quote, notizie, classifica).
- Nessuna chiave, nessun token, nessuna protezione osservata. Codici: `ita.1`, `eng.1`, `ger.1`, `esp.1`, `fra.1`. Gli `id` evento sono del tipo 4018xxxxx (2025/26-2026/27) o 4-6 cifre (stagioni precedenti).

## 2. Tre partite campione (Serie A, Premier League, una con un rigore)
Roma-Monza 4-0 (29/11/2026, id 401874769), Man United-Brentford 0-4 (28/11/2026, id 401879226), **Udinese-Pisa 2-2 (10/1/2026, id 736978, rigore segnato)**; le altre 7 partite sono nella sezione 7.

### Eventi con minuto
| Evento | Dove e come è codificato | Verificato |
|---|---|---|
| Gol | `keyEvents` e `scoreboard.details`: `type.text` = «Goal», «Goal - Header», «Goal - Free-kick», «Goal - Volley», `scoringPlay` = true; minuto in `clock.displayValue` («19'», «90'+3'») e `clock.value` in secondi; squadra in `team.id`; marcatore in `participants[0].athlete` (**id** e nome), assist nel secondo partecipante | sì, 10 partite |
| Rigore segnato | `type.text` = «Penalty - Scored», `penaltyKick` = true (scoreboard) | sì: Davis (Udinese) 40' |
| Rigore sbagliato o parato | `keyEvents` e cronaca: `type.text` = «Penalty - Saved» (parato) o «Penalty - Missed» (fuori/palo: visto nella raccolta di prova, Lorient 85'), `scoringPlay` = false; `team` = squadra del **tiratore**, `participants[0]` = tiratore (id). **Non compare** nel `details` dello scoreboard né ha il flag `penaltyKick`. Statistiche di squadra: `penaltyKickShots` (tiri) e `penaltyKickGoals` (segnati) | **sì**: Spezia-Inter del 10/3/2023, rigore di Lautaro Martínez parato da Dragowski, ESPN lo mette al **14'** (le fonti pubbliche dicono 13'); «Missed» visto in Lorient (28/11/2026) |
| Autogol | `keyEvents`: `type.text` = «Own Goal», `scoringPlay` = true, testo «Own Goal by …»; **`team` = squadra che beneficia** del gol, `participants[0]` = chi lo commette (della squadra avversaria, con id); nello scoreboard `ownGoal` = true. Statistica `ownGoals` del giocatore; i `totalGoals` dei giocatori **non** contano l'autogol (gol della squadra = Σ `totalGoals` propri + Σ `ownGoals` degli avversari) | **sì**: Arsenal-Tottenham del 6/11/2016, Wimmer 42' (fonti pubbliche: stesso minuto) e Everton-Liverpool del 29/11/2026 (Frimpong) |
| Giallo | «Yellow Card», `yellowCard` = true, giocatore con id | sì |
| Rosso diretto | «Red Card» (testo: «violent conduct»), `redCard` = true | sì, 2 casi |
| Secondo giallo | un «Yellow Card» (il primo) e poi un «Red Card» con testo «Second yellow card to …» (nello scoreboard solo `redCard` = true, senza testo). Nelle **statistiche del giocatore** il secondo giallo appare come rosso e `yellowCards` può restare 0: i gialli vanno ricostruiti dagli eventi | **sì**: Roma-Napoli del 2/11/2019, Çetin (giallo al 90'+3', secondo giallo/rosso al 90'+5'; fonti pubbliche 90'+3 e 90'+6), Bellingham e Kluivert nel 2026/27 |
| Sostituzioni | `keyEvents` tipo «Substitution» con minuto e coppia (entra, esce) con id; per giocatore `subbedIn`/`subbedOut`, `subbedInFor`/`subbedOutFor` e `plays[].clock` | sì |
| Tiri uno per uno | `commentary` (cronaca): «Shot On Target», «Shot Off Target», «Shot Blocked», «Goal»... con minuto, tiratore (**solo nome**, nessun id), assistente, descrizione, coordinate (`fieldPositionX/Y`, `goalPositionY`). Nessun xG | sì (vedi sezione 5) |

### Statistiche per giocatore (`rosters[].roster[]`)
| Campo | Come | Note |
|---|---|---|
| Minuti | **non c'è il campo**: si ricavano da `starter`, `subbedIn`/`subbedOut` e dal minuto del cambio in `plays`; apparizione = `appearances` | minuti totali approssimati a 90 (il recupero non è noto) |
| Posizione | `position` (nome, abbreviazione): ruolo di formazione («Goalkeeper», «Center Right Defender»...) o «Substitute» per chi entra | nel campione 2016/17 della Serie A solo 34 giocatori su 46 avevano la posizione |
| Titolare | `starter` (true/false), `formationPlace` | sì |
| Tiri, tiri in porta | `totalShots`, `shotsOnTarget` | sì |
| Falli commessi e subiti | `foulsCommitted`, `foulsSuffered` | sì |
| Parate | `saves` (solo portieri), più `shotsFaced`, `goalsConceded` | sì |
| Gialli, rossi | `yellowCards`, `redCards` | sì |
| Gol, assist, autogol | `totalGoals`, `goalAssists`, `ownGoals` | sì |
| Altro | fuorigioco, `subIns` | |

### Statistiche di squadra (`boxscore.teams[].statistics`, 28 voci)
Tiri, tiri in porta, corner vinti, falli, gialli, rossi, parate, fuorigioco, possesso, rigori (`penaltyKickShots`/`penaltyKickGoals`), passaggi, cross, contrasti, intercetti, rilanci. **Confronto con football-data.co.uk** (10 partite, 20 squadre): tiri 20/20, tiri in porta 20/20, corner 20/20, falli 20/20, gialli 20/20, rossi 20/20 uguali. Le parate di ESPN coincidono con tiri in porta avversari − gol avversari in 18 squadre su 20 (le due differenze non sono spiegate dal campione). Sulle 346 partite del 2026/27 del round 8 (`backtest/round8_parts/ESPN.md`): gol e gol del primo tempo identici; tiri in porta 99-100 %, tiri 97-98 %, corner 98 %, falli 98-100 %, gialli di una squadra 93 %.

## 3. Profondità storica (una partita per lega, tre stagioni; scoreboard di un giorno + summary)
Ho campionato 2016/17, 2019/20 e 2022/23 (non tutte le 10 stagioni, per restare nel tetto delle richieste). Per ogni cella una partita intorno alla decima giornata; ✓ = blocco presente; il summary completo è stato scaricato per le 9 celle con riepilogo («S»), le altre sono verificate solo con lo scoreboard («B»).

| Stagione | Lega | Verifica | Eventi (gol, cartellini) | Statistiche di squadra (scoreboard) | keyEvents / sostituzioni | Giocatori con statistiche | Cronaca con i tiri |
|---|---|---|---|---|---|---|---|
| 2016/17 | Serie A | S | ✓ | ✓ | 17 / 6 | 46/46 | ✓ (18 tiri = 18) |
| 2016/17 | Premier | S | ✓ | **zeri** (3 partite su 3) | 15 / 6 | 36/36 | ✓ (24 tiri; squadra 0) |
| 2016/17 | Bundesliga | S | ✓ | ✓ | 16 / 6 | 36/36 | ✓ (23 = 23) |
| 2016/17 | La Liga | S | ✓ | ✓ | 19 / 6 | 36/36 | ✓ (19 = 19) |
| 2016/17 | Ligue 1 | S | ✓ | **zeri** (1 partita su 3) | 17 / 5 | 36/36 | ✓ |
| 2019/20 | Serie A | S | ✓ | ✓ | 23 / 6 | 41/41 | **assente in 1 partita su 3** (Napoli-Roma), presente nelle altre 2 |
| 2019/20 | Premier | S | ✓ | ✓ | 16 / 5 | 36/36 | ✓ |
| 2019/20 | Bundesliga, La Liga, Ligue 1 | B | ✓ | ✓ | n.d. | n.d. | n.d. |
| 2022/23 | Serie A | S | ✓ | ✓ | 22 / 10 | 51/51 | ✓ (25 contro 26 tiri) |
| 2022/23 | Premier | S | ✓ | ✓ | 16 / 8 | 40/40 | ✓ |
| 2022/23 | Bundesliga, La Liga, Ligue 1 | B | ✓ | ✓ | n.d. | n.d. | n.d. |

Per le celle con una lacuna ho provato altre 2 partite (6 richieste): **Serie A 2019/20**: le altre due hanno cronaca e tiri completi (26 = 26, 28 = 28) → lacuna isolata. **Premier 2016/17**: tutte e 3 le partite hanno le statistiche di squadra a zero, ma i giocatori hanno le statistiche (somma dei tiri 25, 25, 39) e la cronaca ha i tiri → il boxscore di squadra non è affidabile in quella stagione, si ricava dai giocatori. **Ligue 1 2016/17**: 2 partite su 3 complete, 1 con statistiche di squadra a zero. Il campione è di 1-3 partite per cella: **non misura la copertura reale**, solo che i blocchi esistono dal 2016/17.

## 4. Coerenza su 10 partite (`scripts/espn_probe_analysis.py`)
- **Gol dagli eventi = risultato finale**: 10/10 (e uguale a football-data).
- **Tiri e cartellini di squadra contro football-data**: 20/20 per tiri, tiri in porta, corner, falli, gialli e rossi.
- **Somma dei giocatori = squadra**: tiri, tiri in porta, falli, gialli, rossi, parate e gol 20/20 uguali.
- **Cronaca (tiri uno per uno) = tiri di squadra**: 9 partite su 9 con testo (uguali); i tiri in porta ricostruiti dalla cronaca («on target» più gol) coincidono con la squadra in 5 partite su 9 e sono inferiori fino a 3 in 4 (la classificazione dei parati non è completa).
Limite: 10 partite recenti di 2 leghe, nessun autogol, secondo giallo né rigore sbagliato nel campione.

## 5. Tiri uno per uno (cronaca)
La cronaca elenca ogni tiro con minuto, tiratore (solo nome, senza id: va abbinato alle formazioni), assistente, tipo (in porta, fuori, murato, gol) e coordinate; non c'è l'xG. Il numero di tiri coincide con le statistiche di squadra quando la cronaca c'è; nel 2016/17 è presente anche dove il boxscore di squadra è a zero. È l'unico modo con ESPN di avere un «elenco dei tiri», ma senza xG e con id da ricostruire.

## 6. Accesso da GitHub Actions
`probe_sources.yml` (manuale) ora ha un passo ESPN (una partita: scoreboard di una data + summary). Esito: **200 da Actions, byte identici al locale** (scoreboard 41.479 byte, summary 421.670 byte della stessa partita Juventus-Como). Nota: il primo tentativo ha dato 400 perché `espn_probe.py ci` usava un intervallo di date (corretto) e un altro run non partiva per un nome di passo YAML non valido (due punti), corretto.

## 7. Rate limit e termini d'uso
- **Rate limit**: nessun 429, nessuna intestazione `X-RateLimit`; latenza 0,6-1,9 s per richiesta con pausa di 1,5 s; `cache-control: max-age` di 1-463 s sullo scoreboard. Non ho cercato il limite (46 richieste in pochi minuti senza problemi). Su un uso a tappeto il comportamento è sconosciuto.
- **Termini d'uso**: le API `site.api.espn.com` sono pubbliche ma **non documentate né offerte come servizio**; non ho trovato (ricerca web) una pagina che le autorizzi o le vieti, e non ho potuto leggere i termini correnti di ESPN. Ricordo, **senza averlo verificato**, che i termini dei servizi Disney/ESPN vietano l'accesso automatizzato massivo (robot, scraper). Il progetto usa già lo scoreboard giornaliero come ripiego (una richiesta al giorno per campionato); scaricare ~18.500 summary da ~420 KB (circa 8 GB, circa 8 ore con pausa di 1,5 s) sarebbe un uso sistematico di tutt'altra scala.
- **Stabilità**: struttura dell'API non garantita; i campi sono cambiati con gli anni (es. nel 2016/17 una decina di voci di cronaca per partita senza il blocco `play` e boxscore di squadra a zero in alcune partite).

## 8. Tabella ESPN contro Understat (per quando tornerà)
Understat: schema da due librerie pubbliche, non verificato sul sito vivo (in manutenzione dal 3/11/2026; vedi `FONTI.md`).

| | ESPN (verificato) | Understat (da verificare) |
|---|---|---|
| Gol con minuto e marcatore (id) | sì (`keyEvents`/`details`) | sì (tiri con `result` = Goal, minuto, `player_id`) |
| Rigori segnati | sì («Penalty - Scored», `penaltyKick`) | sì (`situation` = Penalty) |
| Rigori sbagliati/parati | solo conteggio di squadra (non verificato l'evento) | sì (tiri con `situation` = Penalty e `result` ≠ Goal), con xG |
| Autogol | flag e statistica presenti, **non verificati** | sì (`result` = OwnGoal) |
| Gialli, rossi, secondo giallo | gialli e rossi sì; secondo giallo non verificato | gialli e rossi per giocatore (roster) |
| Sostituzioni con minuto | sì (eventi con id e `plays`) | no come evento (collegamento `roster_in`/`roster_out`, minuto da `time`) |
| Minuti giocati | non c'è il campo (da cambi e titolarità, ~90) | sì (`time`) |
| Posizione, titolare | ruolo di formazione e `starter` | posizione e ordine |
| Tiri, tiri in porta per giocatore | **sì entrambi** | solo tiri totali |
| Falli commessi/subiti, parate per giocatore | **sì** | **no** |
| Gialli, rossi, gol, assist per giocatore | sì | sì |
| xG, xA, coordinate dei tiri | **no** (coordinate nella cronaca, xG no) | **sì** |
| Tiri uno per uno con minuto e giocatore | sì (cronaca, giocatore solo per nome) | sì (id, tipo, xG, coordinate) |
| Statistiche di squadra (tiri, corner, falli, parate) | sì, uguali a football-data (20/20) | tiri e xG di squadra; non corner/falli |
| Storico dal 2016/17 | sì, con lacune isolate (1/3 con cronaca assente nel 2019/20 Serie A; boxscore a zero nel 2016/17 Premier) | sì (30.000+ partite in cache dal 2014/15) |
| Accesso locale / da Actions | sì / sì (byte identici) | manutenzione / manutenzione |
| Volume | ~420 KB a partita (~8 GB per lo storico) | ~28 KB a richiesta (~0,5 GB) |
| Stabilità | struttura non garantita | schema stabile da anni, ma 4 settimane fermo |
| Termini d'uso | API non documentata; limiti non verificati | non verificabile ora |

## 9. Raccomandazione per round
Premessa: ESPN ha già i dati che servono per **eventi e giocatori** (tranne xG), con coerenza 10/10 e 20/20 sul campione; la copertura reale su ~18.500 partite non è misurata (il campione è di 1-3 partite per cella) e un download sistematico è un rischio sui termini d'uso.
- **Round 14C (rigori)**: **ESPN basta per i rigori segnati, parati e sbagliati** (evento con tiratore, id e minuto; verificato dopo la mini-sonda dell'11/12). Limiti: minuto arrotondato per eccesso (14' contro 13'), nessun xG del rigore (≈ 0,79 da Understat/FotMob), tipi «Missed» e «Saved» osservati ma non l'elenco completo dei possibili tipi (palo, ripetizione VAR).
- **Round 15 (tempi dei gol)**: **ESPN basta da sola**: minuto di ogni gol (con recupero), marcatore, assist; 10/10 coerente con il risultato. Da gestire: autogol (non verificati) e supplementari/rigori finali (i gol dei 90 minuti vanno separati, come già fa `predictions/espn.py`).
- **Round 17-19 (giocatori)**: **ESPN basta per falli commessi/subiti, parate, tiri e tiri in porta per giocatore, gialli, rossi, gol, assist, titolarità e cambi** (dati che Understat non ha). Limiti: i minuti vanno ricostruiti (≈ 90 per i titolari non sostituiti), la posizione è il ruolo di formazione (e manca per alcuni giocatori nel 2016/17), nel 2016/17 il boxscore di squadra può essere a zero (si usa la somma dei giocatori), qualche partita senza cronaca. Per **xG/xA e qualità dei tiri** serve Understat.
- **Raccomandazione operativa**: Understat primaria per xG e tiri con qualità (quando torna), **ESPN seconda fonte per eventi e giocatori** (e unica per falli, parate e tiri in porta per giocatore). Prima di qualsiasi raccolta storica: (a) misurare la copertura su un campione casuale di ~200 partite (200 richieste, una stagione per comando, riprendibile, come il piano di Understat) invece di ~18.500 summary; (b) decidere in anticipo se accettare il rischio sui termini d'uso (stessa questione di FotMob, già escluso per lo storico). Nessun download massivo senza il tuo ok.

## 10. Raccolta in avanti (`scripts/espn_collect.py`; prova del 11/12/2026 su 28-29/11/2026, in una copia con `ODDS_API_DISABLED=1`)
**Regole.** Solo partite di campionato giocate dal 1/12/2026 (`START`); nessun modello, nessuna modifica al sito. Per ogni (campionato, giorno) dello storico `docs/history.csv` non ancora raccolto: 1 richiesta allo scoreboard e 1 al summary di ogni partita finita; pausa ≥ 2 s; un solo nuovo tentativo (dopo 5 s) per errori di rete, 429 e 5xx, poi si salta e si registra in `data/espn/failures.csv` (al massimo 3 tentativi su giri diversi, poi rinuncia registrata). **Recupero dei buchi**: ogni giro riparte da tutte le partite non ancora raccolte (non solo ieri), con tetto di 60 riepiloghi per giro (il resto va al giro dopo; `days.csv` segna «partial»). Il processo esce sempre con codice 0 e il passo del workflow è `continue-on-error`. JSON grezzi in `data/cache/espn_summaries/` (ignorata da git).

**File** (`data/espn/`, con commit; stagione = anno di inizio, es. `_2026`): `events_*.csv.gz`, `players_*.csv.gz`, `team_*.csv.gz`, `matches_*.csv.gz` (una riga per partita con i controlli e il confronto con football-data), `days.csv`, `failures.csv`, `state.json`.

**Convenzioni.**
- **Minuti**: come li dà ESPN, cioè arrotondati per eccesso (il rigore di Lautaro è al 14' mentre le fonti pubbliche dicono 13'; Çetin 90'+5' contro 90'+6'); recupero separato: «45'+2'» → `minute` = 45, `extra` = 2, più `clock_display` e `clock_seconds` grezzi. **Nessuna correzione.**
- **Minuti giocati ricostruiti** (`minutes_est`): titolari da 0, subentrati dal minuto del cambio, uscita dal cambio o dal rosso, tetto 90; il recupero è ignorato.
- **Autogol**: evento separato (`type` = `own_goal`): `player_*` = chi lo commette (con la sua squadra, `committer_side`), `team_*` e `benefit_side` = squadra che beneficia.
- **Rigori**: `type` = `penalty` con `penalty_result` = scored / saved / missed (squadra e giocatore del tiratore).
- **Gialli e rossi dagli eventi**: `yellows_events` = eventi «Yellow Card» (conta anche il giallo che precede un secondo giallo); il rosso per doppia ammonizione ha `second_yellow` = true; `yellows_incl_second` = eventi gialli + secondi gialli. Le statistiche del giocatore (`yellow_cards_stat`, `red_cards_stat`) si conservano a parte.

**Controlli automatici per partita** (le incoerenti sono marcate `status` = «incoerente» con l'elenco in `checks_failed`, mai scartate): (1) gol dagli eventi (squadra che beneficia) = risultato; (2) gol della squadra = Σ gol dei suoi giocatori + Σ `ownGoals` dei giocatori avversari; (3) Σ giocatori = squadra per tiri, tiri in porta, falli, parate, gialli e rossi (statistiche); boxscore di squadra vuoto segnalato. Confronto informativo con football-data.co.uk (se la partita è già nel CSV; si ricalcola a ogni giro) per tiri, tiri in porta, corner, falli, gialli (due convenzioni) e rossi.

**Prova su 40 partite (28 e 29/11/2026, 5 campionati)**: 36 richieste per 28 partite al secondo giro e 15 per 12 al primo (tetto di prova a 12, ripreso correttamente al giro dopo), 0 fallimenti, 680 eventi (372 cambi, 156 gialli, 131 gol, 12 rigori di cui 1 sbagliato, 8 rossi di cui 2 secondi gialli, 1 autogol), 1.695 giocatori, 80 squadre. **Controlli: 40/40 «ok»**. Confronto con football-data (40/40 partite trovate): tiri 38/40, tiri in porta 40/40, corner 39/40, falli 39/40, rossi 40/40; **gialli: 38/40 con i soli eventi «Yellow Card», 40/40 contando anche il secondo giallo** → football-data.co.uk conta il secondo giallo **anche come giallo** (oltre che come rosso). Test offline su 26 partite già scaricate (2016-2026): 18 «ok», 8 «incoerente» (boxscore di squadra vuoto nel 2016/17, somme dei falli diverse in alcune partite del 2022/23), tutte marcate; l'autogol e il secondo giallo si trattano correttamente.
