from datetime import datetime, time, timedelta
import logging
import re
import secrets

from django.conf import settings
from django.core.cache import cache
from django.shortcuts import render, get_object_or_404, redirect
from django.urls import reverse
from django.http import Http404, JsonResponse
from django.db import DatabaseError, IntegrityError, transaction
from django.db.models import Sum, Count, Q, Subquery, OuterRef, CharField, Exists
from django.db.models.functions import Cast, TruncDate
from django.core.paginator import Paginator
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_GET, require_POST

from .models import (
    User, BlockedUser, Profile, Transfer, VipUser, Para, Geroy, Chat, Giveaway,
    WalletEntry,
    CampaignLink,
    Game, GamePlayer, GamePhase, DiamondBuyStars, TransferPrice, GroupSubscription,
    BotErrorLog, ShopPrice, XCoinPrice, SubscriptionConfig, CrocodileProfile,
    CrocodileWord, CrocodileChat, CrocodileGame, CrocodileRound,
    CrocodileGuess, CrocodileScore,
)
from main.models import GroupOwner
from .utils.time import cleanup_old_crocodile_guesses, get_week_start
from .utils.vip import build_vip_subscription
from .utils.top_players import (
    DEFAULT_TOP_PLAYER_PERIOD,
    TOP_PLAYER_PERIODS,
    calculate_and_cache_top_players,
    get_cached_top_players,
    normalize_period,
    paginate_top_players,
    top_players_lock_key,
)


logger = logging.getLogger(__name__)


def _with_chat_title(queryset):
    chat_title_sq = Chat.objects.filter(chat_id=OuterRef('chat_id')).values('title')[:1]
    return queryset.annotate(chat_title=Subquery(chat_title_sq))


def _require_feature(flag_name):
    if not getattr(settings, flag_name, True):
        raise Http404


def _page(request, queryset, per_page=50):
    return Paginator(queryset, per_page).get_page(request.GET.get('page'))


def _stat_item(label, value, icon, color="#5288c1"):
    return {"label": label, "value": value, "icon": icon, "color": color}


def _share(part, whole):
    if not whole:
        return 0
    return max(0, min(100, round(100 * part / whole)))


def _spaced(value):
    return f"{int(value or 0):,}".replace(",", " ")


def _as_date(value, tz):
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.astimezone(tz).date() if value.tzinfo else value.date()
    return value


def _polyline(values):
    count = len(values)
    if not count:
        return ""
    peak = max(max(values), 1)
    span = max(count - 1, 1)
    coords = []
    for index, value in enumerate(values):
        x = 8 + (344 * index / span)
        y = 14 + 118 * (1 - value / peak)
        coords.append(f"{x:.1f},{y:.1f}")
    return " ".join(coords)


def _series(rows, slots, tz, field="n"):
    totals = { _as_date(row["day"], tz): int(row[field] or 0) for row in rows }
    return [totals.get(slot.date(), 0) for slot in slots]


@login_required
def dashboard(request):
    total_users = User.objects.filter(profile__isnull=False).count()
    total_vip = VipUser.objects.count()
    total_blocked = BlockedUser.objects.count()
    total_transfers = Transfer.objects.count()

    top_players = Profile.objects.select_related('user').order_by('-wins')[:10]
    richest = Profile.objects.select_related('user').order_by('-dollar')[:10]
    recent_transfers = _with_chat_title(
        Transfer.objects.select_related('from_user', 'to_user')
    ).order_by('-created_at')[:10]

    from zoneinfo import ZoneInfo

    tz = ZoneInfo("Asia/Tashkent")
    local = timezone.now().astimezone(tz)
    start_day = local.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=13)
    slots = [start_day + timedelta(days=offset) for offset in range(14)]
    labels = [slot.strftime("%d.%m") for slot in slots]
    analysis_ready = True
    dollar_counts = [0] * 14
    diamond_counts = [0] * 14
    game_counts = [0] * 14
    wallet_in = [0] * 14
    wallet_out = [0] * 14
    modes = []
    phases = []
    tiers = []
    win_share = 0
    wealth_share = 0
    played_games = 0
    try:
        transfer_rows = (
            Transfer.objects.filter(created_at__gte=start_day)
            .annotate(day=TruncDate("created_at", tzinfo=tz))
            .values("day", "type")
            .annotate(n=Count("id"))
        )
        for row in transfer_rows:
            index = next((i for i, slot in enumerate(slots) if slot.date() == _as_date(row["day"], tz)), None)
            if index is None:
                continue
            if row["type"] == "diamond":
                diamond_counts[index] = int(row["n"] or 0)
            else:
                dollar_counts[index] = int(row["n"] or 0)
        game_rows = (
            Game.objects.filter(created_at__gte=start_day)
            .annotate(day=TruncDate("created_at", tzinfo=tz))
            .values("day")
            .annotate(n=Count("id"))
        )
        game_counts = _series(game_rows, slots, tz)
        mode_rows = list(Game.objects.values("mode").annotate(n=Count("id")).order_by("-n")[:8])
        mode_peak = max((row["n"] for row in mode_rows), default=0) or 1
        modes = [
            {"label": row["mode"] or "noma'lum", "n": row["n"], "h": _share(row["n"], mode_peak)}
            for row in mode_rows
        ]
        phase_names = {"waiting": "Kutilyapti", "night": "Tun", "day": "Kun", "end": "Tugagan"}
        phase_rows = list(Game.objects.filter(is_active=True).values("phase").annotate(n=Count("id")).order_by("-n"))
        phase_peak = max((row["n"] for row in phase_rows), default=0) or 1
        phases = [
            {"label": phase_names.get(row["phase"], row["phase"] or "noma'lum"), "n": row["n"], "h": _share(row["n"], phase_peak)}
            for row in phase_rows
        ]
        tier_rows = list(VipUser.objects.values("tier").annotate(n=Count("id")).order_by("-n"))
        tier_total = sum(row["n"] for row in tier_rows) or 1
        tiers = [
            {"label": (row["tier"] or "plus").upper(), "n": row["n"], "h": _share(row["n"], tier_total)}
            for row in tier_rows
        ]
        played = Profile.objects.filter(games_count__gt=0).aggregate(games=Sum("games_count"), wins=Sum("wins"))
        played_games = int(played["games"] or 0)
        win_share = _share(played["wins"] or 0, played_games)
        dollar_total = Profile.objects.aggregate(total=Sum("dollar"))["total"] or 0
        wealth_share = _share(sum(item.dollar or 0 for item in richest), dollar_total)
    except DatabaseError:
        analysis_ready = False
    try:
        wallet_rows = (
            WalletEntry.objects.filter(currency="dollar", created_at__gte=start_day)
            .annotate(day=TruncDate("created_at", tzinfo=tz))
            .values("day", "direction")
            .annotate(total=Sum("amount"))
        )
        for row in wallet_rows:
            index = next((i for i, slot in enumerate(slots) if slot.date() == _as_date(row["day"], tz)), None)
            if index is None:
                continue
            if row["direction"] == "in":
                wallet_in[index] = int(row["total"] or 0)
            elif row["direction"] == "out":
                wallet_out[index] = int(row["total"] or 0)
    except DatabaseError:
        wallet_in = [0] * 14
        wallet_out = [0] * 14

    dollar_h = [_share(value, max(dollar_counts + diamond_counts) or 1) for value in dollar_counts]
    diamond_h = [_share(value, max(dollar_counts + diamond_counts) or 1) for value in diamond_counts]
    transfer_days = [
        {"label": label, "dollar": dollar_counts[i], "diamond": diamond_counts[i], "dollar_h": dollar_h[i], "diamond_h": diamond_h[i]}
        for i, label in enumerate(labels)
    ]

    context = {
        'total_users': total_users,
        'total_vip': total_vip,
        'total_blocked': total_blocked,
        'total_transfers': total_transfers,
        'vip_share': _share(total_vip, total_users),
        'blocked_share': _share(total_blocked, total_users),
        'win_share': win_share,
        'played_games': _spaced(played_games),
        'wealth_share': wealth_share,
        'analysis_ready': analysis_ready,
        'transfer_days': transfer_days,
        'game_line': _polyline(game_counts),
        'game_total': _spaced(sum(game_counts)),
        'day_labels': [label if index in {0, 6, 13} else "" for index, label in enumerate(labels)],
        'wallet_in_line': _polyline(wallet_in),
        'wallet_out_line': _polyline(wallet_out),
        'wallet_in_total': _spaced(sum(wallet_in)),
        'wallet_out_total': _spaced(sum(wallet_out)),
        'modes': modes,
        'phases': phases,
        'tiers': tiers,
        'top_players': top_players,
        'richest': richest,
        'recent_transfers': recent_transfers,
    }
    return render(request, 'bot/dashboard.html', context)


