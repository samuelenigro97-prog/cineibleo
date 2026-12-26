import unittest
from datetime import date, datetime
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError, URLError
from zoneinfo import ZoneInfo

ROME = ZoneInfo("Europe/Rome")

from scripts.update_site import (
    PROGRAMME_TMDB_OVERRIDES,
    UpdateError,
    apply_manual_programme,
    check_source_locality,
    _auth_mode,
    _search_and_fetch,
    extract_card_candidates,
    fetch_appuntamento_programme,
    fetch_json,
    fold,
    load_programme_films,
    merge_programme,
    normalize_tmdb_key,
    parse_appuntamento_html,
    personal_payload,
    render_page,
    search_tmdb_result,
    title_variants,
)


class ScheduleParsingTests(unittest.TestCase):
    def test_extracts_showtimes_on_weekday_following_title(self):
        parsed = extract_card_candidates(
            "Dune - Parte Due\nSabato 13/12\n17:00\n20:30",
            heading="Dune - Parte Due",
        )
        self.assertEqual(len(parsed), 1)
        self.assertEqual(parsed[0]["title"], "Dune - Parte Due")
        self.assertEqual(parsed[0]["screenings"][0]["times"], ["17:00", "20:30"])
        self.assertEqual(parsed[0]["screenings"][0]["day"], "Sabato")

    def test_merge_joins_duplicate_titles_without_duplicate_screenings(self):
        cards = [
            {"title": "È STATA LA MANO DI DIO", "screenings": [
                {"day": "Lunedì", "date": None, "times": ["18:00"]},
            ]},
            {"title": "E' stata la mano di Dio", "screenings": [
                {"day": "Lunedì", "date": None, "times": ["18:00"]},
            ]},
        ]
        programme = merge_programme(cards)
        self.assertEqual(len(programme), 1)
        self.assertEqual(len(next(iter(programme.values()))["screenings"]), 1)


class PageRenderingTests(unittest.TestCase):
    def test_page_uses_italian_title_and_release_sections(self):
        films = [
            {"id": "1", "title_it": "Film <uno>", "release_date_it": "2026-12-20"},
            {"id": "2", "title_it": "Film due", "release_date_it": "2026-11-15"},
        ]
        page = render_page(films, [], [], date(2026, 12, 12), "Madison")
        # The film-first list is the page's main view. The release
        # sections ("Prossimamente" / "Già usciti") moved to the
        # personal layer: their data, Italian release dates included,
        # now travels in data/personal.json's payload.
        self.assertIn('data-section="in-programmazione"', page)
        payload = personal_payload(films, set(), date(2026, 12, 12))
        self.assertEqual(len(payload["upcoming"]), 1)
        self.assertEqual(payload["upcoming"][0]["title_it"], "Film <uno>")
        self.assertEqual(payload["upcoming"][0]["release_date_it"], "2026-12-20")
        self.assertEqual(len(payload["recent"]), 1)
        self.assertEqual(payload["recent"][0]["release_date_it"], "2026-11-15")

    def _cinema_and_programme(self):
        cinema = {
            "id": "madison",
            "nome": "Madison",
            "citta": "Ragusa",
            "colore_principale": "#06121E",
            "colore_secondario": "#2CB7C6",
            "tipo_fonte": "madison",
        }
        programme = {
            "un film italiano": {
                "title": "Un Film Italiano",
                "screenings": [
                    {"day": "2026-12-12", "times": ["18:00", "21:00"]},
                    {"day": "2026-12-13", "times": ["19:30"]},
                ],
            }
        }
        return cinema, programme

    def test_film_schedule_groups_times_by_day_and_cinema(self):
        film = {
            "id": "42",
            "title_it": "Un Film Italiano",
            "year": 2026,
            "programme_key": "un film italiano",
        }
        cinema, programme = self._cinema_and_programme()
        page = render_page(
            [],
            [film],
            [(cinema, programme)],
            date(2026, 12, 12),
            "Madison",
            now_dt=datetime(2026, 12, 12, 10, 0, tzinfo=ROME),
        )
        # One card per film, showtimes grouped by day then cinema.
        self.assertEqual(page.count('data-tmdb-id="42"'), 1)
        self.assertIn("Oggi", page)
        self.assertIn("Domani", page)
        self.assertIn("Madison", page)
        self.assertIn("18:00", page)
        self.assertIn("19:30", page)
        self.assertIn('data-cities="ragusa"', page)
        self.assertIn('data-city="ragusa"', page)
        # By-city filter chips replace the per-cinema ones.
        self.assertIn('data-filter="all">Tutte</button>', page)
        self.assertIn('data-filter="ragusa">Ragusa</button>', page)
        self.assertNotIn('data-filter="madison"', page)

    def test_personal_state_is_never_baked_into_the_page(self):
        # Privacy split: even for a film Samuele has watched / listed,
        # the static HTML carries no baked band or list badge — those
        # are painted client-side only when his personal key matches.
        film = {
            "id": "42",
            "title_it": "Un Film Italiano",
            "year": 2026,
            "programme_key": "un film italiano",
            "sofa_watched": True,
            "sofa_watchlist": True,
            "watched_on": "2026-12-01",
            "custom_lists": ["Preferiti"],
        }
        cinema, programme = self._cinema_and_programme()
        page = render_page(
            [],
            [film],
            [(cinema, programme)],
            date(2026, 12, 12),
            "Madison",
            now_dt=datetime(2026, 12, 12, 10, 0, tzinfo=ROME),
        )
        self.assertIn('data-tmdb-id="42"', page)
        self.assertNotIn('class="status-pill status-seen"', page)
        self.assertNotIn('class="film seen"', page)
        self.assertNotIn('class="film in-list"', page)
        self.assertNotIn("Lista: Preferiti", page)


