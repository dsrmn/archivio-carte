# Controlli automatici

`run_tests.py` apre `index.html` (il nuovo DSR Archive) in Chromium, senza internet, e prova:

- `test_avvio.py` – il sito si apre senza errori come su GitHub Pages (server locale, service worker, manifest) su PC, tablet e telefono, in tutte le schede, vuoto e con i dati di esempio; fallisce anche se `render()` mostra l'avviso “errore di visualizzazione”
- `test_coerenza.py` – saldo dei lotti sul totale, unione delle righe della stessa carta (anche con apostrofi/trattini diversi e dopo una modifica), import ordini CardTrader, segnaposto per immagini mancanti, ordini CardTrader eliminati che non tornano
- `test_app.py` – aggiunta/modifica/eliminazione carte, ricerca nel catalogo CardTrader (simulato), filtri, contenitori, riordino, backup JSON/CSV, telefono e PC
- `test_sales.py` – vendite, commissioni, registri mensili/annui, piattaforme, impostazioni
- `test_lots.py` – lotti, inserimento rapido, bilancio del lotto
- `test_edge.py` – casi limite, dati danneggiati, 5.000 carte
- `test_sync.py` – sincronizzazione tra due dispositivi con un Supabase simulato (anche conflitti e offline)
- `test_import_old.py` – importazione dal vecchio archivio (dati inventati, con controllo dei conti)
- `test_vetrina.py` – vetrina pubblica (carrello e richiesta), link e richieste lato proprietario, pannello CardTrader
- `ct_archivio_logic_test.ts` – logica della funzione Supabase `ct-archivio` (collegamento inserzioni, vendite da mettere in sosta, stato degli ordini confermati)
- `test_stats.py` – Statistiche (tempi di vendita, margini, espansioni, piattaforme, lotti) e Giacenze (carte ferme, filtri, stima)
- `test_files.py` – backup cifrati del workflow settimanale, Excel (tracker), CSV di Cardmarket (acquisto e vendita) e degli ordini CardTrader, ordini e spedizioni

- `test_multi.py` – vendita di più carte insieme (prezzo di gruppo diviso al centesimo), prezzi in blocco con annulla, tasto Indietro

- `test_sosta.py` – vendite in sosta: abbinamento, scelta a mano, conferma, annulla, scarto, niente doppioni
- `test_verifica.py` – pagina Verifica (carte a zero o in poche copie, elenco YGOPRODeck simulato) e scheda Annuncio Vinted

`fixtures/` contiene i file di prova (estratto del catalogo Cardmarket, un ordine Cardmarket e uno CardTrader, un tracker Excel); `xlsx.full.min.js` è la libreria Excel (SheetJS, licenza Apache 2.0) usata dai test al posto di quella scaricata da internet.

In locale: `pip install playwright && python -m playwright install chromium && python tests/run_tests.py`

`ct_immagini_test.ts` è il test della funzione Supabase `ct-immagini`.