@login_required
def shop_prices(request):
    prices = list(ShopPrice.objects.order_by('category', 'sort_order', 'id'))
    xcoin_price = XCoinPrice.objects.order_by('id').first()
    subscription_config = SubscriptionConfig.objects.order_by('id').first()

    if request.method == 'POST':
        errors = []
        updates = []

        def validate_price(item, field_name, label, update_fields):
            raw_price = request.POST.get(field_name)
            if raw_price is None:
                errors.append(f"{label}: narx yuborilmadi.")
                return

            normalized = raw_price.strip().replace(' ', '').replace(',', '')
            try:
                value = int(normalized)
            except (TypeError, ValueError):
                errors.append(f"{label}: butun son kiriting.")
                return

            if value < 0:
                errors.append(f"{label}: narx manfiy bo'lishi mumkin emas.")
                return

            if value != item.price:
                item.price = value
                updates.append((item, update_fields))

        for item in prices:
            validate_price(item, f'price_{item.id}', item.label, ['price', 'updated_at'])

        if xcoin_price:
            validate_price(xcoin_price, 'xcoin_price', 'XCoin almashuv narxi', ['price', 'updated_at'])

        if subscription_config:
            validate_price(
                subscription_config,
                'subscription_price',
                'Guruh obunasi',
                ['price'],
            )

        if errors:
            for error in errors:
                messages.error(request, error)
        else:
            if updates:
                with transaction.atomic():
                    for item, update_fields in updates:
                        item.save(update_fields=update_fields)
                messages.success(request, f"{len(updates)} ta narx yangilandi.")
            else:
                messages.info(request, "Narxlarda o'zgarish yo'q.")
            return redirect('shop_prices')

    grouped_prices = []
    for item in prices:
        if not grouped_prices or grouped_prices[-1]['name'] != item.category:
            grouped_prices.append({'name': item.category, 'items': []})
        grouped_prices[-1]['items'].append(item)

    system_price_groups = []
    if xcoin_price:
        system_price_groups.append({
            'name': 'XCoin',
            'items': [{
                'field_name': 'xcoin_price',
                'label': 'XCoin almashuv narxi',
                'price': xcoin_price.price,
                'currency': 'almashuv nisbati',
                'meta': '1 ta XCoin uchun olmos miqdori',
            }],
        })
    if subscription_config:
        system_price_groups.append({
            'name': 'Guruh obunasi',
            'items': [{
                'field_name': 'subscription_price',
                'label': 'Premium guruh obunasi',
                'price': subscription_config.price,
                'currency': '💎 olmos',
                'meta': f'{subscription_config.duration_days} kun (davomiylik faqat ko\'rish uchun)',
            }],
        })

    return render(request, 'bot/shop_prices.html', {
        'price_groups': grouped_prices,
        'system_price_groups': system_price_groups,
    })


@login_required
def users_list(request):
    query = request.GET.get('q', '')
    sort = request.GET.get('sort', '-id')

    sort_map = {
        'name': 'full_name',
        '-name': '-full_name',
        'dollar': 'profile__dollar',
        '-dollar': '-profile__dollar',
        'diamond': 'profile__diamond',
        '-diamond': '-profile__diamond',
        'wins': 'profile__wins',
        '-wins': '-profile__wins',
        'id': 'id',
        '-id': '-id',
    }
    order_by = sort_map.get(sort, '-id')

    users = User.objects.filter(profile__isnull=False).select_related('profile').order_by(order_by)

    if query:
        users = users.filter(
            Q(full_name__icontains=query) | Q(mention__icontains=query) | Q(user_id__icontains=query)
        )

    paginator = Paginator(users, 50)
    page = request.GET.get('page')
    users = paginator.get_page(page)

    return render(request, 'bot/users.html', {'users': users, 'query': query, 'sort': sort})


@login_required
def user_detail(request, user_id):
    user = get_object_or_404(User, id=user_id)
    profile = Profile.objects.filter(user=user).first()
    vip_subscription = build_vip_subscription(VipUser.objects.filter(user=user).first())
    is_blocked = BlockedUser.objects.filter(user=user).exists()
    transfers_sent = _with_chat_title(Transfer.objects.filter(from_user=user)).order_by('-created_at')[:20]
    transfers_received = _with_chat_title(Transfer.objects.filter(to_user=user)).order_by('-created_at')[:20]
    pairs = Para.objects.filter(Q(user1=user) | Q(user2=user)).select_related('user1', 'user2')[:10]

    context = {
        'user': user,
        'profile': profile,
        'is_vip': vip_subscription is not None,
        'vip_subscription': vip_subscription,
        'is_blocked': is_blocked,
        'transfers_sent': transfers_sent,
        'transfers_received': transfers_received,
        'pairs': pairs,
    }
    return render(request, 'bot/user_detail.html', context)


