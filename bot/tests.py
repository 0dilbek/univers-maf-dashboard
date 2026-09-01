import json
from datetime import datetime, timezone as dt_timezone
from types import SimpleNamespace
from unittest.mock import patch

from django.core.cache import cache
from django.test import RequestFactory, SimpleTestCase

from bot.views import top_players_data
from bot.utils.time import period_bounds_utc
from bot.utils.top_players import (
    calculate_and_cache_top_players,
    get_cached_top_players,
    normalize_period,
    paginate_top_players,
    top_players_cache_key,
)


class TopPlayersPeriodTests(SimpleTestCase):
    now = datetime(2026, 9, 1, 10, 0, tzinfo=dt_timezone.utc)

    def test_tashkent_calendar_periods_are_converted_to_utc(self):
        self.assertEqual(
            period_bounds_utc("today", self.now),
            (
                datetime(2026, 8, 31, 19, 0, tzinfo=dt_timezone.utc),
                datetime(2026, 9, 1, 19, 0, tzinfo=dt_timezone.utc),
            ),
        )
        self.assertEqual(
            period_bounds_utc("yesterday", self.now),
            (
                datetime(2026, 8, 30, 19, 0, tzinfo=dt_timezone.utc),
                datetime(2026, 8, 31, 19, 0, tzinfo=dt_timezone.utc),
            ),
        )
        self.assertEqual(
            period_bounds_utc("this_week", self.now),
            (
                datetime(2026, 8, 30, 19, 0, tzinfo=dt_timezone.utc),
                datetime(2026, 9, 6, 19, 0, tzinfo=dt_timezone.utc),
            ),
        )

    def test_month_and_year_periods(self):
        self.assertEqual(
            period_bounds_utc("this_month", self.now),
            (
                datetime(2026, 8, 31, 19, 0, tzinfo=dt_timezone.utc),
                datetime(2026, 9, 30, 19, 0, tzinfo=dt_timezone.utc),
            ),
        )
        self.assertEqual(
            period_bounds_utc("last_month", self.now),
            (
                datetime(2026, 7, 31, 19, 0, tzinfo=dt_timezone.utc),
                datetime(2026, 8, 31, 19, 0, tzinfo=dt_timezone.utc),
            ),
        )
        self.assertEqual(
            period_bounds_utc("year", self.now),
            (
                datetime(2025, 12, 31, 19, 0, tzinfo=dt_timezone.utc),
                datetime(2026, 12, 31, 19, 0, tzinfo=dt_timezone.utc),
            ),
        )
        self.assertEqual(period_bounds_utc("all", self.now), (None, None))

    def test_cache_key_rotates_with_calendar_period(self):
        today_key = top_players_cache_key("today", self.now)
        next_day = datetime(2026, 9, 2, 10, 0, tzinfo=dt_timezone.utc)
        self.assertNotEqual(today_key, top_players_cache_key("today", next_day))
        self.assertEqual(normalize_period("invalid"), "all")


class TopPlayersPaginationTests(SimpleTestCase):
    def test_rank_is_global_across_pages(self):
        payload = {
            "period": "all",
            "period_label": "Boshidan beri",
            "calculated_at": "2026-09-01T10:00:00+00:00",
            "players": [{"user_pk": index} for index in range(1, 56)],
        }
        result = paginate_top_players(payload, 2, cache_hit=True)
        self.assertEqual(result["items"][0]["rank"], 51)
        self.assertEqual(result["pagination"]["total"], 55)
        self.assertTrue(result["cache_hit"])

    @patch("bot.utils.top_players.build_top_players", return_value=[])
    def test_calculated_payload_is_cached(self, build_top_players):
        cache.clear()
        now = datetime(2026, 9, 1, 10, 0, tzinfo=dt_timezone.utc)

        payload = calculate_and_cache_top_players("today", now)

        self.assertEqual(get_cached_top_players("today", now), payload)
        build_top_players.assert_called_once_with("today", now)


class TopPlayersDataViewTests(SimpleTestCase):
    def setUp(self):
        self.request = RequestFactory().get("/panel/top/data/?period=today")
        self.request.user = SimpleNamespace(is_authenticated=True)

    @patch("bot.views.cache.delete")
    @patch("bot.views.cache.add", return_value=True)
    @patch("bot.views.get_cached_top_players", return_value=None)
    @patch("bot.views.calculate_and_cache_top_players")
    def test_cache_miss_calculates_and_marks_response(self, calculate, _cached, _add, _delete):
        calculate.return_value = {
            "period": "today",
            "period_label": "Bugun",
            "calculated_at": "2026-09-01T10:00:00+00:00",
            "players": [],
        }

        response = top_players_data(self.request)
        data = json.loads(response.content)

        self.assertEqual(response.status_code, 200)
        self.assertFalse(data["cache_hit"])
        calculate.assert_called_once_with("today")

    @patch("bot.views.cache.add", return_value=False)
    @patch("bot.views.get_cached_top_players", return_value=None)
    def test_concurrent_cache_miss_returns_calculating_state(self, _cached, _add):
        response = top_players_data(self.request)
        data = json.loads(response.content)

        self.assertEqual(response.status_code, 202)
        self.assertEqual(data["status"], "calculating")
