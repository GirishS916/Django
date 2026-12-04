from django.contrib import admin

from .models import ChecklistItem, Expense, Member, Stop, Trip


@admin.register(Trip)
class TripAdmin(admin.ModelAdmin):
    list_display = ('name', 'destination', 'start_date', 'end_date', 'budget', 'created_by')


@admin.register(Member)
class MemberAdmin(admin.ModelAdmin):
    list_display = ('trip', 'user', 'role')


@admin.register(Expense)
class ExpenseAdmin(admin.ModelAdmin):
    list_display = ('trip', 'description', 'amount', 'paid_by', 'date')


@admin.register(ChecklistItem)
class ChecklistItemAdmin(admin.ModelAdmin):
    list_display = ('trip', 'item', 'packed', 'assigned_to')


@admin.register(Stop)
class StopAdmin(admin.ModelAdmin):
    list_display = ('trip', 'day', 'title', 'duration_minutes', 'is_next_up')
