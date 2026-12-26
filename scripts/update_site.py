#!/usr/bin/env python3
"""Fetch the Sofa Time list and Madison schedule, then render the static page."""

from __future__ import annotations

import hashlib
import html
import json
import os
import re
import sys
import time
import unicodedata
from datetime import date, datetime, timedelta
from html.parser import HTMLParser
from http.cookiejar import CookieJar
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import HTTPCookieProcessor, Request, build_opener, urlopen
from zoneinfo import ZoneInfo

from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import sync_playwright


ROOT = Path(__file__).resolve().parents[1]
SOFA_URL = (
    "https://gist.githubusercontent.com/samuelenigro97-prog/"
    "699c44ce3b10db28e566b4926835711e/raw/sofa_time_full.json"
)
MADISON_SOURCES = [
    "https://madisoncinemas.it/programmazione-cinema-madison-ragusa/",
    "https://www.appuntamentoalcinema.it/",
    "https://www.oraricinema.com/",
]
TMDB_API = "https://api.themoviedb.org/3/movie"
TMDB_SEARCH = "https://api.themoviedb.org/3/search/movie"
TMDB_POSTER_BASE = "https://image.tmdb.org/t/p/w500"
# Official Sofa Time app icon (App Store artwork, bundle com.theclashsoft.tvsofa3),
# embedded as a data URI so the generated page stays a single self-contained file.
SOFA_ICON_DATA_URI = "data:image/jpeg;base64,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"
# The app's public name (page <title> and <h1>): change it here only.
APP_NAME = "CineIbleo"
ROME = ZoneInfo("Europe/Rome")
WEEKDAYS = {
    "lunedi": "Lunedì",
    "martedi": "Martedì",
    "mercoledi": "Mercoledì",
    "giovedi": "Giovedì",
    "venerdi": "Venerdì",
    "sabato": "Sabato",
    "domenica": "Domenica",
}
WEEKDAY_RE = re.compile(
    r"\b(lun(?:edi)?|mar(?:tedi)?|mer(?:coledi)?|gio(?:vedi)?|"
    r"ven(?:erdi)?|sab(?:ato)?|dom(?:enica)?)\b",
    re.IGNORECASE,
)
TIME_RE = re.compile(r"(?<!\d)([01]?\d|2[0-3])[:.]([0-5]\d)(?!\d)")
DATE_RE = re.compile(r"\b(\d{1,2})[/-](\d{1,2})(?:[/-](\d{2,4}))?\b")
USER_AGENT = "cinema-madison-watchlist/1.0 (scheduled personal project)"
# Fields stored in data/tmdb_cache.json for every film. A cached entry that
# lacks any of them is refreshed from TMDB, so older caches are upgraded
# automatically on the first run after a generator update.
CACHE_FIELDS = (
    "poster_path",
    "overview",
    "runtime",
    "genres",
    "vote_average",
    "year",
    "imdb_id",
    "trailer_youtube",
)


class UpdateError(RuntimeError):
    pass


def normalize_tmdb_key(raw: str) -> str:
    """Clean a TMDB credential read from the environment.

    A secret pasted into a settings page routinely picks up the
    decorations of wherever it was copied from — surrounding quotes,
    a leading "Bearer " copied along with the token — and each of
    them silently turns a valid credential into a 401 on every call:
    the decorated value no longer starts with "eyJ", so a v4 token
    would be sent as a (meaningless) v3 query key. Strip the
    decorations; never log the value itself.
    """
    key = raw.strip()
    if len(key) >= 2 and key[0] == key[-1] and key[0] in "\"'":
        key = key[1:-1].strip()
    if key.lower().startswith("bearer "):
        key = key[7:].strip()
    return key


def _auth_mode(api_key: str | None) -> str:
    """How fetch_json will authenticate, for log lines: naming the
    mode (never the key) makes a 401 self-diagnosing in a run log —
    "nessuna chiave" and "api_key in query" for a v4 token are
    different problems with different fixes."""
    if not api_key:
        return "nessuna chiave"
    if api_key.startswith("eyJ"):
        return "token Bearer"
    return "api_key in query"


def _is_transient_error(exc: Exception) -> bool:
    """Whether a failed request is worth retrying: a rate-limit or
    server answer (429/5xx) and connection trouble are routinely
    transient — on shared CI runners TMDB's per-IP limiter alone
    makes 429s a normal event — while a 4xx or a garbled body will
    read the same on every attempt."""
    if isinstance(exc, HTTPError):
        return exc.code == 429 or 500 <= exc.code < 600
    return isinstance(exc, (URLError, TimeoutError))


def fetch_json(url: str, api_key: str | None = None) -> object:
    headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    if api_key:
        if api_key.startswith("eyJ"):
            headers["Authorization"] = f"Bearer {api_key}"
        else:
            separator = "&" if "?" in url else "?"
            url = f"{url}{separator}{urlencode({'api_key': api_key})}"
    request = Request(url, headers=headers)
    # Up to three attempts on transient failures, with a short
    # backoff (the server's Retry-After wins when it sends one): a
    # single hiccup used to sink a whole film lookup for the run.
    delays = (0.5, 1.5)
    for attempt in range(3):
        try:
            with urlopen(request, timeout=40) as response:
                return json.loads(response.read().decode("utf-8"))
        except (HTTPError, URLError, TimeoutError, json.JSONDecodeError) as exc:
            safe_url = url.split("?", 1)[0] if api_key else url
            reason = getattr(exc, "reason", None) or getattr(exc, "code", None) or type(exc).__name__
            if attempt == 2 or not _is_transient_error(exc):
                if isinstance(exc, HTTPError):
                    # Status + auth mode, never the key: enough to
                    # tell an absent key from a wrong-type one at a
                    # glance in the run log.
                    reason = (
                        f"HTTP {exc.code} {reason} "
                        f"(autenticazione TMDB: {_auth_mode(api_key)})"
                    )
                raise UpdateError(f"Impossibile leggere {safe_url}: {reason}") from exc
            delay = delays[attempt]
            if isinstance(exc, HTTPError) and exc.code == 429:
                retry_after = None
                if exc.headers is not None:
                    try:
                        retry_after = float(exc.headers.get("Retry-After"))
                    except (TypeError, ValueError):
                        retry_after = None
                if retry_after is not None:
                    delay = min(max(retry_after, delay), 10.0)
            time.sleep(delay)


def sofa_date(raw: object) -> str | None:
    """Return the ISO date of a Sofa Time timestamp, or None.

    Sofa Time exports use 1970-01-01 as a placeholder for "unknown date"
    (most imported watched entries carry it), so those are treated as
    missing instead of being shown as a real viewing date.
    """
    if not isinstance(raw, str) or not raw:
        return None
    part = raw[:10]
    if part.startswith("1970"):
        return None
    try:
        return date.fromisoformat(part).isoformat()
    except ValueError:
        return None


def fetch_watchlist() -> tuple[list[dict], dict[str, dict]]:
    """Read the Sofa Time backup and attach the real Sofa Time state.

    The backup (sofa_time_full.json) holds one list per top-level key:
    ``watchlistMovie`` (films to watch), ``watchedMovie`` (films seen, with
    ``watchedAt`` and ``plays``) and custom collections whose key looks like
    ``<Name>__listid_<id>``. There is NO personal rating field anywhere in
    the export, so no user vote is ever shown. Watched state and list
    membership come only from these real fields.

    Returns the watchlist films plus the full watched map (TMDB id ->
    ``{watched_on, plays}``). The map covers every seen film, not just
    the ones still in the watchlist: callers need it to mark programme
    films that were watched and have since left the watchlist.
    """
    data = fetch_json(SOFA_URL)
    if not isinstance(data, dict):
        raise UpdateError("Il JSON Sofa Time non è un dizionario.")

    watch_entries: list = []
    watched: dict[str, dict] = {}
    custom_lists: dict[str, list[str]] = {}
    for key, entries in data.items():
        if not isinstance(entries, list):
            continue
        base = key.split("_(", 1)[0]
        lowered = base.lower()
        if lowered.startswith("watchlistmovie"):
            watch_entries = entries
        elif lowered.startswith("watchedmovie"):
            for item in entries:
                if not isinstance(item, dict) or item.get("type") == "tv":
                    continue
                tmdb_id = item.get("tmdb")
                if tmdb_id is None or not str(tmdb_id).isdigit():
                    continue
                plays = item.get("plays")
                watched[str(tmdb_id)] = {
                    "watched_on": sofa_date(item.get("watchedAt")),
                    "plays": plays if isinstance(plays, int) and plays > 0 else None,
                }
        elif "__listid_" in base:
            list_name = base.split("__listid_", 1)[0].strip()
            if not list_name:
                continue
            for item in entries:
                if not isinstance(item, dict):
                    continue
                tmdb_id = item.get("tmdb")
                if tmdb_id is None or not str(tmdb_id).isdigit():
                    continue
                names = custom_lists.setdefault(str(tmdb_id), [])
                if list_name not in names:
                    names.append(list_name)

    films: dict[str, dict] = {}
    for item in watch_entries:
        if not isinstance(item, dict) or item.get("type") == "tv":
            continue
        tmdb_id = item.get("tmdb")
        if tmdb_id is None or not str(tmdb_id).isdigit():
            continue
        film_id = str(tmdb_id)
        films[film_id] = {
            "id": film_id,
            "sofa_title": str(item.get("title") or "").strip(),
            "sofa_imdb": str(item.get("imdb") or "").strip() or None,
            "sofa_added": sofa_date(item.get("addedDate")) or sofa_date(item.get("listedAt")),
            "sofa_watchlist": True,
            "sofa_lists": sorted(custom_lists.get(film_id, [])),
            "sofa_watched": watched.get(film_id),
        }
    if not films:
        raise UpdateError("Nessun film valido trovato nella watchlistMovie Sofa Time.")
    return list(films.values()), watched


def load_cache(path: Path) -> dict[str, dict]:
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise UpdateError(f"Cache TMDB non leggibile ({path}): {exc}") from exc
    if not isinstance(data, dict):
        raise UpdateError("La cache TMDB deve contenere un oggetto JSON.")
    return data


def italian_release_date(payload: dict) -> str | None:
    releases = payload.get("release_dates", {}).get("results", [])
    for desired_type in (3, 2):
        dates = []
        for country in releases:
            if country.get("iso_3166_1") != "IT":
                continue
            for release in country.get("release_dates", []):
                raw_date = release.get("release_date", "")[:10]
                if release.get("type") == desired_type and raw_date:
                    try:
                        dates.append(date.fromisoformat(raw_date).isoformat())
                    except ValueError:
                        continue
        if dates:
            return min(dates)
    return None


def pick_trailer(videos: object) -> str | None:
    """Best YouTube trailer/teaser key from a TMDB videos result list."""
    if not isinstance(videos, list):
        return None
    candidates = [
        video
        for video in videos
        if isinstance(video, dict)
        and video.get("site") == "YouTube"
        and video.get("key")
        and video.get("type") in ("Trailer", "Teaser")
    ]

    def rank(video: dict) -> tuple:
        type_rank = 0 if video.get("type") == "Trailer" else 1
        official_rank = 0 if video.get("official") else 1
        return (type_rank, official_rank, -(video.get("size") or 0))

    candidates.sort(key=rank)
    return str(candidates[0]["key"]) if candidates else None


def fetch_tmdb_details(film_id: str, fallback_title: str, api_key: str) -> dict:
    """Full TMDB detail record for one film id (the cache entry shape)."""
    url = (
        f"{TMDB_API}/{quote(film_id)}"
        "?language=it-IT&append_to_response=release_dates,videos,external_ids"
    )
    payload = fetch_json(url, api_key)
    if not isinstance(payload, dict) or payload.get("id") is None:
        raise UpdateError(f"Risposta TMDB non valida per il film {film_id}.")
    title = str(payload.get("title") or payload.get("original_title") or fallback_title)

    overview = str(payload.get("overview") or "").strip()
    if not overview:
        # Italian plot missing on TMDB: fall back to the English one.
        # Auxiliary call: its failure must not sink the record — the
        # main payload already carries the poster and everything the
        # card needs, and a transient error here used to discard the
        # whole film (this is how the hand-pinned programme titles
        # kept their placeholder posters in the live runs).
        try:
            english = fetch_json(f"{TMDB_API}/{quote(film_id)}?language=en-US", api_key)
        except UpdateError:
            english = None
        if isinstance(english, dict):
            overview = str(english.get("overview") or "").strip()

    videos = payload.get("videos", {})
    trailer = pick_trailer(videos.get("results") if isinstance(videos, dict) else None)
    if not trailer:
        # The it-IT call may only carry Italian videos; retry without a
        # language filter so English trailers are found too. Same
        # auxiliary-call rule as above: a failure leaves the trailer
        # empty, never the film unresolved.
        try:
            all_videos = fetch_json(f"{TMDB_API}/{quote(film_id)}/videos", api_key)
        except UpdateError:
            all_videos = None
        if isinstance(all_videos, dict):
            trailer = pick_trailer(all_videos.get("results"))

    external_ids = payload.get("external_ids") or {}
    release_year = str(payload.get("release_date") or "")[:4]
    vote = payload.get("vote_average")
    return {
        "title_it": title,
        "release_date_it": italian_release_date(payload),
        "poster_path": payload.get("poster_path") or None,
        "overview": overview,
        "runtime": payload.get("runtime") or None,
        "genres": [
            str(genre["name"])
            for genre in payload.get("genres", [])
            if isinstance(genre, dict) and genre.get("name")
        ],
        "vote_average": round(float(vote), 1) if isinstance(vote, (int, float)) and vote else None,
        "year": int(release_year) if release_year.isdigit() else None,
        "imdb_id": external_ids.get("imdb_id") or payload.get("imdb_id") or None,
        "trailer_youtube": trailer,
    }


def load_tmdb_details(films: list[dict], cache: dict[str, dict], api_key: str) -> None:
    for film in films:
        cached = cache.get(film["id"])
        if (
            cached
            and cached.get("title_it") is not None
            and "release_date_it" in cached
            and all(field in cached for field in CACHE_FIELDS)
        ):
            film.update(cached)
            continue

        if not api_key:
            film.update({"title_it": film["sofa_title"]})
            continue
        details = fetch_tmdb_details(film["id"], film["sofa_title"], api_key)
        cache[film["id"]] = details
        film.update(details)
        time.sleep(0.05)



# Programme titles TMDB search cannot pin down on its own, mapped by
# hand to the right TMDB id. Keys are fold()ed scraped titles, like the
# programme dict itself; the map is consulted before any search, and a
# resolved id is cached with matched_title like any search hit, so an
# entry only matters until the cache has picked the film up.
PROGRAMME_TMDB_OVERRIDES = {
    # "Oceania" is the Italian title of Disney's live-action Moana
    # (2026); a plain search surfaces the 2016 animation instead.
    "oceania 2026": "1108427",
    # Zach Cregger's Resident Evil (2026).
    "resident evil 2026 vm 14": "1423191",
    # "Minions & Monsters" (2026, Illumination) screened in the
    # "Cinemamma" event format: the suffix is the event brand, not part
    # of the title, and search cannot see past it.
    "minions monsters cinemamma": "1315772",
    # Jesse Eisenberg's "When You Finish Saving the World" (2022),
    # screened by Cinema di Quartiere under its Italian title. TMDB's
    # primary release year is 2023 (the US release), not the event
    # data's 2022 (the Sundance premiere), and the live search never
    # pinned it down (see the per-attempt isolation in
    # search_tmdb_result).
    "quando avrai finito di salvare il mondo": "691422",
    # Alessandro Genovesi's "La notte delle fragole" (2026), with
    # Ficarra & Picone (Medusa, in sala dal 26/11/2026).
    "la notte delle fragole": "1708090",
    # Toni Trupia's "Il destino dell'ape" (2026): small RS
    # Productions release the live search kept missing.
    "il destino dell ape": "1725336",
    # Aardman's third Shaun feature (2026): TMDB knows it only as
    # "Shaun the Sheep: The Beast of Mossy Bottom"; the Italian
    # title's acronym subtitle defeats the variant search.
    "shaun vita da pecora operazione z u c c a": "1477104",
    # Ferzan Özpetek's "Nella gioia e nel dolore" (2026): TMDB
    # displays the film in English as "For Better And For Worse".
    "nella gioia e nel dolore": "1632174",
    # Nanni Moretti's "Succederà questa notte" (2026), from Eshkol
    # Nevo's "Legami": the film reached TMDB only on 2026-12-03 and
    # entered the programme while the TMDB key was dead, so it
    # rendered as a bare placeholder until the fixed key let the
    # search resolve it; pinned to the id that search settled on.
    "succedera questa notte": "1499546",
}

# Pollution the cinema programme sticks onto titles: an age-rating
# suffix ("Vm 14", "V.M. 18") and a trailing release year in
# parentheses. Both poison the TMDB search, so they are stripped from
# the search query only; the card keeps showing the scraped title.
RATING_SUFFIX_RE = re.compile(r"[\s\-–—]*\bv\.?\s?m\.?\s*\d{1,2}\s*$", re.IGNORECASE)
TRAILING_YEAR_RE = re.compile(r"\((\d{4})\)\s*$")


# Format markers a programme can attach to a title ("3d - Avengers:
# Doomsday", "Avengers: Doomsday (3D)"): they describe the screening,
# not the film. TMDB does not know them, and left in the title they
# split one film into two cards, the marked one ending up with no
# poster or metadata at all.
FORMAT_PREFIX_RE = re.compile(r"^\s*(?:3d|2d)\s*[-–—·:]\s*", re.IGNORECASE)
FORMAT_SUFFIX_RE = re.compile(r"\s*[-–—·:]\s*(?:3d|2d)\s*$", re.IGNORECASE)
FORMAT_PAREN_RE = re.compile(r"\s*\((?:3d|2d)\)\s*", re.IGNORECASE)


