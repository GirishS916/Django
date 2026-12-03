from django import forms

from .models import Trip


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
