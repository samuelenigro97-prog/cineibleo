# CineIbleo

**I cinema della provincia di Ragusa** — pagina statica unificata con la programmazione delle sale della zona, incrociata con la tua watchlist e lo stato di visione su **Sofa Time** e arricchita con metadati italiani da **TMDB**.

Pagina live: https://samuelenigro97-prog.github.io/cineibleo/

## Sale coperte (Fase 1)

La configurazione delle sale è guidata da [`cinemas.json`](cinemas.json):

- **Madison (Ragusa)** — colore `#06121E` / `#2CB7C6`, fonte `madisoncinemas.it`
- **Cine Teatro Giardino (Pozzallo)** — colore `#1E7A34` / `#4ADE80`, fonte `cinegiardino.it/programmazione`

## Fonti dati

- **Programmazione sale:** scraper dedicato per ciascuna sala configurata in `cinemas.json`.
- **Metadati e date italiane:** [TMDB](https://www.themoviedb.org/) (locandine, trame, trailer, durate, uscite italiane) con cache locale in `data/tmdb_cache.json`.
- **Stato di visione e watchlist:** Gist Sofa Time (`sofa_time_full.json`), con bande di stato dedicate sulle card (`GIÀ VISTO` gialla e `NELLA TUA LISTA` ciano) e link diretto a **Guarda in Nuvio**.

## Aggiornamento automatico

Il workflow GitHub Actions (`.github/workflows/update.yml`) esegue `scripts/update_site.py` **2 volte al giorno** (`07:17` e `19:17` UTC) oltre all'avvio manuale (`workflow_dispatch`), rigenerando `index.html` e aggiornando la cache su `main`.
