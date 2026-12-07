from datetime import timedelta

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Q, Sum
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from .forms import SearchForm, SignUpForm, TripForm
from .models import Member, Trip, TripIdea


def _get_trip_and_member(pk, user):
    """Return (trip, member) for a trip member, or raise 404 for non-members."""
    trip = get_object_or_404(Trip, pk=pk)
    member = Member.objects.filter(trip=trip, user=user).first()
    if member is None:
        raise Http404('Trip not found.')
    return trip, member


def _require_organizer(member):
    """Raise 403 Forbidden if the member does not have the organizer role."""
    if member.role != Member.ROLE_ORGANIZER:
        raise PermissionDenied('Only the trip organizer can perform this action.')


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


@login_required
def trip_list(request):
    """List all trips the logged-in user belongs to."""
    trips = Trip.objects.filter(members__user=request.user).prefetch_related('members__user').distinct()
    return render(request, 'trips/trip_list.html', {'trips': trips})


@login_required
def trip_create(request):
    """Create a new trip (optionally pre-filled from ?idea=<id>) and add creator as organizer."""
    idea = None
    idea_id = request.GET.get('idea', '').strip()
    if idea_id.isdigit():
        idea = TripIdea.objects.filter(pk=int(idea_id), is_active=True).first()

    if request.method == 'POST':
        form = TripForm(request.POST)
        if form.is_valid():
            trip = form.save(commit=False)
            trip.created_by = request.user
            if idea is not None:
                trip.idea = idea
            trip.save()
            Member.objects.get_or_create(
                trip=trip,
                user=request.user,
                defaults={'role': Member.ROLE_ORGANIZER},
            )
            messages.success(request, f'Trip "{trip.name}" created.')
            return redirect('trip_detail', pk=trip.pk)
    else:
        initial = {}
        if idea is not None:
            start = timezone.localdate() + timedelta(days=14)
            end = start + timedelta(days=max(0, idea.days - 1))
            initial = {
                'name': idea.title,
                'destination': idea.region,
                'start_date': start,
                'end_date': end,
                'budget': idea.typical_budget,
            }
        form = TripForm(initial=initial)

    return render(request, 'trips/trip_form.html', {'form': form, 'is_edit': False, 'idea': idea})


@login_required
def trip_detail(request, pk):
    """Display the trip workspace with session-remembered tab and day filters."""
    trip, current_member = _get_trip_and_member(pk, request.user)

    valid_tabs = {'timeline', 'split', 'pack'}
    if 'tab' in request.GET:
        active_tab = request.GET.get('tab', 'timeline')
        if active_tab not in valid_tabs:
            active_tab = 'timeline'
    else:
        saved_tab = request.session.get('last_tab', 'timeline')
        active_tab = saved_tab if saved_tab in valid_tabs else 'timeline'

    day_choices = list(range(1, trip.day_count() + 1))
    if 'day' in request.GET:
        day_param = request.GET.get('day', '').strip()
        if day_param.isdigit() and 1 <= int(day_param) <= trip.day_count():
            selected_day = int(day_param)
        else:
            selected_day = None
    else:
        saved_day = request.session.get('last_day')
        same_trip = request.session.get('last_trip_id') == trip.pk
        if same_trip and isinstance(saved_day, int) and 1 <= saved_day <= trip.day_count():
            selected_day = saved_day
        else:
            selected_day = None

    # Save workspace context in session so Discover & reloads remember where the user left off.
    request.session['last_trip_id'] = trip.pk
    request.session['last_tab'] = active_tab
    request.session['last_day'] = selected_day

    all_items = trip.itinerary_items.select_related('expense')
    itinerary_items = all_items.filter(day=selected_day) if selected_day else all_items

    # Identify the next upcoming stop for the amber glow dot.
    next_stop_id = None
    trip_status = trip.status()
    if trip_status == 'upcoming':
        first_item = all_items.first()
        next_stop_id = first_item.pk if first_item else None
    elif trip_status == 'ongoing':
        current_day = (timezone.localdate() - trip.start_date).days + 1
        now_time = timezone.localtime().time()
        upcoming_item = (
            all_items.filter(Q(day__gt=current_day) | Q(day=current_day, start_time__gte=now_time)).first()
            or all_items.filter(day__gte=current_day).first()
        )
        next_stop_id = upcoming_item.pk if upcoming_item else None

    members = trip.members.select_related('user').order_by('role', 'id')
    expenses = trip.expenses.select_related('paid_by__user')
    checklist_items = trip.checklist_items.select_related('assigned_to__user')
    total_spent = expenses.aggregate(total=Sum('amount'))['total'] or 0

    words = trip.name.split()
    title_prefix = ' '.join(words[:-1]) if len(words) > 1 else ''
    title_highlight = words[-1] if words else trip.name

    context = {
        'trip': trip,
        'title_prefix': title_prefix,
        'title_highlight': title_highlight,
        'current_member': current_member,
        'is_organizer': current_member.role == Member.ROLE_ORGANIZER,
        'active_tab': active_tab,
        'selected_day': selected_day,
        'day_choices': day_choices,
        'itinerary_items': itinerary_items,
        'next_stop_id': next_stop_id,
        'members': members,
        'expenses': expenses,
        'total_spent': total_spent,
        'checklist_items': checklist_items,
    }
    return render(request, 'trips/trip_detail.html', context)


@login_required
def trip_edit(request, pk):
    """Allow the trip organizer to edit trip details."""
    trip, current_member = _get_trip_and_member(pk, request.user)
    _require_organizer(current_member)

    if request.method == 'POST':
        form = TripForm(request.POST, instance=trip)
        if form.is_valid():
            form.save()
            messages.success(request, 'Trip updated.')
            return redirect('trip_detail', pk=trip.pk)
    else:
        form = TripForm(instance=trip)

    return render(request, 'trips/trip_form.html', {'form': form, 'trip': trip, 'is_edit': True})


@login_required
def trip_delete(request, pk):
    """Allow the trip organizer to delete the trip via POST."""
    trip, current_member = _get_trip_and_member(pk, request.user)
    _require_organizer(current_member)

    if request.method == 'POST':
        name = trip.name
        trip.delete()
        messages.success(request, f'Trip "{name}" deleted.')
        return redirect('trip_list')

    return redirect('trip_detail', pk=trip.pk)
