from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render

from .forms import SearchForm, SignUpForm
from .models import Trip, TripIdea


def discover(request):
    """Show the curated TripIdea catalogue with search, category filter, and cookie memory."""
    valid_categories = {slug for slug, _ in TripIdea.CATEGORY_CHOICES}

    if 'category' in request.GET:
        selected_category = request.GET.get('category', '').strip()
        if selected_category not in valid_categories:
            selected_category = ''
    else:
        cookie_cat = request.COOKIES.get('last_category', '').strip()
        selected_category = cookie_cat if cookie_cat in valid_categories else ''

    form_data = request.GET.copy() if request.GET else None
    if form_data is not None and 'category' not in form_data and selected_category:
        form_data['category'] = selected_category

    form = SearchForm(form_data, initial={'category': selected_category})

    ideas = TripIdea.objects.filter(is_active=True)
    q = ''
    region = ''
    if form.is_valid():
        q = form.cleaned_data.get('q', '').strip()
        region = form.cleaned_data.get('region', '').strip()
        category = form.cleaned_data.get('category', '').strip() or selected_category
    else:
        category = selected_category

    if q:
        ideas = ideas.filter(
            Q(title__icontains=q) | Q(summary__icontains=q) | Q(region__icontains=q)
        )
    if region:
        ideas = ideas.filter(region__icontains=region)
    if category:
        ideas = ideas.filter(category=category)

    # Read session for "Continue planning" pill if user is signed in.
    continue_trip = None
    last_trip_id = request.session.get('last_trip_id')
    if last_trip_id and request.user.is_authenticated:
        continue_trip = Trip.objects.filter(pk=last_trip_id, members__user=request.user).first()

    context = {
        'form': form,
        'ideas': ideas,
        'categories': TripIdea.CATEGORY_CHOICES,
        'selected_category': category,
        'continue_trip': continue_trip,
    }
    response = render(request, 'trips/discover.html', context)

    # Persist the last explicitly selected category in a 30-day cookie.
    if 'category' in request.GET:
        response.set_cookie('last_category', selected_category, max_age=30 * 24 * 60 * 60)

    return response


def idea_detail(request, slug):
    """Display full details for a single active TripIdea."""
    idea = get_object_or_404(TripIdea, slug=slug, is_active=True)
    return render(request, 'trips/idea_detail.html', {'idea': idea})


def signup(request):
    """Register a new user account, log them in, and redirect."""
    if request.user.is_authenticated:
        return redirect(settings.LOGIN_REDIRECT_URL)

    if request.method == 'POST':
        form = SignUpForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, 'Welcome to WhereTo.')
            return redirect(settings.LOGIN_REDIRECT_URL)
    else:
        form = SignUpForm()

    return render(request, 'registration/signup.html', {'form': form})
