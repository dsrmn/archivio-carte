# DSR Archive

Archivio di carte collezionabili (Yu-Gi-Oh!, Pokémon, One Piece) in stile Cardmarket: carte, contenitori e riordino, vendite con ordini e spedizioni, registri mensili/annui, lotti, vetrina pubblica.

- `index.html` – la web-app (GitHub Pages). I dati di ogni utente sono un documento JSON nella tabella Supabase `archivio`, sincronizzato tra PC e telefono.
- `vecchio.html` – la versione precedente, lasciata per sicurezza (usa ancora le vecchie tabelle).
- `tests/` – controlli automatici (vedi `tests/README.md`).

## Sincronizzazione e copie
- Se due dispositivi salvano insieme, le modifiche si uniscono voce per voce (`mergeDb`): si parte dall'ultima versione sincronizzata, le copie si sommano come movimenti, i casi dubbi finiscono in “Da ricontrollare”.
- Ogni giorno il browser tiene una copia dell'archivio (IndexedDB, ultime 10) più una prima delle operazioni che sostituiscono i dati (ultime 8): si ripristinano da Backup.
- Salvataggio leggero: con la funzione SQL `archivio_patch` (`supabase/migrations/20261223_salvataggio_leggero.sql`) si inviano solo le voci cambiate. Senza la funzione l'app invia il documento intero, come prima. Prova: `tests/archivio_patch_test.mjs`.

## Workflow GitHub
- **Controlli automatici** – a ogni modifica: ESLint e test dell'app in Chromium.
- **Backup settimanale** – ogni lunedì un backup cifrato nel ramo `backup` (tabelle vecchie + tabella `archivio`); si riapre dall'app (Backup → Importa un file) con la password del secret `BACKUP_PASSWORD`.
- **Prezzi Cardmarket** – ogni notte il catalogo Cardmarket nel ramo `cm-data`; l'app lo usa per leggere i CSV di Cardmarket.
- **Tieni sveglio Supabase** – ogni 3 giorni.

## Supabase
- `catalog` + funzione `catalogo-sync` (ogni ora) – catalogo CardTrader con un'immagine per stampa.
- `guest_stock2` / `guest_info` + funzione `vetrina-richiesta` – vetrina pubblica (`#/vetrina/<token>`), richieste in `vetrina_requests`, avviso Telegram.
- `vendite_sosta` – vendite arrivate dai siti, in attesa: entrano nell'archivio solo quando le confermi in Vendite → Da confermare.
- funzione `email-vendite` – riceve le email di vendita da un programma Google Apps Script e le mette in sosta (per ora Vinted); il programma si copia da Backup → Email di vendita.
- funzione `ct-archivio` – collega le inserzioni CardTrader alle carte, mette in sosta gli ordini CardTrader nuovi e aggiorna la spedizione di quelli già confermati.
- Le altre funzioni (`ct-vendite`, `ct-collega`, `ct-importa`, `ct-analisi`, `ct-immagini`, `img-cerca`, `ct-debug`) servono solo a `vecchio.html`.
