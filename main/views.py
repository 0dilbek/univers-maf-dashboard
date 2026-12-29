from datetime import timedelta, timezone as dt_timezone
from pathlib import Path

from django.conf import settings
from django.core.cache import cache
from django.core.paginator import Paginator
from django.db import DatabaseError, connection
from django.db.models import Case, Count, F, IntegerField, OuterRef, Q, Subquery, Sum, When
from django.db.models.functions import Coalesce, TruncDate, TruncHour
from django.http import FileResponse, HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from bot.models import (
    BlockedUser,
    Chat,
    CommandPermissionsChat,
    Game,
    GamePlayer,
    GameModeSet,
    GameSetListRoles,
    GroupBalance,
    Geroy,
    GroupIncome,
    GroupSubscription,
    Para,
    PlayersGameBall,
    Profile,
    SubscriptionConfig,
    Transfer,
    User,
    VipUser,
    WalletEntry,
    ActiveRole,
    XCoinWallet,
)
from .models import GroupOwner, GroupStatsLink, UserProfileLink
from .you_page import (
    CHIP_FLOWS,
    EXPENSE_FLOWS,
    FLOWS,
    INCOME_FLOWS,
    PERIODS,
    TASHKENT,
    amount_text,
    chart_slots,
    format_when,
    line_chart,
    money,
    share_pie,
    narrow,
    period_start,
    presence,
    series_from_rows,
    vip_label,
)


ROLE_NAMES = [
    "🤵🏻 Don", "🤵🏼 Mafia", "🔪 Manyak", "🕵🏼 Komissar", "👨🏼‍⚕️️ Doktor",
    "👮🏼 Serjant", "🧙‍♂️ Daydi", "💃 Mashuqa", "👨🏼‍💼 Advokat", "🧌 Suidsid",
    "🥷 убийца", "💣 Kamikaze", "🤹🏻 Aferist", "☠️  Minior", "🤵🏻‍♀️ Donning xotini",
    "🧟 Zombi", "👨‍🔬 Kimyogar", "👨🏻‍🦲 Tentak", "🦎 Buqalamun", "🎁 Sotuvchi",
    "🔮 Muxlis", "🤞🏼 Omadli", "💰 Rais", "🧙 Sehrgar", "👨🏻‍🎤 Mergan",
    "🎖 Janob", "🐑 Qo'y",
]
BASE_ROLES = {"🤵🏻 Don", "🤵🏼 Mafia", "🕵🏼 Komissar", "👨🏼 Tinch axoli", "🧟 Zombi", "👨🏼‍⚕️️ Doktor"}
OPTIONAL_ROLES = [role for role in ROLE_NAMES if role not in BASE_ROLES]
GAME_MODES = [
    "classic", "baku", "bloody", "bloody mega",
    "zombie x classic 1", "zombie x baku 1", "zombie x bloody 1",
    "para x classic", "para x baku", "para x bloody",
]
COMMAND_OPTIONS = ["admin", "member", "ega"]
COMMAND_LABELS = {
    "start": "Start",
    "stop": "Stop",
    "game": "Game",
    "top1": "Top 1",
    "top7": "Top 7",
    "top30": "Top 30",
}


def _active_owner_from_session(request):
    owner_id = request.session.get('group_owner_id')
    if not owner_id:
        return None
    return GroupOwner.objects.filter(id=owner_id, is_active=True).select_related('chat', 'user').first()


def index(request):
    return render(request, 'main/index.html')


def owner_login(request):
    owner = _active_owner_from_session(request)
    if owner:
        return redirect('owner_dashboard')

    error = ""
    if request.method == 'POST':
        login = (request.POST.get('login') or '').strip()
        password = request.POST.get('password') or ''
        owner = GroupOwner.objects.filter(login=login, is_active=True).select_related('chat', 'user').first()
        if owner and owner.check_password(password):
            request.session['group_owner_id'] = owner.id
            return redirect('owner_dashboard')
        error = "Login yoki parol noto'g'ri."

    return render(request, 'main/owner_login.html', {'error': error})