class CityFilterTests(unittest.TestCase):
    def _page_with_two_cities_and_event(self):
        madison = {
            "id": "madison", "nome": "Madison", "citta": "Ragusa",
            "colore_principale": "#06121E", "colore_secondario": "#2CB7C6",
            "tipo_fonte": "madison",
        }
        giardino = {
            "id": "giardino", "nome": "Cine Teatro Giardino",
            "citta": "Pozzallo",
            "colore_principale": "#1E7A34", "colore_secondario": "#4ADE80",
            "tipo_fonte": "appuntamento",
        }
        quartiere = {
            "id": "quartiere", "nome": "Cinema di Quartiere",
            "citta": "Provincia di Ragusa",
            "colore_principale": "#3D0E06", "colore_secondario": "#E8442E",
            "tipo_fonte": "quartiere",
        }
        film_a = {"id": "1", "title_it": "Film A", "year": 2026,
                  "programme_key": "film a"}
        film_b = {"id": "2", "title_it": "Film B", "year": 2026,
                  "programme_key": "film b"}
        prog_madison = {"film a": {"title": "Film A", "screenings": [
            {"day": "2026-12-12", "times": ["18:00"]}]}}
        prog_giardino = {"film a": {"title": "Film A", "screenings": [
            {"day": "2026-12-12", "times": ["21:00"]}]},
            "film b": {"title": "Film B", "screenings": [
                {"day": "2026-12-12", "times": ["20:00"]}]}}
        prog_quartiere = {"film b": {"title": "Film B", "screenings": [
            {"day": "2026-12-29", "date": "2026-12-29", "times": ["20:30"],
             "venue_label": "Casa delle associazioni · Ispica",
             "free": True, "city": "Ispica"}]}}
        return render_page(
            [],
            [film_a, film_b],
            [(madison, prog_madison), (giardino, prog_giardino),
             (quartiere, prog_quartiere)],
            date(2026, 12, 12),
            "Test",
            now_dt=datetime(2026, 12, 12, 10, 0, tzinfo=ROME),
        )

    def test_city_chips_cover_cinema_and_event_cities(self):
        page = self._page_with_two_cities_and_event()
        self.assertIn('data-filter="ragusa">Ragusa</button>', page)
        self.assertIn('data-filter="pozzallo">Pozzallo</button>', page)
        # Ispica has no cinema of its own: it arrives via the event.
        self.assertIn('data-filter="ispica">Ispica</button>', page)
        # The pseudo-cinema's province label is not a filter city.
        self.assertNotIn('data-filter="provincia di ragusa"', page)
        # Cards carry every city they play in; rows carry their own.
        self.assertIn('data-cities="ragusa pozzallo"', page)
        self.assertIn('data-cities="pozzallo ispica"', page)
        self.assertIn('data-city="ispica"', page)

    def test_header_has_no_cinema_description_notes(self):
        piccolo = {
            "id": "piccolo-moderno", "nome": "Piccolo Moderno",
            "citta": "Modica",
            "colore_principale": "#3E2723", "colore_secondario": "#D7A86E",
            "tipo_fonte": "nessuna",
            "nota": "Auditorium Pietro Floridia, piazza Matteotti. "
                    "Programmazione non ancora disponibile.",
        }
        page = render_page(
            [], [], [(piccolo, {})], date(2026, 12, 12), "Test",
            quartiere={"meta": {"organizer": "ModicAltra",
                                "fundraiser_url": "https://example.org/fund"}},
            now_dt=datetime(2026, 12, 12, 10, 0, tzinfo=ROME),
        )
        self.assertNotIn("cinema-notes", page)
        self.assertNotIn("Auditorium Pietro Floridia", page)
        self.assertNotIn("raccolta fondi", page)


