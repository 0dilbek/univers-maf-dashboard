import re

from django.contrib.auth.decorators import login_required
from django.db import IntegrityError
from django.db.models import Count
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from bot.models import CrocodileWord
from .models import KrokCategory


def _ctx(request, **extra):
    return {'admin': request.user, **extra}


def _slugify(text):
    text = text.lower().strip()
    text = re.sub(r"[^\w\s]", "", text)
    return re.sub(r"\s+", "_", text).strip("_")


@login_required
def categories(request):
    if request.method == 'POST':
        display_name = request.POST.get('display_name', '').strip()
        emoji = request.POST.get('emoji', '').strip() or '📝'
        slug = request.POST.get('slug', '').strip() or _slugify(display_name)
        if display_name and slug:
            try:
                KrokCategory.objects.get_or_create(
                    name=slug,
                    defaults={'display_name': display_name, 'emoji': emoji, 'order': 10},
                )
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


@login_required
@require_POST
def category_edit(request, pk):
    category = get_object_or_404(KrokCategory, pk=pk)
    display_name = request.POST.get('display_name', '').strip()
    emoji = request.POST.get('emoji', '').strip()
    if display_name:
        category.display_name = display_name
        if emoji:
            category.emoji = emoji
        category.save(update_fields=['display_name', 'emoji'] if emoji else ['display_name'])
    return redirect('krok_categories')


@login_required
@require_POST
def category_delete(request, pk):
    category = get_object_or_404(KrokCategory, pk=pk)
    category.delete()
    return redirect('krok_categories')


@login_required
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
                )
            except IntegrityError:
                pass
        return redirect('krok_words', category_pk=category_pk)

    words = CrocodileWord.objects.filter(category=category.name).order_by('text')
    return render(request, 'krok/words.html', _ctx(
        request,
        category=category,
        words=words,
    ))


@login_required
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
            word.text = text
            word.language = language
            word.difficulty = difficulty
            word.is_active = is_active
            word.save()
        except IntegrityError:
            pass
    if category_pk.isdigit():
        return redirect('krok_words', category_pk=int(category_pk))
    return redirect('krok_categories')


@login_required
@require_POST
def word_delete(request, word_pk):
    word = get_object_or_404(CrocodileWord, pk=word_pk)
    category_pk = request.POST.get('category_pk', '')
    word.delete()
    if category_pk.isdigit():
        return redirect('krok_words', category_pk=int(category_pk))
    return redirect('krok_categories')


@login_required
def api_words(request):
    category_pk = request.GET.get('category_pk', '')
    query = request.GET.get('q', '').strip()
    if not category_pk.isdigit():
        return JsonResponse({'words': []})
    try:
        category = KrokCategory.objects.get(pk=int(category_pk))
    except KrokCategory.DoesNotExist:
        return JsonResponse({'words': []})
    words = CrocodileWord.objects.filter(category=category.name)
    if query:
        words = words.filter(text__icontains=query)
    return JsonResponse({'words': [
        {
            'id': word.id,
            'text': word.text,
            'language': word.language,
            'difficulty': word.difficulty,
            'is_active': word.is_active,
        }
        for word in words.order_by('text')[:300]
    ]})