@login_required
@require_POST
def cancel_user_vip(request, user_id):
    with transaction.atomic():
        # Use the bot's purchase/expiry lock so a renewal cannot be overwritten.
        user = get_object_or_404(User.objects.select_for_update(), id=user_id)
        vip = VipUser.objects.filter(user=user).first()
        now = timezone.now()
        if build_vip_subscription(vip, now=now) is None:
            messages.info(request, "Foydalanuvchining faol VIP obunasi yo'q.")
        else:
            # Keep the expired row for the bot's cleanup of boosts, extra paras,
            # and VIP statuses. Deleting it here would bypass that cleanup.
            vip.expires_at = now
            vip.save(update_fields=['expires_at', 'updated_at'])
            messages.success(request, 'VIP obunasi bekor qilindi.')

    return redirect('user_detail', user_id=user.id)


@login_required
def transfers_list(request):
    type_filter = request.GET.get('type', '')
    transfers = _with_chat_title(
        Transfer.objects.select_related('from_user', 'to_user')
    ).order_by('-created_at')

    if type_filter:
        transfers = transfers.filter(type=type_filter)

    paginator = Paginator(transfers, 50)
    page = request.GET.get('page')
    transfers = paginator.get_page(page)

    return render(request, 'bot/transfers.html', {'transfers': transfers, 'type_filter': type_filter})


@login_required
def vip_list(request):
    vips = VipUser.objects.select_related('user').order_by('-created_at')
    return render(request, 'bot/vip.html', {'vips': vips})


@login_required
def top_players(request):
    period = normalize_period(request.GET.get('period', DEFAULT_TOP_PLAYER_PERIOD))
    try:
        page_number = max(1, int(request.GET.get('page', 1)))
    except (TypeError, ValueError):
        page_number = 1

    cached_payload = get_cached_top_players(period)
    initial_payload = None
    if cached_payload is not None:
        initial_payload = paginate_top_players(cached_payload, page_number, cache_hit=True)

    return render(request, 'bot/top.html', {
        'period_options': TOP_PLAYER_PERIODS,
        'selected_period': period,
        'selected_page': page_number,
        'initial_payload': initial_payload,
    })


@login_required
@require_GET
def top_players_data(request):
    period = normalize_period(request.GET.get('period', DEFAULT_TOP_PLAYER_PERIOD))
    try:
        page_number = max(1, int(request.GET.get('page', 1)))
    except (TypeError, ValueError):
        page_number = 1

    cached_payload = get_cached_top_players(period)
    if cached_payload is not None:
        return JsonResponse(paginate_top_players(cached_payload, page_number, cache_hit=True))

    lock_key = top_players_lock_key(period)
    lock_timeout = getattr(settings, 'TOP_PLAYERS_CACHE_LOCK_TIMEOUT', 120)
    if not cache.add(lock_key, True, timeout=lock_timeout):
        return JsonResponse({
            'status': 'calculating',
            'message': 'Statistika boshqa so\'rovda hisoblanmoqda.',
            'retry_after_ms': 1000,
        }, status=202)

    try:
        payload = calculate_and_cache_top_players(period)
    except Exception:
        logger.exception("Top o'yinchilar statistikasini hisoblashda xato")
        return JsonResponse({
            'status': 'error',
            'message': 'Statistikani hisoblab bo\'lmadi. Qayta urinib ko\'ring.',
        }, status=500)
    finally:
        cache.delete(lock_key)

    return JsonResponse(paginate_top_players(payload, page_number, cache_hit=False))


@login_required
def blocked_list(request):
    query = request.GET.get('q', '')
    blocked = BlockedUser.objects.select_related('user').order_by('-created_at')

    if query:
        blocked = blocked.filter(
            Q(user__full_name__icontains=query) |
            Q(user__mention__icontains=query) |
            Q(user__user_id__icontains=query)
        )

    paginator = Paginator(blocked, 50)
    page = request.GET.get('page')
    blocked = paginator.get_page(page)

    return render(request, 'bot/blocked.html', {'blocked': blocked, 'query': query})


@login_required
def block_user(request):
    if request.method == 'POST':
        user_id_input = request.POST.get('user_id', '').strip()
        user = None

        if user_id_input.isdigit():
            user = User.objects.filter(user_id=int(user_id_input)).first()
        if not user:
            user = User.objects.filter(
                Q(full_name__icontains=user_id_input) | Q(mention__icontains=user_id_input)
            ).first()

        if not user:
            messages.error(request, f'Foydalanuvchi topilmadi: {user_id_input}')
        elif BlockedUser.objects.filter(user=user).exists():
            messages.warning(request, f'{user.full_name or user.mention} allaqachon bloklangan.')
        else:
            BlockedUser.objects.create(user=user)
            messages.success(request, f'{user.full_name or user.mention} bloklandi.')

    return redirect('blocked')


@login_required
def unblock_user(request, blocked_id):
    if request.method == 'POST':
        blocked = get_object_or_404(BlockedUser, id=blocked_id)
        name = blocked.user.full_name or blocked.user.mention
        blocked.delete()
        messages.success(request, f'{name} blokdan chiqarildi.')
    return redirect('blocked')


@login_required
def geroys_list(request):
    query = request.GET.get('q', '')
    level_filter = request.GET.get('level', '')
    geroys = Geroy.objects.select_related('user').order_by('-level', '-ball')

    if query:
        geroys = geroys.filter(
            Q(name__icontains=query) |
            Q(user__full_name__icontains=query) |
            Q(user__mention__icontains=query)
        )
    if level_filter.isdigit():
        geroys = geroys.filter(level=int(level_filter))

    paginator = Paginator(geroys, 50)
    page = request.GET.get('page')
    geroys = paginator.get_page(page)

    levels = Geroy.objects.values_list('level', flat=True).distinct().order_by('level')
    return render(request, 'bot/geroys.html', {'geroys': geroys, 'query': query, 'level_filter': level_filter, 'levels': levels})


