import unittest
from datetime import date
from unittest.mock import patch
from urllib.error import URLError

from scripts.update_site import (
    UpdateError,
    extract_card_candidates,
    fetch_json,
    merge_programme,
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
        page = render_page(films, {}, date(2026, 12, 12), "Madison")
        self.assertIn("Film &lt;uno&gt;", page)
        self.assertIn("In arrivo", page)
        self.assertIn("Già usciti, da recuperare", page)
        self.assertIn("Uscita italiana: 20/12/2026", page)
        self.assertIn("Uscito in Italia: 15/11/2026", page)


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