class TmdbSearchTests(unittest.TestCase):
    """The programme-title matching, with the TMDB search faked.

    The fake answers per query string: a query with no entry returns
    no results, like TMDB does for titles it cannot parse.
    """

    def _search_with(self, answers, title, **kwargs):
        # TMDB search is case-insensitive, so the fake keys its
        # answers by folded query.
        lookup = {fold(query): results for query, results in answers.items()}

        def fake(query, api_key, year=None, language="it-IT"):
            return lookup.get(fold(query), [])

        with patch("scripts.update_site._tmdb_search_results", side_effect=fake):
            return search_tmdb_result(title, "key", **kwargs)

    def test_title_variants_strip_subtitle_and_dots(self):
        self.assertEqual(
            title_variants("Shaun, vita da pecora - Operazione Z.U.C.C.A."),
            [
                "Shaun, vita da pecora - Operazione Z.U.C.C.A.",
                "Shaun, vita da pecora",
                "Shaun, vita da pecora - Operazione ZUCCA",
            ],
        )

    def test_subtitle_variant_finds_the_match(self):
        # The full programme title is unknown to TMDB; the base title
        # (how tonight's Shaun card lost its poster) finds the film.
        result = self._search_with(
            {
                "Shaun, vita da pecora": [
                    {"id": 999, "title": "Shaun, vita da pecora",
                     "original_title": "Shaun the Sheep",
                     "poster_path": "/shaun.jpg",
                     "release_date": "2026-01-01", "popularity": 12.0},
                ],
            },
            "Shaun, vita da pecora - Operazione Z.U.C.C.A.",
        )
        self.assertIsNotNone(result)
        self.assertEqual(result["id"], 999)

    def test_exact_match_with_poster_beats_exact_without(self):
        result = self._search_with(
            {
                "Il destino dell'ape": [
                    {"id": 1, "title": "Il destino dell'ape",
                     "original_title": "Il destino dell'ape",
                     "poster_path": None,
                     "release_date": "2026-03-01", "popularity": 3.0},
                    {"id": 2, "title": "Il destino dell'ape",
                     "original_title": "The Bee's Fate",
                     "poster_path": "/bee.jpg",
                     "release_date": "2026-03-01", "popularity": 2.0},
                ],
            },
            "IL DESTINO DELL'APE",
        )
        self.assertIsNotNone(result)
        self.assertEqual(result["id"], 2)

    def test_original_title_and_year_hint_find_the_match(self):
        # Quartiere events carry the original title and year: the
        # Italian query alone finds nothing, the original title does.
        result = self._search_with(
            {
                "When You Finish Saving the World": [
                    {"id": 777, "title": "Quando avrai finito di salvare il mondo",
                     "original_title": "When You Finish Saving the World",
                     "poster_path": "/wyfstw.jpg",
                     "release_date": "2022-01-21", "popularity": 9.0},
                ],
            },
            "Quando avrai finito di salvare il mondo",
            year_hint=2022,
            original_title="When You Finish Saving the World",
        )
        self.assertIsNotNone(result)
        self.assertEqual(result["id"], 777)

    def test_one_failed_attempt_does_not_sink_the_search(self):
        # Regression: a failed request (rate limit, timeout) on an
        # early attempt must not abort the whole search — the
        # attempts that pin the film down (the original title, the
        # neighbouring years) come later in the list. This is how
        # "Quando avrai finito di salvare il mondo" lost its poster:
        # the Quartiere title is resolved last in the run, after
        # hundreds of TMDB calls, and a single UpdateError used to
        # discard the year/original-title hints entirely.
        answers = {
            "When You Finish Saving the World": [
                {"id": 691422, "title": "When You Finish Saving the World",
                 "original_title": "When You Finish Saving the World",
                 "poster_path": "/wyfstw.jpg",
                 "release_date": "2023-01-20", "popularity": 9.0},
            ],
        }
        lookup = {fold(query): results for query, results in answers.items()}

        def fake(query, api_key, year=None, language="it-IT"):
            if fold(query) not in lookup:
                raise UpdateError("rate limited")
            return lookup[fold(query)]

        with patch("scripts.update_site._tmdb_search_results", side_effect=fake):
            result = search_tmdb_result(
                "Quando avrai finito di salvare il mondo",
                "key",
                year_hint=2022,
                original_title="When You Finish Saving the World",
            )
        self.assertIsNotNone(result)
        self.assertEqual(result["id"], 691422)

    def test_weak_fallback_is_rejected(self):
        # A non-exact result sharing few title words is not adopted:
        # a placeholder is more honest than the wrong film's poster.
        result = self._search_with(
            {
                "La notte delle fragole": [
                    {"id": 5, "title": "Notte di paura",
                     "original_title": "Night of Fear",
                     "poster_path": "/night.jpg",
                     "release_date": "2026-01-01", "popularity": 40.0},
                ],
            },
            "La notte delle fragole",
        )
        self.assertIsNone(result)