def strip_format_markers(title: str) -> str:
    """Title without its screening-format markers (3D/2D)."""
    title = FORMAT_PAREN_RE.sub(" ", title)
    title = FORMAT_PREFIX_RE.sub("", title)
    title = FORMAT_SUFFIX_RE.sub("", title)
    return re.sub(r"\s+", " ", title).strip(" -–—·")


def clean_search_title(raw_title: str) -> tuple[str, int | None]:
    """Searchable title and release year hidden in a scraped programme title."""
    title = strip_format_markers(raw_title.strip())
    year: int | None = None
    # Rating and year can appear in either order ("Film (2026) Vm 14" or
    # "Film Vm 14 (2026)"), so strip both twice.
    for _ in range(2):
        title = RATING_SUFFIX_RE.sub("", title).strip()
        match = TRAILING_YEAR_RE.search(title)
        if match:
            if year is None:
                year = int(match.group(1))
            title = title[: match.start()].strip()
    title = re.sub(r"\s+", " ", title).strip(" -–—·")
    return title, year


def _tmdb_search_results(
    query: str,
    api_key: str,
    year: int | None = None,
    language: str | None = "it-IT",
) -> list[dict]:
    url = f"{TMDB_SEARCH}?query={quote(query)}&include_adult=false"
    if language:
        url += f"&language={language}"
    if year:
        url += f"&year={year}"
    payload = fetch_json(url, api_key)
    if not isinstance(payload, dict):
        return []
    return [
        result
        for result in payload.get("results", [])
        if isinstance(result, dict) and result.get("id")
    ]


# A subtitle hangs off the main title after ":" or a spaced dash
# ("Shaun, vita da pecora - Operazione Z.U.C.C.A.", "Film: Il seguito").
SUBTITLE_SPLIT_RE = re.compile(r"\s*:\s*|\s+[-–—]\s+")


def title_variants(query: str) -> list[str]:
    """Searchable variants of a cleaned programme title, best first.

    The full title leads. Then the title without its subtitle (the part
    after ":" or " - ": programmes append event brands and episode tags
    TMDB does not know, and a long query can make TMDB return nothing
    at all), then the full title with acronym dots removed
    ("Z.U.C.C.A." -> "ZUCCA", the spelling TMDB uses), then the
    subtitle-less title without dots.
    """
    variants: list[str] = []

    def add(candidate: str) -> None:
        candidate = re.sub(r"\s+", " ", candidate).strip(" -–—·")
        if candidate and candidate not in variants and len(fold(candidate)) >= 3:
            variants.append(candidate)

    add(query)
    base = SUBTITLE_SPLIT_RE.split(query, maxsplit=1)[0]
    add(base)
    add(query.replace(".", ""))
    add(base.replace(".", ""))
    return variants


def _result_year(result: dict) -> int | None:
    raw = str(result.get("release_date") or "")[:4]
    return int(raw) if raw.isdigit() else None


def _score_result(
    result: dict,
    wanted: set[str],
    bases: set[str],
    year: int | None,
) -> tuple[float, bool, float]:
    """Score one TMDB search result against the programme title.

    ``wanted`` holds the folded full titles (Italian programme title,
    plus the original title when the source provides one) and ``bases``
    their folded subtitle-less variants. An exact title match (Italian
    or original) dominates; a poster and a plausible year then break
    ties towards the record that can actually dress a card. Returns
    (score, is_exact, token_overlap).
    """
    titles = {
        fold(str(result.get("title") or "")),
        fold(str(result.get("original_title") or "")),
    }
    titles.discard("")
    exact = bool(titles & wanted)
    base_exact = bool(titles & bases)
    overlap = 0.0
    for candidate in titles:
        tokens = set(candidate.split())
        for reference in wanted | bases:
            reference_tokens = set(reference.split())
            if tokens and reference_tokens:
                overlap = max(
                    overlap,
                    len(tokens & reference_tokens) / len(reference_tokens),
                )
    score = 0.0
    if exact:
        score += 100.0
    elif base_exact:
        score += 70.0
    score += 30.0 * overlap
    if result.get("poster_path"):
        score += 20.0
    result_year = _result_year(result)
    if year and result_year:
        diff = abs(result_year - year)
        if diff == 0:
            score += 15.0
        elif diff == 1:
            score += 8.0
        elif diff > 5:
            score -= 30.0
    popularity = result.get("popularity")
    if isinstance(popularity, (int, float)):
        score += min(float(popularity), 100.0) * 0.05
    return score, exact or base_exact, overlap


def _fallback_acceptable(
    result: dict, overlap: float, year: int | None
) -> bool:
    """Bar for a non-exact match: it must be able to dress the card
    (poster present), share most of the title's words, and — when the
    programme year is known — come from a nearby year. Anything weaker
    is more likely a different film than the right one."""
    if not result.get("poster_path"):
        return False
    if overlap < 0.5:
        return False
    result_year = _result_year(result)
    if year and result_year and abs(result_year - year) > 3:
        return False
    return True


def search_tmdb_result(
    title: str,
    api_key: str,
    year_hint: int | None = None,
    original_title: str | None = None,
) -> dict | None:
    """Best TMDB search result for a cinema-programme title, or None.

    Programmes list titles as the cinema shows them, ratings and year
    included; the search works on the cleaned title and tries every
    title variant (full, subtitle-less, acronym dots removed) against
    the release year, no year and the neighbouring years, first in
    Italian, then — for the full titles — without a language filter,
    so original titles match too. ``year_hint``/``original_title`` are
    extra knowledge some sources carry (the Cinema di Quartiere event
    data has both). Every candidate is scored (see _score_result): an
    exact match wins, preferring one with a poster and a plausible
    year; a non-exact result is only accepted over the
    _fallback_acceptable bar. Each attempt is isolated: a failed
    request (rate limit, timeout) skips to the next attempt instead
    of aborting the search.
    """
    query, year = clean_search_title(title)
    if year is None and isinstance(year_hint, int):
        year = year_hint
    if not query:
        return None
    variants = title_variants(query)
    wanted = {fold(query)}
    bases = {fold(variant) for variant in variants[1:]}
    original_variant: str | None = None
    if original_title:
        original_query, original_year = clean_search_title(original_title)
        if original_query and fold(original_query) != fold(query):
            original_variant = original_query
            variants.append(original_query)
            wanted.add(fold(original_query))
            bases.update(
                fold(variant) for variant in title_variants(original_query)[1:]
            )
            if year is None and original_year:
                year = original_year
    years: list[int | None] = [year, None] if year else [None]
    if year:
        years += [year - 1, year + 1]
    attempts: list[tuple[str, int | None, str | None]] = [
        (variant, attempt_year, "it-IT")
        for variant in variants
        for attempt_year in years
    ]
    no_language_variants = [query] + ([original_variant] if original_variant else [])
    attempts += [
        (variant, attempt_year, None)
        for variant in no_language_variants
        for attempt_year in ([year, None] if year else [None])
    ]
    best_exact: tuple[float, dict] | None = None
    best_fallback: tuple[float, dict] | None = None
    for variant, attempt_year, language in attempts:
        try:
            results = _tmdb_search_results(query=variant, api_key=api_key,
                                           year=attempt_year, language=language)
        except UpdateError:
            # One failed request (rate limit, timeout) must not sink
            # the whole search: the attempts that can still pin the
            # film down — the original title, the neighbouring
            # years — come later in the list, and a title resolved
            # late in the run (the Cinema di Quartiere events are
            # processed last, after hundreds of TMDB calls) is the
            # one most likely to meet a transient failure first.
            continue
        for result in results:
            score, is_exact, overlap = _score_result(result, wanted, bases, year)
            if is_exact:
                if best_exact is None or score > best_exact[0]:
                    best_exact = (score, result)
            elif _fallback_acceptable(result, overlap, year):
                if best_fallback is None or score > best_fallback[0]:
                    best_fallback = (score, result)
        if best_exact is not None:
            # An exact match with a poster and a plausible year cannot
            # be beaten by a later attempt: stop searching.
            exact_result = best_exact[1]
            exact_year = _result_year(exact_result)
            if exact_result.get("poster_path") and (
                not year or not exact_year or abs(exact_year - year) <= 1
            ):
                break
    if best_exact is not None:
        return best_exact[1]
    return best_fallback[1] if best_fallback is not None else None


def search_tmdb_id(
    title: str,
    api_key: str,
    year_hint: int | None = None,
    original_title: str | None = None,
) -> str | None:
    """Best TMDB id for a cinema-programme title, or None."""
    result = search_tmdb_result(
        title, api_key, year_hint=year_hint, original_title=original_title
    )
    return str(result["id"]) if result else None


def details_from_search_result(result: dict, fallback_title: str) -> dict:
    """Cache-shaped detail record built from a search result alone.

    Used when the detail lookup fails after a successful search: the
    card still gets the poster, year, plot and vote the search already
    returned, instead of dropping the match and showing a bare
    placeholder.
    """
    release_year = str(result.get("release_date") or "")[:4]
    vote = result.get("vote_average")
    return {
        "title_it": str(
            result.get("title") or result.get("original_title") or fallback_title
        ),
        "release_date_it": None,
        "poster_path": result.get("poster_path") or None,
        "overview": str(result.get("overview") or "").strip(),
        "runtime": None,
        "genres": [],
        "vote_average": (
            round(float(vote), 1)
            if isinstance(vote, (int, float)) and vote
            else None
        ),
        "year": int(release_year) if release_year.isdigit() else None,
        "imdb_id": None,
        "trailer_youtube": None,
    }


def _cache_complete(entry: object) -> bool:
    return (
        isinstance(entry, dict)
        and entry.get("title_it") is not None
        and "release_date_it" in entry
        and all(field in entry for field in CACHE_FIELDS)
    )


def _search_and_fetch(
    key: str,
    item: dict,
    cache: dict[str, dict],
    api_key: str,
) -> tuple[str, dict] | None:
    """Search TMDB for one programme title and load its details.

    Returns (tmdb_id, details), or None when nothing acceptable is
    found. A detail lookup that fails after a successful search
    degrades to the search result itself (poster, year, plot) instead
    of dropping the match. Successful resolutions are cached with
    ``matched_title`` like any other match.
    """
    title = item["title"]
    try:
        tmdb_id = PROGRAMME_TMDB_OVERRIDES.get(key)
        pinned = tmdb_id is not None
        result: dict | None = None
        if not tmdb_id:
            result = search_tmdb_result(
                title,
                api_key,
                year_hint=item.get("year_hint"),
                original_title=item.get("original_title"),
            )
            if result:
                tmdb_id = str(result["id"])
        if not tmdb_id:
            return None
        cached_entry = cache.get(tmdb_id)
        if _cache_complete(cached_entry) and (
            cached_entry.get("poster_path")
            or not result
            or not result.get("poster_path")
        ):
            details = dict(cached_entry)
        else:
            try:
                details = fetch_tmdb_details(tmdb_id, title, api_key)
            except UpdateError:
                if result is None and pinned:
                    # A hand-pinned id has no search result in hand
                    # to degrade to, so a failed fetch used to end
                    # the resolution outright — and silently, leaving
                    # the placeholder poster and nothing in the cache
                    # for the next run to learn from. Give the plain
                    # search one chance instead: when it finds the
                    # pinned film itself, its result still dresses
                    # the card. A different film is not adopted: the
                    # pin was verified by hand, the search was not.
                    result = search_tmdb_result(
                        title,
                        api_key,
                        year_hint=item.get("year_hint"),
                        original_title=item.get("original_title"),
                    )
                    if result is not None and str(result.get("id")) != tmdb_id:
                        result = None
                if result is None:
                    raise
                details = details_from_search_result(result, title)
        details["matched_title"] = title
        cache[tmdb_id] = details
        time.sleep(0.05)
        return tmdb_id, details
    except UpdateError as exc:
        if pinned:
            # A pinned title that still cannot be resolved is a
            # generator problem, not programme noise: name it in the
            # run log instead of swallowing it like a plain miss.
            print(
                f"ATTENZIONE: override TMDB {PROGRAMME_TMDB_OVERRIDES[key]} "
                f"per «{title}» non risolto: {exc}",
                file=sys.stderr,
            )
        return None


def _resolve_programme_film(
    key: str,
    item: dict,
    by_scraped: dict[str, tuple[str, dict]],
    cache: dict[str, dict],
    api_key: str,
) -> tuple[str | None, dict | None]:
    """TMDB id + details for one programme title.

    A title already matched in the cache keeps its match — unless the
    cached record has no poster: then the search gets one more chance
    to find a record that can actually dress the card, and the new
    match is adopted only if it brings a poster with it.
    """
    title = item["title"]
    found = by_scraped.get(key)
    if found:
        tmdb_id, cached_entry = found
        if _cache_complete(cached_entry):
            if cached_entry.get("poster_path"):
                return tmdb_id, cached_entry
            retry = _search_and_fetch(key, item, cache, api_key)
            if retry is not None and retry[1].get("poster_path"):
                return retry
            return tmdb_id, cached_entry
        try:
            details = fetch_tmdb_details(tmdb_id, title, api_key)
            details["matched_title"] = title
            cache[tmdb_id] = details
            time.sleep(0.05)
            return tmdb_id, details
        except UpdateError:
            return tmdb_id, cached_entry
    return _search_and_fetch(key, item, cache, api_key) or (None, None)


def load_programme_films(
    programme: dict[str, dict],
    watchlist_keys: set[str],
    cache: dict[str, dict],
    api_key: str,
    watched: dict[str, dict],
) -> list[dict]:
    """Renderable entries for programme titles that are NOT in the watchlist.

    Best-effort by design: a title TMDB cannot identify is still listed
    with its showtimes and a placeholder poster, and a per-film lookup
    failure never aborts the update (unlike watchlist films, whose data
    is the page's core). Resolved titles are remembered in the cache via
    a ``matched_title`` field, so later runs skip the search.

    ``watched`` is the full Sofa Time watched map from fetch_watchlist:
    a programme title that resolves to a seen film's TMDB id gets its
    watched state attached here, even though the film is no longer in
    the watchlist (the usual case for something already seen).
    """
    by_scraped: dict[str, tuple[str, dict]] = {}
    for cache_id, entry in cache.items():
        if isinstance(entry, dict) and entry.get("matched_title"):
            by_scraped[fold(str(entry["matched_title"]))] = (cache_id, entry)

    films: list[dict] = []
    for key, item in programme.items():
        if key in watchlist_keys:
            continue
        title = item["title"]
        tmdb_id, details = _resolve_programme_film(
            key, item, by_scraped, cache, api_key
        )
        details = details or {}
        films.append(
            {
                "id": tmdb_id or f"madison-{key}",
                "tmdb_id": tmdb_id,
                "programme_key": key,
                "programme_only": True,
                "sofa_watchlist": False,
                "sofa_lists": [],
                "sofa_watched": watched.get(tmdb_id) if tmdb_id else None,
                "sofa_added": None,
                "title_it": details.get("title_it") or title,
                "release_date_it": details.get("release_date_it"),
                "poster_path": details.get("poster_path"),
                "overview": details.get("overview") or "",
                "runtime": details.get("runtime"),
                "genres": details.get("genres") or [],
                "vote_average": details.get("vote_average"),
                "year": details.get("year"),
                "imdb_id": details.get("imdb_id"),
                "trailer_youtube": details.get("trailer_youtube"),
            }
        )
    return films


def fold(value: str) -> str:
    decomposed = unicodedata.normalize("NFKD", value.casefold())
    ascii_text = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9]+", " ", ascii_text).strip()


def _relative_luminance(hex_color: str) -> float:
    """WCAG relative luminance of a #RRGGBB colour."""
    value = hex_color.lstrip("#")
    channels = [int(value[i : i + 2], 16) / 255 for i in (0, 2, 4)]
    linear = [
        c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
        for c in channels
    ]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def _on_color(accent: str) -> str:
    """Text colour (dark or white) with the best contrast on an accent fill."""
    try:
        lum = _relative_luminance(accent)
    except (ValueError, IndexError):
        return "#101114"
    dark_ratio = (lum + 0.05) / (_relative_luminance("#101114") + 0.05)
    light_ratio = 1.05 / (lum + 0.05)
    return "#101114" if dark_ratio >= light_ratio else "#FFFFFF"


def weekday_name(value: str) -> str | None:
    key = fold(value)
    for short, label in WEEKDAYS.items():
        if key.startswith(short[:3]):
            return label
    return None


