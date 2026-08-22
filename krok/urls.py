from django.urls import path

from . import views


urlpatterns = [
    path('login/', views.login_view, name='krok_login'),
    path('logout/', views.logout_view, name='krok_logout'),
    path('', views.categories, name='krok_categories'),
    path('categories/<int:pk>/edit/', views.category_edit, name='krok_category_edit'),
    path('categories/<int:pk>/delete/', views.category_delete, name='krok_category_delete'),
    path('categories/<int:category_pk>/words/', views.words_view, name='krok_words'),
    path('words/<int:word_pk>/edit/', views.word_edit, name='krok_word_edit'),
    path('words/<int:word_pk>/delete/', views.word_delete, name='krok_word_delete'),
    path('api/words/', views.api_words, name='krok_api_words'),
]
