import secrets
import string

from django.contrib.auth.models import User
from django.db import models
from django.utils import timezone


def _generate_join_code():
    """Generate a random 6-character uppercase alphanumeric join code."""
    alphabet = string.ascii_uppercase + string.digits
    return ''.join(secrets.choice(alphabet) for _ in range(6))


class TripIdea(models.Model):
    """Admin-managed catalogue of curated trip ideas."""

    CATEGORY_CHOICES = [
        ('treks', 'Treks'),
        ('mountains', 'Mountains'),
        ('beaches', 'Beaches'),
        ('weekends', 'Weekends'),
        ('camps', 'Camps'),
    ]
    DIFFICULTY_CHOICES = [
        ('easy', 'Easy'),
        ('moderate', 'Moderate'),
        ('hard', 'Hard'),
    ]
    SHAPE_CHOICES = [
        ('dome', 'Dome'),
        ('sphere', 'Sphere'),
        ('lantern', 'Lantern'),
        ('sun', 'Sun'),
        ('peak', 'Peak'),
    ]

    title = models.CharField(max_length=120)
    slug = models.SlugField(max_length=140, unique=True)
    region = models.CharField(max_length=80)
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES)
    nights = models.PositiveIntegerField(default=1)
    days = models.PositiveIntegerField(default=2)
    difficulty = models.CharField(max_length=20, choices=DIFFICULTY_CHOICES, default='moderate')
    summary = models.TextField()
    typical_budget = models.PositiveIntegerField()
    shape = models.CharField(max_length=20, choices=SHAPE_CHOICES, default='peak')
    is_active = models.BooleanField(default=True)
    saved_by = models.ManyToManyField(User, related_name='saved_ideas', blank=True)

    class Meta:
        ordering = ['title']

    def __str__(self):
        return f'{self.title} ({self.region})'


class IdeaStop(models.Model):
    """Suggested day-by-day stop template belonging to a curated TripIdea."""

    CATEGORY_CHOICES = [
        ('travel', 'Travel'),
        ('food', 'Food'),
        ('trek', 'Trek'),
        ('stay', 'Stay'),
        ('other', 'Other'),
    ]

    idea = models.ForeignKey(
        TripIdea,
        on_delete=models.CASCADE,
        related_name='stops',
    )
    day = models.PositiveIntegerField(default=1)
    start_time = models.TimeField()
    duration_minutes = models.PositiveIntegerField(default=60)
    title = models.CharField(max_length=150)
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, default='other')
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ['day', 'start_time']

    def bubble_min_height(self):
        """Scale bubble height with duration (max(46, minutes * 0.28)px)."""
        return max(46, round(self.duration_minutes * 0.28))

    def __str__(self):
        return f'{self.idea.title} - Day {self.day} {self.start_time:%H:%M} {self.title}'


class Trip(models.Model):
    """Group trip workspace with dates, extras budget, and unique join code."""

    name = models.CharField(max_length=120)
    idea = models.ForeignKey(
        TripIdea,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='trips',
    )
    destination = models.CharField(max_length=120)
    start_date = models.DateField()
    end_date = models.DateField()
    budget = models.PositiveIntegerField(default=0)
    join_code = models.CharField(max_length=6, unique=True, blank=True)
    invite_enabled = models.BooleanField(default=True)
    created_by = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='created_trips',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['start_date', 'name']

    def save(self, *args, **kwargs):
        # Auto-generate a unique 6-char A-Z0-9 join code on first save.
        if not self.join_code:
            code = _generate_join_code()
            while Trip.objects.filter(join_code=code).exists():
                code = _generate_join_code()
            self.join_code = code
        super().save(*args, **kwargs)

    def days_to_go(self):
        """Return days remaining until start_date (0 if already started/past)."""
        today = timezone.localdate()
        return max(0, (self.start_date - today).days)

    def day_count(self):
        """Return total inclusive days in the trip."""
        return max(1, (self.end_date - self.start_date).days + 1)

    def status(self):
        """Compute trip status dynamically from today's date."""
        today = timezone.localdate()
        if today < self.start_date:
            return 'upcoming'
        if today <= self.end_date:
            return 'ongoing'
        return 'completed'

    def __str__(self):
        return f'{self.name} ({self.destination})'