class ProgrammeOverrideTests(unittest.TestCase):
    """The hand-pinned programme titles: keys must be the fold()ed
    scraped titles exactly as the programme dict carries them, or
    the override is never consulted."""

    EXPECTED = {
        "Quando avrai finito di salvare il mondo": "691422",
        "La notte delle fragole": "1708090",
        "IL DESTINO DELL'APE": "1725336",
        "Shaun, vita da pecora - Operazione Z.U.C.C.A.": "1477104",
        "Nella gioia e nel dolore": "1632174",
    }

    def test_hand_pinned_titles_are_keyed_by_folded_scraped_title(self):
        for scraped_title, tmdb_id in self.EXPECTED.items():
            self.assertEqual(
                PROGRAMME_TMDB_OVERRIDES.get(fold(scraped_title)),
                tmdb_id,
                scraped_title,
            )

    def test_override_resolves_without_searching(self):
        details = {
            "title_it": "La notte delle fragole",
            "release_date_it": "2026-11-26",
            "poster_path": "/fragole.jpg",
            "overview": "Commedia.",
            "runtime": 92,
            "genres": ["Commedia"],
            "vote_average": 5.9,
            "year": 2026,
            "imdb_id": None,
            "trailer_youtube": None,
        }
        with patch(
            "scripts.update_site.search_tmdb_result",
            side_effect=AssertionError("search must not run for overrides"),
        ), patch(
            "scripts.update_site.fetch_tmdb_details", return_value=dict(details)
        ) as fetch_details:
            resolved = _search_and_fetch(
                fold("La notte delle fragole"),
                {"title": "La notte delle fragole", "screenings": []},
                {},
                "key",
            )
        self.assertIsNotNone(resolved)
        tmdb_id, resolved_details = resolved
        self.assertEqual(tmdb_id, "1708090")
        self.assertEqual(resolved_details["poster_path"], "/fragole.jpg")
        fetch_details.assert_called_once_with(
            "1708090", "La notte delle fragole", "key"
        )

    def test_override_survives_auxiliary_videos_failure(self):
        # Regression (the live failure): the details payload for the
        # pinned id HAS the poster, but the auxiliary /videos lookup
        # — fired only because the it-IT payload carries no trailer —
        # fails transiently. That failure used to sink the whole
        # fetch; combined with the pinned path having no search
        # result to degrade to, the film kept its placeholder poster
        # and nothing was cached, run after run, while the update
        # itself reported success.
        payload = {
            "id": 1708090,
            "title": "La notte delle fragole",
            "original_title": "La notte delle fragole",
            "poster_path": "/fragole.jpg",
            "overview": "Una commedia.",
            "release_date": "2026-11-26",
            "runtime": 92,
            "genres": [{"name": "Commedia"}],
            "vote_average": 5.9,
            "videos": {"results": []},
            "release_dates": {"results": []},
            "external_ids": {},
        }

        def fake_fetch_json(url, api_key=None):
            if "/videos" in url:
                raise UpdateError("Impossibile leggere: 429")
            return dict(payload)

        with patch(
            "scripts.update_site.fetch_json", side_effect=fake_fetch_json
        ), patch(
            "scripts.update_site.search_tmdb_result",
            side_effect=AssertionError("search must not be needed"),
        ):
            resolved = _search_and_fetch(
                fold("La notte delle fragole"),
                {"title": "La notte delle fragole", "screenings": []},
                {},
                "key",
            )
        self.assertIsNotNone(resolved)
        tmdb_id, resolved_details = resolved
        self.assertEqual(tmdb_id, "1708090")
        self.assertEqual(resolved_details["poster_path"], "/fragole.jpg")

    def test_override_fetch_failure_degrades_to_same_id_search_result(self):
        # When the pinned id's detail fetch fails outright, the plain
        # search gets one chance: if it finds the pinned film itself,
        # its result (poster included) dresses the card, exactly like
        # the search path degrades. A different film is not adopted.
        search_result = {
            "id": 1708090,
            "title": "La notte delle fragole",
            "original_title": "La notte delle fragole",
            "poster_path": "/fragole.jpg",
            "release_date": "2026-11-26",
            "vote_average": 5.9,
            "overview": "Una commedia.",
            "popularity": 5.0,
        }
        with patch(
            "scripts.update_site.fetch_tmdb_details",
            side_effect=UpdateError("Impossibile leggere: 429"),
        ), patch(
            "scripts.update_site.search_tmdb_result",
            return_value=dict(search_result),
        ):
            resolved = _search_and_fetch(
                fold("La notte delle fragole"),
                {"title": "La notte delle fragole", "screenings": []},
                {},
                "key",
            )
        self.assertIsNotNone(resolved)
        tmdb_id, resolved_details = resolved
        self.assertEqual(tmdb_id, "1708090")
        self.assertEqual(resolved_details["poster_path"], "/fragole.jpg")

    def test_posterless_cache_entry_is_replaced_by_override_poster(self):
        # The cached-match path: the title sits in the cache under a
        # wrong id, complete but posterless. The retry must reach
        # the override and adopt its record, poster included.
        posterless = {
            "title_it": "La notte delle fragole",
            "release_date_it": None,
            "poster_path": None,
            "overview": "",
            "runtime": None,
            "genres": [],
            "vote_average": None,
            "year": 2026,
            "imdb_id": None,
            "trailer_youtube": None,
            "matched_title": "La notte delle fragole",
        }
        details = {
            "title_it": "La notte delle fragole",
            "release_date_it": "2026-11-26",
            "poster_path": "/fragole.jpg",
            "overview": "Commedia.",
            "runtime": 92,
            "genres": ["Commedia"],
            "vote_average": 5.9,
            "year": 2026,
            "imdb_id": None,
            "trailer_youtube": None,
        }
        cache = {"999999": dict(posterless)}
        programme = {
            fold("La notte delle fragole"): {
                "title": "La notte delle fragole",
                "screenings": [],
            }
        }
        with patch(
            "scripts.update_site.fetch_tmdb_details",
            return_value=dict(details),
        ) as fetch_details:
            films = load_programme_films(programme, set(), cache, "key", {})
        self.assertEqual(len(films), 1)
        self.assertEqual(films[0]["tmdb_id"], "1708090")
        self.assertEqual(films[0]["poster_path"], "/fragole.jpg")
        fetch_details.assert_called_once_with(
            "1708090", "La notte delle fragole", "key"
        )