def extract_card_candidates(
    text: str, heading: str | None = None, links: list[dict] | None = None
) -> list[dict]:
    """Parse film-card text where title, weekday/date, and times appear on nearby lines."""
    lines = [re.sub(r"\s+", " ", line).strip(" \t|•-") for line in text.splitlines()]
    lines = [line for line in lines if line]
    if not lines:
        return []

    title = heading.strip() if heading else ""
    if not title:
        for line in lines:
            if WEEKDAY_RE.search(fold(line)) or TIME_RE.search(line):
                continue
            if len(line) > 2 and len(line) < 140:
                title = line
                break
    if not title:
        return []

    # Booking URLs scraped alongside the card text (Madison site only;
    # the fallback sources have none). Keyed by day + time when the
    # anchor carried a weekday label, otherwise by time alone.
    url_by_day_time: dict[tuple[str, str], str] = {}
    url_by_time: dict[str, str] = {}
    for link in links or []:
        if not isinstance(link, dict):
            continue
        href = link.get("href")
        time_value = link.get("time")
        if not href or not time_value:
            continue
        day_hint = link.get("day")
        if day_hint:
            url_by_day_time.setdefault(
                (fold(str(day_hint)), str(time_value)), str(href)
            )
        else:
            url_by_time.setdefault(str(time_value), str(href))

    def urls_for(day_label: str | None, times: list[str]) -> dict[str, str]:
        found: dict[str, str] = {}
        for time_value in times:
            href = None
            if day_label:
                href = url_by_day_time.get((fold(day_label), time_value))
            if href is None:
                href = url_by_time.get(time_value)
            if href:
                found[time_value] = href
        return found

    screenings: list[dict] = []
    current_day: str | None = None
    current_date: str | None = None
    for index, line in enumerate(lines):
        folded_line = fold(line)
        day_match = WEEKDAY_RE.search(folded_line)
        if day_match:
            current_day = weekday_name(day_match.group(0))
            current_date = None
            parsed_date = DATE_RE.search(line)
            if parsed_date:
                day, month, year = parsed_date.groups()
                year = int(year) if year else datetime.now(ROME).year
                if year < 100:
                    year += 2000
                try:
                    current_date = date(year, int(month), int(day)).isoformat()
                except ValueError:
                    current_date = None

        times = [f"{hour.zfill(2)}:{minute}" for hour, minute in TIME_RE.findall(line)]
        if times and current_day:
            existing = next(
                (
                    item
                    for item in screenings
                    if item["day"] == current_day and item.get("date") == current_date
                ),
                None,
            )
            if existing:
                existing["times"] = sorted(set(existing["times"] + times))
                for time_value, href in urls_for(current_day, times).items():
                    existing.setdefault("urls", {}).setdefault(time_value, href)
            else:
                screening = {
                    "day": current_day,
                    "date": current_date,
                    "times": sorted(set(times)),
                }
                screening_urls = urls_for(current_day, screening["times"])
                if screening_urls:
                    screening["urls"] = screening_urls
                screenings.append(screening)

    # Also support a single-line card such as "Lunedì 18:00 20:30".
    if not screenings:
        all_text = " ".join(lines)
        match = WEEKDAY_RE.search(fold(all_text))
        times = [f"{h.zfill(2)}:{m}" for h, m in TIME_RE.findall(all_text)]
        if match and times:
            day_label = weekday_name(match.group(0))
            screening = {"day": day_label, "date": None, "times": sorted(set(times))}
            screening_urls = urls_for(day_label, screening["times"])
            if screening_urls:
                screening["urls"] = screening_urls
            screenings.append(screening)
    return [{"title": title, "screenings": screenings}] if screenings else []


def _collect_madison_week(page, cards_js: str, cards: list[dict]) -> list[dict]:
    """Collect the Madison programme for the whole week, one tab per day.

    The Madison widget renders a single day at a time behind day tabs
    and loads a day's cards only when its tab is opened. Reading just
    the landing day makes a closure day (e.g. Christmas Eve, when the
    cinema is shut) look like a broken source and fail the whole
    update; visiting every tab yields the full week instead.
    """
    try:
        tabs = page.evaluate(
            """() => {
              const out = [];
              document.querySelectorAll('a').forEach(a => {
                const t = (a.innerText || '').trim();
                if (/^(Lun|Mar|Mer|Gio|Ven|Sab|Dom)[a-z]*\s+\d{1,2}\/\d{1,2}$/.test(t) && !out.includes(t)) out.push(t);
              });
              return out;
            }"""
        )
    except (PlaywrightTimeoutError, PlaywrightError):
        return cards
    seen = {c.get("text") for c in cards}
    for label in tabs[1:]:
        try:
            page.get_by_text(label, exact=True).first.click(timeout=5000)
            page.wait_for_timeout(2500)
            more = page.evaluate(cards_js)
        except (PlaywrightTimeoutError, PlaywrightError):
            continue
        for card in more.get("cards") or []:
            if card.get("text") not in seen:
                seen.add(card.get("text"))
                cards.append(card)
    return cards


def scrape_source(page, url: str) -> tuple[str, list[dict]]:
    try:
        page.goto(url, wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(3500)
        if url != MADISON_SOURCES[0]:
            links = page.locator("a").evaluate_all(
                """anchors => anchors.map(anchor => ({
                  href: anchor.href,
                  label: (anchor.innerText || anchor.getAttribute('aria-label') || '').trim()
                }))"""
            )
            target = next(
                (
                    link["href"]
                    for link in links
                    if "madison" in fold(link["label"] + " " + link["href"])
                    and "ragusa" in fold(link["label"] + " " + link["href"])
                ),
                None,
            )
            if not target:
                raise UpdateError(f"Nessun collegamento alla scheda Madison di Ragusa su {url}.")
            page.goto(target, wait_until="domcontentloaded", timeout=60000)
            page.wait_for_timeout(2500)
        page.locator("body").wait_for(timeout=15000)
        _cards_js = """() => {
              const selectors = [
                'article', 'li', '[class*="film"]', '[class*="movie"]',
                '[class*="program"]', '[class*="show"]', '[class*="event"]'
              ].join(',');
              const dayPattern = /(luned[iì]|marted[iì]|mercoled[iì]|gioved[iì]|venerd[iì]|sabato|domenica)/i;
              const foldDay = value => value.toLowerCase().normalize('NFD').replace(/[\\u0300-\\u036f]/g, '');
              const collectTimeLinks = root => {
                // Booking anchors (one per screening; the href carries the
                // performance id) in document order, each tagged with the
                // weekday label most recently seen above it in the card,
                // so Python can key every URL by day + time.
                const links = [];
                let day = null;
                const walker = document.createTreeWalker(
                  root, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT
                );
                let node;
                while ((node = walker.nextNode())) {
                  if (node.nodeType === Node.TEXT_NODE) {
                    const match = (node.textContent || '').match(dayPattern);
                    if (match) { day = foldDay(match[1]); }
                  } else if (node.tagName === 'A' && (node.getAttribute('href') || '').includes('performance=')) {
                    const match = (node.innerText || '').match(/(\\d{1,2}):(\\d{2})/);
                    if (match) {
                      links.push({
                        day: day,
                        time: match[1].padStart(2, '0') + ':' + match[2],
                        href: node.href
                      });
                    }
                  }
                }
                return links;
              };
              const nodes = [...document.querySelectorAll(selectors)];
              const cards = nodes
                .map(el => {
                  const text = (el.innerText || '').trim();
                  const heading = el.querySelector('h1,h2,h3,h4,h5,h6,[class*="title"]');
                  // A container holding the whole day's programme matches
                  // the broad selectors too, but it has one heading per
                  // film: treating it as a card would attribute every
                  // screening to the first film. Real cards have at most
                  // one heading, so wrappers are dropped here.
                  const headingCount = el.querySelectorAll('h1,h2,h3,h4,h5,h6').length;
                  return {text, heading: heading ? heading.innerText.trim() : null, links: collectTimeLinks(el), headingCount};
                })
                .filter(card => card.text.length > 3 && card.text.length < 2000 && card.headingCount <= 1);
              return {title: document.title, text: document.body.innerText, cards};
            }"""
        result = page.evaluate(_cards_js)
        cards = result["cards"] or []
        if url == MADISON_SOURCES[0]:
            cards = _collect_madison_week(page, _cards_js, cards)
        return result["title"], cards or [{"text": result["text"], "heading": None}]
    except (PlaywrightTimeoutError, PlaywrightError) as exc:
        raise UpdateError(f"Errore caricando la programmazione da {url}: {exc}") from exc


def fetch_programme() -> tuple[str, list[dict]]:
    errors = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        page = browser.new_page(locale="it-IT", user_agent=USER_AGENT)
        for url in MADISON_SOURCES:
            try:
                source_title, cards = scrape_source(page, url)
                parsed: dict[tuple[str, str], dict] = {}
                for card in cards:
                    for candidate in extract_card_candidates(
                        card["text"], card.get("heading"), card.get("links")
                    ):
                        key = (fold(candidate["title"]), json.dumps(candidate["screenings"], sort_keys=True))
                        parsed[key] = candidate
                # Do not silently publish an empty/partial schedule if the site layout changes.
                if parsed:
                    browser.close()
                    return source_title, list(parsed.values())
                errors.append(f"{url}: nessuna scheda con titolo, giorno e orari riconosciuti")
            except UpdateError as exc:
                errors.append(str(exc))
        browser.close()
    # Last resort: ANICA's own Madison page, addressed directly (today
    # only). The homepage anchor hunts above can never succeed — ANICA
    # and oraricinema link cinema pages from their city indexes, not
    # from their homepages — but the Madison cinema page URL is stable,
    # so use it as a typed source instead of a third scrape attempt.
    try:
        label, anica = fetch_appuntamento_programme(
            "https://www.appuntamentoalcinema.it/sale-cinematografiche/madison-cinemas-ragusa",
            date.today(),
            "Madison Cinemas Ragusa (ANICA)",
        )
        if anica:
            return label, list(anica.values())
        errors.append("ANICA Madison: nessun film in programmazione oggi")
    except UpdateError as exc:
        errors.append(str(exc))
    raise UpdateError("Programmazione Madison non disponibile o non interpretabile:\n- " + "\n- ".join(errors))


MONTHS_IT = {
    "gennaio": 1,
    "febbraio": 2,
    "marzo": 3,
    "aprile": 4,
    "maggio": 5,
    "giugno": 6,
    "luglio": 7,
    "agosto": 8,
    "settembre": 9,
    "ottobre": 10,
    "novembre": 11,
    "dicembre": 12,
}


def load_cinemas() -> list[dict]:
    config_path = ROOT / "cinemas.json"
    if not config_path.exists():
        raise UpdateError(f"File di configurazione mancante: {config_path}")
    try:
        data = json.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise UpdateError(f"cinemas.json non leggibile: {exc}") from exc
    return [c for c in data if c.get("attivo", True)]


QUARTIERE_EVENTS_PATH = ROOT / "data" / "eventi-quartiere.json"


def load_quartiere_events(now: datetime) -> tuple[dict, list[dict]]:
    """One-off community screenings from data/eventi-quartiere.json.

    The file is a small hand/watched-maintained list (series metadata
    plus one object per event), kept separate from the cinema feeds so
    new events can be appended without touching the generator. It is an
    add-on section, so a missing or unreadable file degrades to "no
    events" instead of taking the whole page down. Events whose
    screening is over are dropped with the same rule as showtimes:
    start + runtime + grace when the runtime is known, end of day
    otherwise.
    """
    try:
        data = json.loads(QUARTIERE_EVENTS_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}, []
    if not isinstance(data, dict):
        return {}, []
    events: list[dict] = []
    for raw in data.get("events") or []:
        if not isinstance(raw, dict):
            continue
        try:
            day = date.fromisoformat(str(raw["date"]))
        except (KeyError, TypeError, ValueError):
            continue
        runtime = raw.get("runtime_min")
        if (
            isinstance(runtime, (int, float))
            and not isinstance(runtime, bool)
            and runtime > 0
        ):
            if _showtime_expired(day, raw.get("time"), runtime, now):
                continue
        elif day < now.date():
            continue
        events.append(raw)
    events.sort(key=lambda e: (str(e.get("date")), str(e.get("time") or "")))
    return data, events






WEEKDAY_NAMES_IT = [
    "Lunedì", "Martedì", "Mercoledì", "Giovedì", "Venerdì", "Sabato", "Domenica",
]

# The Aurora (Modica) and Italia (Scicli) Telegram channels are run by
# the same operator (Novecento srl) and cross-post each other's special
# events: a post that names only the sister venue is not part of this
# cinema's programme. Keyed by channel handle: (sister markers, own
# markers), matched against the folded post text.
TELEGRAM_VENUE_FILTERS = {
    "NuovoCineteatroAurora": (
        ("scicli", "cineteatro italia"),
        ("modica", "cineteatro aurora"),
    ),
    "NuovoCineteatroItalia": (
        ("modica", "cineteatro aurora"),
        ("scicli", "cineteatro italia"),
    ),
}

# Telegram's channel preview (t.me/s/<handle>) only serves the message
# list to a browser-like user agent; a plain bot UA gets a "contact"
# page with no messages at all.
TELEGRAM_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36"
)


def fetch_telegram_messages(url: str) -> list[tuple[date, str]]:
    """(post date, plain text) pairs from a public Telegram channel preview."""
    req = Request(
        url,
        headers={
            "User-Agent": TELEGRAM_USER_AGENT,
            "Accept-Language": "it-IT,it;q=0.9",
        },
    )
    try:
        with urlopen(req, timeout=30) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
    except (HTTPError, URLError, TimeoutError) as exc:
        raise UpdateError(f"Errore nel recupero di {url}: {exc}") from exc
    messages: list[tuple[date, str]] = []
    for chunk in re.split(r'class="tgme_widget_message ', raw)[1:]:
        text_m = re.search(
            r'tgme_widget_message_text[^>]*>(.*?)</div>', chunk, re.S
        )
        dt_m = re.search(r'datetime="(\d{4})-(\d{2})-(\d{2})T', chunk)
        if not text_m or not dt_m:
            continue
        text = html.unescape(re.sub(r"<[^>]+>", " ", text_m.group(1)))
        text = re.sub(r"\s+", " ", text).strip()
        if not text:
            continue
        post_date = date(int(dt_m.group(1)), int(dt_m.group(2)), int(dt_m.group(3)))
        messages.append((post_date, text))
    messages.sort(key=lambda item: item[0])
    return messages


_TG_WEEKDAY = (
    r"(?:luned[iì]|marted[iì]|mercoled[iì]|gioved[iì]|venerd[iì]|sabato|domenica)"
)
_TG_MONTH = (
    r"(gennaio|febbraio|marzo|aprile|maggio|giugno|luglio|agosto|"
    r"settembre|ottobre|novembre|dicembre)"
)
_TG_DATE = (
    r"(?:" + _TG_WEEKDAY + r"\s+)?(\d{1,2})(?:\s+(?:di\s+)?" + _TG_MONTH + r")?"
)
_TG_RANGE_RE = re.compile(
    r"(?:dal(?:l['’])?|da)\s+" + _TG_DATE + r"\s+(?:al|alla|a)\s+" + _TG_DATE,
    re.IGNORECASE,
)
_TG_FINO_RE = re.compile(
    r"fino\s+a(?:l|lla)?\s+" + _TG_DATE, re.IGNORECASE
)
_TG_START_ONLY_RE = re.compile(
    r"(?:dal(?:l['’])?|da)\s+" + _TG_DATE + r"(?!\s+(?:al|alla|a)\s)", re.IGNORECASE
)
_TG_ALLE_RE = re.compile(r"\s+(?:solo\s+)?alle\s+", re.IGNORECASE)
_TG_CAPS_TITLE_RE = re.compile(r"([A-ZÀ-Þ][A-ZÀ-Þ0-9'’\-.,: ]{2,})$")
_TG_SOLO_DATE_RE = re.compile(
    r"(?:" + _TG_WEEKDAY + r"\s+)?(\d{1,2})(?:\s+(?:di\s+)?" + _TG_MONTH
    + r")?\s+solo\s+alle\s+",
    re.IGNORECASE,
)
_TG_ANCHE_RE = re.compile(
    r"(?:sabato\s+e\s+domenica|sabato\s+(\d{1,2})\s+e\s+domenica\s+(\d{1,2})"
    r"(?:\s+(?:di\s+)?" + _TG_MONTH + r")?)\s+anche\s+alle\s+",
    re.IGNORECASE,
)
_TG_ESCLUSO_RE = re.compile(
    r"(\d{1,2})(?:\s+(?:di\s+)?" + _TG_MONTH + r")?\s+escluso", re.IGNORECASE
)
_TG_APERTI_RE = re.compile(
    r"luned[iì]\s+(\d{1,2})\s+(?:di\s+)?" + _TG_MONTH + r"\s+aperti\b",
    re.IGNORECASE,
)
_TG_QUOTED_TITLE_RE = re.compile(r'["“«]([^"”»]{3,80})["”»]')

_TG_TITLE_STOPS = {
    "rimane in programmazione",
    "in programmazione",
    "programmazione",
    "rimane",
    "solo",
    "alle",
}


def _tg_resolve(day_num: int, month_name: str | None, ref: date) -> date | None:
    """Closest plausible date for a day/month mention near the post date."""
    month = MONTHS_IT.get(fold(month_name)) if month_name else ref.month
    if not month:
        return None
    candidates = []
    for year in (ref.year - 1, ref.year, ref.year + 1):
        try:
            candidates.append(date(year, month, day_num))
        except ValueError:
            continue
    if not candidates:
        return None
    return min(candidates, key=lambda cand: abs((cand - ref).days))


def _tg_fragment(text: str) -> str:
    """Text up to the first emoji/pictograph (posts separate data with them)."""
    out = []
    for ch in text:
        if ord(ch) >= 0x2100:
            break
        out.append(ch)
    return "".join(out)


def _tg_times(fragment: str) -> list[str]:
    """Showtimes from the fragment after "alle": HH:MM, HH.MM or bare hours."""
    fragment = _tg_fragment(fragment)
    times = [f"{h.zfill(2)}:{m}" for h, m in TIME_RE.findall(fragment)]
    if times:
        return sorted(set(times))
    bare = []
    for token in re.split(r",|\s+e\s+", fragment):
        token = token.strip(" .")
        if token.isdigit() and 0 < int(token) <= 24:
            bare.append(f"{int(token):02d}:00")
    return sorted(set(bare))


def _tg_clean_title(raw: str) -> str | None:
    title = re.sub(r"[\U00010000-\U0010ffff\u2100-\u2bff\ufe0f]", " ", raw)
    title = re.sub(r"https?://\S+", " ", title)
    title = re.sub(r"\s+", " ", title).strip(" \t-–—·.,;:!¡¿?\"'“”«»()[]")
    title = re.sub(r"(['’])\s+", r"\1", title)
    folded = fold(title)
    if len(folded) < 3 or not re.search(r"[a-zà-þ]", folded):
        return None
    # A "title" that carries a showtime or starts with a number is a
    # misparsed times fragment, not a film ("17:00, 19:00 e 21:00 ...").
    if TIME_RE.search(title) or folded[0].isdigit():
        return None
    if folded in _TG_TITLE_STOPS or " alle " in f" {folded} ":
        return None
    if folded.split(" ", 1)[0] in WEEKDAY_INDEX_FOLDED:
        return None
    return title


WEEKDAY_INDEX_FOLDED = {fold(name) for name in WEEKDAY_NAMES_IT}


