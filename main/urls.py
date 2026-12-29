from django.urls import path

from . import views


urlpatterns = [
    path('', views.index, name='index'),
    path('owner/login/', views.owner_login, name='owner_login'),
    path('owner/', views.owner_dashboard, name='owner_dashboard'),
    path('owner/logout/', views.owner_logout, name='owner_logout'),
    path('group/<uuid:token>/', views.group_stats, name='group_stats'),
    path('profile/<uuid:token>/', views.user_profile, name='user_profile'),
    path('you/<uuid:token>/', views.you_profile, name='you_profile'),
    path('you/<uuid:token>/photo/', views.you_photo, name='you_photo'),
    path('api/you-photo/', views.save_you_photo, name='save_you_photo'),
    path('api/generate-link/', views.generate_group_link, name='generate_group_link'),
    path('api/generate-profile-link/', views.generate_user_profile_link, name='generate_user_profile_link'),
]
