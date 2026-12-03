from decimal import Decimal

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.core.exceptions import PermissionDenied
from django.db.models import Sum
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render

from .forms import TripForm
from .models import Member, Trip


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


def signup(request):
    """Create a new user account and log the user in."""
    if request.user.is_authenticated:
        return redirect(settings.LOGIN_REDIRECT_URL)

    if request.method == 'POST':
        form = UserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, 'Account created! Welcome to WhereTo.')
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
    """Display trip summary, members, expenses, and packing checklist."""
    trip, current_member = _get_trip_and_member(pk, request.user)
    members = trip.members.select_related('user').order_by('role', 'user__username')
    expenses = trip.expenses.select_related('paid_by__user')
    checklist_items = trip.checklist_items.select_related('assigned_to__user')
    total_spent = expenses.aggregate(total=Sum('amount'))['total'] or Decimal('0.00')
    remaining_budget = trip.budget - total_spent

    context = {
        'trip': trip,
        'current_member': current_member,
        'is_organizer': current_member.role == Member.ROLE_ORGANIZER,
        'members': members,
        'expenses': expenses,
        'checklist_items': checklist_items,
        'total_spent': total_spent,
        'remaining_budget': remaining_budget,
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