class FetchJsonRetryTests(unittest.TestCase):
    def _response(self, body=b'{"ok": true}'):
        class Response:
            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

            def read(self):
                return body

        return Response()

    def test_transient_429_is_retried_until_success(self):
        failures = [
            HTTPError("https://api.themoviedb.org/3/movie/1", 429, "rate", None, None),
            HTTPError("https://api.themoviedb.org/3/movie/1", 429, "rate", None, None),
        ]
        with patch(
            "scripts.update_site.urlopen",
            side_effect=[*failures, self._response()],
        ) as mocked, patch("scripts.update_site.time.sleep"):
            payload = fetch_json("https://api.themoviedb.org/3/movie/1", "key")
        self.assertEqual(payload, {"ok": True})
        self.assertEqual(mocked.call_count, 3)

    def test_permanent_404_is_not_retried(self):
        with patch(
            "scripts.update_site.urlopen",
            side_effect=HTTPError(
                "https://api.themoviedb.org/3/movie/1", 404, "missing", None, None
            ),
        ) as mocked, patch("scripts.update_site.time.sleep"):
            with self.assertRaises(UpdateError):
                fetch_json("https://api.themoviedb.org/3/movie/1", "key")
        self.assertEqual(mocked.call_count, 1)


class TmdbAuthenticationTests(unittest.TestCase):
    def test_v3_key_is_encoded_in_query_but_redacted_from_errors(self):
        key = "do-not-log-this-key"
        with patch(
            "scripts.update_site.urlopen", side_effect=URLError("network down")
        ) as mocked:
            with self.assertRaises(UpdateError) as error:
                fetch_json("https://api.themoviedb.org/3/movie/1?language=it-IT", key)
        request = mocked.call_args.args[0]
        self.assertIn("api_key=do-not-log-this-key", request.full_url)
        self.assertNotIn(key, str(error.exception))

    def test_v4_token_is_sent_as_bearer_not_in_url(self):
        token = "eyJ-this-is-a-token"
        class Response:
            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

            def read(self):
                return b'{"ok": true}'

        with patch("scripts.update_site.urlopen", return_value=Response()) as mocked:
            fetch_json("https://api.themoviedb.org/3/movie/1", token)
        request = mocked.call_args.args[0]
        self.assertNotIn(token, request.full_url)
        self.assertEqual(request.get_header("Authorization"), f"Bearer {token}")


