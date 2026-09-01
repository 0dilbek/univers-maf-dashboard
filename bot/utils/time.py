from datetime import datetime, time, timedelta, timezone as dt_timezone
from zoneinfo import ZoneInfo

from django.utils import timezone


TASHKENT_TIMEZONE = ZoneInfo("Asia/Tashkent")


def period_bounds_utc(period, now=None):
    """Toshkent kalendari bo'yicha davr chegaralarini UTCda qaytaradi."""
    current = now or timezone.now()
    if timezone.is_naive(current):
        current = timezone.make_aware(current, dt_timezone.utc)

    local_now = current.astimezone(TASHKENT_TIMEZONE)
    local_midnight = datetime.combine(local_now.date(), time.min, TASHKENT_TIMEZONE)

    if period == "today":
        start_local = local_midnight
        end_local = start_local + timedelta(days=1)
    elif period == "yesterday":
        end_local = local_midnight
        start_local = end_local - timedelta(days=1)
    elif period == "this_week":
        start_local = local_midnight - timedelta(days=local_midnight.weekday())
        end_local = start_local + timedelta(days=7)
    elif period == "this_month":
        start_local = datetime(local_now.year, local_now.month, 1, tzinfo=TASHKENT_TIMEZONE)
        end_local = _next_month(start_local)
    elif period == "last_month":
        end_local = datetime(local_now.year, local_now.month, 1, tzinfo=TASHKENT_TIMEZONE)
        if end_local.month == 1:
            start_local = datetime(end_local.year - 1, 12, 1, tzinfo=TASHKENT_TIMEZONE)
        else:
            start_local = datetime(end_local.year, end_local.month - 1, 1, tzinfo=TASHKENT_TIMEZONE)
    elif period == "year":
        start_local = datetime(local_now.year, 1, 1, tzinfo=TASHKENT_TIMEZONE)
        end_local = datetime(local_now.year + 1, 1, 1, tzinfo=TASHKENT_TIMEZONE)
    elif period == "all":
        return None, None
    else:
        raise ValueError(f"Noma'lum statistika davri: {period}")

    return start_local.astimezone(dt_timezone.utc), end_local.astimezone(dt_timezone.utc)


def _next_month(value):
    if value.month == 12:
        return datetime(value.year + 1, 1, 1, tzinfo=value.tzinfo)
    return datetime(value.year, value.month + 1, 1, tzinfo=value.tzinfo)


def get_week_start():
    """Joriy haftaning dushanba 00:00 vaqtini qaytaradi."""
    now = timezone.localtime(timezone.now())
    week_start = now - timedelta(days=now.weekday())
    return week_start.replace(hour=0, minute=0, second=0, microsecond=0)


def cleanup_old_crocodile_guesses():
    """Shu haftadan oldingi Krokodil javoblarini o'chiradi."""
    from bot.models import CrocodileGuess

    week_start = get_week_start()
    queryset = CrocodileGuess.objects.filter(created_at__lt=week_start)
    count = queryset.count()
    if count:
        queryset.delete()
    return count, week_start
