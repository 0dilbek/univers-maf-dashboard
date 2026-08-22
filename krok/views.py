import re
from functools import wraps

from django.db import IntegrityError
from django.db.models import Count
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from bot.models import CrocodileWord
from .models import KrokAdminLog, KrokAdminUser, KrokCategory


def _get_ip(request):
    forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
    return forwarded_for.split(',')[0].strip() if forwarded_for else request.META.get('REMOTE_ADDR')


def _log(admin, action, detail='', request=None):
    ip = _get_ip(request) if request else None
    KrokAdminLog.objects.create(admin=admin, action=action, detail=detail, ip=ip)


def _krok_login_required(view_func):
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        admin_id = request.session.get('krok_admin_id')
        if not admin_id:
            return redirect('krok_login')
        try:
            request.krok_admin = KrokAdminUser.objects.get(id=admin_id, is_active=True)
        except KrokAdminUser.DoesNotExist:
            request.session.pop('krok_admin_id', None)
            return redirect('krok_login')
        return view_func(request, *args, **kwargs)
    return wrapper


def _ctx(request, **extra):
    return {'admin': request.krok_admin, **extra}


def login_view(request):
    if request.session.get('krok_admin_id'):
        return redirect('krok_categories')
    error = False
    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')
        try:
            admin = KrokAdminUser.objects.get(username=username, is_active=True)
            if admin.check_password(password):
                request.session['krok_admin_id'] = admin.id
                admin.last_login = timezone.now()
                admin.save(update_fields=['last_login'])
                _log(admin, 'login', request=request)
                return redirect('krok_categories')
        except KrokAdminUser.DoesNotExist:
            pass
        error = True
    return render(request, 'krok/login.html', {'error': error})


def logout_view(request):
    admin_id = request.session.pop('krok_admin_id', None)
    if admin_id:
        try:
            _log(KrokAdminUser.objects.get(id=admin_id), 'logout', request=request)
        except KrokAdminUser.DoesNotExist:
            pass
    return redirect('krok_login')


def _slugify(text):
    text = text.lower().strip()
    text = re.sub(r"[^\w\s]", "", text)
    return re.sub(r"\s+", "_", text).strip("_")


@_krok_login_required
def categories(request):
    if request.method == 'POST':
        display_name = request.POST.get('display_name', '').strip()
        emoji = request.POST.get('emoji', '').strip() or '📝'
        slug = request.POST.get('slug', '').strip() or _slugify(display_name)
        if display_name and slug:
            try:
                category, created = KrokCategory.objects.get_or_create(
                    name=slug,
                    defaults={'display_name': display_name, 'emoji': emoji, 'order': 10},
                )
                if created:
                    _log(request.krok_admin, 'create_category', f'"{display_name}" (slug: {slug})', request)
            except IntegrityError:
                pass
        return redirect('krok_categories')

    categories_list = list(KrokCategory.objects.order_by('name'))
    category_names = [category.name for category in categories_list]
    word_counts = dict(
        CrocodileWord.objects.filter(category__in=category_names)
        .values('category')
        .annotate(count=Count('id'))
        .values_list('category', 'count')
    ) if category_names else {}
    for category in categories_list:
        category.word_count = word_counts.get(category.name, 0)
    return render(request, 'krok/categories.html', _ctx(
        request,
        categories=categories_list,
        total_words=sum(word_counts.values()),
    ))


@_krok_login_required
@require_POST
def category_edit(request, pk):
    category = get_object_or_404(KrokCategory, pk=pk)
    display_name = request.POST.get('display_name', '').strip()
    emoji = request.POST.get('emoji', '').strip()
    if display_name:
        old_display = category.display_name
        category.display_name = display_name
        if emoji:
            category.emoji = emoji
        category.save(update_fields=['display_name', 'emoji'] if emoji else ['display_name'])
        _log(request.krok_admin, 'edit_category', f'"{old_display}" → "{display_name}"', request)
    return redirect('krok_categories')


@_krok_login_required
@require_POST
def category_delete(request, pk):
    category = get_object_or_404(KrokCategory, pk=pk)
    name = category.name
    category.delete()
    _log(request.krok_admin, 'delete_category', f'"{name}"', request)
    return redirect('krok_categories')


@_krok_login_required
def words_view(request, category_pk):
    category = get_object_or_404(KrokCategory, pk=category_pk)
    if request.method == 'POST':
        text = request.POST.get('text', '').strip()
        language = request.POST.get('language', 'uz')
        difficulty = request.POST.get('difficulty', 'medium')
        if text:
            try:
                CrocodileWord.objects.create(
                    text=text,
                    language=language,
                    category=category.name,
                    difficulty=difficulty,
                    is_active=True,
                    created_by=request.krok_admin,
                )
                _log(request.krok_admin, 'create_word', f'"{text}" [{category.name}]', request)
            except IntegrityError:
                pass
        return redirect('krok_words', category_pk=category_pk)

    words = CrocodileWord.objects.select_related('created_by').filter(
        category=category.name
    ).order_by('text')
    return render(request, 'krok/words.html', _ctx(
        request,
        category=category,
        words=words,
    ))


@_krok_login_required
@require_POST
def word_edit(request, word_pk):
    word = get_object_or_404(CrocodileWord, pk=word_pk)
    text = request.POST.get('text', '').strip()
    language = request.POST.get('language', word.language)
    difficulty = request.POST.get('difficulty', word.difficulty)
    is_active = request.POST.get('is_active') == 'on'
    category_pk = request.POST.get('category_pk', '')
    if text:
        try:
            old_text = word.text
            word.text = text
            word.language = language
            word.difficulty = difficulty
            word.is_active = is_active
            word.save()
            detail = f'"{old_text}" → "{text}"' if old_text != text else f'"{text}" (tahrirlandi)'
            _log(request.krok_admin, 'edit_word', detail, request)
        except IntegrityError:
            pass
    if category_pk.isdigit():
        return redirect('krok_words', category_pk=int(category_pk))
    return redirect('krok_categories')


@_krok_login_required
@require_POST
def word_delete(request, word_pk):
    word = get_object_or_404(CrocodileWord, pk=word_pk)
    category_pk = request.POST.get('category_pk', '')
    text = word.text
    word.delete()
    _log(request.krok_admin, 'delete_word', f'"{text}"', request)
    if category_pk.isdigit():
        return redirect('krok_words', category_pk=int(category_pk))
    return redirect('krok_categories')


@_krok_login_required
def api_words(request):
    category_pk = request.GET.get('category_pk', '')
    query = request.GET.get('q', '').strip()
    if not category_pk.isdigit():
        return JsonResponse({'words': []})
    try:
        category = KrokCategory.objects.get(pk=int(category_pk))
    except KrokCategory.DoesNotExist:
        return JsonResponse({'words': []})
    words = CrocodileWord.objects.select_related('created_by').filter(category=category.name)
    if query:
        words = words.filter(text__icontains=query)
    return JsonResponse({'words': [
        {
            'id': word.id,
            'text': word.text,
            'language': word.language,
            'difficulty': word.difficulty,
            'is_active': word.is_active,
            'created_by': word.created_by.username if word.created_by else '',
        }
        for word in words.order_by('text')[:300]
    ]})