class TmdbKeyHandlingTests(unittest.TestCase):
    """The 2026-12-15 CI failure signature: every TMDB call answered
    401 and the error printed the FULL url (query included, no
    api_key parameter) — the tell-tale of a key that reached
    fetch_json empty. These tests pin the defences: pasted-key
    decorations are normalised away, and a 401 names the HTTP status
    and the auth mode (never the key) so the next failure diagnoses
    itself in the run log."""

    def test_normalize_strips_paste_decorations(self):
        self.assertEqual(normalize_tmdb_key("  abc123  "), "abc123")
        self.assertEqual(normalize_tmdb_key('"abc123"'), "abc123")
        self.assertEqual(normalize_tmdb_key("'abc123'"), "abc123")
        self.assertEqual(normalize_tmdb_key("Bearer eyJ-token"), "eyJ-token")
        self.assertEqual(normalize_tmdb_key("bearer eyJ-token"), "eyJ-token")
        self.assertEqual(normalize_tmdb_key('  "Bearer eyJ-token" '), "eyJ-token")
        self.assertEqual(normalize_tmdb_key(""), "")

    def test_auth_mode_names(self):
        self.assertEqual(_auth_mode(""), "nessuna chiave")
        self.assertEqual(_auth_mode(None), "nessuna chiave")
        self.assertEqual(_auth_mode("eyJ-token"), "token Bearer")
        self.assertEqual(_auth_mode("a1b2c3"), "api_key in query")

    def _401(self, url):
        return HTTPError(url, 401, "Unauthorized", None, None)

    def test_401_without_key_names_mode_and_keeps_query_in_message(self):
        url = (
            "https://api.themoviedb.org/3/movie/1477104"
            "?language=it-IT&append_to_response=videos"
        )
        with patch("scripts.update_site.urlopen", side_effect=self._401(url)):
            with self.assertRaises(UpdateError) as error:
                fetch_json(url, "")
        message = str(error.exception)
        self.assertIn("HTTP 401", message)
        self.assertIn("nessuna chiave", message)
        # The exact signature seen in the live run log.
        self.assertIn("append_to_response=videos", message)

    def test_401_with_v3_key_names_mode_but_never_the_key(self):
        key = "do-not-log-this-key"
        url = "https://api.themoviedb.org/3/movie/1?language=it-IT"
        with patch("scripts.update_site.urlopen", side_effect=self._401(url)):
            with self.assertRaises(UpdateError) as error:
                fetch_json(url, key)
        message = str(error.exception)
        self.assertIn("HTTP 401", message)
        self.assertIn("api_key in query", message)
        self.assertNotIn(key, message)

    def test_decorated_v4_token_authenticates_as_bearer(self):
        key = normalize_tmdb_key('  "Bearer eyJ-real-token" ')
        self.assertEqual(_auth_mode(key), "token Bearer")

        class Response:
            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

            def read(self):
                return b'{"ok": true}'

        with patch("scripts.update_site.urlopen", return_value=Response()) as mocked:
            fetch_json("https://api.themoviedb.org/3/movie/1", key)
        request = mocked.call_args.args[0]
        self.assertEqual(request.get_header("Authorization"), "Bearer eyJ-real-token")
        self.assertNotIn("eyJ-real-token", request.full_url)