class Member(models.Model):
    """Links a user to a trip with a role and RSVP status."""

    ROLE_ORGANIZER = 'organizer'
    ROLE_MEMBER = 'member'
    ROLE_CHOICES = [
        (ROLE_ORGANIZER, 'Organizer'),
        (ROLE_MEMBER, 'Member'),
    ]

    RSVP_GOING = 'going'
    RSVP_MAYBE = 'maybe'
    RSVP_OUT = 'out'
    RSVP_CHOICES = [
        (RSVP_GOING, 'Going'),
        (RSVP_MAYBE, 'Maybe'),
        (RSVP_OUT, 'Out'),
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
    rsvp = models.CharField(
        max_length=10,
        choices=RSVP_CHOICES,
        default=RSVP_GOING,
    )

    class Meta:
        unique_together = ('trip', 'user')

    def initials(self):
        """Return 2-letter initials for avatar circles."""
        if self.user.first_name and self.user.last_name:
            return (self.user.first_name[0] + self.user.last_name[0]).upper()
        parts = self.user.username.replace('_', ' ').replace('-', ' ').split()
        if len(parts) >= 2:
            return (parts[0][0] + parts[1][0]).upper()
        return self.user.username[:2].upper()

    def __str__(self):
        return f'{self.user.username} - {self.trip.name} ({self.role})'


class Expense(models.Model):
    """Records a shared trip expense paid by one member."""

    CATEGORY_CHOICES = [
        ('travel', 'Travel'),
        ('food', 'Food'),
        ('stay', 'Stay'),
        ('activity', 'Activity'),
        ('other', 'Other'),
    ]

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
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, default='other')
    amount = models.PositiveIntegerField()
    description = models.CharField(max_length=200)
    date = models.DateField()

    class Meta:
        ordering = ['-date', '-id']

    def __str__(self):
        return f'{self.description} (Rs {self.amount})'


class ItineraryItem(models.Model):
    """Day-by-day itinerary stop, optionally linked to an Expense."""

    CATEGORY_CHOICES = [
        ('travel', 'Travel'),
        ('food', 'Food'),
        ('trek', 'Trek'),
        ('stay', 'Stay'),
        ('other', 'Other'),
    ]

    trip = models.ForeignKey(
        Trip,
        on_delete=models.CASCADE,
        related_name='itinerary_items',
    )
    day = models.PositiveIntegerField(default=1)
    start_time = models.TimeField()
    duration_minutes = models.PositiveIntegerField(default=60)
    title = models.CharField(max_length=150)
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, default='other')
    notes = models.TextField(blank=True)
    expense = models.OneToOneField(
        Expense,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='itinerary_item',
    )

    class Meta:
        ordering = ['day', 'start_time']

    def bubble_min_height(self):
        """Scale timeline bubble height with duration (max(46, minutes * 0.28)px)."""
        return max(46, round(self.duration_minutes * 0.28))

    def __str__(self):
        return f'Day {self.day} {self.start_time:%H:%M} - {self.title}'


class ChecklistItem(models.Model):
    """Shared packing checklist item for a trip."""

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


class Activity(models.Model):
    """Lightweight activity feed entry for a trip."""

    trip = models.ForeignKey(
        Trip,
        on_delete=models.CASCADE,
        related_name='activities',
    )
    actor = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='trip_activities',
    )
    verb = models.CharField(max_length=120)
    detail = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at', '-id']

    def __str__(self):
        who = self.actor.username if self.actor else 'Someone'
        return f'{who} {self.verb}'


class ContactMessage(models.Model):
    """Stores contact form submissions (no email sending)."""

    SUBJECT_CHOICES = [
        ('question', 'Question'),
        ('feedback', 'Feedback'),
        ('bug', 'Bug'),
        ('other', 'Other'),
    ]

    user = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='contact_messages',
    )
    name = models.CharField(max_length=80)
    email = models.EmailField()
    subject = models.CharField(max_length=20, choices=SUBJECT_CHOICES, default='question')
    message = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    is_read = models.BooleanField(default=False)

    class Meta:
        ordering = ['-created_at', '-id']

    def __str__(self):
        return f'{self.name} - {self.subject}'