def generate_group_link(request):
    chat_id = request.GET.get('chat_id')
    if not chat_id:
        return JsonResponse({'error': 'chat_id is required'}, status=400)

    chat = Chat.objects.filter(chat_id=chat_id).first()
    if not chat:
        return JsonResponse({'error': 'Chat not found'}, status=404)

    now = timezone.now()
    link = GroupStatsLink.objects.filter(chat=chat, expires_at__gt=now).order_by('-expires_at').first()
    if not link:
        link = GroupStatsLink.objects.create(chat=chat, expires_at=now + timedelta(days=1))

    url = request.build_absolute_uri(f'/group/{link.token}/')
    return JsonResponse({'url': url, 'expires_at': link.expires_at.isoformat()})


def generate_user_profile_link(request):
    user_id = request.GET.get('user_id')
    if not user_id:
        return JsonResponse({'error': 'user_id is required'}, status=400)

    user = User.objects.filter(user_id=user_id).first()
    if not user:
        return JsonResponse({'error': 'User not found'}, status=404)

    now = timezone.now()
    link = UserProfileLink.objects.filter(user=user, expires_at__gt=now).order_by('-expires_at').first()
    if not link:
        link = UserProfileLink.objects.create(user=user, expires_at=now + timedelta(days=1))

    url = request.build_absolute_uri(f'/profile/{link.token}/')
    you_url = request.build_absolute_uri(f'/you/{link.token}/')
    return JsonResponse({'url': url, 'you_url': you_url, 'expires_at': link.expires_at.isoformat()})


def _period_start(period):
    now = timezone.now()
    if period == 'day':
        return now.replace(hour=0, minute=0, second=0, microsecond=0)
    if period == 'week':
        start = now - timedelta(days=now.weekday())
        return start.replace(hour=0, minute=0, second=0, microsecond=0)
    return now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)


def _players_score_queryset(players_qs):
    game_player_qs = GamePlayer.objects.filter(game_id=OuterRef('game_id'))
    total_players = Subquery(game_player_qs.values('game_id').annotate(c=Count('id')).values('c')[:1])
    winners_count = Subquery(
        game_player_qs.filter(win=True).values('game_id').annotate(c=Count('id')).values('c')[:1]
    )
    extra_ball = Subquery(PlayersGameBall.objects.filter(player_id=OuterRef('id')).values('ball')[:1])

    return players_qs.annotate(
        game_total=Coalesce(total_players, 0),
        game_winners=Coalesce(winners_count, 0),
        extra=Coalesce(extra_ball, 0),
    ).annotate(
        delta=Case(
            When(win=True, then=2 * F('game_total') - F('game_winners')),
            default=-F('game_winners'),
            output_field=IntegerField(),
        ) + F('extra')
    )


