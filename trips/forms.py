from django import forms
from django.contrib.auth.forms import UserCreationForm

from .models import (
    ChecklistItem,
    ContactMessage,
    Expense,
    ItineraryItem,
    Member,
    Trip,
    TripIdea,
)


class SignUpForm(UserCreationForm):
    """User registration form extending Django's built-in UserCreationForm."""

    class Meta(UserCreationForm.Meta):
        fields = ('username', 'email')


class SearchForm(forms.Form):
    """GET form for filtering active TripIdea records on the Discover page."""

    q = forms.CharField(
        required=False,
        label='Search',
        widget=forms.TextInput(attrs={'placeholder': 'Kasol, Spiti, ridge...'}),
    )
    region = forms.CharField(
        required=False,
        label='Region',
        widget=forms.TextInput(attrs={'placeholder': 'Himachal, Karnataka...'}),
    )
    category = forms.ChoiceField(
        required=False,
        label='Category',
        choices=[('', 'All categories')] + TripIdea.CATEGORY_CHOICES,
    )


class TripForm(forms.ModelForm):
    """Form for creating or editing a Trip."""

    class Meta:
        model = Trip
        fields = ('name', 'destination', 'start_date', 'end_date', 'budget')
        widgets = {
            'start_date': forms.DateInput(attrs={'type': 'date'}),
            'end_date': forms.DateInput(attrs={'type': 'date'}),
        }

    def clean(self):
        cleaned_data = super().clean()
        start_date = cleaned_data.get('start_date')
        end_date = cleaned_data.get('end_date')
        budget = cleaned_data.get('budget')

        if start_date and end_date and end_date < start_date:
            raise forms.ValidationError('End date cannot be earlier than start date.')
        if budget is not None and budget < 0:
            raise forms.ValidationError('Budget cannot be negative.')

        return cleaned_data