def _tg_title_before(text: str, start: int) -> str | None:
    """ALL-CAPS title immediately before a date expression, if any.

    The channels write clauses both ways ("Dal 3 al 9 dicembre TITOLO
    alle..." and "TITOLO dal 19 al 25 novembre SOLO alle..."), so a
    range with no title after it borrows the caps span right before it.
    """
    window = text[max(0, start - 90):start]
    cut = max(
        window.rfind("."),
        window.rfind("!"),
        max((i for i, ch in enumerate(window) if ord(ch) >= 0x2100), default=-1),
    )
    tail = window[cut + 1:].strip()
    match = _TG_CAPS_TITLE_RE.search(tail)
    if not match:
        return None
    return _tg_clean_title(match.group(1))


def _tg_title_after(text: str, pos: int) -> tuple[str | None, list[str], int]:
    """Title + times from a "... TITOLO alle HH:MM ..." clause at pos."""
    alle = _TG_ALLE_RE.search(text, pos)
    if not alle or alle.start() - pos > 110:
        return None, [], pos
    raw_title = text[pos:alle.start()]
    raw_title = re.sub(
        r"(?i)\b(rimane\s+in\s+programmazione|in\s+programmazione|rimane)\b",
        " ",
        raw_title,
    )
    title = _tg_clean_title(raw_title)
    if title is None:
        return None, [], pos
    times = _tg_times(text[alle.end():alle.end() + 70])
    return title, times, alle.end()


def fetch_telegram_programme(
    cinema: dict, today: date
) -> tuple[str, dict[str, dict]]:
    """Programme from the cinema's official Telegram channel.

    The channel announces runs in free text ("Dal 3 al 9 dicembre
    TITOLO alle 17:00, 19:00 e 21:00", "Fino al 16 dicembre rimane in
    programmazione TITOLO alle...", plus per-day exceptions). Posts are
    applied in chronological order, so later announcements override
    earlier ones for the same film and day. Both channels close on
    Mondays unless a post announces an opening ("LUNEDÌ 7 DICEMBRE
    APERTI"): a post that says "lunedì chiuso" drops the Mondays of
    its own runs.
    """
    url = cinema["url_fonte"]
    handle = url.rstrip("/").rsplit("/", 1)[-1]
    messages = fetch_telegram_messages(url)
    venue_filter = TELEGRAM_VENUE_FILTERS.get(handle)

    # fold(title) -> {"title": str, "days": {date: [times]}}
    schedule: dict[str, dict] = {}
    closed_dates: set[date] = set()

    def apply(title: str, start: date, end: date, times: list[str],
              skip_mondays: bool) -> None:
        entry = schedule.setdefault(
            fold(title), {"title": title, "days": {}}
        )
        current = start
        while current <= end:
            if not (skip_mondays and current.weekday() == 0):
                entry["days"][current] = list(times)
            current += timedelta(days=1)

    for post_date, text in messages:
        if venue_filter:
            sister, own = venue_filter
            folded_text = fold(text)
            if any(marker in folded_text for marker in sister) and not any(
                marker in folded_text for marker in own
            ):
                continue
        folded = fold(text)
        if "resterà chiuso" in text or "resta chiuso" in text or (
            "chiuso" in folded and "problemi tecnici" in folded
        ):
            closed_dates.add(post_date)
        skip_mondays = "lunedi chiuso" in folded
        films_in_message: list[str] = []

        def note(title: str | None) -> None:
            if title and fold(title) not in films_in_message:
                films_in_message.append(fold(title))

        # Range clauses: "Dal D1 al D2 TITOLO alle..." / "TITOLO dal...".
        consumed_until = -1
        for match in _TG_RANGE_RE.finditer(text):
            if match.start() < consumed_until:
                continue
            d1, mon1, d2, mon2 = (
                int(match.group(1)),
                match.group(2),
                int(match.group(3)),
                match.group(4),
            )
            start = _tg_resolve(d1, mon1 or mon2, post_date)
            end = _tg_resolve(d2, mon2 or mon1, post_date)
            if not start or not end:
                continue
            if end < start:
                end = _tg_resolve(d2, mon2 or mon1, start + timedelta(days=30)) or end
            title = _tg_title_before(text, match.start())
            times: list[str] = []
            if title is None:
                title, times, _ = _tg_title_after(text, match.end())
            else:
                alle = _TG_ALLE_RE.search(text, match.end())
                if alle and alle.start() - match.end() <= 110:
                    times = _tg_times(text[alle.end():alle.end() + 70])
            if title is None:
                continue
            note(title)
            if times:
                apply(title, start, end, times, skip_mondays)
                consumed_until = match.end()

        # "Fino al D ..." extensions: the run ends on D, starts with the post.
        for match in _TG_FINO_RE.finditer(text):
            end = _tg_resolve(int(match.group(1)), match.group(2), post_date)
            if not end:
                continue
            title = _tg_title_before(text, match.start())
            times = []
            endpos = match.end()
            if title is None:
                title, times, endpos = _tg_title_after(text, match.end())
            else:
                alle = _TG_ALLE_RE.search(text, match.end())
                if alle and alle.start() - match.end() <= 110:
                    times = _tg_times(text[alle.end():alle.end() + 70])
                    endpos = alle.end()
            if title is None or not times:
                continue
            note(title)
            apply(title, post_date, end, times, skip_mondays)
            # A "Fino al" post can carry a second film with the same end
            # date ("... TITOLO A alle 19:00 🎶 TITOLO B alle 21:00").
            extra_title, extra_times, _ = _tg_title_after(text, endpos)
            if extra_title and extra_times and fold(extra_title) != fold(title):
                note(extra_title)
                apply(extra_title, post_date, end, extra_times, skip_mondays)

        # Start-only clauses: "Da giovedì D TITOLO alle..." runs a week.
        for match in _TG_START_ONLY_RE.finditer(text):
            start = _tg_resolve(int(match.group(1)), match.group(2), post_date)
            if not start:
                continue
            title, times, _ = _tg_title_after(text, match.end())
            if title is None or not times:
                continue
            if any(
                abs((known - start).days) <= 6
                for known in schedule.get(fold(title), {}).get("days", {})
            ):
                continue  # already covered by a range/fino clause
            note(title)
            apply(title, start, start + timedelta(days=6), times, skip_mondays)

        # Monday openings: "LUNEDÌ 7 DICEMBRE APERTI ... TITOLO alle ...".
        for match in _TG_APERTI_RE.finditer(text):
            day = _tg_resolve(int(match.group(1)), match.group(2), post_date)
            if not day:
                continue
            tail = text[match.end():match.end() + 160]
            alle = _TG_ALLE_RE.search(tail)
            if not alle:
                continue
            raw_title = re.sub(r"(?i)\bsolo\s*$", "", tail[:alle.start()].strip())
            title = _tg_clean_title(raw_title)
            times = _tg_times(tail[alle.end():alle.end() + 70])
            if title and times:
                note(title)
                entry = schedule.setdefault(
                    fold(title), {"title": title, "days": {}}
                )
                entry["days"][day] = list(times)

        # Per-day overrides inside the same post: "MERCOLEDÌ 16 SOLO
        # alle...", "... anche alle..." additions, "MARTEDÌ 17 ESCLUSO".
        if films_in_message:
            target = schedule.get(films_in_message[-1])
            if target:
                for match in _TG_SOLO_DATE_RE.finditer(text):
                    day = _tg_resolve(
                        int(match.group(1)), match.group(2), post_date
                    )
                    if day and day in target["days"]:
                        times = _tg_times(text[match.end():match.end() + 70])
                        if times:
                            target["days"][day] = times
                for match in _TG_ANCHE_RE.finditer(text):
                    times = _tg_times(text[match.end():match.end() + 70])
                    if not times:
                        continue
                    if match.group(1) and match.group(2):
                        for group_day in (match.group(1), match.group(2)):
                            day = _tg_resolve(
                                int(group_day), match.group(3), post_date
                            )
                            if day and day in target["days"]:
                                target["days"][day] = sorted(
                                    set(target["days"][day]) | set(times)
                                )
                    else:
                        for day in list(target["days"]):
                            if day.weekday() in (5, 6):
                                target["days"][day] = sorted(
                                    set(target["days"][day]) | set(times)
                                )
                for match in _TG_ESCLUSO_RE.finditer(text):
                    day = _tg_resolve(
                        int(match.group(1)), match.group(2), post_date
                    )
                    if day:
                        target["days"].pop(day, None)

        # One-off events with a quoted title (guest nights): "Mercoledì
        # 16 dicembre alle 21:00 ... presentare "TITOLO"".
        if not films_in_message:
            quoted = _TG_QUOTED_TITLE_RE.search(text)
            date_m = re.search(_TG_DATE, text, re.IGNORECASE)
            # No emoji-cut fragment here: the post may open with an
            # emoji, which would truncate the text before the time.
            times = sorted(
                {f"{h.zfill(2)}:{m}" for h, m in TIME_RE.findall(text)}
            )
            if quoted and date_m and times:
                day = _tg_resolve(
                    int(date_m.group(1)), date_m.group(2), post_date
                )
                title = _tg_clean_title(quoted.group(1))
                if day and title:
                    entry = schedule.setdefault(
                        fold(title), {"title": title, "days": {}}
                    )
                    entry["days"][day] = list(times)

    by_title: dict[str, dict] = {}
    for key, film in schedule.items():
        # A run that has already started is "in sala" even when the
        # cinema is closed today (e.g. Monday) and only future days
        # remain: coming_soon is about the run, not about today.
        started = any(day <= today for day in film["days"])
        days = {
            day: times
            for day, times in film["days"].items()
            if day >= today and day not in closed_dates and times
        }
        if not days:
            continue
        screenings = [
            {
                "day": WEEKDAY_NAMES_IT[day.weekday()],
                "date": day.isoformat(),
                "times": sorted(days[day]),
            }
            for day in sorted(days)
        ]
        by_title[key] = {
            "title": film["title"],
            "screenings": screenings,
            "coming_soon": not started,
        }
    return cinema["nome"], by_title


_AAC_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "it-IT,it;q=0.9,en;q=0.8",
}


def check_source_locality(header_lines: list[str], tokens, label: str, url: str) -> None:
    """Bind a scraped cinema page to its expected locality, not its name.

    Aggregator sites host same-named cinemas from other cities (the
    Giardino of Pozzallo vs the Giardino of San Giorgio delle Pertiche):
    before trusting a programme, the page header (the lines above the
    programme section, which carry the venue address) must declare every
    expected locality token from cinemas.json ("localita_tokens"). On a
    mismatch the programme is discarded, never published.
    """
    if not tokens:
        return
    header = fold(" ".join(header_lines))
    missing = [t for t in tokens if fold(t) not in header]
    if missing:
        raise UpdateError(
            f"Localita non corrispondente per {label}: la fonte {url} non "
            f"dichiara {' / '.join(missing)} nell intestazione (possibile "
            "cinema omonimo di un altra citta): programmazione scartata."
        )


def _extract_aac_map_cinemas(page_html: str) -> list[dict]:
    """Extract the cinema list embedded in window.aacCreaMappaCinema(...)."""
    match = re.search(
        r"window\.aacCreaMappaCinema\(\s*\{.*?cinemas\s*:\s*(\[.*?\])\s*\}\s*\);",
        page_html,
        re.DOTALL,
    )
    if not match:
        return []
    try:
        parsed = json.loads(match.group(1))
        return parsed if isinstance(parsed, list) else []
    except json.JSONDecodeError:
        return []


class _AacCinemaPageParser(HTMLParser):
    """Stdlib HTMLParser for server-rendered appuntamentoalcinema.it pages."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.cinema_name: str | None = None
        self.address: str | None = None
        self.films: list[tuple[str, str]] = []

        self._in_page_header = False
        self._in_h1 = False
        self._h1_buf: list[str] = []

        self._in_address = False
        self._addr_buf: list[str] = []

        self._in_programmazione = False
        self._prog_depth = 0

        self._in_film = False
        self._film_depth = 0
        self._current_title = ""
        self._current_orari = ""

        self._in_film_title = False
        self._title_buf: list[str] = []

        self._in_orari = False
        self._orari_depth = 0
        self._orari_buf: list[str] = []

    @staticmethod
    def _classes(attrs: list[tuple[str, str | None]]) -> set[str]:
        for k, v in attrs:
            if k == "class" and v:
                return set(v.split())
        return set()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        classes = self._classes(attrs)

        if tag == "div" and "page-header" in classes:
            self._in_page_header = True
        elif tag == "h1" and self._in_page_header and self.cinema_name is None:
            self._in_h1 = True
            self._h1_buf = []
        elif tag == "address" and self.address is None:
            self._in_address = True
            self._addr_buf = []

        if tag == "div" and "programmazione" in classes and not self._in_programmazione:
            self._in_programmazione = True
            self._prog_depth = 1
            return

        if not self._in_programmazione:
            return

        if tag == "div":
            self._prog_depth += 1

        if tag == "div" and "film" in classes and not self._in_film:
            self._in_film = True
            self._film_depth = 1
            self._current_title = ""
            self._current_orari = ""
            return

        if self._in_film:
            if self._in_orari:
                self._orari_buf.append(" ")
            if tag == "div":
                self._film_depth += 1
                if self._in_orari:
                    self._orari_depth += 1
                elif "film-orari" in classes:
                    self._in_orari = True
                    self._orari_depth = 1
                    self._orari_buf = []
            elif tag == "h3" and "film-title" in classes:
                self._in_film_title = True
                self._title_buf = []

    def handle_endtag(self, tag: str) -> None:
        if tag == "h1" and self._in_h1:
            self._in_h1 = False
            self._in_page_header = False
            self.cinema_name = re.sub(r"\s+", " ", "".join(self._h1_buf)).strip()
        elif tag == "address" and self._in_address:
            self._in_address = False
            self.address = re.sub(r"\s+", " ", "".join(self._addr_buf)).strip()

        if not self._in_programmazione:
            return

        if self._in_film:
            if tag == "h3" and self._in_film_title:
                self._in_film_title = False
                self._current_title = re.sub(
                    r"\s+", " ", "".join(self._title_buf)
                ).strip()
            elif tag == "div":
                if self._in_orari:
                    self._orari_depth -= 1
                    if self._orari_depth == 0:
                        self._in_orari = False
                        self._current_orari = re.sub(
                            r"\s+", " ", "".join(self._orari_buf)
                        ).strip()
                self._film_depth -= 1
                if self._film_depth == 0:
                    if self._current_title:
                        self.films.append((self._current_title, self._current_orari))
                    self._in_film = False

        if tag == "div":
            self._prog_depth -= 1
            if self._prog_depth <= 0:
                self._in_programmazione = False

    def handle_data(self, data: str) -> None:
        if self._in_h1:
            self._h1_buf.append(data)
        if self._in_address:
            self._addr_buf.append(data)
        if self._in_film_title:
            self._title_buf.append(data)
        if self._in_orari:
            self._orari_buf.append(data)


def parse_appuntamento_html(
    page_html: str,
    today: date,
    label: str,
    url: str = "",
    localita_tokens=None,
) -> tuple[str, dict[str, dict]]:
    """Parse an appuntamentoalcinema.it cinema page HTML into today's programme."""
    parser = _AacCinemaPageParser()
    parser.feed(page_html)
    parser.close()

    map_entries = _extract_aac_map_cinemas(page_html)
    map_info = map_entries[0] if map_entries else {}

    header_lines = [
        part
        for part in (
            parser.cinema_name,
            parser.address,
            map_info.get("name"),
            map_info.get("address"),
        )
        if isinstance(part, str) and part.strip()
    ]
    check_source_locality(header_lines, localita_tokens, label, url)

    by_title: dict[str, dict] = {}
    for title, raw_orari in parser.films:
        times = sorted(
            {f"{h.zfill(2)}:{m}" for h, m in TIME_RE.findall(raw_orari)}
        )
        key = fold(title)
        if not key:
            continue
        existing = by_title.get(key)
        if existing is not None:
            merged_times = sorted(
                set(existing["screenings"][0]["times"]) | set(times)
            )
            existing["screenings"][0]["times"] = merged_times
            if merged_times:
                existing.pop("orari_da_confermare", None)
            continue
        entry: dict = {
            "title": title,
            "screenings": [
                {
                    "day": WEEKDAY_NAMES_IT[today.weekday()],
                    "date": today.isoformat(),
                    "times": times,
                }
            ],
            "coming_soon": False,
        }
        if not times:
            entry["orari_da_confermare"] = True
        by_title[key] = entry
    return label, by_title


def _fetch_appuntamento_html(url: str, timeout: int = 20) -> str:
    """Fetch a server-rendered appuntamentoalcinema.it page via stdlib urllib."""
    jar = CookieJar()
    opener = build_opener(HTTPCookieProcessor(jar))
    last_exc: Exception | None = None
    for attempt in range(3):
        req = Request(url, headers=_AAC_HEADERS)
        try:
            with opener.open(req, timeout=timeout) as response:
                charset = response.headers.get_content_charset() or "utf-8"
                return response.read().decode(charset, errors="replace")
        except HTTPError as exc:
            last_exc = exc
            if exc.code in (401, 403) and attempt == 0:
                jar.clear()
                continue
            if _is_transient_error(exc) and attempt < 2:
                time.sleep(1.5 * (attempt + 1))
                continue
            raise UpdateError(
                f"Errore caricando la programmazione da {url}: {exc}"
            ) from exc
        except (URLError, TimeoutError, OSError) as exc:
            last_exc = exc
            if attempt < 2:
                time.sleep(1.5 * (attempt + 1))
                continue
            raise UpdateError(
                f"Errore caricando la programmazione da {url}: {exc}"
            ) from exc
    raise UpdateError(f"Errore caricando la programmazione da {url}: {last_exc}")


