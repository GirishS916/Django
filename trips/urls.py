from django.urls import path

from . import views

urlpatterns = [
    path('', views.discover, name='discover'),
    path('ideas/<slug:slug>/', views.idea_detail, name='idea_detail'),
]
