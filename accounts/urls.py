from django.urls import path
from . import views

urlpatterns = [
    path('profile/', views.profile, name='profile'),
    path('profile/picture/', views.profile_picture_upload, name='profile_picture_upload'),
    path('profile/delete/', views.profile_delete, name='profile_delete'),
]
