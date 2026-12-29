"""Formatting for the public /you wallet page. This module does not touch the database."""

import math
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


def bucket_key(value, grain):
    if value is None:
        return None
    if grain == "day" and not hasattr(value, "hour"):
        return value
    if getattr(value, "tzinfo", None) is not None:
        value = value.astimezone(TASHKENT)
    if grain == "hour":
        return (value.date(), value.hour)
    return value.date()


def chart_slots(period, now, first_at=None):
    local = now.astimezone(TASHKENT)
    if period == "day":
        start = local.replace(hour=0, minute=0, second=0, microsecond=0)
        slots = [start + timedelta(hours=hour) for hour in range(24)]
        labels = [f"{hour:02d}" for hour in range(24)]
        return "hour", slots, labels
    if period == "week":
        start = period_start("week", now)
    elif period == "month":
        start = period_start("month", now)
    elif first_at is not None:
        start = first_at.astimezone(TASHKENT).replace(hour=0, minute=0, second=0, microsecond=0)
    else:
        start = local.replace(hour=0, minute=0, second=0, microsecond=0)
    end = local.replace(hour=0, minute=0, second=0, microsecond=0)
    slots = []
    cursor = start
    while cursor <= end and len(slots) < 400:
        slots.append(cursor)
        cursor += timedelta(days=1)
    if not slots:
        slots = [end]
    return "day", slots, [slot.strftime("%d.%m") for slot in slots]


def series_from_rows(slots, grain, rows):
    income = [0] * len(slots)
    expense = [0] * len(slots)
    index = {bucket_key(slot, grain): position for position, slot in enumerate(slots)}
    for row in rows:
        position = index.get(bucket_key(row.get("bucket"), grain))
        if position is None:
            continue
        amount = int(row.get("total") or 0)
        if row.get("direction") == "in":
            income[position] += amount
        elif row.get("direction") == "out":
            expense[position] += amount
    return income, expense


def share_pie(income, expense):
    income = int(income or 0)
    expense = int(expense or 0)
    total = income + expense
    radius = 42
    circ = 2 * math.pi * radius
    if total <= 0:
        verdict = "Yozuv yo'q"
        income_pct = 0
        expense_pct = 0
        income_len = 0
        expense_len = 0
    else:
        income_pct = int(round(100 * income / total))
        expense_pct = 100 - income_pct
        income_len = circ * income / total
        expense_len = circ - income_len
        if income > expense:
            verdict = "Kirim ko'p"
        elif expense > income:
            verdict = "Chiqim ko'p"
        else:
            verdict = "Teng"
    return {
        "empty": total <= 0,
        "verdict": verdict,
        "income_text": money(income),
        "expense_text": money(expense),
        "income_pct": income_pct,
        "expense_pct": expense_pct,
        "income_len": f"{income_len:.2f}",
        "expense_len": f"{expense_len:.2f}",
        "circ": f"{circ:.2f}",
    }


def line_chart(labels, income, expense, grain):
    count = len(labels)
    width, height = 360, 150
    left, right, top, bottom = 6, 6, 10, 8
    shown_peak = max([*income, *expense, 0])
    peak = max(shown_peak, 1)
    span = max(count - 1, 1)

    def points(values):
        coords = []
        for index, value in enumerate(values):
            x = left + (width - left - right) * (index / span)
            y = top + (height - top - bottom) * (1 - value / peak)
            coords.append(f"{x:.1f},{y:.1f}")
        return " ".join(coords)

    step = 1 if count <= 8 else max(1, round(count / 6))
    marks = []
    for index, label in enumerate(labels):
        if index not in {0, count - 1} and index % step:
            continue
        marks.append({"label": label, "x": f"{(index / span) * 100:.2f}"})
    return {
        "income_points": points(income),
        "expense_points": points(expense),
        "marks": marks,
        "peak_text": money(shown_peak),
        "grain_label": "Soatlar" if grain == "hour" else "Kunlar",
    }
