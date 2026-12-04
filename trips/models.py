from django.contrib.auth.models import User
from django.db import models


class Trip(models.Model):
    """Represents a group trip or trek with dates and a shared budget."""

    name = models.CharField(max_length=120)
    destination = models.CharField(max_length=120)
    start_date = models.DateField()
    end_date = models.DateField()
    budget = models.DecimalField(max_digits=10, decimal_places=2)
    created_by = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='created_trips',
    )

    class Meta:
        ordering = ['start_date', 'name']

    def __str__(self):
        return f'{self.name} ({self.destination})'


class Member(models.Model):
    """Links a user to a trip with either an organizer or member role."""

    ROLE_ORGANIZER = 'organizer'
    ROLE_MEMBER = 'member'
    ROLE_CHOICES = [
        (ROLE_ORGANIZER, 'Organizer'),
        (ROLE_MEMBER, 'Member'),
    ]

    trip = models.ForeignKey(
        Trip,
        on_delete=models.CASCADE,
        related_name='members',
    )
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='trip_memberships',
    )
    role = models.CharField(
        max_length=20,
        choices=ROLE_CHOICES,
        default=ROLE_MEMBER,
    )

    class Meta:
        # Prevent the same user from being added to the same trip twice.
        unique_together = ('trip', 'user')

    def __str__(self):
        return f'{self.user.username} - {self.trip.name} ({self.role})'


class Expense(models.Model):
    """Records a shared expense paid by one trip member."""

    trip = models.ForeignKey(
        Trip,
        on_delete=models.CASCADE,
        related_name='expenses',
    )
    paid_by = models.ForeignKey(
        Member,
        on_delete=models.CASCADE,
        related_name='expenses_paid',
    )
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    description = models.CharField(max_length=200)
    date = models.DateField()

    class Meta:
        ordering = ['-date', '-id']

    def __str__(self):
        return f'{self.description}: {self.amount} ({self.paid_by.user.username})'


class ChecklistItem(models.Model):
    """Tracks a packing checklist item for a trip and who brings it."""

    trip = models.ForeignKey(
        Trip,
        on_delete=models.CASCADE,
        related_name='checklist_items',
    )
    item = models.CharField(max_length=150)
    packed = models.BooleanField(default=False)
    assigned_to = models.ForeignKey(
        Member,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='checklist_items',
    )

    class Meta:
        ordering = ['packed', 'item']

    def __str__(self):
        return self.item


class Stop(models.Model):
    """Represents a scheduled itinerary stop for a specific trip day."""

    trip = models.ForeignKey(
        Trip,
        on_delete=models.CASCADE,
        related_name='stops',
    )
    title = models.CharField(max_length=150)
    day = models.PositiveIntegerField(default=1)
    duration_minutes = models.PositiveIntegerField(default=60)
    notes = models.TextField(blank=True)
    is_next_up = models.BooleanField(default=False)

    class Meta:
        ordering = ['day', 'id']

    @property
    def bubble_min_height(self):
        """Scale timeline bubble height with duration (minutes * 0.28px, min 44px)."""
        return max(44, round(self.duration_minutes * 0.28))

    def __str__(self):
        return f'Day {self.day}: {self.title} ({self.duration_minutes}m)'
