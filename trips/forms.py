from django import forms
from django.contrib.auth.models import User

from .models import ChecklistItem, Expense, Member, Stop, Trip


class TripForm(forms.ModelForm):
    """Form for creating or editing a trip."""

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


class AddMemberForm(forms.Form):
    """Form to add an existing user to a trip by username."""

    username = forms.CharField(max_length=150)

    def __init__(self, *args, trip=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.trip = trip
        self.target_user = None

    def clean_username(self):
        username = self.cleaned_data['username'].strip()
        user = User.objects.filter(username=username).first()
        if user is None:
            raise forms.ValidationError(f'No user found with username "{username}".')

        if self.trip and Member.objects.filter(trip=self.trip, user=user).exists():
            raise forms.ValidationError(f'"{username}" is already a member of this trip.')

        self.target_user = user
        return username


class ExpenseForm(forms.ModelForm):
    """Form for adding a shared expense with positive-amount and trip-member validation."""

    class Meta:
        model = Expense
        fields = ('paid_by', 'amount', 'description', 'date')
        widgets = {
            'date': forms.DateInput(attrs={'type': 'date'}),
        }

    def __init__(self, *args, trip=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.trip = trip
        if trip is not None:
            # Restrict dropdown choices to members of this trip.
            self.fields['paid_by'].queryset = Member.objects.filter(trip=trip).select_related('user')

    def clean_amount(self):
        amount = self.cleaned_data.get('amount')
        if amount is None or amount <= 0:
            raise forms.ValidationError('Expense amount must be greater than zero.')
        return amount

    def clean_paid_by(self):
        paid_by = self.cleaned_data.get('paid_by')
        if self.trip and paid_by and paid_by.trip_id != self.trip.id:
            raise forms.ValidationError('Selected member does not belong to this trip.')
        return paid_by


class ChecklistItemForm(forms.ModelForm):
    """Form for adding a packing checklist item to a trip."""

    class Meta:
        model = ChecklistItem
        fields = ('item', 'assigned_to')

    def __init__(self, *args, trip=None, **kwargs):
        super().__init__(*args, **kwargs)
        if trip is not None:
            self.fields['assigned_to'].queryset = Member.objects.filter(trip=trip).select_related('user')
        self.fields['assigned_to'].required = False
        self.fields['assigned_to'].empty_label = 'Unassigned'


class StopForm(forms.ModelForm):
    """Form for adding a timeline stop to a trip day."""

    class Meta:
        model = Stop
        fields = ('title', 'day', 'duration_minutes', 'notes', 'is_next_up')

    def clean_day(self):
        day = self.cleaned_data.get('day')
        if day is None or day < 1:
            raise forms.ValidationError('Day must be 1 or greater.')
        return day

    def clean_duration_minutes(self):
        duration = self.cleaned_data.get('duration_minutes')
        if duration is None or duration <= 0:
            raise forms.ValidationError('Duration must be greater than zero minutes.')
        return duration
