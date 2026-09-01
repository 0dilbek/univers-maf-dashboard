from django.conf import settings
from django.core.cache import cache
from django.core.paginator import Paginator
from django.db.models import Count, Q, Sum
from django.db.models.functions import Coalesce
from django.utils import timezone

from bot.models import GamePlayer
from bot.utils.time import period_bounds_utc


TOP_PLAYER_PERIODS = (
    ("today", "Bugun"),
    ("yesterday", "Kecha"),
    ("this_week", "Shu hafta"),
    ("this_month", "Shu oy"),
    ("last_month", "O'tgan oy"),
    ("year", "Yil"),
    ("all", "Boshidan beri"),
)
TOP_PLAYER_PERIOD_LABELS = dict(TOP_PLAYER_PERIODS)
DEFAULT_TOP_PLAYER_PERIOD = "all"
TOP_PLAYERS_PER_PAGE = 50
TOP_PLAYERS_CACHE_VERSION = 1


def normalize_period(period):
    return period if period in TOP_PLAYER_PERIOD_LABELS else DEFAULT_TOP_PLAYER_PERIOD


def top_players_cache_key(period, now=None):
    period = normalize_period(period)
    start, end = period_bounds_utc(period, now)
    start_key = start.strftime("%Y%m%d%H%M") if start else "start"
    end_key = end.strftime("%Y%m%d%H%M") if end else "end"
    return f"top-players:v{TOP_PLAYERS_CACHE_VERSION}:{period}:{start_key}:{end_key}"


def top_players_lock_key(period, now=None):
    return f"{top_players_cache_key(period, now)}:lock"


def get_cached_top_players(period, now=None):
    return cache.get(top_players_cache_key(period, now))


def build_top_players(period, now=None):
    """Botdagi global statistika kabi ballarni foydalanuvchi bo'yicha yig'adi."""
    period = normalize_period(period)
    start, end = period_bounds_utc(period, now)

    players = GamePlayer.objects.all()
    if start is not None:
        players = players.filter(game__created_at__gte=start)
    if end is not None:
        players = players.filter(game__created_at__lt=end)

    rows = (
        players.values(
            "user_id",
            "user__user_id",
            "user__full_name",
            "user__mention",
            "user__profile__dollar",
            "user__profile__diamond",
        )
        .annotate(
            score=Coalesce(Sum("ball"), 0),
            played=Count("id"),
            wins=Count("id", filter=Q(win=True)),
        )
        .order_by("-score", "-wins", "-played", "user_id")
    )

    return [
        {
            "user_pk": row["user_id"],
            "telegram_id": row["user__user_id"],
            "name": row["user__full_name"] or "",
            "mention": row["user__mention"] or "",
            "score": row["score"] or 0,
            "played": row["played"] or 0,
            "wins": row["wins"] or 0,
            "dollar": row["user__profile__dollar"] or 0,
            "diamond": row["user__profile__diamond"] or 0,
        }
        for row in rows
    ]


def calculate_and_cache_top_players(period, now=None):
    period = normalize_period(period)
    calculated_at = now or timezone.now()
    payload = {
        "period": period,
        "period_label": TOP_PLAYER_PERIOD_LABELS[period],
        "calculated_at": calculated_at.isoformat(),
        "players": build_top_players(period, calculated_at),
    }
    timeout = getattr(settings, "TOP_PLAYERS_CACHE_TIMEOUT", 900)
    cache.set(top_players_cache_key(period, calculated_at), payload, timeout=timeout)
    return payload


def paginate_top_players(payload, page_number, cache_hit):
    paginator = Paginator(payload["players"], TOP_PLAYERS_PER_PAGE)
    page = paginator.get_page(page_number)
    items = [
        {**player, "rank": rank}
        for rank, player in enumerate(page.object_list, start=page.start_index())
    ]
    return {
        "status": "ready",
        "cache_hit": cache_hit,
        "period": payload["period"],
        "period_label": payload["period_label"],
        "calculated_at": payload["calculated_at"],
        "items": items,
        "pagination": {
            "page": page.number,
            "num_pages": paginator.num_pages,
            "total": paginator.count,
            "has_previous": page.has_previous(),
            "previous_page": page.previous_page_number() if page.has_previous() else None,
            "has_next": page.has_next(),
            "next_page": page.next_page_number() if page.has_next() else None,
        },
    }