def fetch_appuntamento_programme(
    url: str, today: date, label: str, localita_tokens=None
) -> tuple[str, dict[str, dict]]:
    """Today's programme from a cinema page on appuntamentoalcinema.it.

    ANICA's cinema pages are server-rendered HTML: a plain HTTP GET
    already returns the venue metadata (<h1>, <address> and
    window.aacCreaMappaCinema) and the .programmazione block, with no
    browser required. It publishes no multi-day schedule, so every
    screening is dated today. A film listed without an "Orari:" block
    is kept with the "orari da confermare" flag instead of being dropped.
    """
    page_html = _fetch_appuntamento_html(url)
    return parse_appuntamento_html(
        page_html, today, label, url=url, localita_tokens=localita_tokens
    )


# Folded titles that are the cinema site's own page header, not films:
# the Madison page heading leaks into the scraped cards and would
# otherwise be listed as a movie with the day's showtimes.
GENERIC_PROGRAMME_TITLES = {
    "programmazione cinema madison ragusa",
    "programmazione cinema madison ragusa madison cinemas",
}


def merge_programme(cards: list[dict]) -> dict[str, dict]:
    by_title: dict[str, dict] = {}
    for card in cards:
        # Group by the canonical title (format markers, year and
        # rating suffixes removed): "3d - Avengers: Doomsday" and
        # "Avengers: Doomsday" are one film with two kinds of
        # screenings and must land on a single card.
        canonical = clean_search_title(card["title"])[0]
        key = fold(canonical)
        if not key or key in GENERIC_PROGRAMME_TITLES:
            continue
        entry = by_title.setdefault(
            key, {"title": canonical, "screenings": []}
        )
        # The same film can arrive as several cards (e.g. one per room)
        # whose screening sets overlap: merge per day, so each day keeps
        # one row with the sorted union of its showtimes instead of one
        # row per card.
        days = {(s["day"], s.get("date")): s for s in entry["screenings"]}
        for screening in card["screenings"]:
            day_key = (screening["day"], screening.get("date"))
            merged = days.get(day_key)
            if merged is None:
                merged = {
                    "day": screening["day"],
                    "date": screening.get("date"),
                    "times": [],
                    "urls": {},
                }
                entry["screenings"].append(merged)
                days[day_key] = merged
            merged["times"] = sorted(set(merged["times"]) | set(screening["times"]))
            # Booking URLs follow the same per-day merge: every showtime
            # keeps the performance link of its own screening.
            for time_value, href in (screening.get("urls") or {}).items():
                merged["urls"].setdefault(time_value, href)
    return by_title



def format_date_it(iso_date: str) -> str:
    return date.fromisoformat(iso_date).strftime("%d/%m/%Y")


WEEKDAY_INDEX = {
    "Lunedì": 0,
    "Martedì": 1,
    "Mercoledì": 2,
    "Giovedì": 3,
    "Venerdì": 4,
    "Sabato": 5,
    "Domenica": 6,
}


def resolve_screening_dates(screenings: list[dict], today: date) -> list[dict]:
    """Give every screening an ISO date.

    Aggregator cards often carry only a weekday name; the programme covers
    the coming week, so a bare weekday resolves to its next occurrence
    (today included). Screenings that already carry a date keep it.
    """
    resolved = []
    for screening in screenings:
        item = dict(screening)
        if not item.get("date"):
            weekday = WEEKDAY_INDEX.get(item["day"])
            if weekday is not None:
                offset = (weekday - today.weekday()) % 7
                item["date"] = (today + timedelta(days=offset)).isoformat()
        resolved.append(item)
    return resolved


# A showtime stays on the page until the screening has been over for a
# while: it leaves only once the clock passes start + runtime +
# SHOWTIME_GRACE_MINUTES. Films without a known runtime use the default.
DEFAULT_RUNTIME_MINUTES = 120
SHOWTIME_GRACE_MINUTES = 20


def _showtime_start(day_date: date, hhmm: object) -> datetime | None:
    """Local (Europe/Rome) start datetime of an 'HH:MM' showtime on the
    given day, or None when the label cannot be parsed."""
    try:
        hours_s, minutes_s = str(hhmm).split(":")[:2]
        hours, minutes = int(hours_s), int(minutes_s)
    except (TypeError, ValueError):
        return None
    if not (0 <= hours <= 47 and 0 <= minutes <= 59):
        return None
    midnight = datetime(day_date.year, day_date.month, day_date.day, tzinfo=ROME)
    return midnight + timedelta(hours=hours, minutes=minutes)


def _removal_instant(
    day_date: date, hhmm: object, runtime: object
) -> datetime | None:
    """When a showtime leaves the page: start + runtime + grace.
    None when the label cannot be parsed (such showtimes never expire)."""
    start = _showtime_start(day_date, hhmm)
    if start is None:
        return None
    runtime_min = (
        runtime
        if isinstance(runtime, (int, float))
        and not isinstance(runtime, bool)
        and runtime > 0
        else DEFAULT_RUNTIME_MINUTES
    )
    return start + timedelta(minutes=runtime_min + SHOWTIME_GRACE_MINUTES)


def _showtime_expired(
    day_date: date, hhmm: object, runtime: object, now: datetime
) -> bool:
    """True when the showtime's removal instant has passed at `now`."""
    remove_at = _removal_instant(day_date, hhmm, runtime)
    return remove_at is not None and now > remove_at




def sofa_time_url(film: dict) -> str:
    """Public Sofa Time title page (sofatime.app/d/?id=<TMDB id>&t=movie).

    Sofa Time's own site publishes one page per title and offers an
    "Open this title in Sofa Time" action there; no app URL scheme is
    documented publicly, so this web page is the link used.
    """
    return f"https://www.sofatime.app/d/?id={quote(film['id'], safe='')}&t=movie"


def nuvio_url(film: dict) -> str | None:
    """Deep link to the title in Nuvio, or None without an IMDb id.

    ``nuvio://movie/<imdb id>`` is not in Nuvio's official docs; it is
    attested by public third-party projects that read Nuvio's own
    deep-link parsing (e.g. yogeshpaliyal/skiff, letterboxd-morphe-patches).
    It must still be confirmed on Samuele's iPhone, so every card also
    carries a plain web fallback (Stremio web search). Stremio's own
    documented scheme, for reference, is
    ``stremio:///detail/movie/<imdb id>/<imdb id>``
    (stremio.github.io/stremio-addon-sdk/deep-links.html).
    """
    imdb_id = film.get("imdb_id") or film.get("sofa_imdb")
    if not imdb_id:
        return None
    return f"nuvio://movie/{quote(str(imdb_id), safe='')}"


def stremio_search_url(film: dict) -> str:
    return "https://web.stremio.com/#/search?query=" + quote(film["title_it"], safe="")


def meta_line(film: dict) -> str:
    parts = []
    if film.get("year"):
        parts.append(str(film["year"]))
    if film.get("runtime"):
        parts.append(f"{film['runtime']} min")
    genres = [str(name) for name in film.get("genres") or []][:3]
    if genres:
        parts.append(", ".join(genres))
    if film.get("vote_average"):
        parts.append(f"★ {film['vote_average']:.1f}".replace(".", ","))
    return " · ".join(parts)






def plot_html(film: dict) -> str:
    overview = str(film.get("overview") or "").strip()
    if not overview:
        return ""
    # The .plot CSS clamps the text to 3 lines with an ellipsis, so the
    # full overview can be emitted as a plain paragraph.
    return f'<p class="plot">{html.escape(overview)}</p>'


def actions_html(film: dict, show_nuvio: bool, show_sofa: bool = True, status_pill: str = "", official_links: list[tuple[str, str]] | None = None) -> str:
    actions = []
    if film.get("trailer_youtube"):
        url = "https://www.youtube.com/watch?v=" + quote(str(film["trailer_youtube"]), safe="")
        actions.append(
            f'<a class="btn btn-trailer" href="{html.escape(url, quote=True)}" '
            'target="_blank" rel="noopener">▶ Trailer</a>'
        )
    if show_nuvio:
        deep_link = nuvio_url(film)
        if deep_link:
            actions.append(
                f'<a class="btn btn-nuvio" href="{html.escape(deep_link, quote=True)}">'
                "Guarda in Nuvio</a>"
            )
            actions.append(
                f'<a class="btn btn-web" href="{html.escape(stremio_search_url(film), quote=True)}" '
                'target="_blank" rel="noopener">Cerca sul web</a>'
            )
    if show_sofa:
        actions.append(
            f'<a class="btn btn-sofa-icon" href="{html.escape(sofa_time_url(film), quote=True)}" '
            'target="_blank" rel="noopener" title="Apri in Sofa Time" '
            'aria-label="Apri in Sofa Time">'
            f'<img src="{SOFA_ICON_DATA_URI}" alt="Sofa Time" width="22" height="22"></a>'
        )
    # Official-site link(s), right after Sofa Time as Samuele asked
    # (25/12): the page where the cinema itself announces the film -
    # the cinema's own programme/source page from cinemas.json. One
    # button per cinema when the film plays in more than one.
    for label, url in official_links or []:
        actions.append(
            f'<a class="btn btn-web" href="{html.escape(url, quote=True)}" '
            f'target="_blank" rel="noopener">{html.escape(label)}</a>'
        )
    if status_pill:
        actions.append(status_pill)
    return f'<div class="actions">{"".join(actions)}</div>'


def film_card(
    film: dict,
    detail_html: str,
    show_nuvio: bool = False,
    in_sala: bool = False,
    cinema: dict | None = None,
    city_keys: list[str] | None = None,
    remove_at: str | None = None,
    official_links: list[tuple[str, str]] | None = None,
) -> str:
    title = html.escape(film["title_it"])
    tmdb_id = film.get("tmdb_id") or (None if film.get("programme_only") else film["id"])
    if tmdb_id:
        tmdb_url = (
            f"https://www.themoviedb.org/movie/{html.escape(str(tmdb_id))}?language=it-IT"
        )
        title_html = (
            f'<h3><a href="{tmdb_url}" target="_blank" rel="noopener">{title}</a></h3>'
        )
    else:
        title_html = f"<h3>{title}</h3>"
    if film.get("poster_path"):
        poster = (
            f'<img class="poster" src="{TMDB_POSTER_BASE}{html.escape(str(film["poster_path"]), quote=True)}" '
            f'alt="Locandina di {title}" width="500" height="750" loading="lazy">'
        )
    else:
        initial = html.escape(film["title_it"][:1].upper() or "?")
        poster = (
            f'<div class="poster poster-empty" aria-hidden="true">{initial}</div>'
        )
    # NO personal state is baked into the card: the watched/watchlist
    # bands, the seen/in-list classes, the custom-list badges and the
    # poster "+" button are Samuele's private layer and are added by
    # the page's inline script only when his personal key is present
    # (see PERSONAL_SCRIPT in render_page). The card carries the TMDB
    # id in data-tmdb-id so that script can match films to his lists.
    # The only badge rendered here is the public "in sala adesso" one,
    # which the refresh script shows while a screening is on.
    poster_html = f'<div class="poster-wrap">{poster}</div>'
    meta = meta_line(film)
    meta_html = f'<p class="meta">{html.escape(meta)}</p>' if meta else ""
    badges_html = ""
    if in_sala:
        badges_html = (
            '<div class="badges">'
            '<span class="badge badge-now" style="display:none">'
            "● In sala adesso</span></div>"
        )
    classes = "film"
    if (
        not film.get("poster_path")
        and not meta
        and not str(film.get("overview") or "").strip()
    ):
        # Minimal-data card (placeholder poster, no meta line, no plot):
        # render it compact instead of a tall, mostly empty box.
        classes += " compact"
    runtime_attr = (
        f' data-runtime="{int(film["runtime"])}"' if film.get("runtime") else ""
    )
    # The Sofa Time button links the public title page, which is keyed by
    # TMDB id: show it on every card that has one, watchlist or not.
    # Programme-only films without a TMDB match keep no button: their
    # film["id"] is a local placeholder, not a TMDB id.
    show_sofa = tmdb_id is not None
    cinema_attr = ""
    cinema_pill = ""
    if cinema:
        cid = html.escape(cinema["id"], quote=True)
        c_primary = html.escape(cinema["colore_principale"], quote=True)
        c_accent = html.escape(cinema["colore_secondario"], quote=True)
        c_name = html.escape(cinema["nome"])
        c_city = html.escape(cinema["citta"])
        cinema_attr = f' data-cinema="{cid}" style="--cinema-primary:{c_primary};--cinema-accent:{c_accent}"'
        cinema_pill = (
            f'<div class="cinema-pill">'
            f'<span class="cinema-dot"></span>{c_name} · {c_city}'
            f"</div>"
        )
    tmdb_attr = (
        f' data-tmdb-id="{html.escape(str(tmdb_id), quote=True)}"'
        if tmdb_id
        else ""
    )
    cinemas_attr = ""
    if city_keys:
        cinemas_attr = (
            ' data-cities="'
            + html.escape(" ".join(city_keys), quote=True)
            + '"'
        )
    remove_attr = (
        f' data-remove-at="{html.escape(remove_at, quote=True)}"'
        if remove_at
        else ""
    )
    return (
        f'<article class="{classes}"{runtime_attr}{cinema_attr}{tmdb_attr}{cinemas_attr}{remove_attr}>'
        '<div class="film-main">'
        f"{poster_html}"
        '<div class="film-body">'
        f"{cinema_pill}{title_html}"
        f"{meta_html}{badges_html}{detail_html}"
        f"{plot_html(film)}{actions_html(film, show_nuvio, show_sofa, official_links=official_links)}"
        "</div></div></article>"
    )


def day_label(day_date: date, today: date) -> str:
    """Day-group heading: Oggi / Domani / weekday + dd/mm."""
    if day_date == today:
        return "Oggi"
    if day_date == today + timedelta(days=1):
        return "Domani"
    return (
        f"{WEEKDAY_NAMES_IT[day_date.weekday()]} "
        f"{day_date.strftime('%d/%m')}"
    )


def _time_chip(
    time_value: str,
    url: str | None,
    day_date: date,
    runtime: object,
    now: datetime,
) -> str | None:
    """One showtime chip, or None when it is already past its removal
    instant (start + runtime + grace) at generation time."""
    if _showtime_expired(day_date, time_value, runtime, now):
        return None
    label = html.escape(time_value)
    start = _showtime_start(day_date, time_value)
    remove_at = _removal_instant(day_date, time_value, runtime)
    stamp = ""
    if start is not None and remove_at is not None:
        stamp = (
            f' data-dt="{start.strftime("%Y-%m-%dT%H:%M")}"'
            f' data-remove-at="{remove_at.strftime("%Y-%m-%dT%H:%M")}"'
        )
    if url:
        return (
            f'<a class="time" data-time="{label}"{stamp} '
            f'href="{html.escape(str(url), quote=True)}" '
            f'target="_blank" rel="noopener">{label}</a>'
        )
    return f'<span class="time" data-time="{label}"{stamp}>{label}</span>'


def build_film_schedule(
    cinema_showings: list[tuple[dict, dict]],
    film: dict,
    today: date,
    now: datetime,
) -> dict | None:
    """One film's showings across every cinema, normalized for the
    film-first view.

    Past dates and expired showtimes (the generator's expiry rule)
    are dropped. Returns None when nothing remains; otherwise a dict
    with the day groups plus the aggregates the card and the sort need:
    ``days`` [(date, [(cinema, chips_html, unconfirmed, venue, free,
    city), ...]), ...] (venue/free are per-screening extras used by
    the Cinema di Quartiere events; city is the screening's own city
    when the source gives one — Quartiere events — else the cinema's
    city, and feeds the by-city page filter),
    ``has_today``, ``next_dt`` (earliest remaining start, or None when
    only unconfirmed listings remain), ``last_remove_at`` (when the
    film's last chip leaves the page) and ``any_unconfirmed``.
    """
    runtime = film.get("runtime")
    by_date: dict[date, list[tuple[dict, list[str], bool]]] = {}
    next_dt: datetime | None = None
    last_remove_at: datetime | None = None
    any_unconfirmed = False
    for cinema, showing in cinema_showings:
        unconfirmed = bool(showing.get("orari_da_confermare"))
        for screening in resolve_screening_dates(showing["screenings"], today):
            if not screening.get("date"):
                # A screening whose day label is already an ISO date
                # (some sources) resolves directly; anything else
                # without a date cannot join a day group.
                try:
                    screening = {
                        **screening,
                        "date": date.fromisoformat(
                            str(screening.get("day") or "")
                        ).isoformat(),
                    }
                except ValueError:
                    continue
            day_date = date.fromisoformat(screening["date"])
            if day_date < today:
                continue
            urls = screening.get("urls") or {}
            chips: list[str] = []
            for time_value in screening["times"]:
                chip = _time_chip(
                    time_value, urls.get(time_value), day_date, runtime, now
                )
                if chip is None:
                    continue
                chips.append(chip)
                start = _showtime_start(day_date, time_value)
                if start is not None and (next_dt is None or start < next_dt):
                    next_dt = start
                remove_at = _removal_instant(day_date, time_value, runtime)
                if remove_at is not None and (
                    last_remove_at is None or remove_at > last_remove_at
                ):
                    last_remove_at = remove_at
            venue_label = screening.get("venue_label")
            free = bool(screening.get("free"))
            city = screening.get("city") or cinema["citta"]
            if chips:
                by_date.setdefault(day_date, []).append(
                    (cinema, chips, False, venue_label, free, city)
                )
            elif unconfirmed and not screening["times"] and day_date == today:
                by_date.setdefault(day_date, []).append(
                    (cinema, [], True, venue_label, free, city)
                )
                any_unconfirmed = True
    if not by_date:
        return None
    days = [(day, by_date[day]) for day in sorted(by_date)]
    return {
        "days": days,
        "has_today": today in by_date,
        "next_dt": next_dt,
        "last_remove_at": last_remove_at,
        "any_unconfirmed": any_unconfirmed,
    }


