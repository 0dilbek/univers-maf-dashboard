import unittest
from datetime import datetime, timedelta, timezone

from main.you_page import (
    amount_text,
    bucket_key,
    chart_slots,
    line_chart,
    money,
    share_pie,
    narrow,
    period_start,
    series_from_rows,
    vip_label,
)


class YouPageTests(unittest.TestCase):
    def test_money_uses_spaces(self):
        self.assertEqual(money(12500000), "12 500 000")
        self.assertEqual(money(-4200000), "4 200 000")

    def test_rows_are_filters_and_can_overlap(self):
        rows = [
            {"currency": "dollar", "direction": "in", "kind": "transfer", "total": 8500000},
            {"currency": "dollar", "direction": "in", "kind": "giveaway", "total": 2000000},
            {"currency": "diamond", "direction": "in", "kind": "purchase", "total": 1750},
            {"currency": "dollar", "direction": "out", "kind": "shop", "total": 4200000},
            {"currency": "diamond", "direction": "out", "kind": "game", "total": 500},
        ]
        diamond, dollar = narrow(rows, {"direction": "in", "currency": "dollar"})
        self.assertEqual((diamond, dollar), (0, 10500000))
        buy_diamond, buy_dollar = narrow(rows, {"direction": "in", "kinds": ("transfer", "purchase", "sale")})
        self.assertEqual(buy_dollar, 8500000)
        self.assertEqual(buy_diamond, 1750)
        primary, secondary = amount_text({"kinds": ("transfer",)}, buy_diamond, buy_dollar)
        self.assertEqual(primary, "8 500 000")
        self.assertEqual(secondary, "1 750 almaz")
        self.assertEqual(amount_text({"currency": "diamond"}, 500, 0), ("500", None))

    def test_period_starts_at_tashkent_midnight(self):
        now = datetime(2026, 12, 29, 20, 30, tzinfo=timezone.utc)
        start = period_start("day", now)
        utc = start.astimezone(timezone.utc)
        self.assertEqual((start.hour, start.day), (0, 30))
        self.assertEqual((utc.hour, utc.day), (19, 29))
        self.assertIsNone(period_start("all", now))

    def test_vip_days_round_up_and_hide_when_expired(self):
        now = datetime(2026, 12, 29, 12, tzinfo=timezone.utc)
        self.assertEqual(vip_label(now + timedelta(days=29, hours=2), None, now), "VIP: 30 kun")
        self.assertIsNone(vip_label(now - timedelta(minutes=1), None, now))
        self.assertEqual(vip_label(None, now - timedelta(days=1), now), "VIP: 29 kun")

    def test_today_is_hourly_and_tashkent_hour(self):
        now = datetime(2026, 12, 29, 20, 30, tzinfo=timezone.utc)
        grain, slots, labels = chart_slots("day", now)
        self.assertEqual(grain, "hour")
        self.assertEqual(labels[0], "00")
        self.assertEqual(len(slots), 24)
        self.assertEqual(bucket_key(now, "hour"), (datetime(2026, 12, 30).date(), 1))
        rows = [{"bucket": now, "direction": "in", "total": 1000}, {"bucket": now, "direction": "out", "total": 250}]
        income, expense = series_from_rows(slots, grain, rows)
        self.assertEqual(income[1], 1000)
        self.assertEqual(expense[1], 250)
        self.assertEqual(sum(income), 1000)

    def test_longer_period_is_daily(self):
        now = datetime(2026, 12, 29, 20, 30, tzinfo=timezone.utc)
        grain, slots, labels = chart_slots("week", now)
        self.assertEqual(grain, "day")
        self.assertGreater(len(slots), 1)
        self.assertEqual(labels[0], "28.12")
        self.assertEqual(labels[-1], "30.12")
        chart = line_chart(labels, [0, 10, 0], [5, 0, 1], grain)
        self.assertEqual(chart["grain_label"], "Kunlar")
        self.assertIn("10", chart["peak_text"])

    def test_share_pie_uses_the_period_totals(self):
        pie = share_pie(8000, 2000)
        self.assertEqual(pie["verdict"], "Kirim ko'p")
        self.assertEqual(pie["income_pct"], 80)
        self.assertEqual(pie["expense_pct"], 20)
        self.assertEqual(share_pie(3, 9)["verdict"], "Chiqim ko'p")
        self.assertEqual(share_pie(4, 4)["verdict"], "Teng")
        self.assertTrue(share_pie(0, 0)["empty"])


if __name__ == "__main__":
    unittest.main()