class LocalityGuardTests(unittest.TestCase):
    def test_accepts_matching_header(self):
        check_source_locality(
            ["GIARDINO", "Corso Vittorio Veneto Pozzallo (Ragusa) Sicilia"],
            ["pozzallo", "corso vittorio veneto"], "Giardino", "http://x",
        )

    def test_rejects_same_named_cinema_from_another_city(self):
        with self.assertRaises(UpdateError):
            check_source_locality(
                ["GIARDINO", "Via Roma 74, San Giorgio delle Pertiche (PD)"],
                ["pozzallo", "corso vittorio veneto"], "Giardino", "http://x",
            )

    def test_no_tokens_no_check(self):
        check_source_locality(["anything"], None, "X", "http://x")


class AppuntamentoHtmlParserTests(unittest.TestCase):
    FIXTURE_PATH = Path(__file__).resolve().parent / "fixtures" / "anica_giardino.html"

    def test_parses_live_giardino_fixture_films_times_and_locality(self):
        html_doc = self.FIXTURE_PATH.read_text(encoding="utf-8")
        label, prog = parse_appuntamento_html(
            html_doc,
            date(2026, 12, 26),
            "Cine Teatro Giardino",
            url="https://www.appuntamentoalcinema.it/sale-cinematografiche/giardino",
            localita_tokens=["pozzallo", "corso vittorio veneto"],
        )
        self.assertEqual(label, "Cine Teatro Giardino")
        self.assertIn("avengers doomsday", prog)
        entry = prog["avengers doomsday"]
        self.assertEqual(entry["title"], "Avengers: Doomsday")
        self.assertFalse(entry["coming_soon"])
        self.assertNotIn("orari_da_confermare", entry)
        self.assertEqual(
            entry["screenings"],
            [
                {
                    "day": "Sabato",
                    "date": "2026-12-26",
                    "times": ["15:30", "18:00", "21:00"],
                }
            ],
        )

    def test_rejects_fixture_when_locality_tokens_do_not_match(self):
        html_doc = self.FIXTURE_PATH.read_text(encoding="utf-8")
        with self.assertRaises(UpdateError):
            parse_appuntamento_html(
                html_doc,
                date(2026, 12, 26),
                "Cine Teatro Giardino",
                url="https://www.appuntamentoalcinema.it/sale-cinematografiche/giardino",
                localita_tokens=["san giorgio delle pertiche", "via roma"],
            )

    def test_uses_map_metadata_and_keeps_film_without_orari(self):
        html_doc = """
        <html><body>
        <script>
          window.aacCreaMappaCinema({
            mapId: 'mappa',
            cinemas: [{"ref":"1290","lat":36.78,"lng":14.90,"name":"Diana","address":"Via Sozzi Olivo, 54, Ispica","link":"/sale-cinematografiche/diana"}]
          });
        </script>
        <div class="programmazione">
          <div class="lista-film">
            <div class="film">
              <div class="film-info">
                <h3 class="film-title"><a href="/film/test">Film Senza Orari</a></h3>
              </div>
            </div>
          </div>
        </div>
        </body></html>
        """
        _, prog = parse_appuntamento_html(
            html_doc,
            date(2026, 12, 26),
            "Cinema Diana",
            url="https://www.appuntamentoalcinema.it/sale-cinematografiche/diana",
            localita_tokens=["ispica", "via sozzi"],
        )
        self.assertIn("film senza orari", prog)
        entry = prog["film senza orari"]
        self.assertEqual(entry["screenings"][0]["times"], [])
        self.assertTrue(entry["orari_da_confermare"])

    def test_fetch_appuntamento_uses_http_never_playwright(self):
        html_doc = self.FIXTURE_PATH.read_text(encoding="utf-8")
        with patch(
            "scripts.update_site.sync_playwright",
            side_effect=AssertionError("Playwright must not be called for ANICA"),
        ), patch(
            "scripts.update_site._fetch_appuntamento_html",
            return_value=html_doc,
        ) as mocked_fetch:
            label, prog = fetch_appuntamento_programme(
                "https://www.appuntamentoalcinema.it/sale-cinematografiche/giardino",
                date(2026, 12, 26),
                "Cine Teatro Giardino",
                localita_tokens=["pozzallo", "corso vittorio veneto"],
            )
        mocked_fetch.assert_called_once()
        self.assertEqual(label, "Cine Teatro Giardino")
        self.assertIn("avengers doomsday", prog)


class ManualProgrammeTests(unittest.TestCase):
    def test_merges_today_and_skips_past(self):
        import json
        import tempfile

        entries = [{
            "cinema": "giardino", "title": "Avengers: Doomsday",
            "screenings": [
                {"date": "2026-12-24", "times": ["21:00", "18:00"]},
                {"date": "2026-12-20", "times": ["18:00"]},
            ],
            "fonte": "test",
        }]
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "manuale.json"
            path.write_text(json.dumps(entries), encoding="utf-8")
            cinema_programmes = [({"id": "giardino"}, {})]
            programme = {}
            apply_manual_programme(
                cinema_programmes, programme, date(2026, 12, 24), path=path
            )
        prog = cinema_programmes[0][1]
        self.assertIn("avengers doomsday", prog)
        screenings = prog["avengers doomsday"]["screenings"]
        self.assertEqual(len(screenings), 1)
        self.assertEqual(screenings[0]["times"], ["18:00", "21:00"])
        self.assertIn("avengers doomsday", programme)


if __name__ == "__main__":
    unittest.main()