@login_required
def giveaways_list(request):
    query = request.GET.get('q', '')
    sort = request.GET.get('sort', '-created_at')

    sort_map = {
        'total': 'total_amount',
        '-total': '-total_amount',
        'remaining': 'remaining_amount',
        '-remaining': '-remaining_amount',
        'date': 'created_at',
        '-date': '-created_at',
    }
    order_by = sort_map.get(sort, '-created_at')

    chat_title_sq = Chat.objects.filter(chat_id=OuterRef('chat_id')).values('title')[:1]
    giveaways = Giveaway.objects.select_related('creator').exclude(remaining_amount=0).annotate(
        chat_title=Subquery(chat_title_sq)
    ).order_by(order_by)

    if query:
        giveaways = giveaways.filter(
            Q(creator__full_name__icontains=query) |
            Q(creator__mention__icontains=query) |
            Q(creator__user_id__icontains=query)
        )

    paginator = Paginator(giveaways, 50)
    page = request.GET.get('page')
    giveaways = paginator.get_page(page)

    return render(request, 'bot/giveaways.html', {'giveaways': giveaways, 'query': query, 'sort': sort})


@login_required
def chats_list(request):
    query = request.GET.get('q', '')
    type_filter = request.GET.get('type', '')
    subscription_filter = request.GET.get('subscription', '')
    if subscription_filter not in ('ever', 'active'):
        subscription_filter = ''
    now = timezone.now()
    subscriptions_sq = GroupSubscription.objects.filter(chat_id=OuterRef('chat_id'))
    subscription_expires_sq = subscriptions_sq.values('expires_at')[:1]
    chats = Chat.objects.annotate(
        subscription_expires_at=Subquery(subscription_expires_sq),
        has_subscription=Exists(subscriptions_sq),
    ).order_by('-created_at')

    if query:
        chats = chats.filter(Q(title__icontains=query) | Q(chat_id__icontains=query))
    if type_filter:
        chats = chats.filter(type=type_filter)
    if subscription_filter == 'ever':
        chats = chats.filter(has_subscription=True)
    elif subscription_filter == 'active':
        chats = chats.filter(subscription_expires_at__gt=now)

    paginator = Paginator(chats, 50)
    page = request.GET.get('page')
    chats = paginator.get_page(page)

    return render(request, 'bot/chats.html', {
        'chats': chats,
        'query': query,
        'type_filter': type_filter,
        'subscription_filter': subscription_filter,
        'now': now,
    })


def _clean_query_string(request, *drop_keys):
    params = request.GET.copy()
    for key in ('page', *drop_keys):
        params.pop(key, None)
    return params.urlencode()


def _distinct_error_values(field, limit=30):
    return [
        value for value in
        BotErrorLog.objects.exclude(**{f"{field}__isnull": True})
        .exclude(**{field: ""})
        .values_list(field, flat=True)
        .distinct()
        .order_by(field)[:limit]
    ]


@login_required
def error_logs_list(request):
    query = request.GET.get('q', '').strip()
    status = request.GET.get('status', 'unresolved')
    exception_type = request.GET.get('exception_type', '').strip()
    update_type = request.GET.get('update_type', '').strip()
    chat_type = request.GET.get('chat_type', '').strip()
    date_from = request.GET.get('date_from', '').strip()
    date_to = request.GET.get('date_to', '').strip()

    errors = BotErrorLog.objects.all().order_by('-created_at')

    if query:
        errors = errors.annotate(
            id_text=Cast('id', CharField()),
            update_id_text=Cast('update_id', CharField()),
            chat_id_text=Cast('chat_id', CharField()),
            user_id_text=Cast('user_id', CharField()),
            line_text=Cast('line', CharField()),
        ).filter(
            Q(id_text__icontains=query) |
            Q(exception_type__icontains=query) |
            Q(message__icontains=query) |
            Q(short_message__icontains=query) |
            Q(update_id_text__icontains=query) |
            Q(update_type__icontains=query) |
            Q(chat_id_text__icontains=query) |
            Q(chat_title__icontains=query) |
            Q(user_id_text__icontains=query) |
            Q(username__icontains=query) |
            Q(user_full_name__icontains=query) |
            Q(function__icontains=query) |
            Q(file__icontains=query) |
            Q(line_text__icontains=query) |
            Q(request_text__icontains=query) |
            Q(callback_data__icontains=query) |
            Q(request_summary__icontains=query) |
            Q(request_info__icontains=query)
        )

    if status == 'resolved':
        errors = errors.filter(is_resolved=True)
    elif status == 'all':
        pass
    else:
        status = 'unresolved'
        errors = errors.filter(is_resolved=False)

    if exception_type:
        errors = errors.filter(exception_type=exception_type)
    if update_type:
        errors = errors.filter(update_type=update_type)
    if chat_type:
        errors = errors.filter(chat_type=chat_type)
    if date_from:
        errors = errors.filter(created_at__date__gte=date_from)
    if date_to:
        errors = errors.filter(created_at__date__lte=date_to)

    counters = BotErrorLog.objects.aggregate(
        total=Count('id'),
        unresolved=Count('id', filter=Q(is_resolved=False)),
        resolved=Count('id', filter=Q(is_resolved=True)),
    )

    paginator = Paginator(errors, 40)
    page = paginator.get_page(request.GET.get('page'))

    return render(request, 'bot/error_logs.html', {
        'errors': page,
        'query': query,
        'status': status,
        'exception_type': exception_type,
        'update_type': update_type,
        'chat_type': chat_type,
        'date_from': date_from,
        'date_to': date_to,
        'exception_types': _distinct_error_values('exception_type'),
        'update_types': _distinct_error_values('update_type'),
        'chat_types': _distinct_error_values('chat_type'),
        'counters': counters,
        'query_string': _clean_query_string(request),
    })


@login_required
def error_log_detail(request, error_id):
    error = get_object_or_404(BotErrorLog, id=error_id)

    if request.method == 'POST':
        action = request.POST.get('action', '')
        note = request.POST.get('note', '').strip()
        if action == 'resolve':
            error.is_resolved = True
            error.note = note
            error.save(update_fields=['is_resolved', 'note', 'updated_at'])
            messages.success(request, "Xato hal qilingan deb belgilandi.")
        elif action == 'reopen':
            error.is_resolved = False
            error.note = note
            error.save(update_fields=['is_resolved', 'note', 'updated_at'])
            messages.success(request, "Xato qayta ochildi.")
        elif action == 'note':
            error.note = note
            error.save(update_fields=['note', 'updated_at'])
            messages.success(request, "Izoh saqlandi.")
        return redirect('error_log_detail', error_id=error.id)

    return render(request, 'bot/error_log_detail.html', {'error': error})