class ItineraryItemForm(forms.ModelForm):
    """Form for adding or editing a stop, with optional linked expense cost."""

    cost = forms.IntegerField(
        required=False,
        label='Optional cost (₹)',
        widget=forms.NumberInput(attrs={'placeholder': 'Leave blank if free'}),
    )
    paid_by = forms.ModelChoiceField(
        queryset=Member.objects.none(),
        required=False,
        label='Paid by (if cost entered)',
    )

    class Meta:
        model = ItineraryItem
        fields = ('day', 'start_time', 'duration_minutes', 'title', 'category', 'notes')
        widgets = {
            'start_time': forms.TimeInput(attrs={'type': 'time'}),
            'notes': forms.Textarea(attrs={'rows': 3}),
        }

    def __init__(self, *args, trip=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.trip = trip
        if trip is not None:
            self.fields['paid_by'].queryset = Member.objects.filter(trip=trip).select_related('user')
        if self.instance.pk and self.instance.expense_id:
            self.fields['cost'].initial = self.instance.expense.amount
            self.fields['paid_by'].initial = self.instance.expense.paid_by

    def clean_duration_minutes(self):
        duration = self.cleaned_data.get('duration_minutes')
        if duration is None or duration <= 0:
            raise forms.ValidationError('Duration must be greater than zero minutes.')
        return duration

    def clean(self):
        cleaned_data = super().clean()
        day = cleaned_data.get('day')
        start_time = cleaned_data.get('start_time')
        cost = cleaned_data.get('cost')
        paid_by = cleaned_data.get('paid_by')

        if self.trip and day is not None:
            max_day = self.trip.day_count()
            if day < 1 or day > max_day:
                self.add_error('day', f'Day must be between 1 and {max_day}.')

        if self.trip and day is not None and start_time is not None:
            conflict_qs = ItineraryItem.objects.filter(
                trip=self.trip,
                day=day,
                start_time=start_time,
            )
            if self.instance.pk:
                conflict_qs = conflict_qs.exclude(pk=self.instance.pk)
            if conflict_qs.exists():
                raise forms.ValidationError('Another stop already starts at this day and time.')

        if cost is not None:
            if cost <= 0:
                self.add_error('cost', 'Optional cost must be greater than zero.')
            if paid_by is None:
                self.add_error('paid_by', 'Select which member paid this cost.')
            elif self.trip and paid_by.trip_id != self.trip.id:
                self.add_error('paid_by', 'Selected member does not belong to this trip.')

        return cleaned_data


class ExpenseForm(forms.ModelForm):
    """Form for logging an expense paid by a member of the trip."""

    class Meta:
        model = Expense
        fields = ('paid_by', 'category', 'amount', 'description', 'date')
        widgets = {
            'date': forms.DateInput(attrs={'type': 'date'}),
        }

    def __init__(self, *args, trip=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.trip = trip
        if trip is not None:
            self.fields['paid_by'].queryset = Member.objects.filter(trip=trip).select_related('user')

    def clean_amount(self):
        amount = self.cleaned_data.get('amount')
        if amount is None or amount <= 0:
            raise forms.ValidationError('Expense amount must be greater than zero.')
        return amount

    def clean_paid_by(self):
        paid_by = self.cleaned_data.get('paid_by')
        if self.trip and paid_by and paid_by.trip_id != self.trip.id:
            raise forms.ValidationError('Selected payer does not belong to this trip.')
        return paid_by


class ChecklistItemForm(forms.ModelForm):
    """Form for adding a packing checklist item."""

    class Meta:
        model = ChecklistItem
        fields = ('item', 'assigned_to')

    def __init__(self, *args, trip=None, **kwargs):
        super().__init__(*args, **kwargs)
        if trip is not None:
            self.fields['assigned_to'].queryset = Member.objects.filter(trip=trip).select_related('user')
        self.fields['assigned_to'].required = False
        self.fields['assigned_to'].empty_label = 'Unassigned'


class ExpenseFilterForm(forms.Form):
    """GET form for filtering and sorting expenses on the Split tab."""

    SORT_CHOICES = [
        ('newest', 'Newest first'),
        ('oldest', 'Oldest first'),
        ('amount', 'Highest amount'),
    ]

    cat = forms.ChoiceField(
        required=False,
        label='Category',
        choices=[('', 'All categories')] + Expense.CATEGORY_CHOICES,
    )
    member = forms.ModelChoiceField(
        required=False,
        label='Paid by',
        queryset=Member.objects.none(),
        empty_label='All members',
    )
    sort = forms.ChoiceField(
        required=False,
        label='Sort by',
        choices=SORT_CHOICES,
    )

    def __init__(self, *args, trip=None, **kwargs):
        super().__init__(*args, **kwargs)
        if trip is not None:
            self.fields['member'].queryset = Member.objects.filter(trip=trip).select_related('user')


class ContactForm(forms.ModelForm):
    """Public contact form with length validation and a hidden honeypot field."""

    website = forms.CharField(
        required=False,
        widget=forms.HiddenInput(
            attrs={'aria-hidden': 'true', 'tabindex': '-1', 'autocomplete': 'off'}
        ),
    )

    class Meta:
        model = ContactMessage
        fields = ('name', 'email', 'subject', 'message')
        widgets = {
            'name': forms.TextInput(attrs={'placeholder': 'Your name'}),
            'email': forms.EmailInput(attrs={'placeholder': 'you@example.com'}),
            'message': forms.Textarea(
                attrs={'rows': 6, 'placeholder': 'Tell us what is on your mind...'}
            ),
        }

    def clean_name(self):
        name = self.cleaned_data.get('name', '').strip()
        if len(name) < 2:
            raise forms.ValidationError('Name must be at least 2 characters long.')
        return name

    def clean_message(self):
        message = self.cleaned_data.get('message', '').strip()
        if len(message) < 10:
            raise forms.ValidationError('Message must be at least 10 characters long.')
        if len(message) > 1000:
            raise forms.ValidationError('Message cannot exceed 1000 characters.')
        return message
