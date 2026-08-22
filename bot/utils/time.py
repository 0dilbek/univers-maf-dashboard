from datetime import timedelta

from django.utils import timezone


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