@login_required
def chat_detail(request, chat_id):
    chat = get_object_or_404(Chat, id=chat_id)
    subscription = GroupSubscription.objects.filter(chat_id=chat.chat_id).first()

    if request.method == 'POST':
        action = request.POST.get('action', '')

        if action == 'set_date':
            expires_date = request.POST.get('expires_at', '').strip()
            if not expires_date:
                messages.error(request, "Obuna tugash sanasini kiriting.")
            else:
                try:
                    selected_date = datetime.strptime(expires_date, '%Y-%m-%d').date()
                    expires_at = timezone.make_aware(datetime.combine(selected_date, time.max))
                    subscription, _ = GroupSubscription.objects.get_or_create(chat_id=chat.chat_id)
                    subscription.expires_at = expires_at
                    subscription.save(update_fields=['expires_at', 'updated_at'])
                    messages.success(request, f"Obuna {selected_date.strftime('%d.%m.%Y')} sanasigacha belgilandi.")
                except ValueError:
                    messages.error(request, "Sana formati noto'g'ri.")

        elif action == 'add_days':
            days_value = request.POST.get('days', '').strip()
            if not days_value.isdigit() or int(days_value) <= 0:
                messages.error(request, "Kunlar sonini musbat raqam qilib kiriting.")
            else:
                days = int(days_value)
                now = timezone.now()
                base_date = subscription.expires_at if subscription and subscription.expires_at and subscription.expires_at > now else now
                subscription, _ = GroupSubscription.objects.get_or_create(chat_id=chat.chat_id)
                subscription.expires_at = base_date + timedelta(days=days)
                subscription.save(update_fields=['expires_at', 'updated_at'])
                messages.success(request, f"Obunaga {days} kun qo'shildi.")

        elif action == 'cancel':
            if subscription:
                subscription.expires_at = None
                subscription.save(update_fields=['expires_at', 'updated_at'])
            messages.success(request, "Obuna bekor qilindi.")

        return redirect('chat_detail', chat_id=chat.id)

    now = timezone.now()
    expires_at = subscription.expires_at if subscription else None
    subscription_is_active = bool(expires_at and expires_at > now)
    subscription_days_left = (expires_at - now).days if subscription_is_active else 0

    if subscription_is_active:
        subscription_status = 'Faol'
    elif expires_at:
        subscription_status = 'Tugagan'
    else:
        subscription_status = "Yo'q"

    return render(request, 'bot/chat_detail.html', {
        'chat': chat,
        'subscription': subscription,
        'subscription_status': subscription_status,
        'subscription_is_active': subscription_is_active,
        'subscription_days_left': subscription_days_left,
        'expires_date_value': expires_at.date().isoformat() if expires_at else '',
    })


def _find_owner_user(value):
    value = (value or '').strip()
    if not value:
        return None

    lookup = (
        Q(full_name__icontains=value) |
        Q(mention__icontains=value) |
        Q(user_id_text__icontains=value)
    )
    return User.objects.annotate(user_id_text=Cast('user_id', CharField())).filter(lookup).order_by('id').first()


def _find_owner_chat(value):
    value = (value or '').strip()
    if not value:
        return None

    lookup = Q(title__icontains=value) | Q(chat_id_text__icontains=value)
    return Chat.objects.annotate(chat_id_text=Cast('chat_id', CharField())).filter(lookup).order_by('id').first()


@login_required
def group_owner_user_suggestions(request):
    query = request.GET.get('q', '').strip()
    users = User.objects.all()

    if query:
        users = users.annotate(user_id_text=Cast('user_id', CharField()))
        lookup = (
            Q(full_name__icontains=query) |
            Q(mention__icontains=query) |
            Q(user_id_text__icontains=query)
        )
        users = users.filter(lookup)

    items = []
    for user in users.order_by('-id')[:6]:
        telegram_id = str(user.user_id)
        label = user.full_name or telegram_id
        meta = f"Telegram ID: {telegram_id}"
        items.append({
            'value': str(user.user_id),
            'title': label,
            'meta': meta,
        })
    return JsonResponse({'items': items})


@login_required
def group_owner_chat_suggestions(request):
    query = request.GET.get('q', '').strip()
    chats = Chat.objects.all()

    if query:
        chats = chats.annotate(chat_id_text=Cast('chat_id', CharField()))
        lookup = Q(title__icontains=query) | Q(chat_id_text__icontains=query)
        chats = chats.filter(lookup)

    items = []
    for chat in chats.order_by('-created_at')[:6]:
        telegram_id = str(chat.chat_id)
        items.append({
            'value': telegram_id,
            'title': chat.title or telegram_id,
            'meta': f"Telegram ID: {telegram_id}",
        })
    return JsonResponse({'items': items})


@login_required
def group_owners_list(request):
    query = request.GET.get('q', '').strip()
    status = request.GET.get('status', '')
    owners = GroupOwner.objects.select_related('user', 'chat').order_by('-created_at')

    if query:
        owners = owners.filter(
            Q(login__icontains=query) |
            Q(user__full_name__icontains=query) |
            Q(user__mention__icontains=query) |
            Q(user__user_id__icontains=query) |
            Q(chat__title__icontains=query) |
            Q(chat__chat_id__icontains=query)
        )
    if status == 'active':
        owners = owners.filter(is_active=True)
    elif status == 'inactive':
        owners = owners.filter(is_active=False)

    paginator = Paginator(owners, 40)
    owners = paginator.get_page(request.GET.get('page'))

    return render(request, 'bot/group_owners.html', {
        'owners': owners,
        'query': query,
        'status': status,
    })


@login_required
def group_owner_create(request):
    if request.method == 'POST':
        user_value = request.POST.get('user', '')
        chat_value = request.POST.get('chat', '')
        login = request.POST.get('login', '').strip()
        password = request.POST.get('password', '').strip()
        is_active = request.POST.get('is_active') == 'on'

        user = _find_owner_user(user_value)
        chat = _find_owner_chat(chat_value)

        if not user:
            messages.error(request, "Foydalanuvchi topilmadi. Telegram ID, @mention yoki ism bilan qayta kiriting.")
        elif not chat:
            messages.error(request, "Guruh topilmadi. Chat ID yoki guruh nomi bilan qayta kiriting.")
        elif not login:
            messages.error(request, "Login kiritish kerak.")
        elif not password:
            messages.error(request, "Parol kiritish kerak.")
        elif GroupOwner.objects.filter(login=login).exists():
            messages.error(request, "Bu login band. Boshqa login kiriting.")
        elif GroupOwner.objects.filter(user=user, chat=chat).exists():
            messages.error(request, "Bu foydalanuvchi allaqachon shu guruhga owner qilib biriktirilgan.")
        else:
            owner = GroupOwner(user=user, chat=chat, login=login, is_active=is_active)
            owner.set_password(password)
            owner.save()
            messages.success(request, "Group owner yaratildi.")
            return redirect('group_owners')

    return render(request, 'bot/group_owner_form.html', {
        'owner': None,
        'form_action': 'create',
    })


