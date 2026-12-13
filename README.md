# DSR Archive

Archivio di carte collezionabili (Yu-Gi-Oh!, Pokémon, One Piece) in stile Cardmarket: carte, contenitori e riordino, vendite con ordini e spedizioni, registri mensili/annui, lotti, vetrina pubblica.

- `index.html` – la web-app (GitHub Pages). I dati di ogni utente sono un documento JSON nella tabella Supabase `archivio`, sincronizzato tra PC e telefono.
- `vecchio.html` – la versione precedente, lasciata per sicurezza (usa ancora le vecchie tabelle).
- `tests/` – controlli automatici (vedi `tests/README.md`).

## Workflow GitHub
- **Controlli automatici** – a ogni modifica: ESLint e test dell'app in Chromium.
- **Backup settimanale** – ogni lunedì un backup cifrato nel ramo `backup` (tabelle vecchie + tabella `archivio`); si riapre dall'app (Backup → Importa un file) con la password del secret `BACKUP_PASSWORD`.
- **Prezzi Cardmarket** – ogni notte il catalogo Cardmarket nel ramo `cm-data`; l'app lo usa per leggere i CSV di Cardmarket.
- **Tieni sveglio Supabase** – ogni 3 giorni.

## Supabase
- `catalog` + funzione `catalogo-sync` (ogni ora) – catalogo CardTrader con un'immagine per stampa.
- `guest_stock2` / `guest_info` + funzione `vetrina-richiesta` – vetrina pubblica (`#/vetrina/<token>`), richieste in `vetrina_requests`, avviso Telegram.
- funzione `ct-archivio` – collega le inserzioni CardTrader alle carte e registra le vendite CardTrader nel documento `archivio` (avvio dall'app; l'avvio automatico è spento).
- Le altre funzioni (`ct-vendite`, `ct-collega`, `ct-importa`, `ct-analisi`, `ct-immagini`, `img-cerca`, `ct-debug`) servono solo a `vecchio.html`.
