# I miei film al Madison

Pagina statica personale che confronta la watchlist dei film di Sofa Time con la programmazione settimanale del Cinema Madison di Ragusa e le date di uscita italiane TMDB. La pagina generata è [`index.html`](index.html).

## Come funziona

GitHub Actions esegue l'aggiornamento due volte al giorno (07:17 e 19:17 UTC) e può essere avviato anche manualmente da **Actions → Aggiorna programmazione Madison → Run workflow**. Il job:

1. Scarica il JSON Sofa Time e seleziona le liste con chiave `watchlistMovie`. Dallo stesso backup legge anche `watchedMovie` (film visti, con `watchedAt` e `plays`) e le collezioni personali (chiavi `<Nome>__listid_<id>`), per mostrare lo stato Sofa Time di ogni film. Nel backup **non esiste un voto personale**, quindi non viene mostrato nessun voto dell'utente; le date `watchedAt` del 1970 sono segnaposto di Sofa Time e vengono ignorate.
2. Legge la programmazione in un browser Chromium headless; se il sito Madison non è raggiungibile prova le fonti alternative configurate in `scripts/update_site.py`.
3. Per ogni ID TMDB non ancora in cache (o con cache di vecchio formato) fa una richiesta con `language=it-IT` e `append_to_response=release_dates,videos,external_ids`, così ricava titolo italiano, uscita in sala italiana (`type=3`, con `type=2` come riserva), locandina (`poster_path`), trama (italiana, con riserva inglese), durata, generi, voto TMDB, anno, ID IMDb e il miglior trailer/teaser YouTube (preferenza italiano, poi inglese). I dati sono mantenuti in `data/tmdb_cache.json`.
4. Incrocia i titoli italiani con i film e gli orari, rigenera `index.html` e aggiunge al riepilogo del run i nuovi film in programmazione e quelli usciti oggi.
5. Salva pagina e cache nel branch `main`.

La pagina mostra **In sala al Madison** (orari in bella vista, un badge grande per ogni orario), **In arrivo** (data di uscita italiana in evidenza) e **Già usciti, da recuperare** (ultimi 90 giorni, esclusi i film attualmente in programmazione). Ogni film è una card con locandina, anno/durata/generi/voto TMDB, trama (ripiegata con "Leggi tutto" se molto lunga), badge di stato Sofa Time ("In lista da vedere", "✓ Già visto" con data e numero di visioni, liste personali) e pulsanti:

- **▶ Trailer**: apre il trailer YouTube in una nuova scheda (solo se TMDB ne ha uno).
- **Guarda in Nuvio** (solo in "Già usciti, da recuperare"): deep link `nuvio://movie/<id IMDb>`. Lo schema non è nelle documentazioni ufficiali Nuvio: è attestato da progetti pubblici che hanno letto il parsing dei deep link dell'app (es. `yogeshpaliyal/skiff`), ma **va confermato sull'iPhone**; accanto c'è sempre il pulsante **Cerca sul web** (ricerca web Stremio per titolo) come riserva. Lo schema documentato ufficialmente da Stremio è `stremio:///detail/movie/<id IMDb>/<id IMDb>`.
- **Apri in Sofa Time**: pagina pubblica del titolo su Sofa Time (`sofatime.app/d/?id=<id TMDB>&t=movie`), che a sua volta propone l'apertura nell'app; Sofa Time non documenta pubblicamente uno schema URL proprio.

## Configurazione

1. Crea una chiave TMDB dal tuo account (sono supportate la chiave API v3 o il Read Access Token v4).
2. Nel repository apri **Settings → Secrets and variables → Actions → New repository secret**.
3. Usa il nome esatto `TMDB_API_KEY` e incolla il valore come secret. Non inserire mai la chiave nel codice, nei file del repository o nei log.
4. Avvia il workflow manualmente da **Actions**. Lo script si interrompe con un errore chiaro se il secret manca; non pubblica dati incompleti.

La chiave è letta esclusivamente dall'ambiente `TMDB_API_KEY` fornito da GitHub Actions; le richieste usano l'autenticazione corrispondente al tipo di chiave e gli errori non ne stampano il valore. Per consultare la pagina generata apri `index.html` nel repository; per pubblicarla come sito, abilita GitHub Pages dalle impostazioni del repository scegliendo il branch `main` e la cartella `/ (root)`.

## Sviluppo locale

```sh
python -m pip install -r requirements.txt
python -m playwright install chromium
TMDB_API_KEY=... python scripts/update_site.py
```

Non condividere la chiave in chat o inserirla in un file tracciato da Git.