def render_film_schedule(schedule: dict, today: date) -> str:
    """Day groups; inside each day, one row per cinema (name in the
    cinema's own colour) with that day's showtime chips."""
    parts = []
    for day_date, rows in schedule["days"]:
        row_html = []
        for cinema, chips, unconfirmed, venue_label, free, city in rows:
            cid = html.escape(cinema["id"], quote=True)
            city_attr = (
                f' data-city="{html.escape(fold(str(city)), quote=True)}"'
                if city
                else ""
            )
            c_primary = html.escape(cinema["colore_principale"], quote=True)
            c_accent = html.escape(cinema["colore_secondario"], quote=True)
            name = (
                '<span class="show-cinema">'
                f'<span class="cinema-dot"></span>{html.escape(cinema["nome"])}'
                "</span>"
            )
            style = (
                f' style="--cinema-primary:{c_primary};'
                f'--cinema-accent:{c_accent}"'
            )
            extras = ""
            if venue_label:
                extras += (
                    '<span class="show-venue">'
                    + html.escape(str(venue_label))
                    + "</span>"
                )
            if free:
                extras += (
                    '<span class="badge q-free">Ingresso libero</span>'
                )
            if unconfirmed:
                row_html.append(
                    f'<div class="show" data-date="{day_date.isoformat()}" '
                    f'data-cinema="{cid}"{city_attr}{style}>{name}{extras}'
                    '<span class="badge badge-unconfirmed">'
                    "Orari da confermare</span></div>"
                )
            else:
                row_html.append(
                    f'<div class="show" data-date="{day_date.isoformat()}" '
                    f'data-cinema="{cid}"{city_attr}{style}>{name}{extras}'
                    f'<span class="show-times">{"".join(chips)}</span></div>'
                )
        parts.append(
            '<div class="day-group">'
            f'<div class="day-head">{html.escape(day_label(day_date, today))}</div>'
            + "".join(row_html)
            + "</div>"
        )
    return "".join(parts)


# Fields of a watchlist film the personal layer needs to rebuild the
# "Prossimamente" / "Già usciti" cards in the browser. Everything here
# is public TMDB data; what makes the file personal is the SELECTION
# (it is Samuele's watchlist), so it is only fetched by the browser
# when his personal key is present, exactly like the Sofa Time Gist.
PERSONAL_FILM_FIELDS = (
    "id",
    "title_it",
    "poster_path",
    "overview",
    "runtime",
    "genres",
    "vote_average",
    "year",
    "imdb_id",
    "trailer_youtube",
    "release_date_it",
)


def personal_payload(
    films: list[dict], playing_keys: set[str], today: date
) -> dict:
    """The personal layer's data file (data/personal.json): watchlist
    films NOT in programming, split into future Italian releases
    ("Prossimamente") and releases of the last 90 days ("Già usciti,
    da recuperare"). The static page no longer contains them."""
    upcoming: list[tuple[date, dict]] = []
    recent: list[tuple[date, dict]] = []
    cutoff = today - timedelta(days=90)
    for film in films:
        if not film.get("title_it"):
            continue
        if fold(film["title_it"]) in playing_keys:
            continue
        release_raw = film.get("release_date_it")
        if not release_raw:
            continue
        try:
            release = date.fromisoformat(release_raw)
        except ValueError:
            continue
        entry = {field: film.get(field) for field in PERSONAL_FILM_FIELDS}
        if release > today:
            upcoming.append((release, entry))
        elif cutoff <= release <= today:
            recent.append((release, entry))
    upcoming.sort(key=lambda pair: (pair[0], fold(pair[1]["title_it"] or "")))
    recent.sort(key=lambda pair: pair[0], reverse=True)
    return {
        "upcoming": [entry for _, entry in upcoming],
        "recent": [entry for _, entry in recent],
    }


# The personal layer, as a plain (non-f) string with two placeholders
# the generator fills in: __KEY_HASH__ (SHA-256 of Samuele's personal
# key — the key itself never reaches the page) and __GIST_URL__ (the
# Sofa Time backup his lists are read from). Without a key match the
# script returns immediately: the public page fetches none of his
# data and shows none of it.
PERSONAL_SCRIPT_TEMPLATE = """
  <script>
  (function () {
    var KEY_HASH = "__KEY_HASH__";
    var GIST_URL = "__GIST_URL__";
    var STORE = "cineibleo-personal-key";
    if (!KEY_HASH || !window.crypto || !crypto.subtle) { return; }
    function sha256(text) {
      return crypto.subtle.digest("SHA-256", new TextEncoder().encode(text))
        .then(function (buf) {
          return Array.prototype.map.call(new Uint8Array(buf), function (b) {
            return ("0" + b.toString(16)).slice(-2);
          }).join("");
        });
    }
    function esc(s) {
      return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
        return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
      });
    }
    function sofaDate(raw) {
      if (!raw || typeof raw !== "string") { return null; }
      var part = raw.slice(0, 10);
      if (part.indexOf("1970") === 0) { return null; }
      return /^\\d{4}-\\d{2}-\\d{2}$/.test(part) ? part : null;
    }
    function fmtDate(iso) {
      var p = String(iso).split("-");
      return p.length === 3 ? p[2] + "/" + p[1] + "/" + p[0] : String(iso);
    }
    function parseState(data) {
      var state = { watched: {}, watchlist: {}, lists: {} };
      Object.keys(data || {}).forEach(function (key) {
        var entries = data[key];
        if (!Array.isArray(entries)) { return; }
        var base = key.split("_(")[0];
        var lowered = base.toLowerCase();
        function eachId(fn) {
          entries.forEach(function (item) {
            if (item && item.type !== "tv" && item.tmdb != null && /^\\d+$/.test(String(item.tmdb))) {
              fn(String(item.tmdb), item);
            }
          });
        }
        if (lowered.indexOf("watchlistmovie") === 0) {
          eachId(function (id) { state.watchlist[id] = true; });
        } else if (lowered.indexOf("watchedmovie") === 0) {
          eachId(function (id, item) {
            state.watched[id] = {
              watched_on: sofaDate(item.watchedAt),
              plays: (typeof item.plays === "number" && item.plays > 0) ? item.plays : null
            };
          });
        } else if (base.indexOf("__listid_") !== -1) {
          var name = base.split("__listid_")[0].trim();
          if (!name) { return; }
          eachId(function (id) {
            var arr = state.lists[id] || (state.lists[id] = []);
            if (arr.indexOf(name) === -1) { arr.push(name); }
          });
        }
      });
      return state;
    }
    function applyBands(state) {
      document.querySelectorAll("article.film[data-tmdb-id]").forEach(function (card) {
        var id = card.getAttribute("data-tmdb-id");
        var watched = state.watched[id];
        var inList = !!state.watchlist[id];
        var body = card.querySelector(".film-body");
        if (!body) { return; }
        var lists = state.lists[id] || [];
        if (lists.length) {
          var badges = body.querySelector(".badges");
          if (!badges) {
            badges = document.createElement("div");
            badges.className = "badges";
            body.insertBefore(badges, body.querySelector(".actions"));
          }
          lists.forEach(function (name) {
            var b = document.createElement("span");
            b.className = "badge badge-list";
            b.textContent = "Lista: " + name;
            badges.appendChild(b);
          });
        }
        var actions = body.querySelector(".actions");
        if (watched) {
          card.classList.add("seen");
          if (actions) {
            var pill = document.createElement("span");
            pill.className = "status-pill status-seen";
            var detail = "";
            if (watched.watched_on) { detail += " · visto il " + fmtDate(watched.watched_on); }
            if (watched.plays && watched.plays > 1) { detail += " · " + watched.plays + " visioni"; }
            pill.innerHTML = "✓ GIÀ VISTO" + (detail ? '<span class="status-detail">' + esc(detail) + "</span>" : "");
            actions.appendChild(pill);
          }
        } else if (inList) {
          card.classList.add("in-list");
          if (actions) {
            var pill2 = document.createElement("span");
            pill2.className = "status-pill status-list";
            pill2.textContent = "★ NELLA TUA LISTA";
            actions.appendChild(pill2);
          }
        } else {
          var wrap = card.querySelector(".poster-wrap");
          if (wrap && !wrap.querySelector(".poster-add")) {
            var add = document.createElement("a");
            add.className = "poster-add";
            add.href = "https://www.sofatime.app/d/?id=" + encodeURIComponent(id) + "&t=movie";
            add.target = "_blank";
            add.rel = "noopener";
            add.title = "Non è nella tua lista: aggiungi in Sofa Time";
            add.setAttribute("aria-label", "Aggiungi alla lista in Sofa Time");
            add.textContent = "+";
            wrap.appendChild(add);
          }
        }
      });
    }
    function metaLine(f) {
      var parts = [];
      if (f.year) { parts.push(String(f.year)); }
      if (f.runtime) { parts.push(f.runtime + " min"); }
      if (f.genres && f.genres.length) { parts.push(f.genres.slice(0, 3).join(", ")); }
      if (f.vote_average) { parts.push("★ " + String(f.vote_average).replace(".", ",")); }
      return parts.join(" · ");
    }
    function payloadCard(f, kind) {
      var title = esc(f.title_it || "");
      var poster = f.poster_path
        ? '<img class="poster" src="https://image.tmdb.org/t/p/w500' + esc(f.poster_path) + '" alt="Locandina di ' + title + '" loading="lazy">'
        : '<div class="poster poster-empty" aria-hidden="true">' + esc((f.title_it || "?").charAt(0).toUpperCase()) + "</div>";
      var meta = metaLine(f);
      var release = f.release_date_it
        ? '<p class="release">' + (kind === "upcoming" ? "Uscita italiana: " : "Uscito in Italia: ") + fmtDate(f.release_date_it) + "</p>"
        : "";
      var plot = f.overview ? '<p class="plot">' + esc(f.overview) + "</p>" : "";
      var actions = "";
      if (f.trailer_youtube) {
        actions += '<a class="btn btn-trailer" href="https://www.youtube.com/watch?v=' + encodeURIComponent(f.trailer_youtube) + '" target="_blank" rel="noopener">▶ Trailer</a>';
      }
      if (kind === "recent" && f.imdb_id) {
        actions += '<a class="btn btn-nuvio" href="nuvio://movie/' + encodeURIComponent(f.imdb_id) + '">Guarda in Nuvio</a>';
        actions += '<a class="btn btn-web" href="https://web.stremio.com/#/search?query=' + encodeURIComponent(f.title_it || "") + '" target="_blank" rel="noopener">Cerca sul web</a>';
      }
      var icon = document.querySelector(".btn-sofa-icon img");
      if (icon) {
        actions += '<a class="btn btn-sofa-icon" href="https://www.sofatime.app/d/?id=' + encodeURIComponent(f.id) + '&t=movie" target="_blank" rel="noopener" title="Apri in Sofa Time" aria-label="Apri in Sofa Time"><img src="' + icon.getAttribute("src") + '" alt="Sofa Time" width="22" height="22"></a>';
      }
      var runtimeAttr = f.runtime ? ' data-runtime="' + parseInt(f.runtime, 10) + '"' : "";
      return '<article class="film"' + runtimeAttr + ' data-tmdb-id="' + esc(f.id) + '">'
        + '<div class="film-main"><div class="poster-wrap">' + poster + "</div>"
        + '<div class="film-body"><h3><a href="https://www.themoviedb.org/movie/' + esc(f.id) + '?language=it-IT" target="_blank" rel="noopener">' + title + "</a></h3>"
        + (meta ? '<p class="meta">' + esc(meta) + "</p>" : "")
        + release + plot
        + '<div class="actions">' + actions + "</div>"
        + "</div></div></article>";
    }
    function wireToggle(section) {
      var btn = section.querySelector(".section-toggle");
      if (!btn) { return; }
      btn.addEventListener("click", function () {
        var closed = !section.classList.contains("closed");
        section.classList.toggle("closed", closed);
        btn.setAttribute("aria-expanded", closed ? "false" : "true");
      });
    }
    function addPersonalSections(payload) {
      var anchor = document.querySelector('section[data-section="in-programmazione"]');
      if (!anchor || !payload) { return; }
      [["upcoming", "prossimamente", "Prossimamente"], ["recent", "gia-usciti", "Già usciti, da recuperare"]].forEach(function (spec) {
        var entries = payload[spec[0]] || [];
        if (!entries.length) { return; }
        var section = document.createElement("section");
        section.className = "collapsible closed";
        section.setAttribute("data-section", spec[1]);
        section.innerHTML = '<h2><button type="button" class="section-toggle" aria-expanded="false">'
          + spec[2] + ' <span class="count">' + entries.length + "</span>"
          + '<span class="chevron" aria-hidden="true">▾</span></button></h2>'
          + '<div class="grid">' + entries.map(function (f) { return payloadCard(f, spec[0]); }).join("") + "</div>";
        anchor.parentNode.insertBefore(section, anchor.nextSibling);
        anchor = section;
        wireToggle(section);
      });
    }
    function activate() {
      var legend = document.querySelector(".legend.personal-only");
      if (legend) { legend.hidden = false; legend.classList.add("on"); }
      fetch(GIST_URL).then(function (r) { return r.json(); }).then(function (data) {
        var state = parseState(data);
        return fetch("data/personal.json")
          .then(function (r) { return r.ok ? r.json() : null; })
          .catch(function () { return null; })
          .then(function (payload) {
            if (payload) { addPersonalSections(payload); }
            applyBands(state);
          });
      }).catch(function () {});
    }
    var params = new URLSearchParams(location.search);
    var urlKey = params.get("key");
    var stored = null;
    try { stored = localStorage.getItem(STORE); } catch (e) {}
    var candidate = urlKey || stored;
    if (!candidate) { return; }
    sha256(candidate).then(function (hash) {
      if (hash !== KEY_HASH) { return; }
      try { localStorage.setItem(STORE, candidate); } catch (e) {}
      if (urlKey) {
        params.delete("key");
        var qs = params.toString();
        history.replaceState(null, "", location.pathname + (qs ? "?" + qs : "") + location.hash);
      }
      activate();
    }).catch(function () {});
  })();
  </script>
"""