@login_required
def group_owner_edit(request, owner_id):
    owner = get_object_or_404(GroupOwner.objects.select_related('user', 'chat'), id=owner_id)

    if request.method == 'POST':
        user_value = request.POST.get('user', '')
        chat_value = request.POST.get('chat', '')
        login = request.POST.get('login', '').strip()
        password = request.POST.get('password', '').strip()
        is_active = request.POST.get('is_active') == 'on'

        user = _find_owner_user(user_value)
        chat = _find_owner_chat(chat_value)

        if not user:
            messages.error(request, "Foydalanuvchi topilmadi. Telegram ID, @mention yoki ism bilan qayta kiriting.")
        elif not chat:
            messages.error(request, "Guruh topilmadi. Chat ID yoki guruh nomi bilan qayta kiriting.")
        elif not login:
            messages.error(request, "Login kiritish kerak.")
        elif GroupOwner.objects.exclude(id=owner.id).filter(login=login).exists():
            messages.error(request, "Bu login band. Boshqa login kiriting.")
        elif GroupOwner.objects.exclude(id=owner.id).filter(user=user, chat=chat).exists():
            messages.error(request, "Bu foydalanuvchi allaqachon shu guruhga owner qilib biriktirilgan.")
        else:
            owner.user = user
            owner.chat = chat
            owner.login = login
            owner.is_active = is_active
            if password:
                owner.set_password(password)
            owner.save()
            messages.success(request, "Group owner yangilandi.")
            return redirect('group_owners')

    return render(request, 'bot/group_owner_form.html', {
        'owner': owner,
        'form_action': 'edit',
    })


@login_required
def group_owner_toggle(request, owner_id):
    if request.method == 'POST':
        owner = get_object_or_404(GroupOwner, id=owner_id)
        owner.is_active = not owner.is_active
        owner.save(update_fields=['is_active', 'updated_at'])
        messages.success(request, f"{owner.login} {'aktiv qilindi' if owner.is_active else 'inactive qilindi'}.")
    return redirect('group_owners')


@login_required
def active_games(request):
    """1-bosqich: faol o'yini bor guruhlar ro'yxati"""
    sort = request.GET.get('sort', '-players')

    chat_ids = Game.objects.filter(is_active=True).values_list('chat_id', flat=True).distinct()
    chats = Chat.objects.filter(id__in=chat_ids).annotate(
        active_count=Count('games', filter=Q(games__is_active=True)),
        total_players=Count('games__players', filter=Q(games__is_active=True)),
    )

    sort_map = {
        'players': 'total_players',
        '-players': '-total_players',
        'games': 'active_count',
        '-games': '-active_count',
        'name': 'title',
        '-name': '-title',
    }
    order_by = sort_map.get(sort, '-total_players')
    chats = chats.order_by(order_by)

    total_games = Game.objects.filter(is_active=True).count()

    paginator = Paginator(chats, 30)
    page = request.GET.get('page')
    chats = paginator.get_page(page)

    return render(request, 'bot/active_games.html', {
        'chats': chats,
        'total_games': total_games,
        'sort': sort,
    })


@login_required
def active_games_chat(request, chat_id):
    """2-bosqich: guruhdagi faol o'yinlar tafsiloti bilan"""
    chat = get_object_or_404(Chat, id=chat_id)
    games = Game.objects.filter(chat=chat, is_active=True).select_related('creator').order_by('-created_at')

    games_data = []
    for game in games:
        current_phase = game.phases.order_by('-number').first()
        players = game.players.select_related('user').order_by('-is_alive', 'role')
        games_data.append({
            'game': game,
            'current_phase': current_phase,
            'players': players,
            'alive_count': players.filter(is_alive=True).count(),
            'dead_count': players.filter(is_alive=False).count(),
        })

    return render(request, 'bot/active_games_chat.html', {
        'chat': chat,
        'games_data': games_data,
    })


@login_required
def active_game_detail(request, game_id):
    """3-bosqich: o'yin tafsiloti — o'yinchilar"""
    game = get_object_or_404(Game.objects.select_related('chat', 'creator'), id=game_id)
    current_phase = game.phases.order_by('-number').first()
    players = game.players.select_related('user').order_by('-is_alive', 'role')

    return render(request, 'bot/active_game_detail.html', {
        'game': game,
        'current_phase': current_phase,
        'players': players,
        'alive_count': players.filter(is_alive=True).count(),
        'dead_count': players.filter(is_alive=False).count(),
    })


def _sales_stats(period_start):
    """Berilgan sanadan boshlab savdo statistikasini qaytaradi."""
    qs = TransferPrice.objects.filter(transfer__created_at__gte=period_start)
    agg = qs.aggregate(total=Sum('price'), count=Count('id'))
    return {
        'total': agg['total'] or 0,
        'count': agg['count'] or 0,
    }


@login_required
def sales_analytics(request):
    """Savdo analitikasi: haftalik, oylik, yillik hisobotlar."""
    now = timezone.now()
    week_start = now - timedelta(days=now.weekday())
    week_start = week_start.replace(hour=0, minute=0, second=0, microsecond=0)
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    year_start = now.replace(month=1, day=1, hour=0, minute=0, second=0, microsecond=0)

    # Stars statistikasi
    stars_week = DiamondBuyStars.objects.filter(created_at__gte=week_start).aggregate(
        total_stars=Sum('stars'), total_diamonds=Sum('amount'), count=Count('id')
    )
    stars_month = DiamondBuyStars.objects.filter(created_at__gte=month_start).aggregate(
        total_stars=Sum('stars'), total_diamonds=Sum('amount'), count=Count('id')
    )
    stars_year = DiamondBuyStars.objects.filter(created_at__gte=year_start).aggregate(
        total_stars=Sum('stars'), total_diamonds=Sum('amount'), count=Count('id')
    )

    # So'nggi savdolar listi (narxi bor transferlar)
    tab = request.GET.get('tab', 'sales')
    page_num = request.GET.get('page')

    if tab == 'stars':
        items = DiamondBuyStars.objects.order_by('-created_at')
        paginator = Paginator(items, 50)
        items = paginator.get_page(page_num)
    else:
        chat_title_sq = Chat.objects.filter(chat_id=OuterRef('transfer__chat_id')).values('title')[:1]
        items = TransferPrice.objects.select_related(
            'transfer', 'transfer__from_user', 'transfer__to_user'
        ).annotate(chat_title=Subquery(chat_title_sq)).order_by('-transfer__created_at')
        paginator = Paginator(items, 50)
        items = paginator.get_page(page_num)

    context = {
        'week': _sales_stats(week_start),
        'month': _sales_stats(month_start),
        'year': _sales_stats(year_start),
        'stars_week': stars_week,
        'stars_month': stars_month,
        'stars_year': stars_year,
        'items': items,
        'tab': tab,
    }
    return render(request, 'bot/sales.html', context)


