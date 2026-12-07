from django.urls import path

from . import views

urlpatterns = [
    path('', views.discover, name='discover'),
    path('ideas/<slug:slug>/', views.idea_detail, name='idea_detail'),
    path('trips/', views.trip_list, name='trip_list'),
    path('trips/new/', views.trip_create, name='trip_create'),
    path('trips/<int:pk>/', views.trip_detail, name='trip_detail'),
    path('trips/<int:pk>/edit/', views.trip_edit, name='trip_edit'),
    path('trips/<int:pk>/delete/', views.trip_delete, name='trip_delete'),
]
