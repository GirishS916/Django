from django.urls import path, re_path

from . import views

urlpatterns = [
    path('', views.discover, name='discover'),
    path('ideas/<slug:slug>/', views.idea_detail, name='idea_detail'),
    path('ideas/<slug:slug>/save/', views.idea_save_toggle, name='idea_save'),
    path('saved/', views.saved_ideas, name='saved_ideas'),
    path('trips/', views.trip_list, name='trip_list'),
    path('trips/new/', views.trip_create, name='trip_create'),
    path('trips/<int:pk>/', views.trip_detail, name='trip_detail'),
    path('trips/<int:pk>/edit/', views.trip_edit, name='trip_edit'),
    path('trips/<int:pk>/delete/', views.trip_delete, name='trip_delete'),
    path('trips/<int:pk>/invite/reset/', views.invite_reset, name='invite_reset'),
    path('trips/<int:pk>/invite/toggle/', views.invite_toggle, name='invite_toggle'),
    path('trips/<int:pk>/stops/new/', views.stop_create, name='stop_create'),
    path('stops/<int:item_id>/edit/', views.stop_edit, name='stop_edit'),
    path('stops/<int:item_id>/delete/', views.stop_delete, name='stop_delete'),
    path('trips/<int:pk>/expenses/new/', views.expense_create, name='expense_create'),
    path('expenses/<int:expense_id>/delete/', views.expense_delete, name='expense_delete'),
    path('trips/<int:pk>/checklist/new/', views.checklist_create, name='checklist_create'),
    path('checklist/<int:item_id>/toggle/', views.checklist_toggle, name='checklist_toggle'),
    path('members/<int:member_id>/rsvp/', views.member_rsvp, name='member_rsvp'),
    path('members/<int:member_id>/remove/', views.member_remove, name='member_remove'),
    path('contact/', views.contact_view, name='contact'),
    re_path(r'^join/(?P<code>[A-Z0-9]{6})/$', views.join_trip, name='join'),
]
