from django import forms
from django.contrib.auth.forms import UserCreationForm

from .models import TripIdea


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