def render_page(
    films: list[dict],
    programme_films: list[dict],
    cinema_programmes: list[tuple[dict, dict[str, dict]]],
    today: date,
    source_title: str,
    quartiere: dict | None = None,
    personal_key_hash: str = "",
    now_dt: datetime | None = None,
) -> str:
    # Build lookup of all films by folded title
    films_by_key: dict[str, tuple[dict, bool]] = {}
    for film in films:
        if film.get("title_it"):
            films_by_key[fold(film["title_it"])] = (film, True)
    for film in programme_films:
        key = film.get("programme_key")
        if key and key not in films_by_key:
            films_by_key[key] = (film, False)

    if now_dt is None:
        now_dt = datetime.now(ROME)

    # Film-first model: group every cinema's showings by film. A film
    # resolved through several programme keys (e.g. a watchlist entry
    # and a programme-only entry with the same TMDB id) keeps the
    # richest dict: the watchlist one wins over a programme-only one.
    grouped: dict[str, dict] = {}
    for cinema, prog in cinema_programmes:
        for key, showing in prog.items():
            pair = films_by_key.get(key)
            if not pair:
                continue
            film = pair[0]
            group = grouped.get(film["id"])
            if group is None:
                group = {"film": film, "showings": []}
                grouped[film["id"]] = group
            elif group["film"].get("programme_only") and not film.get(
                "programme_only"
            ):
                group["film"] = film
            group["showings"].append((cinema, showing))

    film_entries: list[tuple[tuple, dict, dict]] = []
    for group in grouped.values():
        film = group["film"]
        schedule = build_film_schedule(group["showings"], film, today, now_dt)
        if schedule is None:
            continue
        next_dt = schedule["next_dt"]
        sort_dt = next_dt or datetime(
            today.year, today.month, today.day, 23, 59, tzinfo=ROME
        )
        sort_key = (
            0 if schedule["has_today"] else 1,
            sort_dt,
            fold(film["title_it"]),
        )
        film_entries.append((sort_key, film, schedule))
    film_entries.sort(key=lambda entry: entry[0])

    film_cards: list[str] = []
    # Folded city key -> display name, for every city that ends up
    # with at least one showing on a rendered card: the by-city
    # filter chips are built from exactly this set.
    present_cities: dict[str, str] = {}
    for _, film, schedule in film_entries:
        city_keys: list[str] = []
        for _, rows in schedule["days"]:
            for cinema, _chips, _unconf, _venue, _free, row_city in rows:
                display_city = str(row_city or cinema["citta"])
                city_key = fold(display_city)
                if city_key and city_key not in city_keys:
                    city_keys.append(city_key)
                    present_cities.setdefault(city_key, display_city)
        if schedule["next_dt"] is not None:
            next_label = (
                day_label(schedule["next_dt"].date(), today)
                + " "
                + schedule["next_dt"].strftime("%H:%M")
            )
        else:
            next_label = "Orari da confermare"
        n_days = len(schedule["days"])
        detail = (
            '<details class="showtimes"><summary>'
            '<span class="showtimes-label">Orari</span>'
            f'<span class="showtimes-next">{html.escape(next_label)}</span>'
            f'<span class="showtimes-days">{n_days} giornat'
            + ("a" if n_days == 1 else "e")
            + '</span><span class="chevron" aria-hidden="true">▾</span>'
            "</summary>"
            '<div class="showtimes-body">'
            + render_film_schedule(schedule, today)
            + "</div></details>"
        )
        remove_at = None
        if schedule["last_remove_at"] is not None and not schedule[
            "any_unconfirmed"
        ]:
            remove_at = schedule["last_remove_at"].strftime("%Y-%m-%dT%H:%M")
        # Official-site buttons for this card: one per cinema the film
        # plays at (schedule order), using each cinema's source page
        # from cinemas.json - the page where the cinema announces its
        # programme. A single cinema gets the plain "Sito ufficiale"
        # label; several get one named button each.
        official_links: list[tuple[str, str]] = []
        seen_cinema_ids: set[str] = set()
        for _, rows in schedule["days"]:
            for row_cinema, _chips, _unconf, _venue, _free, _row_city in rows:
                source_url = str(row_cinema.get("url_fonte") or "").strip()
                if source_url and row_cinema["id"] not in seen_cinema_ids:
                    seen_cinema_ids.add(row_cinema["id"])
                    official_links.append((str(row_cinema["nome"]), source_url))
        if len(official_links) == 1:
            official_links = [("Sito ufficiale", official_links[0][1])]
        else:
            official_links = [
                (f"Sito {name}", url) for name, url in official_links
            ]
        film_cards.append(
            film_card(
                film,
                detail,
                in_sala=schedule["has_today"],
                city_keys=city_keys,
                remove_at=remove_at,
                official_links=official_links,
            )
        )

    def section(section_id: str, title: str, entries: list[str], empty: str) -> str:
        content = "\n".join(entries) if entries else f'<p class="empty">{html.escape(empty)}</p>'
        return (
            f'<section class="collapsible closed" data-section="{section_id}">'
            f'<h2><button type="button" class="section-toggle" aria-expanded="false">'
            f'{title} <span class="count">{len(entries)}</span>'
            f'<span class="chevron" aria-hidden="true">▾</span></button></h2>'
            f'<div class="grid">{content}</div></section>'
        )

    # By-city filter chips: one per city with at least one showing on
    # a rendered card, ordered by the cinemas' own order first (the
    # province's main cities), then any extra city only the Quartiere
    # events bring in (e.g. Ispica), in first-appearance order. The
    # header stays minimal on purpose: title, subtitle, these chips —
    # the old per-cinema descriptive notes under the filters are gone.
    city_order: list[str] = []
    for c, _ in cinema_programmes:
        if c.get("tipo_fonte") == "quartiere":
            continue
        city_key = fold(str(c["citta"]))
        if city_key and city_key not in city_order:
            city_order.append(city_key)
    ordered_city_keys = [key for key in city_order if key in present_cities]
    ordered_city_keys += [
        key for key in present_cities if key not in ordered_city_keys
    ]
    # City filter colours: each city wears the accent of its first
    # cinema in programme order (Pozzallo -> Giardino, Modica ->
    # Aurora). A city only Quartiere events reach (Ispica) has no
    # cinema of its own, so it falls back to the Quartiere accent;
    # the "Tutte" chip uses the page red.
    city_accents: dict[str, str] = {}
    quartiere_accent: str | None = None
    for c, _ in cinema_programmes:
        accent = str(c.get("colore_secondario") or "").strip()
        if not accent:
            continue
        if c.get("tipo_fonte") == "quartiere":
            quartiere_accent = quartiere_accent or accent
            continue
        accent_key = fold(str(c["citta"]))
        if accent_key and accent_key not in city_accents:
            city_accents[accent_key] = accent
    default_accent = quartiere_accent or "#E8442E"

    def chip_style(accent: str) -> str:
        return (
            f' style="--city-accent:{html.escape(accent, quote=True)}'
            f';--city-on:{_on_color(accent)}"'
        )

    city_chips = "".join(
        '<button type="button" class="cinema-filter-btn"'
        + chip_style(city_accents.get(key, default_accent))
        + f' data-filter="{html.escape(key, quote=True)}">'
        f"{html.escape(present_cities[key])}</button>"
        for key in ordered_city_keys
    )
    all_chip_style = chip_style("#E8442E")

    today_label = today.strftime("%d/%m/%Y")
    personal_script = PERSONAL_SCRIPT_TEMPLATE.replace(
        "__KEY_HASH__", personal_key_hash
    ).replace("__GIST_URL__", SOFA_URL)
    return f"""<!doctype html>
<html lang="it">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="theme-color" content="#0B0B0D">
  <link rel="manifest" href="manifest.webmanifest">
  <link rel="icon" type="image/png" sizes="192x192" href="icons/icon-192.png">
  <link rel="apple-touch-icon" href="icons/apple-touch-icon.png">
  <meta name="mobile-web-app-capable" content="yes">
  <meta name="apple-mobile-web-app-capable" content="yes">
  <meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
  <meta name="apple-mobile-web-app-title" content="{APP_NAME}">
  <meta name="description" content="CineIbleo: la programmazione dei cinema della provincia di Ragusa — Modica, Pozzallo e dintorni — aggiornata ogni giorno.">
  <link rel="canonical" href="https://samuelenigro97-prog.github.io/cineibleo/">
  <meta property="og:type" content="website">
  <meta property="og:title" content="CineIbleo — Cinema in provincia di Ragusa">
  <meta property="og:description" content="La programmazione dei cinema della provincia di Ragusa — Modica, Pozzallo e dintorni — aggiornata ogni giorno.">
  <meta property="og:url" content="https://samuelenigro97-prog.github.io/cineibleo/">
  <meta property="og:image" content="https://samuelenigro97-prog.github.io/cineibleo/og-cover.png">
  <meta name="twitter:card" content="summary_large_image">
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Oswald:wght@500;600;700&family=Space+Grotesk:wght@400;500;600;700&display=swap" rel="stylesheet">
  <title>{APP_NAME}</title>
  <style>
    :root {{ color-scheme: dark; font-family: "Space Grotesk", system-ui, -apple-system, "Segoe UI", sans-serif; background: #0B0B0D; color: #FAF5EC; }}
    * {{ box-sizing: border-box; }}
    body {{ margin: 0 auto; max-width: 960px; padding: 28px 16px 56px; min-height: 100vh; background-color: #0B0B0D; background-image: linear-gradient(180deg, #16171B 0%, #0B0B0D 42%, #060607 100%); background-attachment: fixed; }}
    header {{ padding: 8px 0 24px; }}
    h1 {{ font-family: "Oswald", "Space Grotesk", sans-serif; font-weight: 700; font-size: clamp(2.2rem, 8vw, 3.4rem); line-height: 1.02; margin: 0 0 10px; letter-spacing: .015em; text-transform: uppercase; color: #FAF5EC; }}
    header p, .updated {{ color: rgba(255, 255, 255, .62); margin: 0; }}
    section {{ margin: 26px 0 34px; }}
    h2 {{ font-family: "Oswald", "Space Grotesk", sans-serif; font-weight: 600; font-size: 1.45rem; margin: 0 0 14px; color: #FAF5EC; text-transform: uppercase; letter-spacing: .03em; }}
    .section-toggle {{ background: none; border: 0; padding: 0; margin: 0; font: inherit; color: inherit; text-transform: inherit; letter-spacing: inherit; display: flex; gap: 10px; align-items: center; width: 100%; text-align: left; cursor: pointer; }}
    .section-toggle:focus-visible {{ outline: 2px solid #29ABE2; outline-offset: 3px; border-radius: 6px; }}
    h2 .count {{ background: #E8442E; border-radius: 999px; padding: 2px 9px; font-size: .85rem; color: #FFF7ED; font-weight: 700; }}
    .chevron {{ color: rgba(255, 255, 255, .6); font-size: 1.05rem; line-height: 1; margin-left: auto; transition: transform .2s ease; }}
    section.closed .chevron {{ transform: rotate(-90deg); }}
    section.closed .grid {{ display: none; }}
    .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 340px), 1fr)); gap: 12px; align-items: start; }}
    .film {{ display: flex; flex-direction: column; gap: 10px; border: 1px solid rgba(255, 255, 255, .09); border-radius: 16px; background: #17181B; padding: 12px; box-shadow: 0 10px 30px rgba(0, 0, 0, .45); }}
    .film.in-list {{ border-color: rgba(44, 183, 198, .85); box-shadow: 0 0 0 1px rgba(44, 183, 198, .5), 0 0 26px rgba(44, 183, 198, .2), 0 10px 30px rgba(0, 0, 0, .45); }}
    .film-main {{ display: flex; gap: 12px; }}
    .status-pill, .mini-band {{ font-weight: 800; letter-spacing: .05em; text-transform: uppercase; border-radius: 999px; }}
    .status-pill {{ display: inline-flex; align-items: baseline; gap: 6px; padding: 9px 14px; font-size: .85rem; }}
    .mini-band {{ display: inline-flex; align-items: center; padding: 4px 10px; font-size: .78rem; flex: none; }}
    .status-seen {{ background: #FFC400; color: #06121E; }}
    .status-list {{ background: #2CB7C6; color: #06121E; }}
    .status-detail {{ font-weight: 600; letter-spacing: 0; text-transform: none; opacity: .85; font-size: .82rem; }}
    .film.seen .poster {{ filter: saturate(.3) brightness(.55); }}
    .legend {{ border: 1px solid rgba(255, 255, 255, .12); border-radius: 16px; background: #17181C; padding: 12px 14px; }}
    .legend p {{ margin: 0 0 8px; display: flex; gap: 10px; align-items: center; color: rgba(255, 255, 255, .87); font-size: .9rem; line-height: 1.45; }}
    .legend p:last-child {{ margin-bottom: 0; }}
    .legend-plus {{ display: inline-flex; align-items: center; justify-content: center; width: 26px; height: 26px; border-radius: 50%; background: rgba(16, 17, 20, .9); color: #ffffff; border: 2px solid rgba(255, 255, 255, .65); font-size: 1.1rem; font-weight: 800; flex: none; }}
    .poster {{ width: 110px; min-width: 110px; height: 165px; object-fit: cover; border-radius: 10px; background: #26272C; }}
    .poster-empty {{ display: flex; align-items: center; justify-content: center; font-size: 2.6rem; font-weight: 800; color: rgba(255, 255, 255, .38); background: radial-gradient(ellipse at 50% 30%, #2A2B31, #17181C); }}
    .poster-wrap {{ position: relative; flex: none; align-self: flex-start; }}
    .film.compact .poster {{ width: 56px; min-width: 56px; height: 76px; font-size: 1.5rem; }}
    .poster-wrap .poster {{ display: block; }}
    .poster-add {{ position: absolute; right: 6px; bottom: 6px; width: 30px; height: 30px; border-radius: 50%; display: flex; align-items: center; justify-content: center; line-height: 1; box-shadow: 0 2px 8px rgba(0, 0, 0, .55); background: rgba(16, 17, 20, .88); color: #ffffff; border: 2px solid rgba(255, 255, 255, .7); font-size: 1.3rem; font-weight: 800; text-decoration: none; }}
    .poster-add:hover {{ background: #ffffff; color: #101114; text-decoration: none; }}
    .btn-sofa-icon {{ background: rgba(255, 255, 255, .06); border: 1px solid #FFC400; padding: 5px; border-radius: 12px; display: inline-flex; align-items: center; }}
    .btn-sofa-icon img {{ width: 22px; height: 22px; border-radius: 6px; display: block; }}
    .film-body {{ min-width: 0; }}
    .film h3 {{ font-size: 1.12rem; margin: 0 0 4px; line-height: 1.35; }}
    .meta {{ color: rgba(255, 255, 255, .55); margin: 0 0 6px; font-size: .82rem; line-height: 1.4; display: -webkit-box; -webkit-line-clamp: 1; -webkit-box-orient: vertical; overflow: hidden; }}
    .badges {{ display: flex; flex-wrap: wrap; gap: 6px; margin: 0 0 8px; }}
    .badge {{ background: #2A2B31; color: #ffffff; border-radius: 999px; padding: 3px 10px; font-size: .8rem; }}
    .badge-list {{ background: #007096; color: #ffffff; }}
    .badge-now {{ background: #ff0000; color: #ffffff; font-weight: 800; }}
    .badge-unconfirmed {{ background: #B45309; color: #ffffff; font-weight: 700; }}
    .show {{ display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin: 0 0 6px; }}
    .show-day {{ font-weight: 600; color: #ffffff; min-width: 7.4rem; }}
    .show-times {{ display: inline-flex; flex-wrap: wrap; gap: 6px; }}
    .time {{ background: #2A2B31; color: #ffffff; font-weight: 800; font-size: 1.12rem; border-radius: 10px; padding: 5px 12px; letter-spacing: .01em; }}
    .time.past {{ opacity: .35; filter: grayscale(.5); }}
    .time.next {{ background: #E8442E; color: #FFF7ED; box-shadow: 0 0 0 2px rgba(232, 68, 46, .35), 0 0 14px rgba(232, 68, 46, .3); }}
    a.time, a.time:hover {{ text-decoration: none; }}
    .show[data-cinema] .time {{ background: color-mix(in srgb, var(--cinema-accent, #888888) 20%, #232428); border: 1px solid color-mix(in srgb, var(--cinema-accent, #888888) 40%, transparent); }}
    .show[data-cinema] .time.next {{ background: var(--cinema-accent, #F2F2F4); color: #101114; border-color: transparent; box-shadow: 0 0 14px color-mix(in srgb, var(--cinema-accent, #888888) 55%, transparent); }}
    .show-cinema {{ display: inline-flex; align-items: center; gap: 7px; font-weight: 700; color: var(--cinema-accent, #FAF5EC); min-width: 9.2rem; }}
    .show-venue {{ color: rgba(250, 245, 236, .72); font-size: .88rem; font-weight: 600; }}
    .day-group {{ margin: 0 0 10px; }}
    .day-group:last-child {{ margin-bottom: 0; }}
    .day-head {{ font-family: "Oswald", "Space Grotesk", sans-serif; font-weight: 600; text-transform: uppercase; letter-spacing: .06em; color: #29ABE2; font-size: .98rem; margin: 0 0 6px; }}
    details.showtimes {{ border-top: 1px solid rgba(255, 255, 255, .1); padding-top: 8px; }}
    details.showtimes summary {{ display: flex; align-items: center; gap: 10px; cursor: pointer; list-style: none; padding: 2px 0; }}
    details.showtimes summary::-webkit-details-marker {{ display: none; }}
    .showtimes-label {{ font-family: "Oswald", "Space Grotesk", sans-serif; font-weight: 600; text-transform: uppercase; letter-spacing: .05em; color: #FAF5EC; }}
    .showtimes-next {{ color: #E8442E; font-weight: 700; }}
    .showtimes-days {{ color: rgba(250, 245, 236, .55); font-size: .85rem; margin-left: auto; }}
    details.showtimes .chevron {{ margin-left: 0; }}
    details.showtimes[open ] .chevron {{ transform: rotate(180deg); }}
    .showtimes-body {{ padding-top: 8px; }}
    .personal-only {{ display: none; }}
    .personal-only.on {{ display: block; }}
    .release {{ color: #EDEDEF; font-weight: 700; margin: 0 0 6px; font-size: 1rem; }}
    .plot {{ color: rgba(255, 255, 255, .87); margin: 0 0 8px; font-size: .94rem; line-height: 1.5; display: -webkit-box; -webkit-line-clamp: 3; -webkit-box-orient: vertical; overflow: hidden; }}
    .actions {{ display: flex; flex-wrap: wrap; gap: 8px; margin-top: 2px; }}
    .btn {{ display: inline-block; border-radius: 999px; padding: 8px 14px; font-size: .9rem; font-weight: 700; text-decoration: none; }}
    .btn-trailer {{ background: #E8442E; color: #FFF7ED; }}
    .btn-nuvio {{ background: #29ABE2; color: #06121E; }}
    .btn-web, .btn-sofa {{ background: transparent; color: #ffffff; border: 1px solid rgba(255, 255, 255, .4); }}
    a {{ color: #FAF5EC; text-decoration: none; }} a:hover {{ text-decoration: underline; }}
    .btn:hover {{ text-decoration: none; filter: brightness(1.12); }}
    .empty {{ color: rgba(255, 255, 255, .55); margin: 0; }}
    footer {{ border-top: 1px solid rgba(255, 255, 255, .12); padding-top: 16px; color: rgba(255, 255, 255, .45); font-size: .82rem; }}
    .cinema-filters {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; margin-top: 16px; max-width: 600px; }}
    .cinema-filter-btn {{ display: flex; align-items: center; justify-content: center; padding: 15px 8px; border-radius: 14px; border: 2px solid color-mix(in srgb, var(--city-accent, #F2F2F4) 60%, transparent); background: color-mix(in srgb, var(--city-accent, #F2F2F4) 15%, #141416); color: #F5F5F4; font-family: inherit; font-size: 1rem; font-weight: 700; cursor: pointer; transition: all .15s ease; }}
    .cinema-filter-btn:hover {{ background: color-mix(in srgb, var(--city-accent, #F2F2F4) 30%, #141416); }}
    .cinema-filter-btn.active {{ background: var(--city-accent, #F2F2F4); color: var(--city-on, #101114); border-color: transparent; }}
    .cinema-dot {{ width: 8px; height: 8px; border-radius: 50%; background: var(--cinema-accent, #F2F2F4); display: inline-block; flex-shrink: 0; }}
    .hidden-by-filter {{ display: none !important; }}
    .q-free {{ background: #E8442E; color: #FFF7ED; font-weight: 700; text-transform: uppercase; letter-spacing: .04em; }}
    @media (max-width: 480px) {{ body {{ padding-top: 22px; }} section {{ margin-top: 22px; }} .poster {{ width: 92px; min-width: 92px; height: 138px; }} .film.compact .poster {{ width: 52px; min-width: 52px; height: 70px; }} .time {{ font-size: 1.02rem; }} }}
  </style>
</head>
<body>
  <header>
    <h1>{APP_NAME}</h1>
    <p>I cinema della provincia di Ragusa</p>
    <div class="cinema-filters" role="group" aria-label="Filtra per città">
      <button type="button" class="cinema-filter-btn active"{all_chip_style} data-filter="all">Tutte</button>
      {city_chips}
    </div>
  </header>
  <main>
  <div class="legend personal-only" aria-label="Legenda degli stati" hidden>
    <p><span class="mini-band status-seen">✓ GIÀ VISTO</span> Film che hai già visto: la locandina è attenuata, è già fatto.</p>
    <p><span class="mini-band status-list">★ NELLA TUA LISTA</span> È nella tua watchlist Sofa Time, ancora da vedere.</p>
    <p><span class="legend-plus">+</span> Nessuna etichetta: non è nella tua lista. Tocca il + sulla locandina per aggiungerlo in Sofa Time.</p>
  </div>
  {section("in-programmazione", "In programmazione", film_cards, "Nessuno spettacolo in programma nelle sale attive.")}
  </main>
  <footer class="updated">Aggiornato il {today_label}. Programmazione: {html.escape(source_title)} · Locandine, trame, trailer e date italiane: TMDB · Stato di visione e liste: Sofa Time.</footer>
  <script>
  (function () {{
    function refresh() {{
      var parts = new Intl.DateTimeFormat("en-GB", {{ timeZone: "Europe/Rome", year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", hour12: false }}).formatToParts(new Date());
      var v = {{}};
      parts.forEach(function (p) {{ v[p.type] = p.value; }});
      var todayStr = v.year + "-" + v.month + "-" + v.day;
      var nowMin = (parseInt(v.hour, 10) % 24) * 60 + parseInt(v.minute, 10);
      document.querySelectorAll(".show").forEach(function (row) {{
        var d = row.getAttribute("data-date");
        var markedNext = false;
        row.querySelectorAll(".time").forEach(function (t) {{
          var p = (t.getAttribute("data-time") || "").split(":");
          var mins = parseInt(p[0], 10) * 60 + parseInt(p[1], 10);
          var past = !!d && (d < todayStr || (d === todayStr && mins < nowMin));
          t.classList.toggle("past", past);
          var next = d === todayStr && !past && !markedNext;
          t.classList.toggle("next", next);
          if (next) {{ markedNext = true; }}
        }});
      }});
      document.querySelectorAll("article.film").forEach(function (card) {{
        var badge = card.querySelector(".badge-now");
        if (!badge) {{ return; }}
        var runtime = parseInt(card.getAttribute("data-runtime") || "0", 10);
        var playing = false;
        if (runtime > 0) {{
          card.querySelectorAll(".show").forEach(function (row) {{
            if (row.getAttribute("data-date") !== todayStr) {{ return; }}
            row.querySelectorAll(".time").forEach(function (t) {{
              var p = (t.getAttribute("data-time") || "").split(":");
              var start = parseInt(p[0], 10) * 60 + parseInt(p[1], 10);
              if (nowMin >= start && nowMin < start + runtime) {{ playing = true; }}
            }});
          }});
        }}
        badge.style.display = playing ? "" : "none";
      }});
    }}
    refresh();
    setInterval(refresh, 60000);
  }})();
  </script>
  <script>
  (function () {{
    var KEY = "madison-sections-v2";
    var state = {{}};
    try {{ state = JSON.parse(localStorage.getItem(KEY) || "{{}}") || {{}}; }} catch (e) {{ state = {{}}; }}
    document.querySelectorAll("section.collapsible").forEach(function (sec) {{
      var id = sec.getAttribute("data-section");
      var btn = sec.querySelector(".section-toggle");
      if (!id || !btn) {{ return; }}
      function apply(closed) {{
        sec.classList.toggle("closed", closed);
        btn.setAttribute("aria-expanded", closed ? "false" : "true");
      }}
      apply(state[id] !== "open");
      btn.addEventListener("click", function () {{
        var closed = !sec.classList.contains("closed");
        apply(closed);
        state[id] = closed ? "closed" : "open";
        try {{ localStorage.setItem(KEY, JSON.stringify(state)); }} catch (e) {{}}
      }});
    }});
  }})();
    var selectedCities = new Set();
    function applyCityFilter() {{
      var showAll = selectedCities.size === 0;
      document.querySelectorAll(".cinema-filter-btn").forEach(function (b) {{
        var f = b.getAttribute("data-filter");
        b.classList.toggle("active", f === "all" ? showAll : selectedCities.has(f));
      }});
      document.querySelectorAll('section[data-section="in-programmazione"] article.film').forEach(function (card) {{
        var cities = (card.getAttribute("data-cities") || "").split(" ").filter(Boolean);
        var match = showAll || cities.some(function (city) {{ return selectedCities.has(city); }});
        card.classList.toggle("hidden-by-filter", !match);
        if (!match) {{ return; }}
        card.querySelectorAll(".show[data-city]").forEach(function (row) {{
          row.classList.toggle("hidden-by-filter", !showAll && !selectedCities.has(row.getAttribute("data-city")));
        }});
        card.querySelectorAll(".day-group").forEach(function (group) {{
          var anyVisible = false;
          group.querySelectorAll(".show").forEach(function (row) {{
            if (!row.classList.contains("hidden-by-filter")) {{ anyVisible = true; }}
          }});
          group.classList.toggle("hidden-by-filter", !anyVisible);
        }});
      }});
    }}
    document.querySelectorAll(".cinema-filter-btn").forEach(function (btn) {{
      btn.addEventListener("click", function () {{
        var target = btn.getAttribute("data-filter");
        if (target === "all") {{
          selectedCities.clear();
        }} else if (selectedCities.has(target)) {{
          selectedCities.delete(target);
        }} else {{
          selectedCities.add(target);
        }}
        applyCityFilter();
      }});
    }});
  </script>
  <script>
  (function () {{
    // Drop showtimes whose removal instant (start + runtime + grace,
    // precomputed by the generator in each chip's data-remove-at) has
    // passed on the visitor's Europe/Rome clock, then tidy up what
    // they leave behind: cinema rows and day groups emptied by the
    // removals, film cards whose last showtime is gone (their own
    // data-remove-at, or a detail left without chips), and the film
    // section's counter. Runs once, on page load. Rows that never had
    // chips (unconfirmed listings) are left alone.
    var parts = new Intl.DateTimeFormat("en-GB", {{ timeZone: "Europe/Rome", year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", hour12: false }}).formatToParts(new Date());
    var v = {{}};
    parts.forEach(function (p) {{ v[p.type] = p.value; }});
    var hh = ("0" + (parseInt(v.hour, 10) % 24)).slice(-2);
    var nowStr = v.year + "-" + v.month + "-" + v.day + "T" + hh + ":" + v.minute;
    document.querySelectorAll(".show").forEach(function (row) {{
      var removed = 0;
      row.querySelectorAll(".time[data-remove-at]").forEach(function (chip) {{
        if (chip.getAttribute("data-remove-at") < nowStr) {{
          chip.remove();
          removed += 1;
        }}
      }});
      if (removed && !row.querySelector(".time")) {{ row.remove(); }}
    }});
    document.querySelectorAll(".day-group").forEach(function (group) {{
      if (!group.querySelector(".show")) {{ group.remove(); }}
    }});
    var filmSection = document.querySelector('section[data-section="in-programmazione"]');
    if (filmSection) {{
      filmSection.querySelectorAll("article.film").forEach(function (card) {{
        var removeAt = card.getAttribute("data-remove-at");
        if (removeAt && removeAt < nowStr) {{ card.remove(); return; }}
        var detail = card.querySelector("details.showtimes");
        if (detail && !detail.querySelector(".time") && !detail.querySelector(".badge-unconfirmed")) {{
          card.remove();
        }}
      }});
      var counter = filmSection.querySelector(".count");
      if (counter) {{
        counter.textContent = filmSection.querySelectorAll("article.film").length;
      }}
    }}
  }})();
  </script>
  <script>
  if ("serviceWorker" in navigator) {{
    navigator.serviceWorker.register("sw.js").catch(function () {{}});
  }}
  </script>
{personal_script}
</body>
</html>
"""


