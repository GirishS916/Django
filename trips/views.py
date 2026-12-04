from decimal import Decimal

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.core.exceptions import PermissionDenied
from django.db.models import Max, Sum
from django.http import Http404, HttpResponseNotAllowed
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from .forms import AddMemberForm, ChecklistItemForm, ExpenseForm, StopForm, TripForm
from .models import ChecklistItem, Member, Stop, Trip
from .utils import calculate_settle_up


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


def landing(request):
    """Show an editorial welcome page to guests, or redirect signed-in users to trips."""
    if request.user.is_authenticated:
        return redirect('trip_list')
    return render(request, 'trips/landing.html')


def signup(request):
    """Create a new user account and log the user in."""
    if request.user.is_authenticated:
        return redirect(settings.LOGIN_REDIRECT_URL)

    if request.method == 'POST':
        form = UserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, 'Account created. Welcome to WhereTo.')
            return redirect(settings.LOGIN_REDIRECT_URL)
    else:
        form = UserCreationForm()

    return render(request, 'registration/signup.html', {'form': form})


@login_required
def trip_list(request):
    """Show all trips where the logged-in user is a member."""
    trips = Trip.objects.filter(members__user=request.user).distinct()
    return render(request, 'trips/trip_list.html', {'trips': trips})


@login_required
def trip_create(request):
    """Create a new trip and add the creator as its organizer."""
    if request.method == 'POST':
        form = TripForm(request.POST)
        if form.is_valid():
            trip = form.save(commit=False)
            trip.created_by = request.user
            trip.save()
            # Automatically make the trip creator an organizer.
            Member.objects.create(
                trip=trip,
                user=request.user,
                role=Member.ROLE_ORGANIZER,
            )
            messages.success(request, f'Trip "{trip.name}" created.')
            return redirect('trip_detail', pk=trip.pk)
    else:
        form = TripForm()

    return render(request, 'trips/trip_form.html', {'form': form, 'is_edit': False})


