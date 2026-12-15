import unittest
from datetime import date, datetime
from unittest.mock import patch
from urllib.error import URLError
from zoneinfo import ZoneInfo

ROME = ZoneInfo("Europe/Rome")

from scripts.update_site import (
    UpdateError,
    extract_card_candidates,
    fetch_json,
    merge_programme,
    personal_payload,
    render_page,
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
        self.assertIn('data-cinemas="madison"', page)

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


if __name__ == "__main__":
    unittest.main()
