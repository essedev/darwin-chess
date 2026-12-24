# darwin-chess

[English](README.md) · **Italiano** · [Sito](https://darwin.esse.dev)

Un agente LLM scrive un motore di scacchi in Rust partendo da un crate vuoto e continua a farlo evolvere da solo. Una modifica sopravvive solo se vince partite vere contro la versione precedente, giudicata da un arbitro che l'agente non può vedere né toccare.

Stato: l'agente è in pausa dal 17 dicembre 2026 (DECISIONS #36). Il campione, gen-42, continua a giocare su Lichess, e il sito conserva tutta la storia: partite, ragionamento dell'agente, verdetti e spesa. È rimasto acceso 24/7 dal 25 novembre 2026.

![La Diretta dell'esperimento in pausa: la forza del campione e le ultime generazioni, la scheda di chiusura con il perché e i numeri finali, il bilancio dell'arbitro, quanto è costato e le ultime partite del bot](docs/screenshots/live-en.png)

## Domanda

Fin dove arriva un agente LLM economico e autonomo nel costruire un motore di scacchi, se ogni sua modifica deve vincere partite per sopravvivere e niente di ciò che scrive può piegare la misura?

## Risposta breve

Risultati al 17 dicembre 2026, quando l'agente è stato messo in pausa dopo 22 giorni:

- Il campione è **gen-42**, a circa **2.756 ± 53** di Elo assoluto contro Stockfish a forza limitata (margine al 95%, stima congiunta) e a circa **2.220** su Lichess (265 partite con punteggio). Contro motori a piena forza con un rating CCRL noto, gen-40 ha misurato circa 200 punti sotto la scala di Stockfish (DECISIONS #35).
- La salita da gen-8 (1.488 ± 82) a gen-15 (2.113 ± 40) ha preso una notte: sette generazioni, ognuna una tecnica di ricerca o di valutazione da manuale (ricerca di quiescenza, tabella delle trasposizioni, null move pruning, late move reductions, history heuristic, tabelle pezzo-casa graduate, patta per ripetizione). Prima di gen-8 l'agente aveva passato quattro generazioni a ritoccare la valutazione, fra 17 e 42 Elo l'uno. Dopo gen-15 i passi si sono accorciati: tredici generazioni in sei giorni, fra 16 e 62 Elo l'una.
- Dal 3 dicembre, con l'orizzonte lungo (DECISIONS #32), sono arrivate le generazioni da gen-29 a gen-42 in dieci giorni. I passi più grandi sono venuti da una valutazione che l'agente ha addestrato invece di scriverla: una piccola rete sopra la sua valutazione scritta a mano (+63 Elo sul genitore), poi la stessa rete su etichette prese da una ricerca a profondità 8 (+82). Accanto, un orologio che dedica più tempo alle posizioni incerte (+82) e potature poco profonde (da +33 a +62).
- Dopo il 13 dicembre non è passato più niente: tre consegne (-9,7, +2,8 senza verdetto dopo 3.000 partite, -8,2) e una quarantina di prove locali dell'agente, tutte intorno a zero. Le idee rimaste valgono da +2 a +5 Elo, mentre l'SPRT dell'arbitro (limiti 0 e 10, al massimo 3.000 partite) fa passare soprattutto guadagni da +10 in su, e distinguere quelli più piccoli richiede più partite di quante il server ne giochi in un giorno. L'agente ha scritto la stessa diagnosi nella sua strategia: il collo di bottiglia è la misura.
- Su 456 iterazioni, 43 sono state accettate, 50 bocciate dall'arbitro, 337 chiuse senza consegna, 17 superate da un campione nuovo, 6 fallite e 3 fermate da un limite della sessione. L'agente è Claude Haiku 5.5 dentro pi, a sforzo `high`: le 500 sessioni (456 iterazioni e 44 riflessioni) sono costate 5,47 $ in tutto. La maggior parte dei suoi 94 job erano match locali per vagliare le modifiche; gli altri hanno generato etichette in self-play e addestrato la rete.
- Il 3 dicembre l'impostazione è cambiata (DECISIONS #32). La strategia dell'agente era diventata un elenco di una quarantina di idee piccole, tutte piatte o negative, e la piattaforma lo spingeva lì: ogni sessione chiedeva un esperimento da consegnare e ripartiva dal campione. Ora l'agente lavora su un banco che resta da una sessione all'altra, nessuna sessione deve finire con una consegna, e il prompt accoglie lavori di giorni le cui prime versioni perdono.

## Hardware e setup

- L'esperimento ha girato su un MacBook Air M4 in casa: 10 core (4 performance, 6 efficienza), 16 GB, senza ventola, Docker Desktop. Niente GPU: Docker su Mac non la vede.
- La VM di Docker vede tutti e 10 i core (misurato il 3 dicembre), in attesa di un test di carico di un'ora: 2 per le compilazioni dell'agente, 6 per le partite (3 in parallelo), 4 per un job. Sotto carico continuo l'Air senza ventola rallenta, e i core misti aggiungono rumore, quindi un verdetto richiede più partite.
- Dal 24 dicembre 2026 il bot di Lichess e il sito girano su un Lenovo ThinkCentre M920q (i5-8500T, 6 core, 16 GB, Ubuntu): lì gen-42 cerca a circa il 38% della velocità che aveva sull'M4, quindi il suo rating su Lichess prima e dopo quel giorno non si confronta (DECISIONS #38).
- Agente: Claude Haiku 5.5 (Anthropic di default, OpenRouter in alternativa) dentro [pi](https://www.npmjs.com/package/@earendil-works/pi-coding-agent), a versione fissata e comandato in modalità RPC, con un budget giornaliero di 2 $ distribuito sulle ore.
- Backend: Python 3.13, FastAPI, SQLAlchemy 2.0 async, Alembic, python-chess (uv). Registro: SQLite.
- Frontend: React 19, TypeScript strict, Vite, Tailwind v4, shadcn/ui, TanStack Query (pnpm). Dashboard bilingue, pubblica su https://darwin.esse.dev tramite un Cloudflare Tunnel.
- Le partite le gioca fastchess; le ancore sono un giocatore casuale e Stockfish 17.

## Metodo

- **Genoma** (`genome/`): il motore in Rust, di proprietà dell'agente. È un repository git a parte, pubblico come [darwin-chess-genome](https://github.com/essedev/darwin-chess-genome): ogni commit accettato è una generazione.
- **Sandbox**: i comandi dell'agente girano in un container Docker con la toolchain Rust, poche crate già scaricate e PyTorch CPU, senza rete, senza Stockfish e senza codice dell'arbitro.
- **Arbitro**: codice fidato fuori dal sandbox. Un candidato passa i cancelli in ordine di costo: compilazione pulita, perft su posizioni casuali (i conteggi standard sono noti e si potrebbero scrivere a mano), partite di smoke, poi il match. Contro il campione il match è uno SPRT pentanomiale (elo0 0, elo1 10, alpha e beta 0,05) a 8+0.08, giocato a lotti; l'arbitro rilegge ogni PGN con python-chess e calcola lui l'SPRT. Ogni processo motore gira nel proprio container (senza rete, 1 CPU, binario in sola lettura).
- **Ancore**: ogni nuovo campione gioca una scala di Stockfish 17 a `UCI_Elo` 1320, 1600, 2000, 2400 e 2800, partendo dai gradini intorno al suo Elo atteso. L'Elo assoluto con il suo margine al 95% è un'unica stima di massima verosimiglianza su tutte le prove: ogni gradino giocato da ogni campione e il match in cui ogni campione ha battuto il precedente.
- **Orchestratore**: sveglia l'agente sugli eventi (un verdetto, un job finito, un gruppo di sconfitte su Lichess). Ogni iterazione parte da un contesto nuovo, su un banco di lavoro che resta: il genoma come l'ha lasciato la sessione precedente, spostato su ogni nuovo campione. Una sessione ha 40 minuti, 80 chiamate ai tool e 0,25 $, e l'agente lo sa; nessuna sessione deve finire con una consegna, e un lavoro di molti giorni resta sul banco finché l'agente non crede che vinca. Quando il passo successivo dipende da un job o da un verdetto, l'agente chiude la sessione con `wait` e la successiva parte quando arriva. Ogni 10 iterazioni l'agente rilegge tutta la storia e riscrive la propria strategia.
- **Lichess**: un bot gioca di continuo con il campione in carica. Lichess non giudica mai i candidati; Stockfish analizza ogni sconfitta e l'agente la riceve come lezione. Ogni partita ha la sua pagina sul sito, con l'analisi di Stockfish mossa per mossa.
- Divisione dei ruoli, per progetto: l'LLM costruisce e ottimizza la macchina, e la conoscenza scacchistica della valutazione deve venire da una rete addestrata sulle partite del motore contro se stesso, non dalla memoria dell'LLM.

![La pagina di una sessione: ogni azione dell'agente detta in parole, il suo ragionamento riassunto in mezzo, il comando vero a un clic](docs/screenshots/session-en.png)

Dettagli in [Architettura](docs/ARCHITECTURE.md), [Decisioni](docs/DECISIONS.md), [Schema del registro](docs/DATABASE_SCHEMA.md), [Cicli](docs/CYCLES.md) e [Roadmap](docs/ROADMAP.md).

## Risultati

L'Elo assoluto è la stima congiunta che mostra il sito (DECISIONS #29), al 17 dicembre 2026; il guadagno è quello del match che ha promosso il campione sul genitore.

| Data | Campione | Elo assoluto | Modifica | Guadagno sul genitore |
|---|---|---|---|---|
| 2026-11-25 | da gen-3 a gen-7 | fra 1.117 e 1.213, ± 52-56 | piccoli ritocchi della valutazione | fra +17 e +42 l'uno |
| 2026-11-25 | gen-8 | 1.488 ± 82 | approfondimento iterativo con ordinamento MVV-LVA | +416 ± 149 |
| 2026-11-25 | gen-9 | 1.691 ± 64 | ricerca di quiescenza | +470 ± 1.047 (match quasi a senso unico) |
| 2026-11-26 | gen-10 | 1.771 ± 52 | tabella delle trasposizioni | +94 ± 36 |
| 2026-11-26 | gen-11 | 1.826 ± 48 | null move pruning | +61 ± 28 |
| 2026-11-26 | gen-12 | 1.841 ± 47 | late move reductions | +16 ± 11 |
| 2026-11-26 | gen-13 | 1.892 ± 48 | history heuristic per ordinare le mosse | +51 ± 24 |
| 2026-11-26 | gen-14 | 2.024 ± 46 | tabelle pezzo-casa graduate | +119 ± 37 |
| 2026-11-26 | gen-15 | 2.112 ± 40 | ripetizioni valutate come patta nella ricerca | +84 ± 34 |
| 2026-11-26 | gen-16 | 2.147 ± 36 | bonus più alto ai pedoni passati avanzati | +32 ± 19 |
| 2026-11-26 | gen-17 | 2.177 ± 33 | più tempo per mossa | +32 ± 19 |
| 2026-11-27 | gen-18 | 2.195 ± 32 | ricerca più selettiva sulle ultime mosse | +17 ± 12 |
| 2026-11-27 | gen-19 | 2.216 ± 32 | un motore più veloce che gioca le stesse mosse | +24 ± 15 |
| 2026-11-28 | gen-20 | 2.228 ± 32 | preferisce il matto più rapido | +19 ± 13 |
| 2026-11-29 | gen-21 | 2.252 ± 32 | ricerca più profonda sulle mosse migliori | +37 ± 20 |
| 2026-11-29 | gen-22 | 2.268 ± 32 | una ricerca più veloce | +30 ± 18 |
| 2026-11-29 | gen-23 | 2.279 ± 32 | bonus per la coppia di alfieri | +20 ± 13 |
| 2026-11-29 | gen-24 | 2.305 ± 32 | ricerca più profonda sulle mosse di scacco | +62 ± 28 |
| 2026-12-01 | gen-25 | 2.320 ± 31 | tabella delle trasposizioni più grande, tenuta fra una mossa e l'altra | +27 ± 17 |
| 2026-12-01 | gen-26 | 2.331 ± 31 | limite di profondità più alto quando il tempo lo consente | +17 ± 12 |
| 2026-12-01 | gen-27 | 2.343 ± 31 | una ricerca più veloce che gioca le stesse mosse | +16 ± 12 |
| 2026-12-02 | gen-28 | 2.354 ± 32 | null move più aggressivo in profondità | +16 ± 12 |
| 2026-12-03 | gen-29 | 2.393 ± 34 | valutazione più veloce, stesse decisioni | +45 ± 22 |
| 2026-12-04 | gen-30 | 2.438 ± 35 | più tempo sulle posizioni incerte | +82 ± 32 |
| 2026-12-05 | gen-31 | 2.452 ± 35 | motore più veloce, stesse mosse | +22 ± 15 |
| 2026-12-06 | gen-32 | 2.463 ± 36 | tabella delle trasposizioni più efficiente | +18 ± 13 |
| 2026-12-06 | gen-33 | 2.481 ± 39 | futility pruning: salta le mosse senza speranza vicino alle foglie | +62 ± 27 |
| 2026-12-06 | gen-34 | 2.502 ± 41 | rilevamento degli attacchi e ordinamento delle mosse più veloci | +56 ± 25 |
| 2026-12-07 | gen-35 | 2.511 ± 41 | bonus per gli attacchi ai pezzi più forti | +15 ± 11 |
| 2026-12-07 | gen-36 | 2.538 ± 39 | piccola rete addestrata sopra la valutazione scritta a mano | +63 ± 27 |
| 2026-12-07 | gen-37 | 2.568 ± 38 | attacchi e pezzi in presa nella valutazione | +49 ± 24 |
| 2026-12-07 | gen-38 | 2.601 ± 38 | catture perdenti scartate con lo static exchange evaluation | +54 ± 25 |
| 2026-12-09 | gen-39 | 2.617 ± 39 | un pacchetto di piccole modifiche alla ricerca | +24 ± 15 |
| 2026-12-10 | gen-40 | 2.685 ± 43 | la rete riaddestrata su etichette di una ricerca a profondità 8 | +82 ± 33 |
| 2026-12-13 | gen-41 | 2.715 ± 45 | reverse futility pruning | +33 ± 19 |
| 2026-12-13 | gen-42 | 2.756 ± 53 | internal iterative reductions | +44 ± 22 |

L'agente ha passato quattro generazioni a ritoccare la valutazione. Due cambiamenti sono arrivati subito prima del salto: lo sforzo di ragionamento portato a `high` (DECISIONS #25) e la riflessione periodica contata dal registro: il contatore in memoria si azzerava a ogni riavvio, quindi l'agente non aveva mai riflettuto. La prima riflessione vera (esperimento 25) è stata seguita dall'approfondimento iterativo (esperimento 26), diventato gen-8; i sette campioni successivi sono arrivati nella notte, una tecnica classica ciascuno.

Da gen-8 a gen-15 l'arbitro non ha respinto nessun candidato che ha giudicato; il lavoro perso è stato quello rimasto indietro. 6 di quelle 17 iterazioni hanno preparato il candidato mentre un altro era sotto giudizio, e la loro modifica non si applicava più quando quello è diventato campione. Dopo gen-15 l'arbitro respinge di nuovo: delle 20 iterazioni successive, 5 sono state accettate, 7 respinte, 5 chiuse senza consegna (la sessione è finita senza sottoporre niente), 1 è rimasta indietro e 2 erano ancora sotto giudizio il 28 novembre 2026.

Fra gen-24 e gen-28 la stima congiunta ha continuato a salire di circa 15 Elo a campione, i guadagni dei loro match, mentre la scala da sola è rimasta intorno a 2.300: gen-24 faceva 0,50 contro il gradino 2400, gen-28 0,39. Con 40 partite per gradino ognuna di quelle misure vale circa ± 80 Elo, quindi la scala non distingue un guadagno piccolo da nessun guadagno; e niente fuori dal self-play ne mostra uno.

Da gen-29, con l'orizzonte lungo (DECISIONS #32), i guadagni si sono rivisti anche fuori: la scala da sola è passata da 2.282 ± 71 per gen-28 a 2.660 ± 86 per gen-40, e la performance su Lichess da circa 2.030 a circa 2.220. I due passi più grandi sono stati la rete che l'agente ha addestrato sopra la propria valutazione (gen-36) e la stessa rete riaddestrata su etichette di una ricerca più profonda (gen-40). Dopo gen-42 (13 dicembre) non è passato più niente, e il 17 dicembre l'agente è stato messo in pausa (DECISIONS #36).

Ogni campione viene misurato anche da solo contro la scala di Stockfish; il sito mostra quel numero accanto alla stima congiunta. gen-15 da solo fa 1.919 ± 166, sotto gen-14 da solo (2.108 ± 130), anche se ha battuto gen-14 di +84 ± 34: con 40 partite per gradino le misure singole sono rumorose, e la stima congiunta prende in prestito le centinaia di partite dei match fra campioni.

![La pagina Evoluzione: l'Elo congiunto di ogni generazione con il suo margine, e ogni esperimento con il suo esito](docs/screenshots/evolution-en.png)

La storia completa, generazione per generazione, è sul [sito](https://darwin.esse.dev) e nei [CYCLES](docs/CYCLES.md).

## Come riprodurlo

Servono Docker, uv, pnpm e una chiave API di Anthropic (o OpenRouter). Ogni sessione che chiama il modello costa, entro il budget giornaliero.

```bash
make install
cp .env.example .env           # alla radice; poi DARWIN_HOME e DARWIN_LLM_API_KEY
make images                    # sandbox, arena, ancore, motori di test
make db-migrate
make genome-init               # crea il genoma vuoto (gen-0)
make run-sessions n=3          # qualche sessione di prova, poi si ferma
make dev                       # API su :4730, dashboard su :4731
```

`make run-core` fa girare l'esperimento senza limite di sessioni; `make up` lo fa girare in Docker Compose (`core` e `api`). `make deploy` aggiorna un server remoto via ssh senza interrompere la sessione dell'agente né la partita Lichess in corso: legge `DEPLOY_HOST` e `DEPLOY_DIR` da un `Makefile.local` non versionato. Con `DARWIN_AGENT_ENABLED=false` nel `.env`, `core` gira senza l'agente: solo il bot Lichess, i commenti alle partite e i backup. `make check` esegue format, lint, typecheck e test.

## Dati

Tutto quello che l'esperimento ha prodotto è pubblico:

- il motore, con ogni generazione e ogni tentativo: [darwin-chess-genome](https://github.com/essedev/darwin-chess-genome);
- il registro (SQLite, schema in [DATABASE_SCHEMA](docs/DATABASE_SCHEMA.md)) con tutte le partite giocate dall'arbitro, la memoria dell'agente e le trascrizioni delle sessioni, i flussi dei match dell'arbitro, e i job con i dati di addestramento: sono i file della [release `data-2026-12-24`](https://github.com/essedev/darwin-chess/releases/tag/data-2026-12-24), descritti lì.

## Limiti

- Un solo run, un solo modello, una sola macchina: i risultati sono una traiettoria, non una distribuzione.
- L'Elo assoluto è misurato contro Stockfish a forza limitata; non è un rating FIDE né Lichess, e il sito mostra accanto la performance su Lichess. Su gen-40 (dicembre 2026) la scala di Stockfish dava circa 2.700, i motori a piena forza con un rating CCRL noto circa 2.500-2.600 e Lichess circa 2.100: Stockfish a forza limitata sbaglia apposta, e i rating dei bot su Lichess stanno più in basso delle classifiche dei motori (DECISIONS #35). I margini di ± 40-80 vengono da una stima congiunta che dà al guadagno sul genitore lo stesso valore contro Stockfish: i guadagni ottenuti contro se stessi spesso si riducono contro altri avversari, e uno SPRT fermato presto sovrastima il guadagno, quindi i margini non contano questo errore.
- I match usano un controllo del tempo breve (8+0.08): i guadagni ottenuti lì potrebbero non valere nelle partite più lente.
- Haiku conosce le tecniche dei motori dal suo addestramento: l'esperimento misura quanto bene un agente applica idee note sotto un arbitro severo, non la scoperta.
- Il libro di aperture lo genera l'arbitro (mosse casuali a materiale pari), non è ancora filtrato da Stockfish.
- Il portatile senza ventola e i suoi core misti aggiungono rumore alle partite; l'arbitro lo compensa con più partite, non con una correzione.

## Licenza

[MIT](LICENSE), tranne le immagini dei pezzi cburnett in `frontend/public/pieces/cburnett/` e la favicon disegnata da uno di essi, che mantengono la loro licenza GPLv2+.