def _render_group_dashboard(request, chat, owner_access=False):
    section = request.GET.get('section', 'overview')
    if section not in {'overview', 'rating', 'transfers', 'settings'}:
        section = 'overview'
    if section == 'overview' or (not owner_access and section != 'settings'):
        section = 'settings'

    try:
        days = int(request.GET.get('days', 30))
    except (TypeError, ValueError):
        days = 30
    if days not in {1, 7, 30, 90}:
        days = 30

    if request.method == 'POST':
        action = request.POST.get('action')
        response = {'ok': False, 'action': action}
        try:
            if action == 'set_mode':
                mode = request.POST.get('mode')
                if mode in GAME_MODES:
                    mode_set, _ = GameModeSet.objects.get_or_create(chat_id=chat.chat_id)
                    mode_set.mode_name = mode
                    mode_set.save(update_fields=['mode_name'])
                    response.update({'ok': True, 'mode': mode})
            elif action == 'set_command':
                command = request.POST.get('command')
                permission = request.POST.get('permission')
                if command in COMMAND_LABELS and permission in COMMAND_OPTIONS:
                    perms, _ = CommandPermissionsChat.objects.get_or_create(
                        chat_id=chat.chat_id,
                        defaults={
                            'game_cmd': 'admin',
                            'start_cmd': 'admin',
                            'stop_cmd': 'admin',
                            'top1_cmd': 'admin',
                            'top7_cmd': 'admin',
                            'top30_cmd': 'admin',
                            'gtop1_cmd': 'admin',
                            'gtop7_cmd': 'admin',
                            'gtop30_cmd': 'admin',
                        },
                    )
                    setattr(perms, f'{command}_cmd', permission)
                    perms.save(update_fields=[f'{command}_cmd'])
                    response.update({'ok': True, 'command': command, 'permission': permission})
            elif action == 'set_role':
                role = request.POST.get('role')
                enabled = request.POST.get('enabled') == '1'
                if role in OPTIONAL_ROLES:
                    role_set, _ = GameSetListRoles.objects.get_or_create(chat_id=chat.chat_id)
                    banned = set(role_set.get_blacklist())
                    if enabled:
                        banned.discard(role)
                    else:
                        banned.add(role)
                    role_set.blacklist = ",".join(sorted(banned))
                    role_set.save(update_fields=['blacklist'])
                    response.update({'ok': True, 'role': role, 'enabled': enabled})
            cache.delete(f'group_settings_{chat.chat_id}')
        except Exception:
            response.update({'ok': False})
        if request.headers.get('x-requested-with') == 'XMLHttpRequest':
            return JsonResponse(response, status=200 if response['ok'] else 400)

    now = timezone.now()
    if days == 1:
        start_date = now.replace(hour=0, minute=0, second=0, microsecond=0)
        stats_period_label = "Bugun"
    elif days == 7:
        start_date = (now - timedelta(days=now.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
        stats_period_label = "Hafta"
    elif days == 30:
        start_date = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        stats_period_label = "Oy"
    else:
        start_date = now - timedelta(days=90)
        stats_period_label = "So'nggi 90 kun"
    stats = {'games_count': 0, 'participants_count': 0, 'total_diamond': 0}

    top_players_page = Paginator([], 20).get_page(1)
    if section == 'rating':
        cache_key = f'group_rating_{chat.chat_id}_{days}'
        top_players = cache.get(cache_key)
        if top_players is None:
            try:
                players_period = GamePlayer.objects.filter(
                    game__chat=chat,
                    game__created_at__gte=start_date,
                ).select_related('user')
                top_winners = players_period.values('user_id', 'user__full_name', 'user__mention').annotate(
                    total_score=Coalesce(Sum('ball'), 0),
                    games_count=Count('game', distinct=True),
                ).order_by('-total_score')[:200]

                top_players = [
                    {
                        'user_id': entry['user_id'],
                        'user': {'full_name': entry['user__full_name'], 'mention': entry['user__mention']},
                        'score': entry['total_score'],
                        'games_count': entry['games_count'],
                    }
                    for entry in top_winners
                ]
            except Exception:
                top_players = []
            cache.set(cache_key, top_players, 900)

        top_players_page = Paginator(top_players, 20).get_page(request.GET.get('top_page'))
        for index, player in enumerate(top_players_page.object_list, start=top_players_page.start_index()):
            player['rank'] = index

    transfer_history_page = Paginator([], 20).get_page(1)
    transfer_history = []
    if section == 'transfers':
        try:
            transfers_qs = Transfer.objects.filter(
                chat_id=chat.chat_id,
                created_at__gte=start_date,
            ).select_related('from_user', 'to_user').order_by('-created_at')
            transfer_history_page = Paginator(transfers_qs, 20).get_page(request.GET.get('transfers_page'))
            recent_transfers = list(transfer_history_page)
        except Exception:
            recent_transfers = []
            transfer_history_page = Paginator([], 20).get_page(1)

        for transfer in recent_transfers:
            transfer_history.append({
                'from_user': transfer.from_user.full_name or transfer.from_user.mention,
                'to_user': transfer.to_user.full_name or transfer.to_user.mention,
                'amount': transfer.amount,
                'type': transfer.type,
                'created_at': transfer.created_at,
            })

    try:
        group_balance = GroupBalance.objects.filter(chat_id=chat.chat_id).first()
        subscription = GroupSubscription.objects.filter(chat_id=chat.chat_id).first()
        subscription_config = SubscriptionConfig.objects.order_by('id').first()
    except Exception:
        group_balance = None
        subscription = None
        subscription_config = None

    now = timezone.now()
    balance_amount = group_balance.balance if group_balance else 0
    subscription_expires_at = subscription.expires_at if subscription else None
    if subscription_expires_at and timezone.is_naive(subscription_expires_at):
        subscription_expires_at = timezone.make_aware(subscription_expires_at, dt_timezone.utc)
    subscription_is_active = bool(subscription_expires_at and subscription_expires_at > now)
    subscription_days_left = (subscription_expires_at - now).days if subscription_is_active else 0
    if subscription_is_active:
        subscription_status = 'Faol'
    elif subscription_expires_at:
        subscription_status = 'Tugagan'
    else:
        subscription_status = "Yo'q"

    settings_cache_key = f'group_settings_{chat.chat_id}'
    settings_data = cache.get(settings_cache_key)
    if not settings_data:
        try:
            mode_set = GameModeSet.objects.filter(chat_id=chat.chat_id).first()
            role_set = GameSetListRoles.objects.filter(chat_id=chat.chat_id).first()
            command_perms = CommandPermissionsChat.objects.filter(chat_id=chat.chat_id).first()
            banned_roles = set(role_set.get_blacklist()) if role_set else set()
            settings_data = {
                'mode': mode_set.mode_name if mode_set else 'baku',
                'roles': [
                    {'name': role, 'enabled': role not in banned_roles}
                    for role in OPTIONAL_ROLES
                ],
                'commands': [
                    {
                        'key': key,
                        'label': label,
                        'permission': getattr(command_perms, f'{key}_cmd', 'admin') if command_perms else 'admin',
                    }
                    for key, label in COMMAND_LABELS.items()
                ],
            }
        except Exception:
            settings_data = {
                'mode': 'baku',
                'roles': [{'name': role, 'enabled': True} for role in OPTIONAL_ROLES],
                'commands': [{'key': key, 'label': label, 'permission': 'admin'} for key, label in COMMAND_LABELS.items()],
            }
        cache.set(settings_cache_key, settings_data, 300)

    return render(request, 'main/group_stats.html', {
        'chat': chat,
        'stats': stats,
        'top_players': top_players_page,
        'transfer_history': transfer_history,
        'transfer_history_page': transfer_history_page,
        'stats_period_label': stats_period_label,
        'section': section,
        'days': days,
        'game_modes': GAME_MODES,
        'command_options': COMMAND_OPTIONS,
        'settings_data': settings_data,
        'owner_access': owner_access,
        'group_account': {
            'balance': balance_amount,
            'subscription_status': subscription_status,
            'subscription_is_active': subscription_is_active,
            'subscription_expires_at': subscription_expires_at,
            'subscription_days_left': subscription_days_left,
            'subscription_price': subscription_config.price if subscription_config else 80,
            'subscription_duration_days': subscription_config.duration_days if subscription_config else 30,
        },
    })


def group_stats(request, token):
    link = get_object_or_404(GroupStatsLink, token=token)
    if link.is_expired():
        return render(request, 'main/expired.html', {'subject': link.chat}, status=403)

    return _render_group_dashboard(request, link.chat, owner_access=False)


def owner_dashboard(request):
    owner = _active_owner_from_session(request)
    if not owner:
        return redirect('owner_login')
    return _render_group_dashboard(request, owner.chat, owner_access=True)


def owner_logout(request):
    request.session.pop('group_owner_id', None)
    return redirect('owner_login')


def user_profile(request, token):
    link = get_object_or_404(UserProfileLink, token=token)
    if link.is_expired():
        return render(request, 'main/expired.html', {'subject': link.user}, status=403)

    user = link.user
    profile = Profile.objects.filter(user=user).first()
    xcoin_wallet = XCoinWallet.objects.filter(user=user).first()
    geroy = Geroy.objects.filter(user=user).first()
    active_roles = ActiveRole.objects.filter(profile=profile, is_active=True).order_by('-created_at') if profile else []
    is_vip = VipUser.objects.filter(user=user).exists()
    is_blocked = BlockedUser.objects.filter(user=user).exists()
    pairs = Para.objects.filter(Q(user1=user) | Q(user2=user)).select_related('user1', 'user2')[:10]
    transfers = Transfer.objects.filter(Q(from_user=user) | Q(to_user=user)).select_related(
        'from_user', 'to_user'
    ).order_by('-created_at')
    transfers_page = Paginator(transfers, 8).get_page(request.GET.get('transfers_page'))

    games_qs = GamePlayer.objects.filter(user=user).select_related('game', 'game__chat').order_by('-joined_at')
    games_page = Paginator(games_qs, 8).get_page(request.GET.get('games_page'))

    month_start = timezone.now().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    try:
        score = GamePlayer.objects.filter(user=user, game__created_at__gte=month_start).aggregate(
            total=Coalesce(Sum('ball'), 0)
        )['total'] or 0
    except DatabaseError:
        score = 0

    try:
        group_rows = list(GroupIncome.objects.filter(user_id=user.user_id).values('chat_id').annotate(
            total=Sum('amount')
        ).filter(total__gt=0).order_by('-total')[:80])
    except DatabaseError:
        group_rows = list(Transfer.objects.filter(
            Q(from_user=user) | Q(to_user=user),
            chat_id__isnull=False,
        ).values('chat_id').annotate(total=Count('id')).order_by('-total')[:80])

    chats_map = {chat.chat_id: chat for chat in Chat.objects.filter(chat_id__in=[row['chat_id'] for row in group_rows])}
    groups = [{'chat': chats_map.get(row['chat_id']), 'chat_id': row['chat_id'], 'total': row['total']} for row in group_rows]
    groups_page = Paginator(groups, 8).get_page(request.GET.get('groups_page'))

    return render(request, 'main/user_profile.html', {
        'user': user,
        'profile': profile,
        'xcoin_wallet': xcoin_wallet,
        'geroy': geroy,
        'active_roles': active_roles,
        'is_vip': is_vip,
        'is_blocked': is_blocked,
        'pairs': pairs,
        'transfers_page': transfers_page,
        'games_page': games_page,
        'score': score,
        'groups_page': groups_page,
    })


def _you_query(request, **changes):
    params = request.GET.copy()
    for key, value in changes.items():
        if value is None or value == "":
            params.pop(key, None)
        else:
            params[key] = str(value)
    if any(key in changes for key in ("flow", "period", "tab")):
        params.pop("page", None)
    encoded = params.urlencode()
    return f"?{encoded}" if encoded else request.path


def _account_name(user):
    try:
        with connection.cursor() as cursor:
            cursor.execute('SELECT username FROM "user" WHERE id = %s', [user.id])
            row = cursor.fetchone()
    except DatabaseError:
        return ""
    return (row[0] or "").strip() if row else ""


def _flow_row(request, key, grouped, selected):
    spec = FLOWS[key]
    diamond, dollar = narrow(grouped, spec)
    primary, secondary = amount_text(spec, diamond, dollar)
    return {
        "key": key,
        "title": spec["title"],
        "icon": spec["icon"],
        "primary": primary,
        "secondary": secondary,
        "unit": spec.get("currency") or "dollar",
        "active": selected == key,
        "href": _you_query(request, flow=key, tab=None),
    }


def you_profile(request, token):
    link = get_object_or_404(UserProfileLink, token=token)
    if link.is_expired():
        return render(request, "main/expired.html", {"subject": link.user}, status=403)

    user = link.user
    now = timezone.now()
    period = request.GET.get("period") or "all"
    if period not in {key for key, _ in PERIODS}:
        period = "all"
    tab = request.GET.get("tab") or "wallet"
    if tab not in {"wallet", "heroes", "shield", "stats"}:
        tab = "wallet"
    flow = request.GET.get("flow") or ""
    if flow not in FLOWS:
        flow = ""

    profile = None
    vip = None
    heroes = []
    try:
        profile = Profile.objects.filter(user=user).first()
    except DatabaseError:
        profile = None
    try:
        vip = VipUser.objects.filter(user=user).first()
    except DatabaseError:
        vip = None
    try:
        heroes = list(Geroy.objects.filter(user=user).order_by("-level", "name"))
    except DatabaseError:
        heroes = []

    start = period_start(period, now)
    grouped = []
    logs = None
    wallet_ready = True
    try:
        entries = WalletEntry.objects.filter(user_id=user.id)
        if start is not None:
            entries = entries.filter(created_at__gte=start)
        grouped = list(entries.values("currency", "direction", "kind").annotate(total=Sum("amount")))
        if flow:
            spec = FLOWS[flow]
            filtered = entries
            if spec.get("direction"):
                filtered = filtered.filter(direction=spec["direction"])
            if spec.get("currency"):
                filtered = filtered.filter(currency=spec["currency"])
            if spec.get("kinds"):
                filtered = filtered.filter(kind__in=list(spec["kinds"]))
            logs = Paginator(filtered.order_by("-created_at", "-id"), 15).get_page(request.GET.get("page"))
    except DatabaseError:
        wallet_ready = False
        grouped = []
        logs = None

    _, dollar_in = narrow(grouped, {"direction": "in", "currency": "dollar"})
    _, dollar_out = narrow(grouped, {"direction": "out", "currency": "dollar"})
    diamond_in, _ = narrow(grouped, {"direction": "in", "currency": "diamond"})
    diamond_out, _ = narrow(grouped, {"direction": "out", "currency": "diamond"})

    balance = profile.diamond if profile else 0
    dollars = profile.dollar if profile else 0
    himoya = profile.himoya if profile else 0
    voice = profile.osishdan_himoya if profile else 0
    hero_guard = profile.geroy_himoya if profile else 0
    shields = []
    if profile:
        shields = [
            {"name": "Himoya", "count": profile.himoya, "enabled": profile.on_himoya},
            {"name": "Hujjat", "count": profile.hujjat, "enabled": profile.on_hujjat},
            {"name": "Ovozdan himoya", "count": profile.osishdan_himoya, "enabled": profile.on_osishdan_himoya},
            {"name": "Qotildan himoya", "count": profile.qotildan_himoya, "enabled": profile.on_qotildan_himoya},
            {"name": "Geroydan himoya", "count": profile.geroy_himoya, "enabled": profile.on_geroy_himoya},
            {"name": "Dori himoyasi", "count": profile.doridan_himoya, "enabled": profile.on_doridan_himoya},
            {"name": "Slip himoya", "count": profile.slip_himoya, "enabled": profile.on_slip_himoya},
            {"name": "Maska", "count": profile.maska, "enabled": profile.on_maska},
            {"name": "Miltiq", "count": profile.miltiq, "enabled": profile.on_miltiq},
        ]

    log_rows = []
    if logs is not None:
        for entry in logs:
            log_rows.append({
                "title": entry.title,
                "direction": "Kirim" if entry.direction == "in" else "Chiqim",
                "incoming": entry.direction == "in",
                "amount": money(entry.amount),
                "currency": "Almaz" if entry.currency == "diamond" else "Bot puli",
                "balance": money(entry.balance_after),
                "when": format_when(entry.created_at),
            })

    page_number = request.GET.get("page") or "1"
    hero_page = Paginator(heroes, 8).get_page(page_number if tab == "heroes" else 1)
    shield_page = Paginator(shields, 8).get_page(page_number if tab == "shield" else 1)
    section_page = logs if flow else hero_page if tab == "heroes" else shield_page if tab == "shield" else None
    pie = share_pie(dollar_in, dollar_out) if wallet_ready else share_pie(0, 0)
    trend = line_chart(["00"], [0], [0], "hour")
    if tab == "stats" and wallet_ready:
        try:
            first_at = None
            if period == "all":
                first_at = WalletEntry.objects.filter(user_id=user.id, currency="dollar").order_by("created_at").values_list("created_at", flat=True).first()
            grain, slots, labels = chart_slots(period, now, first_at)
            line_qs = WalletEntry.objects.filter(user_id=user.id, currency="dollar")
            if start is not None:
                line_qs = line_qs.filter(created_at__gte=start)
            trunc = TruncHour if grain == "hour" else TruncDate
            bucket_rows = line_qs.annotate(bucket=trunc("created_at", tzinfo=TASHKENT)).values("bucket", "direction").annotate(total=Sum("amount"))
            income_series, expense_series = series_from_rows(slots, grain, bucket_rows)
            trend = line_chart(labels, income_series, expense_series, grain)
        except DatabaseError:
            trend = line_chart(["00"], [0], [0], "hour")

    return render(request, "main/you.html", {
        "user": user,
        "username": _account_name(user),
        "vip_text": vip_label(getattr(vip, "expires_at", None), getattr(vip, "created_at", None), now) if vip else None,
        "diamond": money(balance),
        "dollar": money(dollars),
        "himoya": f"{int(himoya)} ta",
        "hero_count": f"{len(heroes)} ta",
        "heroes": list(hero_page.object_list),
        "voice_guard": presence(voice),
        "hero_guard": presence(hero_guard),
        "income_rows": [_flow_row(request, key, grouped, flow) for key in INCOME_FLOWS],
        "expense_rows": [_flow_row(request, key, grouped, flow) for key in EXPENSE_FLOWS],
        "chips": [_flow_row(request, key, grouped, flow) for key in CHIP_FLOWS],
        "periods": [
            {"key": key, "label": label, "active": period == key, "href": _you_query(request, period=None if key == "all" else key)}
            for key, label in PERIODS
        ],
        "dollar_in": money(dollar_in),
        "dollar_out": money(dollar_out),
        "dollar_net": money(dollar_in - dollar_out),
        "dollar_net_negative": dollar_in - dollar_out < 0,
        "diamond_in": money(diamond_in),
        "diamond_out": money(diamond_out),
        "flow_title": FLOWS[flow]["title"] if flow else "",
        "logs": log_rows,
        "log_page": logs,
        "prev_href": _you_query(request, page=section_page.previous_page_number()) if section_page and section_page.has_previous() else "",
        "next_href": _you_query(request, page=section_page.next_page_number()) if section_page and section_page.has_next() else "",
        "page_number": section_page.number if section_page else 0,
        "page_count": section_page.paginator.num_pages if section_page else 0,
        "wallet_ready": wallet_ready,
        "tab": tab,
        "focused": tab != "wallet" or bool(flow),
        "home_href": _you_query(request, tab=None, flow=None, page=None),
        "shields": list(shield_page.object_list),
        "games_count": money(profile.games_count if profile else 0),
        "wins": money(profile.wins if profile else 0),
        "pie": pie,
        "period_label": dict(PERIODS)[period],
        "trend": trend,
        "tabs": [
            {"key": "wallet", "label": "Hamyon", "href": _you_query(request, tab=None, flow=None), "active": tab == "wallet" and not flow},
            {"key": "heroes", "label": "Geroylar", "href": _you_query(request, tab="heroes", flow=None), "active": tab == "heroes"},
            {"key": "shield", "label": "Himoya", "href": _you_query(request, tab="shield", flow=None), "active": tab == "shield"},
            {"key": "stats", "label": "Statistika", "href": _you_query(request, tab="stats", flow=None), "active": tab == "stats"},
        ],
        "bot_url": settings.BOT_URL,
        "token": link.token,
        "shield_href": _you_query(request, tab="shield", flow=None),
        "heroes_href": _you_query(request, tab="heroes", flow=None),
    })


def _avatar_path(telegram_id):
    return Path(settings.BASE_DIR) / "media" / "you_avatars" / f"{telegram_id}.jpg"


@csrf_exempt
def save_you_photo(request):
    if request.method != "POST":
        return JsonResponse({"error": "method"}, status=405)
    raw_id = request.POST.get("user_id") or ""
    photo = request.FILES.get("photo")
    if not raw_id.isdigit() or photo is None or photo.size > 2_000_000:
        return JsonResponse({"error": "bad"}, status=400)
    head = photo.read(3)
    photo.seek(0)
    if head != b"\xff\xd8\xff":
        return JsonResponse({"error": "bad"}, status=400)
    user = User.objects.filter(user_id=int(raw_id)).first()
    if user is None:
        return JsonResponse({"error": "User not found"}, status=404)
    path = _avatar_path(user.user_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("wb") as handle:
        for chunk in photo.chunks():
            handle.write(chunk)
    return JsonResponse({"ok": True})


def you_photo(request, token):
    link = get_object_or_404(UserProfileLink, token=token)
    if link.is_expired():
        return HttpResponse(status=403)
    path = _avatar_path(link.user.user_id)
    if not path.is_file():
        return HttpResponse(status=404)
    return FileResponse(path.open("rb"), content_type="image/jpeg")
