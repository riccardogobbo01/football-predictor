# Round 20 — archivio delle quote MyCombo (dove le quote italiane sono sopra il nostro prezzo equo)

**La produzione del modello non si tocca.** Nessuno scraping dei bookmaker: le quote le inserisce l'utente a mano, in locale (`scripts/quotes.py`, dati in `data/private/`, cartella in `.gitignore`, mai nel repository). Protocollo scritto il 2/12/2026 PRIMA di raccogliere qualsiasi dato.

## Cosa si registra
Una riga per **combo e bookmaker** (la stessa combo può avere più bookmaker): partita (`league|match_date|home|away`, come `history.csv`), gambe (codici del catalogo), probabilità del modello e quota equa (1/p) **al momento dell'emissione** (come copiate dal sito, scenari della pagina), versione (`mc_version`, `STATS_VERSION`), data/ora dell'emissione delle previsioni, bookmaker, **quota offerta**, giocata sì/no, puntata (facoltativa), esito a partita finita. La combo è «registrata» anche se non giocata.
Le righe si inseriscono solo prima del calcio d'inizio e partendo dalle previsioni correnti (`quotes.py add` avvisa altrimenti); l'esito si chiude con la logica del registro a carta (`predictions/mycombo.eval_spec`) sui dati reali di `history.csv` (e, per il primo tempo per squadra, dai CSV di football-data in cache).

## Famiglia di una combo
**Insieme ordinato dei domini delle gambe, più il numero di giocate.** Dominio di una gamba: *risultato* (1X2, doppia chance, 1X2 del primo tempo), *gol* (Over/Under gol, Gol/No Gol, Over gol del primo tempo), *tiri*, *tiri in porta*, *corner*, *falli*, *gialli*, *parate*, *espulsione*. L'insieme è senza ripetizioni e nell'ordine fisso qui sopra; la chiave è, ad esempio, `gol+tiri in porta|3` (tre giocate, di cui domini gol e tiri in porta). Due combo con gli stessi domini ma un numero diverso di giocate sono famiglie diverse.

## Metriche (per famiglia, per bookmaker, per numero di giocate; solo righe con quota offerta)
Per ogni insieme di righe, con p = probabilità del modello e q = quota offerta:
1. **Margine implicito medio** = media di (1/p) / q − 1 (quota equa / quota offerta − 1): **negativo = quota sopra il prezzo equo**.
2. **EV medio** = media di (p·q − 1) (valore atteso per 1 di puntata secondo il modello).
3. **Vinte contro attese**: combo chiuse vinte contro somma delle p (e differenza, rapporto), con **IC 95 % bootstrap a blocchi per settimana ISO** della partita (2.000 ricampionamenti, seme fisso) sulla differenza media (vinta − p). Per famiglia e numero di giocate ogni combo conta una volta (le righe di bookmaker diversi della stessa combo non si moltiplicano); per bookmaker conta ogni riga di quel bookmaker.
4. **P&L «a carta»** con puntata fissa di 1 su **tutte le combo registrate, giocate o no**: media di (vinta·q − 1) per riga chiusa, con lo stesso IC a blocchi; si riporta anche il P&L effettivo delle sole giocate con la puntata indicata (descrittivo).
Si riportano sempre numero di combo registrate e chiuse.

## Verdetto per famiglia
**Solo con almeno 200 combo chiuse** nella famiglia (combo uniche); sotto soglia il report mostra i numeri e scrive «nessun verdetto (n < 200)». Con n ≥ 200, tre esiti, nell'ordine:
- **«quota sopra il prezzo equo, modello calibrato»**: EV medio > 0 e l'IC della differenza (vinte − attese) comprende lo zero o è positivo;
- **«quota sopra il prezzo equo, ma il modello sovrastima»**: EV medio > 0 e l'IC della differenza è interamente negativo (le vincite reali sono sotto la probabilità del modello: il valore è apparente);
- **«quota non sopra il prezzo equo»**: EV medio ≤ 0.
Il P&L a carta non entra nel verdetto (varianza alta con combo da quota 3-15): è una conferma descrittiva. Nessuna soglia viene cambiata dopo aver visto i dati. Un verdetto non cambia il modello: serve a decidere dove cercare quote.

## Elenco delle combo con EV > 0
Il report elenca le righe con EV > 0 secondo il modello (p·q > 1), con esito (vinta/persa/in attesa), bookmaker, quota, quota equa, EV e se giocata. È un elenco di controllo, non un consiglio di gioco.

## Limiti dichiarati prima
- Probabilità del modello stimate su 4.000 scenari nel browser (errore standard fino a ±0,8 punti: per combo rare l'EV è rumoroso).
- Le quote inserite a mano possono essere sbagliate o cambiare: si registra la quota vista al momento dell'inserimento.
- Selezione: l'utente sceglie le combo (componi tu o proposte): il campione non è casuale; un'eventuale calibrazione migliore o peggiore del modello vale per le combo scelte, non in generale.
- Parate ed espulsione (s7) sono giocate «componi tu» nuove, con stime indicative.
- Autogol non separabili dalle parate (football-data.co.uk).