@login_required
def edit_transfer_price(request, price_id):
    """Keshlanagan narxni qo'lda tahrirlash."""
    tp = get_object_or_404(TransferPrice, id=price_id)
    if request.method == 'POST':
        new_price = request.POST.get('price', '').replace(' ', '').replace(',', '')
        if new_price.isdigit() and int(new_price) > 0:
            tp.price = int(new_price)
            tp.is_manual = True
            tp.save()
            messages.success(request, f"Narx {tp.price:,} so'mga o'zgartirildi.")
        else:
            messages.error(request, "Noto'g'ri narx kiritildi.")
    return redirect('sales')


@login_required
def cancel_transfer_price(request, price_id):
    """Savdoni bekor qilish — narxni 0 ga tushiradi."""
    tp = get_object_or_404(TransferPrice, id=price_id)
    if request.method == 'POST':
        tp.price = 0
        tp.is_manual = True
        tp.save()
        messages.success(request, "Savdo bekor qilindi.")
    return redirect('sales')


@login_required
def crocodile_panel(request):
    _require_feature('SHOW_CROCODILE')
    tab = request.GET.get('tab', 'games')
    query = request.GET.get('q', '').strip()
    status = request.GET.get('status', '')

    stats = [
        _stat_item("Profillar", CrocodileProfile.objects.count(), "bi-person-check", "#71bafa"),
        _stat_item("So'zlar", CrocodileWord.objects.count(), "bi-chat-quote", "#4dbe68"),
        _stat_item("Chatlar", CrocodileChat.objects.count(), "bi-chat-dots", "#f5a623"),
        _stat_item("O'yinlar", CrocodileGame.objects.count(), "bi-play-circle", "#ff7b7b"),
    ]
    context = {'tab': tab, 'query': query, 'status': status, 'stats': stats}

    if tab == 'profiles':
        items = CrocodileProfile.objects.select_related('user').order_by('-rating', '-points')
        if query:
            items = items.filter(
                Q(user__full_name__icontains=query) |
                Q(user__mention__icontains=query) |
                Q(user__user_id__icontains=query)
            )
    elif tab == 'words':
        items = CrocodileWord.objects.order_by('-is_active', 'text')
        if status == 'active':
            items = items.filter(is_active=True)
        elif status == 'inactive':
            items = items.filter(is_active=False)
        if query:
            items = items.filter(
                Q(text__icontains=query) |
                Q(category__icontains=query) |
                Q(language__icontains=query)
            )
    elif tab == 'chats':
        items = CrocodileChat.objects.order_by('-updated_at')
        if status == 'active':
            items = items.filter(is_active=True)
        elif status == 'inactive':
            items = items.filter(is_active=False)
        if query:
            items = items.filter(
                Q(title__icontains=query) |
                Q(username__icontains=query) |
                Q(chat_id__icontains=query)
            )
    elif tab == 'rounds':
        items = CrocodileRound.objects.select_related(
            'game', 'word', 'explainer', 'winner'
        ).order_by('-started_at')
        if status:
            items = items.filter(status=status)
        if query:
            items = items.filter(
                Q(word__text__icontains=query) |
                Q(explainer__full_name__icontains=query) |
                Q(winner__full_name__icontains=query)
            )
    elif tab == 'guesses':
        items = CrocodileGuess.objects.select_related('round', 'user').order_by('-created_at')
        if status == 'correct':
            items = items.filter(is_correct=True)
        elif status == 'wrong':
            items = items.filter(is_correct=False)
        if query:
            items = items.filter(
                Q(text__icontains=query) |
                Q(user__full_name__icontains=query) |
                Q(user__mention__icontains=query)
            )
    elif tab == 'scores':
        items = CrocodileScore.objects.select_related('game', 'user').order_by('-points', '-correct_answers')
        if query:
            items = items.filter(
                Q(user__full_name__icontains=query) |
                Q(user__mention__icontains=query) |
                Q(user__user_id__icontains=query)
            )
    else:
        tab = 'games'
        items = CrocodileGame.objects.select_related(
            'starter', 'current_explainer', 'current_word', 'last_correct_user'
        ).order_by('-created_at')
        if status:
            items = items.filter(status=status)
        if query:
            items = items.filter(
                Q(starter__full_name__icontains=query) |
                Q(current_explainer__full_name__icontains=query) |
                Q(current_word__text__icontains=query) |
                Q(chat_id__icontains=query)
            )
        context['tab'] = tab
        context['statuses'] = CrocodileGame.objects.values_list(
            'status', flat=True
        ).distinct().order_by('status')

    context['items'] = _page(request, items)
    if tab == 'guesses':
        week_start = get_week_start()
        context['week_start'] = week_start
        context['old_guesses_count'] = CrocodileGuess.objects.filter(
            created_at__lt=week_start,
        ).count()
    return render(request, 'bot/crocodile.html', context)


@login_required
@require_POST
def crocodile_guesses_cleanup(request):
    _require_feature('SHOW_CROCODILE')
    count, week_start = cleanup_old_crocodile_guesses()
    if count:
        messages.success(
            request,
            f'{count} ta eski javob o\'chirildi '
            f'({week_start.strftime("%d.%m.%Y")} dan oldin).',
        )
    else:
        messages.info(request, 'Shu haftadan oldingi javoblar topilmadi.')

    query = request.POST.get('q', '').strip()
    status = request.POST.get('status', '').strip()
    url = f"{redirect('crocodile').url}?tab=guesses"
    if status:
        url += f'&status={status}'
    if query:
        url += f'&q={query}'
    return redirect(url)


