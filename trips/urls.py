from django.urls import path

from . import views

urlpatterns = [
    path('', views.trip_list, name='trip_list'),
    path('new/', views.trip_create, name='trip_create'),
    path('<int:pk>/', views.trip_detail, name='trip_detail'),
    path('<int:pk>/edit/', views.trip_edit, name='trip_edit'),
    path('<int:pk>/delete/', views.trip_delete, name='trip_delete'),
    path('<int:pk>/members/add/', views.member_add, name='member_add'),
    path('<int:pk>/expenses/new/', views.expense_create, name='expense_create'),
    path('<int:pk>/stops/new/', views.stop_create, name='stop_create'),
    path('<int:pk>/stops/<int:stop_id>/', views.stop_detail, name='stop_detail'),
    path('<int:pk>/checklist/<int:item_id>/toggle/', views.checklist_toggle, name='checklist_toggle'),
    path('<int:pk>/settle/', views.settle_up, name='settle_up'),
]
