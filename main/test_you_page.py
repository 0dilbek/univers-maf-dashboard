import unittest
from datetime import datetime, timedelta, timezone

from main.you_page import amount_text, money, narrow, period_start, vip_label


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


if __name__ == "__main__":
    unittest.main()