# Krokodil admin management
@login_required
def krok_admins_list(request):
    _require_feature('SHOW_CROCODILE')
    from krok.models import KrokAdminUser, KrokAdminLog
    from django.db.models import Max

    week_start = get_week_start()

    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')
        if username and password:
            try:
                admin = KrokAdminUser(username=username)
                admin.set_password(password)
                admin.save()
                messages.success(request, f'"{username}" admini yaratildi.')
            except Exception:
                messages.error(request, f'"{username}" username allaqachon mavjud.')
        return redirect('krok_admins')

    query = request.GET.get('q', '').strip()
    admins = KrokAdminUser.objects.annotate(
        total_actions=Count('logs'),
        last_activity=Max('logs__created_at'),
    ).order_by('-created_at')
    if query:
        admins = admins.filter(username__icontains=query)

    paginator = Paginator(admins, 20)
    admins_page = paginator.get_page(request.GET.get('page'))

    today = timezone.now().date()
    total = KrokAdminUser.objects.count()
    active_count = KrokAdminUser.objects.filter(is_active=True).count()
    today_actions = KrokAdminLog.objects.filter(created_at__date=today).count()
    total_logs = KrokAdminLog.objects.count()
    week_active_count = KrokAdminUser.objects.filter(
        logs__created_at__gte=week_start,
    ).distinct().count()

    return render(request, 'bot/krok_admins.html', {
        'admins': admins_page,
        'query': query,
        'total': total,
        'active_count': active_count,
        'today_actions': today_actions,
        'total_logs': total_logs,
        'week_start': week_start,
        'week_active_count': week_active_count,
    })


@login_required
@require_POST
def krok_admin_edit(request, pk):
    _require_feature('SHOW_CROCODILE')
    from krok.models import KrokAdminUser
    admin = get_object_or_404(KrokAdminUser, pk=pk)
    username = request.POST.get('username', '').strip()
    password = request.POST.get('password', '')
    is_active = request.POST.get('is_active') == 'on'
    if username:
        try:
            admin.username = username
            if password:
                admin.set_password(password)
            admin.is_active = is_active
            admin.save()
            messages.success(request, f'"{username}" admini yangilandi.')
        except Exception:
            messages.error(request, f'"{username}" username allaqachon mavjud.')
    return redirect('krok_admins')


@login_required
@require_POST
def krok_admin_delete(request, pk):
    _require_feature('SHOW_CROCODILE')
    from krok.models import KrokAdminUser
    admin = get_object_or_404(KrokAdminUser, pk=pk)
    name = admin.username
    admin.delete()
    messages.success(request, f'"{name}" admini o\'chirildi.')
    return redirect('krok_admins')


@login_required
def krok_admin_detail(request, pk):
    _require_feature('SHOW_CROCODILE')
    from krok.models import KrokAdminUser, KrokAdminLog
    krok_admin = get_object_or_404(KrokAdminUser, pk=pk)
    action_filter = request.GET.get('action', '')

    logs = KrokAdminLog.objects.filter(admin=krok_admin)
    if action_filter:
        logs = logs.filter(action=action_filter)

    paginator = Paginator(logs, 50)
    logs_page = paginator.get_page(request.GET.get('page'))

    total_actions = KrokAdminLog.objects.filter(admin=krok_admin).count()
    week_start = get_week_start()
    last_activity = (
        KrokAdminLog.objects.filter(admin=krok_admin)
        .order_by('-created_at')
        .values_list('created_at', flat=True)
        .first()
    )
    last_action = (
        KrokAdminLog.objects.filter(admin=krok_admin)
        .order_by('-created_at')
        .values_list('action', flat=True)
        .first()
    )
    action_types = (
        KrokAdminLog.objects.filter(admin=krok_admin)
        .values_list('action', flat=True)
        .distinct()
        .order_by('action')
    )

    ACTION_LABELS = {
        'login': 'Kirish',
        'logout': 'Chiqish',
        'create_category': 'Kategoriya qo\'shdi',
        'edit_category': 'Kategoriya tahrirladi',
        'delete_category': 'Kategoriya o\'chirdi',
        'create_word': 'So\'z qo\'shdi',
        'edit_word': 'So\'z tahrirladi',
        'delete_word': 'So\'z o\'chirdi',
    }

    return render(request, 'bot/krok_admin_detail.html', {
        'krok_admin': krok_admin,
        'logs': logs_page,
        'action_filter': action_filter,
        'action_types': [(a, ACTION_LABELS.get(a, a)) for a in action_types],
        'total_actions': total_actions,
        'action_labels': ACTION_LABELS,
        'week_start': week_start,
        'last_activity': last_activity,
        'last_action': last_action,
        'last_action_label': ACTION_LABELS.get(last_action, last_action) if last_action else '',
        'is_active_this_week': bool(last_activity and last_activity >= week_start),
    })


@login_required
@require_POST
def crocodile_word_delete(request, word_id):
    _require_feature('SHOW_CROCODILE')
    word = get_object_or_404(CrocodileWord, pk=word_id)
    word_text = word.text
    word.delete()
    messages.success(request, f'"{word_text}" so\'zi o\'chirildi.')

    query = request.POST.get('q', '').strip()
    status = request.POST.get('status', '').strip()
    url = f"{request.POST.get('next') or ''}".strip()
    if url and not url_has_allowed_host_and_scheme(url, allowed_hosts={request.get_host()}):
        url = ''
    if not url:
        url = f"{redirect('crocodile').url}?tab=words"
        if status:
            url += f"&status={status}"
        if query:
            url += f"&q={query}"
    return redirect(url)


_CAMPAIGN_ALPHABET = "abcdefghijkmnopqrstuvwxyz23456789"


def _campaign_code():
    return "".join(secrets.choice(_CAMPAIGN_ALPHABET) for _ in range(8))


@login_required
def referrals_list(request):
    if request.method == "POST":
        name = re.sub(r"\s+", " ", (request.POST.get("name") or "").strip())
        if not name or len(name) > 80:
            messages.error(request, "Referal nomi 1 dan 80 belgigacha bo'lsin.")
            return redirect(f"{reverse('referrals')}?add=1")
        created = None
        for _ in range(5):
            try:
                created = CampaignLink.objects.create(name=name, code=_campaign_code())
                break
            except IntegrityError:
                continue
        if created is None:
            messages.error(request, "Referal kodi yaratilmadi. Qayta urinib ko'ring.")
            return redirect(f"{reverse('referrals')}?add=1")
        messages.success(request, "Referal havola yaratildi.")
        return redirect("referrals")

    links = CampaignLink.objects.annotate(invited=Count("visits")).order_by("-created_at")
    page = Paginator(links, 20).get_page(request.GET.get("page"))
    for item in page.object_list:
        item.invite_url = f"{settings.BOT_URL}?start=camp_{item.code}"
    return render(request, "bot/referrals.html", {
        "links": page,
        "open_add": request.GET.get("add") == "1",
    })
