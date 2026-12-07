from django import forms
from django.contrib.auth.forms import UserCreationForm

from .models import Trip, TripIdea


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
