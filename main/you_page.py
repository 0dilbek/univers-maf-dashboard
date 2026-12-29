"""Formatting for the public /you wallet page. This module does not touch the database."""

from datetime import timedelta
from zoneinfo import ZoneInfo

TASHKENT = ZoneInfo("Asia/Tashkent")

PERIODS = (
    ("all", "Barchasi"),
    ("day", "Bugun"),
    ("week", "Hafta"),
    ("month", "Oy"),
)

FLOWS = {
    "buy": {
        "title": "O'tkazma yoki sotib olish",
        "direction": "in",
        "kinds": ("transfer", "purchase", "sale"),
        "icon": "transfer",
    },
    "giveaway": {
        "title": "Giveawaydan",
        "direction": "in",
        "kinds": ("giveaway", "welcome", "channel", "grench"),
        "icon": "gift",
    },
    "diamond_in": {"title": "Almaz", "direction": "in", "currency": "diamond", "icon": "diamond"},
    "dollar_in": {"title": "Bot puli", "direction": "in", "currency": "dollar", "icon": "dollar"},
    "diamond_out": {"title": "Almaz", "direction": "out", "currency": "diamond", "icon": "diamond"},
    "dollar_out": {"title": "Bot puli", "direction": "out", "currency": "dollar", "icon": "dollar"},
    "game": {"title": "O'yin", "kinds": ("game",), "icon": "game"},
    "shop": {"title": "Do'kon va VIP", "kinds": ("shop", "vip", "knife", "history"), "icon": "shop"},
    "rent": {"title": "Ijara va kanal", "kinds": ("rent", "channel_post"), "icon": "rent"},
    "hero": {"title": "Geroy", "kinds": ("hero",), "icon": "hero"},
    "admin": {"title": "Admin", "kinds": ("admin",), "icon": "admin"},
    "other": {"title": "Boshqa amal", "kinds": ("other",), "icon": "other"},
}

INCOME_FLOWS = ("buy", "giveaway", "diamond_in", "dollar_in")
EXPENSE_FLOWS = ("diamond_out", "dollar_out")
CHIP_FLOWS = ("game", "shop", "rent", "hero", "admin", "other")


def money(value):
    return f"{abs(int(value)):,}".replace(",", " ")


def period_start(period, now):
    if period not in {"day", "week", "month"}:
        return None
    local = now.astimezone(TASHKENT)
    if period == "day":
        start = local.replace(hour=0, minute=0, second=0, microsecond=0)
    elif period == "week":
        start = (local - timedelta(days=local.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
    else:
        start = local.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    return start


def format_when(value):
    return value.astimezone(TASHKENT).strftime("%d.%m.%Y %H:%M")


def narrow(rows, spec):
    diamond = 0
    dollar = 0
    for row in rows:
        if spec.get("direction") and row["direction"] != spec["direction"]:
            continue
        if spec.get("currency") and row["currency"] != spec["currency"]:
            continue
        kinds = spec.get("kinds")
        if kinds and row["kind"] not in kinds:
            continue
        amount = int(row["total"] or 0)
        if row["currency"] == "diamond":
            diamond += amount
        elif row["currency"] == "dollar":
            dollar += amount
    return diamond, dollar


def amount_text(spec, diamond, dollar):
    if spec.get("currency") == "diamond":
        return money(diamond), None
    primary = money(dollar)
    secondary = f"{money(diamond)} almaz" if diamond and not spec.get("currency") else None
    return primary, secondary


def vip_label(expires_at, created_at, now):
    expires = expires_at
    if expires is None and created_at is not None:
        expires = created_at + timedelta(days=30)
    if expires is None or expires <= now:
        return None
    seconds = (expires - now).total_seconds()
    days = int(seconds // 86400)
    if seconds % 86400:
        days += 1
    return f"VIP: {max(days, 1)} kun"


def presence(count):
    return "Mavjud" if int(count or 0) else "Yo'q"
