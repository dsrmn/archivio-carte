# Controlli automatici

`run_tests.py` apre `index.html` (il nuovo DSR Archive) in Chromium, senza internet, e prova:

- `test_app.py` – aggiunta/modifica/eliminazione carte, ricerca nel catalogo CardTrader (simulato), filtri, contenitori, riordino, backup JSON/CSV, telefono e PC
- `test_sales.py` – vendite, commissioni, registri mensili/annui, piattaforme, impostazioni
- `test_lots.py` – lotti, inserimento rapido, bilancio del lotto
- `test_edge.py` – casi limite, dati danneggiati, 5.000 carte
- `test_sync.py` – sincronizzazione tra due dispositivi con un Supabase simulato (anche conflitti e offline)
- `test_import_old.py` – importazione dal vecchio archivio (dati inventati, con controllo dei conti)

In locale: `pip install playwright && python -m playwright install chromium && python tests/run_tests.py`

`ct_immagini_test.ts` è il test della funzione Supabase `ct-immagini`.
