from django.contrib import admin

from .models import (
    Activity,
    ChecklistItem,
    ContactMessage,
    Expense,
    IdeaStop,
    ItineraryItem,
    Member,
    Trip,
    TripIdea,
)

# Admin Group Setup Note ("Catalogue editors"):
# In Django Admin -> Authentication and Authorization -> Groups:
# Create a group named "Catalogue editors" and assign ONLY:
#   trips | trip idea | Can change trip idea (change_tripidea)
# Staff users in this group can update TripIdea records without touching trips or expenses.


class IdeaStopInline(admin.TabularInline):
    model = IdeaStop
    extra = 1


@admin.register(TripIdea)
class TripIdeaAdmin(admin.ModelAdmin):
    list_display = ('title', 'region', 'category', 'days', 'nights', 'difficulty', 'typical_budget', 'shape', 'is_active')
    list_filter = ('category', 'difficulty', 'shape', 'is_active')
    search_fields = ('title', 'region', 'summary')
    prepopulated_fields = {'slug': ('title',)}
    inlines = [IdeaStopInline]


@admin.register(Trip)
class TripAdmin(admin.ModelAdmin):
    list_display = ('name', 'destination', 'start_date', 'end_date', 'budget', 'join_code', 'invite_enabled', 'created_by')
    list_filter = ('start_date', 'invite_enabled', 'idea')
    search_fields = ('name', 'destination', 'join_code', 'created_by__username')

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        # Ensure the trip creator is always added as an organizer.
        Member.objects.get_or_create(
            trip=obj,
            user=obj.created_by,
            defaults={'role': Member.ROLE_ORGANIZER},
        )


@admin.register(Member)
class MemberAdmin(admin.ModelAdmin):
    list_display = ('trip', 'user', 'role', 'rsvp')
    list_filter = ('role', 'rsvp')
    search_fields = ('trip__name', 'user__username')


@admin.register(ItineraryItem)
class ItineraryItemAdmin(admin.ModelAdmin):
    list_display = ('trip', 'day', 'start_time', 'duration_minutes', 'title', 'category', 'expense')
    list_filter = ('category', 'day')
    search_fields = ('title', 'trip__name', 'notes')


@admin.register(Expense)
class ExpenseAdmin(admin.ModelAdmin):
    list_display = ('trip', 'description', 'category', 'amount', 'paid_by', 'date')
    list_filter = ('category', 'date', 'trip')
    search_fields = ('description', 'trip__name', 'paid_by__user__username')


@admin.register(ChecklistItem)
class ChecklistItemAdmin(admin.ModelAdmin):
    list_display = ('trip', 'item', 'packed', 'assigned_to')
    list_filter = ('packed', 'trip')
    search_fields = ('item', 'trip__name', 'assigned_to__user__username')


@admin.register(Activity)
class ActivityAdmin(admin.ModelAdmin):
    list_display = ('trip', 'actor', 'verb', 'detail', 'created_at')
    list_filter = ('trip', 'created_at')
    search_fields = ('verb', 'detail', 'actor__username', 'trip__name')


@admin.register(ContactMessage)
class ContactMessageAdmin(admin.ModelAdmin):
    list_display = ('name', 'email', 'subject', 'created_at', 'is_read')
    list_filter = ('subject', 'is_read')
    search_fields = ('name', 'email', 'message')
    readonly_fields = ('created_at',)
    actions = ['mark_as_read', 'mark_as_unread']

    @admin.action(description='Mark selected as read')
    def mark_as_read(self, request, queryset):
        queryset.update(is_read=True)

    @admin.action(description='Mark selected as unread')
    def mark_as_unread(self, request, queryset):
        queryset.update(is_read=False)