@login_required
def trip_detail(request, pk):
    """Display one active trip panel at a time (timeline, budget, settle, or pack)."""
    trip, current_member = _get_trip_and_member(pk, request.user)

    if request.method == 'POST':
        checklist_form = ChecklistItemForm(request.POST, trip=trip)
        if checklist_form.is_valid():
            checklist_item = checklist_form.save(commit=False)
            checklist_item.trip = trip
            checklist_item.save()
            messages.success(request, 'Checklist item added.')
            return redirect(f"{reverse('trip_detail', args=[trip.pk])}?tab=pack")
        active_tab = 'pack'
    else:
        checklist_form = ChecklistItemForm(trip=trip)
        active_tab = request.GET.get('tab', 'timeline')
        if active_tab not in {'timeline', 'budget', 'settle', 'pack'}:
            active_tab = 'timeline'

    # Optional ?day=N filter for the timeline view.
    selected_day = None
    day_param = request.GET.get('day', '').strip()
    if day_param.isdigit() and int(day_param) >= 1:
        selected_day = int(day_param)

    stops = trip.stops.all()
    if selected_day is not None:
        stops = stops.filter(day=selected_day)

    trip_days = max(1, (trip.end_date - trip.start_date).days + 1)
    max_stop_day = trip.stops.aggregate(max_day=Max('day'))['max_day'] or 1
    day_choices = list(range(1, max(trip_days, max_stop_day) + 1))

    members = trip.members.select_related('user').order_by('role', 'user__username')
    expenses = trip.expenses.select_related('paid_by__user')
    checklist_items = trip.checklist_items.select_related('assigned_to__user')
    total_spent = expenses.aggregate(total=Sum('amount'))['total'] or Decimal('0.00')
    remaining_budget = trip.budget - total_spent
    settle_summary = calculate_settle_up(trip)

    # Split the trip name so only the final word receives the single hand-drawn scribble.
    words = trip.name.split()
    if len(words) > 1:
        title_prefix = ' '.join(words[:-1])
        title_highlight = words[-1]
    else:
        title_prefix = ''
        title_highlight = trip.name

    context = {
        'trip': trip,
        'title_prefix': title_prefix,
        'title_highlight': title_highlight,
        'active_tab': active_tab,
        'selected_day': selected_day,
        'day_choices': day_choices,
        'stops': stops,
        'current_member': current_member,
        'is_organizer': current_member.role == Member.ROLE_ORGANIZER,
        'members': members,
        'expenses': expenses,
        'checklist_items': checklist_items,
        'total_spent': total_spent,
        'remaining_budget': remaining_budget,
        'settle_summary': settle_summary,
        'checklist_form': checklist_form,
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

    return render(
        request,
        'trips/trip_form.html',
        {'form': form, 'trip': trip, 'is_edit': True},
    )


@login_required
def trip_delete(request, pk):
    """Allow the trip organizer to delete the trip via POST."""
    trip, current_member = _get_trip_and_member(pk, request.user)
    _require_organizer(current_member)

    if request.method == 'POST':
        trip_name = trip.name
        trip.delete()
        messages.success(request, f'Trip "{trip_name}" deleted.')
        return redirect('trip_list')

    return redirect('trip_detail', pk=trip.pk)


@login_required
def member_add(request, pk):
    """Allow the organizer to add a user to the trip by username."""
    trip, current_member = _get_trip_and_member(pk, request.user)
    _require_organizer(current_member)

    if request.method == 'POST':
        form = AddMemberForm(request.POST, trip=trip)
        if form.is_valid():
            Member.objects.create(
                trip=trip,
                user=form.target_user,
                role=Member.ROLE_MEMBER,
            )
            messages.success(request, f'Added {form.target_user.username} to the trip.')
            return redirect(f"{reverse('trip_detail', args=[trip.pk])}?tab=budget")
    else:
        form = AddMemberForm(trip=trip)

    return render(
        request,
        'trips/member_form.html',
        {'form': form, 'trip': trip},
    )


@login_required
def expense_create(request, pk):
    """Allow any trip member to log a new expense."""
    trip, current_member = _get_trip_and_member(pk, request.user)

    if request.method == 'POST':
        form = ExpenseForm(request.POST, trip=trip)
        if form.is_valid():
            expense = form.save(commit=False)
            expense.trip = trip
            expense.save()
            messages.success(request, 'Expense added.')
            return redirect(f"{reverse('trip_detail', args=[trip.pk])}?tab=budget")
    else:
        form = ExpenseForm(trip=trip, initial={'paid_by': current_member})

    return render(
        request,
        'trips/expense_form.html',
        {'form': form, 'trip': trip},
    )


@login_required
def stop_create(request, pk):
    """Allow any trip member to add a timeline stop."""
    trip, _ = _get_trip_and_member(pk, request.user)

    if request.method == 'POST':
        form = StopForm(request.POST)
        if form.is_valid():
            stop = form.save(commit=False)
            stop.trip = trip
            if stop.is_next_up:
                trip.stops.update(is_next_up=False)
            stop.save()
            messages.success(request, 'Stop added to timeline.')
            return redirect(f"{reverse('trip_detail', args=[trip.pk])}?tab=timeline&day={stop.day}")
    else:
        day_param = request.GET.get('day', '').strip()
        initial_day = int(day_param) if day_param.isdigit() and int(day_param) >= 1 else 1
        form = StopForm(initial={'day': initial_day})

    return render(
        request,
        'trips/stop_form.html',
        {'form': form, 'trip': trip},
    )


@login_required
def stop_detail(request, pk, stop_id):
    """Display full details and notes for a single timeline stop."""
    trip, _ = _get_trip_and_member(pk, request.user)
    stop = get_object_or_404(Stop, pk=stop_id, trip=trip)
    return render(request, 'trips/stop_detail.html', {'trip': trip, 'stop': stop})


@login_required
def checklist_toggle(request, pk, item_id):
    """Toggle a packing checklist item's packed status via POST."""
    trip, _ = _get_trip_and_member(pk, request.user)
    item = get_object_or_404(ChecklistItem, pk=item_id, trip=trip)

    if request.method != 'POST':
        return HttpResponseNotAllowed(['POST'])

    item.packed = not item.packed
    item.save()
    return redirect(f"{reverse('trip_detail', args=[trip.pk])}?tab=pack")


@login_required
def settle_up(request, pk):
    """Show each member's net balance and the list of settle-up payments."""
    trip, _ = _get_trip_and_member(pk, request.user)
    summary = calculate_settle_up(trip)

    return render(
        request,
        'trips/settle_up.html',
        {
            'trip': trip,
            'total_spent': summary['total_spent'],
            'balances': summary['balances'],
            'transfers': summary['transfers'],
        },
    )