def write_pwa_icons() -> None:
    """Materialise the PWA icons from data/icons_b64.json.

    The icons are PNG binaries and the repository is updated through a
    text-only snapshot channel, so their bytes travel base64-encoded in
    a data file and are decoded here, at generation time; the workflow
    commits the resulting icons/ folder like the other generated files.
    Fail-soft: a missing or unreadable data file only costs the icons,
    never the page update.
    """
    import base64

    try:
        payload = json.loads(
            (ROOT / "data" / "icons_b64.json").read_text(encoding="utf-8")
        )
    except (OSError, json.JSONDecodeError):
        return
    if not isinstance(payload, dict):
        return
    icons_dir = ROOT / "icons"
    icons_dir.mkdir(exist_ok=True)
    for name, encoded in payload.items():
        if not isinstance(name, str) or not name.endswith(".png"):
            continue
        try:
            raw = base64.b64decode(str(encoded), validate=True)
        except (ValueError, TypeError):
            continue
        target = icons_dir / name
        if not target.exists() or target.read_bytes() != raw:
            target.write_bytes(raw)


def write_summary(
    new_at_cinema: list[str], released_today: list[str], source_title: str, count: int
) -> None:
    lines = [
        "## Aggiornamento Cinema Madison",
        f"- Film analizzati: {count}",
        f"- Programmazione: {source_title}",
        "- Nuovi film della watchlist in programmazione: "
        + (", ".join(new_at_cinema) if new_at_cinema else "nessuno"),
        "- Film della watchlist usciti oggi in Italia: "
        + (", ".join(released_today) if released_today else "nessuno"),
    ]
    print("\n".join(lines))
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_path:
        with open(summary_path, "a", encoding="utf-8") as summary:
            summary.write("\n".join(lines) + "\n")


def _read_personal_key() -> str:
    """Samuele's personal-layer key for local runs (CI passes it as
    the CINEIBLEO_PERSONAL_KEY secret instead). The .personal-key
    file is gitignored and the value is never printed or logged."""
    try:
        return (ROOT / ".personal-key").read_text(encoding="utf-8").strip()
    except OSError:
        return ""



MANUAL_PROGRAMME_PATH = ROOT / "data" / "programmazione-manuale.json"


def apply_manual_programme(cinema_programmes, programme, today, path=None) -> None:
    """Merge hand-verified screenings from data/programmazione-manuale.json.

    Documented fallback for a cinema whose automated source is missing
    or stale for one specific programme: every entry names its cinema
    id, its screenings, the source the times were verified against and
    a note. Only today/future dates are applied, so entries expire on
    their own; this is NOT a general schedule source and must not grow
    into one -- fix the automated source instead.
    """
    path = path or MANUAL_PROGRAMME_PATH
    if not path.exists():
        return
    try:
        entries = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise UpdateError(f"programmazione-manuale.json non leggibile: {exc}") from exc
    by_id = {c.get("id"): prog for c, prog in cinema_programmes}
    for entry in entries:
        prog = by_id.get(entry.get("cinema"))
        if prog is None:
            print(f"ATTENZIONE: voce manuale per cinema sconosciuto {entry.get('cinema')!r}, ignorata")
            continue
        screenings = []
        for row in entry.get("screenings", []):
            try:
                d = date.fromisoformat(row["date"])
            except (KeyError, ValueError):
                continue
            if d < today:
                continue
            screenings.append({
                "day": WEEKDAY_NAMES_IT[d.weekday()],
                "date": d.isoformat(),
                "times": sorted(set(row.get("times", []))),
            })
        if not screenings:
            continue
        key = fold(entry["title"])
        existing = prog.setdefault(
            key, {"title": entry["title"], "screenings": [], "coming_soon": False}
        )
        days = {s.get("date"): s for s in existing["screenings"]}
        for s in screenings:
            cur = days.get(s["date"])
            if cur is None:
                existing["screenings"].append(s)
            else:
                cur["times"] = sorted(set(cur["times"]) | set(s["times"]))
        existing["coming_soon"] = False
        programme.setdefault(key, existing)
        print(f"Manuale: {entry['title']} @ {entry.get('cinema')} ({entry.get('fonte', 'fonte non indicata')})")


def run() -> None:
    api_key = normalize_tmdb_key(os.environ.get("TMDB_API_KEY", ""))
    if not api_key:
        # Without the key every TMDB call is a 401 and the run would
        # silently serve the cache alone (search failures degrade in
        # silence by design): say it once, loudly, so the run log
        # shows the real problem instead of five mystery placeholders.
        print(
            "ATTENZIONE: TMDB_API_KEY non impostata o vuota — in questa "
            "run nessuna chiamata TMDB puo riuscire: la pagina viene "
            "generata solo con i dati gia in cache.",
            file=sys.stderr,
        )

    today = datetime.now(ROME).date()
    cache_path = ROOT / "data" / "tmdb_cache.json"
    previous_path = ROOT / "data" / "previous_programme.json"
    cache = load_cache(cache_path)
    films, watched = fetch_watchlist()
    load_tmdb_details(films, cache, api_key)
    cinemas = load_cinemas()
    # Cinema di Quartiere events (data/eventi-quartiere.json) become
    # the programme of the "quartiere" pseudo-cinema: one showing per
    # event, keyed by folded title like every other source, so the
    # events flow through the same TMDB matching and film-first
    # rendering; venue/city ride along on each screening and the
    # free-entry flag becomes the "Ingresso libero" badge.
    quartiere_meta, quartiere_events = load_quartiere_events(datetime.now(ROME))
    quartiere_prog: dict[str, dict] = {}
    for event in quartiere_events:
        key = fold(event.get("title") or "")
        if not key:
            continue
        venue_label = " · ".join(
            str(part) for part in [event.get("venue"), event.get("city")] if part
        )
        entry = quartiere_prog.setdefault(
            key, {"title": event.get("title") or "", "screenings": []}
        )
        # The event data knows the film's year and original title:
        # carry both into the programme item, where the TMDB matching
        # uses them as search hints (the Italian title alone may not
        # be how TMDB spells it).
        if isinstance(event.get("year"), int) and "year_hint" not in entry:
            entry["year_hint"] = event["year"]
        if event.get("original_title") and "original_title" not in entry:
            entry["original_title"] = event["original_title"]
        entry["screenings"].append(
            {
                "day": event.get("date") or "",
                "date": event.get("date") or "",
                "times": [event.get("time")] if event.get("time") else [],
                "venue_label": venue_label or None,
                "free": bool(event.get("free")),
                # The event's own city, kept structured (not just in
                # the venue label) for the by-city page filter: the
                # quartiere pseudo-cinema spans several cities.
                "city": event.get("city") or None,
            }
        )
    cinema_programmes: list[tuple[dict, dict[str, dict]]] = []
    programme: dict[str, dict] = {}
    source_titles: list[str] = []
    for cinema in cinemas:
        tipo = cinema.get("tipo_fonte")
        if tipo == "madison":
            s_title, cards = fetch_programme()
            c_prog = merge_programme(cards)
        elif tipo == "telegram":
            # Weak source (free-text channel posts): a fetch failure
            # must not take the whole page down — the cinema renders
            # with an empty programme instead.
            try:
                s_title, c_prog = fetch_telegram_programme(cinema, today)
            except UpdateError:
                s_title, c_prog = cinema["nome"], {}
        elif tipo == "appuntamento":
            # Weak source (today-only listing): same fail-soft rule.
            try:
                s_title, c_prog = fetch_appuntamento_programme(
                    cinema["url_fonte"], today, cinema["nome"],
                    cinema.get("localita_tokens"),
                )
            except UpdateError as exc:
                print(f"ATTENZIONE: {exc}")
                s_title, c_prog = cinema["nome"], {}
        elif tipo == "quartiere":
            # Events prepared above from data/eventi-quartiere.json.
            s_title = str(quartiere_meta.get("series") or cinema["nome"])
            c_prog = quartiere_prog
        elif tipo == "nessuna":
            # No machine-readable programme source verified yet: the
            # cinema still gets its section, faithfully empty (the
            # Diana 2 pattern), instead of being skipped entirely.
            s_title, c_prog = cinema["nome"], {}
        else:
            continue
        source_titles.append(s_title)
        cinema_programmes.append((cinema, c_prog))
        for k, v in c_prog.items():
            programme.setdefault(k, v)
    apply_manual_programme(cinema_programmes, programme, today)
    source_title = " + ".join(source_titles) if source_titles else APP_NAME
    watchlist_keys = {fold(film["title_it"]) for film in films if film.get("title_it")}
    programme_films = load_programme_films(programme, watchlist_keys, cache, api_key, watched)

    # Personal layer: only the key's SHA-256 reaches the page (the
    # client compares the visitor-supplied key against it). CI passes
    # the key as the CINEIBLEO_PERSONAL_KEY secret; local runs read
    # the gitignored .personal-key file. No key configured -> the
    # personal layer is simply disabled in that build.
    personal_key = (
        os.environ.get("CINEIBLEO_PERSONAL_KEY", "").strip()
        or _read_personal_key()
    )
    personal_key_hash = (
        hashlib.sha256(personal_key.encode("utf-8")).hexdigest()
        if personal_key
        else ""
    )

    old_programme = {}
    if previous_path.exists():
        try:
            old_programme = json.loads(previous_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise UpdateError(f"Programmazione precedente non leggibile: {exc}") from exc
    old_titles = set(old_programme.get("titles", []))
    watchlist_titles = {fold(film["title_it"]): film["title_it"] for film in films}
    new_at_cinema = sorted(
        watchlist_titles[key]
        for key in programme
        if key in watchlist_titles and key not in old_titles
    )
    released_today = sorted(
        film["title_it"]
        for film in films
        if film.get("release_date_it") == today.isoformat()
    )

    write_pwa_icons()
    (ROOT / "data").mkdir(exist_ok=True)
    (ROOT / "data" / "personal.json").write_text(
        json.dumps(
            personal_payload(films, set(programme), today),
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    (ROOT / "robots.txt").write_text(
        "User-agent: *\nAllow: /\n\n"
        "Sitemap: https://samuelenigro97-prog.github.io/cineibleo/sitemap.xml\n",
        encoding="utf-8",
    )
    (ROOT / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        "  <url><loc>https://samuelenigro97-prog.github.io/cineibleo/</loc>"
        f"<lastmod>{today.isoformat()}</lastmod></url>\n</urlset>\n",
        encoding="utf-8",
    )
    (ROOT / "index.html").write_text(
        render_page(
            films,
            programme_films,
            cinema_programmes,
            today,
            source_title,
            quartiere={"meta": quartiere_meta},
            personal_key_hash=personal_key_hash,
        ),
        encoding="utf-8",
    )
    cache_path.write_text(
        json.dumps(cache, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    previous_path.write_text(
        json.dumps({"titles": sorted(programme)}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    write_summary(new_at_cinema, released_today, source_title, len(films))


if __name__ == "__main__":
    try:
        run()
    except UpdateError as exc:
        print(f"ERRORE: {exc}", file=sys.stderr)
        sys.exit(1)
