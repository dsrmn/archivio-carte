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
- `vetrina_richiesta_test.ts` – funzione Supabase `vetrina-richiesta` (richiesta dal carrello della vetrina) con Telegram e supabase-js finti: richieste non valide, copie limitate, avviso Telegram anche con 50 carte dai nomi lunghi, limite di 10 richieste l'ora (con Deno, scaricato da npx)
- `ct_archivio_logic_test.ts` – logica della funzione Supabase `ct-archivio` (collegamento inserzioni, vendite da mettere in sosta, stato degli ordini confermati)
- `ct_archivio_index_test.ts` – parte di rete della funzione `ct-archivio` con CardTrader finto: se CardTrader risponde senza un elenco (messaggio di errore, risposta vuota) la funzione dà un errore chiaro invece di un errore tecnico o di un falso “0 ordini” (con Deno)
- `test_stats.py` – Statistiche (tempi di vendita, margini, espansioni, piattaforme, lotti) e Giacenze (carte ferme, filtri, stima)
- `test_files.py` – backup cifrati del workflow settimanale, Excel (tracker), CSV di Cardmarket (acquisto e vendita) e degli ordini CardTrader, ordini e spedizioni

- `test_cm_script.py` – script dei prezzi Cardmarket (`scripts/cardmarket_prezzi.py`) senza internet: se un gioco non si scarica resta il file del giro precedente e il workflow diventa rosso; se non si scarica niente non si pubblica niente
- `test_plurali.py` – singolare e plurale nei messaggi (niente “1 copie”, “1 giorni”, “le sue 1 carte”)
- `test_ordini.py` – carta aggiunta a un ordine già spedito, consegnato o IRL (resta in quell'ordine), ordine passato a IRL (vendite senza spedizione), data della vendita di più carte che segue il giorno di oggi, spedizioni CardTrader confermate o scartate che non si perdono nella sincronizzazione
- `ct_analisi_test.ts` – funzione Supabase `ct-analisi` (usata da `vecchio.html`): se CardTrader o PokémonTCG non rispondono, le proposte già trovate restano (con Deno)
- `test_multi.py` – vendita di più carte insieme (prezzo di gruppo diviso al centesimo), prezzi in blocco con annulla, tasto Indietro

- `test_sosta.py` – vendite in sosta: abbinamento, scelta a mano, conferma, annulla, scarto, niente doppioni
- `test_verifica.py` – pagina Verifica (carte a zero o in poche copie, elenco YGOPRODeck simulato) e scheda Annuncio Vinted

`fixtures/` contiene i file di prova (estratto del catalogo Cardmarket, un ordine Cardmarket e uno CardTrader, un tracker Excel); `xlsx.full.min.js` è la libreria Excel (SheetJS, licenza Apache 2.0) usata dai test al posto di quella scaricata da internet.

In locale: `pip install playwright && python -m playwright install chromium && python tests/run_tests.py`

`ct_immagini_test.ts` è il test della funzione Supabase `ct-immagini` (CardTrader e accesso finti), anche con una risposta di CardTrader senza elenco (errore chiaro, e la lista vuota non resta in memoria per ore): si lancia a mano con `npx --yes deno run --allow-env --allow-read --import-map tests/deno/import_map.json tests/ct_immagini_test.ts` (`deno/supabase_mock.ts` sostituisce supabase-js). Ora è anche nei controlli automatici: Deno si scarica comunque per i test di `vetrina-richiesta` e `ct-archivio`, e un test non eseguito si rompe senza che nessuno se ne accorga.

`ct_spese_test.ts` prova i conti della funzione Supabase `ct-spese` (spesa giorno per giorno, carte comprate, spedizioni) ed è nei controlli automatici.
