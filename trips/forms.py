from django.contrib.auth.forms import UserCreationForm


class SignUpForm(UserCreationForm):
    """User registration form extending Django's built-in UserCreationForm."""

    class Meta(UserCreationForm.Meta):
        fields = ('username', 'email')
