from datetime import timedelta, timezone as dt_timezone

from django.utils import timezone


# Keep these limits aligned with bloody-mafia-bot/utils/vip_service.py.
VIP_DURATION_DAYS = 30
VIP_TIERS = {
    'plus': ('VIP Plus', 1),
    'pro': ('VIP Pro', 2),
    'ultra': ('VIP Ultra', 4),
}


def _aware(value):
    if value is not None and timezone.is_naive(value):
        return timezone.make_aware(value, dt_timezone.utc)
    return value


def resolve_vip_expiry(expires_at, created_at):
    """Legacy bot subscriptions last 30 days from creation, using UTC."""
    expiry = _aware(expires_at)
    created = _aware(created_at)
    return expiry or (created + timedelta(days=VIP_DURATION_DAYS) if created else None)


def build_vip_subscription(vip, now=None):
    if vip is None:
        return None

    current = _aware(now or timezone.now())
    expires_at = resolve_vip_expiry(vip.expires_at, vip.created_at)
    if expires_at is None or expires_at <= current:
        return None

    tier = vip.tier or 'plus'
    label, limit = VIP_TIERS.get(tier, ('VIP', 1))
    benefits = [
        "Pul o'tkazmalarida komissiya olinmaydi",
        "Geroy marketida sotish komissiyasi olinmaydi",
        'VIP statuslarini sotib olish va tanlash',
        'Geroyni ijaraga berish',
        f'{limit} tagacha para',
        f'{limit} tagacha geroy',
        "Guruh o'tkazma limitlari: standart" if limit == 1 else
        f"Guruh o'tkazma limitlari {limit} barobar",
    ]
    if tier in ('pro', 'ultra'):
        benefits.append("Geroyni komissiyasiz o'tkazish")
    if tier == 'ultra':
        benefits.extend([
            "Para tarixi yashirin bo'ladi",
            '/boost orqali bitta guruhga premium obuna',
            "Boost berilgan guruhning oylik reytingiga +100 ball",
        ])

    remaining = expires_at - current
    return {
        'tier_label': label,
        'created_at': _aware(vip.created_at),
        'expires_at': expires_at,
        'days_left': remaining.days + bool(remaining.seconds or remaining.microseconds),
        'benefits': benefits,
    }
