from datetime import timedelta
import time
from urllib.parse import urlencode

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Q, Sum
from django.http import Http404, HttpResponseNotAllowed
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme

from .forms import (
    ChecklistItemForm,
    ContactForm,
    ExpenseFilterForm,
    ExpenseForm,
    ItineraryItemForm,
    SearchForm,
    SignUpForm,
    TripForm,
)
from .models import ChecklistItem, Expense, ItineraryItem, Member, Trip, TripIdea
from .services import calculate_settle_up, calculate_split_stats, log_activity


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

    saved_ids = set()
    if request.user.is_authenticated:
        saved_ids = set(request.user.saved_ideas.values_list('pk', flat=True))

    paginator = Paginator(ideas, 9)
    page_obj = paginator.get_page(request.GET.get('page'))

    query_params = request.GET.copy()
    query_params.pop('page', None)
    filter_query = query_params.urlencode()

    context = {
        'form': form,
        'ideas': page_obj.object_list,
        'page_obj': page_obj,
        'filter_query': filter_query,
        'categories': TripIdea.CATEGORY_CHOICES,
        'selected_category': category,
        'continue_trip': continue_trip,
        'saved_ids': saved_ids,
    }
    response = render(request, 'trips/discover.html', context)

    if 'category' in request.GET:
        response.set_cookie('last_category', selected_category, max_age=30 * 24 * 60 * 60)

    return response


def idea_detail(request, slug):
    """Display full details and read-only suggested itinerary for a single TripIdea."""
    idea = get_object_or_404(TripIdea, slug=slug, is_active=True)
    idea_stops = idea.stops.all()
    is_saved = (
        request.user.is_authenticated
        and idea.saved_by.filter(pk=request.user.pk).exists()
    )
    return render(
        request,
        'trips/idea_detail.html',
        {'idea': idea, 'idea_stops': idea_stops, 'is_saved': is_saved},
    )


@login_required
def idea_save_toggle(request, slug):
    """Toggle wishlist save state for a TripIdea via POST with safe ?next redirect."""
    idea = get_object_or_404(TripIdea, slug=slug, is_active=True)
    if request.method != 'POST':
        return HttpResponseNotAllowed(['POST'])

    if idea.saved_by.filter(pk=request.user.pk).exists():
        idea.saved_by.remove(request.user)
        messages.info(request, f'Removed "{idea.title}" from saved ideas.')
    else:
        idea.saved_by.add(request.user)
        messages.success(request, f'Saved "{idea.title}" to your wishlist.')

    next_url = request.POST.get('next', '').strip()
    if next_url and url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
        return redirect(next_url)
    return redirect('idea_detail', slug=idea.slug)


@login_required
def saved_ideas(request):
    """Show the logged-in user's saved TripIdeas."""
    ideas = request.user.saved_ideas.filter(is_active=True)
    saved_ids = set(ideas.values_list('pk', flat=True))
    return render(
        request,
        'trips/saved_ideas.html',
        {'ideas': ideas, 'saved_ids': saved_ids},
    )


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
    """List user trips filtered by ?show=upcoming|ongoing|past|all and paginated."""
    show = request.GET.get('show', 'upcoming').strip()
    if show not in {'upcoming', 'ongoing', 'past', 'all'}:
        show = 'upcoming'

    today = timezone.localdate()
    trips = Trip.objects.filter(members__user=request.user).prefetch_related('members__user').distinct()

    if show == 'upcoming':
        trips = trips.filter(start_date__gt=today).order_by('start_date', 'id')
    elif show == 'ongoing':
        trips = trips.filter(start_date__lte=today, end_date__gte=today).order_by('start_date', 'id')
    elif show == 'past':
        trips = trips.filter(end_date__lt=today).order_by('-end_date', 'id')
    else:
        trips = trips.order_by('start_date', 'id')

    paginator = Paginator(trips, 6)
    page_obj = paginator.get_page(request.GET.get('page'))

    return render(
        request,
        'trips/trip_list.html',
        {
            'trips': page_obj.object_list,
            'page_obj': page_obj,
            'show': show,
            'filter_query': urlencode({'show': show}),
        },
    )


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
            if idea is not None:
                idea_stops = list(idea.stops.all())
                if idea_stops:
                    ItineraryItem.objects.bulk_create([
                        ItineraryItem(
                            trip=trip,
                            day=stop.day,
                            start_time=stop.start_time,
                            duration_minutes=stop.duration_minutes,
                            title=stop.title,
                            category=stop.category,
                            notes=stop.notes,
                        )
                        for stop in idea_stops
                    ])
                    messages.success(
                        request,
                        f'We copied {len(idea_stops)} stops from the idea. Edit them anytime.',
                    )
                else:
                    messages.success(request, f'Trip "{trip.name}" created.')
            else:
                messages.success(request, f'Trip "{trip.name}" created.')
            log_activity(trip, request.user, 'created the trip', trip.name)
            return redirect('trip_detail', pk=trip.pk)
    else:
        initial = {}
        if idea is not None:
            start = timezone.localdate() + timedelta(days=14)
            # Trip length from idea is nights + 1 days.
            end = start + timedelta(days=idea.nights)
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

    valid_tabs = {'timeline', 'split', 'pack', 'activity'}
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

    request.session['last_trip_id'] = trip.pk
    request.session['last_tab'] = active_tab
    request.session['last_day'] = selected_day

    all_items = trip.itinerary_items.select_related('expense')
    itinerary_items = all_items.filter(day=selected_day) if selected_day else all_items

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
    expense_filter_form = ExpenseFilterForm(request.GET or None, trip=trip)
    if expense_filter_form.is_valid():
        cat_filter = expense_filter_form.cleaned_data.get('cat')
        member_filter = expense_filter_form.cleaned_data.get('member')
        sort_by = expense_filter_form.cleaned_data.get('sort') or 'newest'
        if cat_filter:
            expenses = expenses.filter(category=cat_filter)
        if member_filter:
            expenses = expenses.filter(paid_by=member_filter)
        if sort_by == 'oldest':
            expenses = expenses.order_by('date', 'id')
        elif sort_by == 'amount':
            expenses = expenses.order_by('-amount', '-date', '-id')
        else:
            expenses = expenses.order_by('-date', '-id')

    checklist_items = trip.checklist_items.select_related('assigned_to__user')
    activities = trip.activities.select_related('actor')[:20]
    settle_summary = calculate_settle_up(trip)
    split_stats = calculate_split_stats(trip)
    total_spent = split_stats['total_spent']

    words = trip.name.split()
    title_prefix = ' '.join(words[:-1]) if len(words) > 1 else ''
    title_highlight = words[-1] if words else trip.name

    invite_url = request.build_absolute_uri(reverse('join', args=[trip.join_code]))

    context = {
        'trip': trip,
        'invite_url': invite_url,
        'title_prefix': title_prefix,
        'title_highlight': title_highlight,
        'current_member': current_member,
        'is_organizer': current_member.role == Member.ROLE_ORGANIZER,
        'rsvp_choices': Member.RSVP_CHOICES,
        'active_tab': active_tab,
        'selected_day': selected_day,
        'day_choices': day_choices,
        'itinerary_items': itinerary_items,
        'next_stop_id': next_stop_id,
        'members': members,
        'expenses': expenses,
        'expense_filter_form': expense_filter_form,
        'total_spent': total_spent,
        'split_stats': split_stats,
        'settle_summary': settle_summary,
        'checklist_items': checklist_items,
        'activities': activities,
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
            log_activity(trip, request.user, 'updated trip details', trip.name)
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


STOP_TO_EXPENSE_CATEGORY = {
    'travel': 'travel',
    'food': 'food',
    'stay': 'stay',
    'trek': 'activity',
    'other': 'other',
}


def _sync_stop_expense(trip, item, cost, paid_by):
    """Create, update, or remove the Expense linked to an ItineraryItem."""
    stop_date = trip.start_date + timedelta(days=item.day - 1)
    expense_category = STOP_TO_EXPENSE_CATEGORY.get(item.category, 'other')
    if cost is not None:
        if item.expense_id:
            expense = item.expense
            expense.amount = cost
            expense.paid_by = paid_by
            expense.category = expense_category
            expense.description = item.title
            expense.date = stop_date
            expense.save()
        else:
            expense = Expense.objects.create(
                trip=trip,
                paid_by=paid_by,
                category=expense_category,
                amount=cost,
                description=item.title,
                date=stop_date,
            )
            item.expense = expense
            item.save()
    elif item.expense_id:
        old_expense = item.expense
        item.expense = None
        item.save()
        old_expense.delete()


@login_required
def stop_create(request, pk):
    """Add an itinerary stop to a trip, optionally creating a linked Expense."""
    trip, current_member = _get_trip_and_member(pk, request.user)

    if request.method == 'POST':
        form = ItineraryItemForm(request.POST, trip=trip)
        if form.is_valid():
            item = form.save(commit=False)
            item.trip = trip
            item.save()
            _sync_stop_expense(
                trip,
                item,
                form.cleaned_data.get('cost'),
                form.cleaned_data.get('paid_by'),
            )
            log_activity(trip, request.user, 'added a stop', item.title)
            messages.success(request, f'Added stop "{item.title}".')
            return redirect(f"{reverse('trip_detail', args=[trip.pk])}?tab=timeline&day={item.day}")
    else:
        day_param = request.GET.get('day', '').strip()
        initial_day = int(day_param) if day_param.isdigit() and 1 <= int(day_param) <= trip.day_count() else 1
        form = ItineraryItemForm(trip=trip, initial={'day': initial_day, 'paid_by': current_member})

    return render(request, 'trips/stop_form.html', {'form': form, 'trip': trip, 'is_edit': False})


@login_required
def stop_edit(request, item_id):
    """Edit an existing itinerary stop and its optional linked expense."""
    item = get_object_or_404(ItineraryItem, pk=item_id)
    trip, current_member = _get_trip_and_member(item.trip_id, request.user)

    if request.method == 'POST':
        form = ItineraryItemForm(request.POST, instance=item, trip=trip)
        if form.is_valid():
            item = form.save()
            _sync_stop_expense(
                trip,
                item,
                form.cleaned_data.get('cost'),
                form.cleaned_data.get('paid_by'),
            )
            log_activity(trip, request.user, 'updated a stop', item.title)
            messages.success(request, f'Updated stop "{item.title}".')
            return redirect(f"{reverse('trip_detail', args=[trip.pk])}?tab=timeline&day={item.day}")
    else:
        form = ItineraryItemForm(instance=item, trip=trip)

    return render(
        request,
        'trips/stop_form.html',
        {'form': form, 'trip': trip, 'item': item, 'is_edit': True},
    )


@login_required
def stop_delete(request, item_id):
    """Delete an itinerary stop (and its linked expense if present) via POST."""
    item = get_object_or_404(ItineraryItem, pk=item_id)
    trip, _ = _get_trip_and_member(item.trip_id, request.user)

    if request.method != 'POST':
        return HttpResponseNotAllowed(['POST'])

    linked_expense = item.expense
    title = item.title
    item.delete()
    if linked_expense is not None:
        linked_expense.delete()
    log_activity(trip, request.user, 'removed a stop', title)
    messages.success(request, f'Removed stop "{title}".')
    return redirect(f"{reverse('trip_detail', args=[trip.pk])}?tab=timeline")


@login_required
def expense_create(request, pk):
    """Log a shared trip expense."""
    trip, current_member = _get_trip_and_member(pk, request.user)

    if request.method == 'POST':
        form = ExpenseForm(request.POST, trip=trip)
        if form.is_valid():
            expense = form.save(commit=False)
            expense.trip = trip
            expense.save()
            log_activity(
                trip,
                request.user,
                'added an expense',
                f'₹{expense.amount:,} {expense.get_category_display()}',
            )
            messages.success(request, 'Expense added.')
            return redirect(f"{reverse('trip_detail', args=[trip.pk])}?tab=split")
    else:
        form = ExpenseForm(
            trip=trip,
            initial={'paid_by': current_member, 'date': timezone.localdate()},
        )

    return render(request, 'trips/expense_form.html', {'form': form, 'trip': trip})


@login_required
def expense_delete(request, expense_id):
    """Delete an expense via POST."""
    expense = get_object_or_404(Expense, pk=expense_id)
    trip, _ = _get_trip_and_member(expense.trip_id, request.user)

    if request.method != 'POST':
        return HttpResponseNotAllowed(['POST'])

    desc = expense.description
    expense.delete()
    log_activity(trip, request.user, 'deleted an expense', desc)
    messages.success(request, 'Expense deleted.')
    return redirect(f"{reverse('trip_detail', args=[trip.pk])}?tab=split")


@login_required
def checklist_create(request, pk):
    """Add a packing checklist item to the trip."""
    trip, _ = _get_trip_and_member(pk, request.user)

    if request.method == 'POST':
        form = ChecklistItemForm(request.POST, trip=trip)
        if form.is_valid():
            item = form.save(commit=False)
            item.trip = trip
            item.save()
            log_activity(trip, request.user, 'added a pack item', item.item)
            messages.success(request, f'Added "{item.item}" to pack list.')
            return redirect(f"{reverse('trip_detail', args=[trip.pk])}?tab=pack")
    else:
        form = ChecklistItemForm(trip=trip)

    return render(request, 'trips/checklist_form.html', {'form': form, 'trip': trip})


@login_required
def checklist_toggle(request, item_id):
    """Toggle a checklist item's packed state via POST."""
    item = get_object_or_404(ChecklistItem, pk=item_id)
    trip, _ = _get_trip_and_member(item.trip_id, request.user)

    if request.method != 'POST':
        return HttpResponseNotAllowed(['POST'])

    item.packed = not item.packed
    item.save()
    verb = 'packed an item' if item.packed else 'unpacked an item'
    log_activity(trip, request.user, verb, item.item)
    return redirect(f"{reverse('trip_detail', args=[trip.pk])}?tab=pack")


@login_required
def member_rsvp(request, member_id):
    """Allow a member to update their own RSVP status via POST."""
    target = get_object_or_404(Member, pk=member_id)
    trip, current_member = _get_trip_and_member(target.trip_id, request.user)

    if target.pk != current_member.pk:
        raise PermissionDenied('You can only update your own RSVP.')

    if request.method != 'POST':
        return HttpResponseNotAllowed(['POST'])

    rsvp = request.POST.get('rsvp', '').strip()
    valid_rsvps = {choice for choice, _ in Member.RSVP_CHOICES}
    if rsvp in valid_rsvps:
        target.rsvp = rsvp
        target.save()
        log_activity(trip, request.user, f'changed RSVP to {target.rsvp}')
        messages.success(request, f'RSVP updated to {target.get_rsvp_display()}.')

    return redirect('trip_detail', pk=trip.pk)


@login_required
def member_remove(request, member_id):
    """Allow the trip organizer to remove another member via POST."""
    target = get_object_or_404(Member, pk=member_id)
    trip, current_member = _get_trip_and_member(target.trip_id, request.user)
    _require_organizer(current_member)

    if request.method != 'POST':
        return HttpResponseNotAllowed(['POST'])

    if target.pk == current_member.pk:
        messages.error(request, 'Organizer cannot remove themselves.')
    else:
        username = target.user.username
        target.delete()
        log_activity(trip, request.user, 'removed a member', username)
        messages.success(request, f'Removed {username} from the trip.')

    return redirect(f"{reverse('trip_detail', args=[trip.pk])}?tab=split")


@login_required
def invite_reset(request, pk):
    """Organizer-only POST to generate a fresh invite join_code."""
    trip, current_member = _get_trip_and_member(pk, request.user)
    _require_organizer(current_member)
    if request.method != 'POST':
        return HttpResponseNotAllowed(['POST'])

    old_code = trip.join_code
    trip.join_code = ''
    trip.save()
    while trip.join_code == old_code:
        trip.join_code = ''
        trip.save()

    log_activity(trip, request.user, 'reset the invite link')
    messages.success(request, 'Invite link reset. The previous link no longer works.')
    return redirect('trip_detail', pk=trip.pk)


@login_required
def invite_toggle(request, pk):
    """Organizer-only POST to enable or disable the trip's invite link."""
    trip, current_member = _get_trip_and_member(pk, request.user)
    _require_organizer(current_member)
    if request.method != 'POST':
        return HttpResponseNotAllowed(['POST'])

    trip.invite_enabled = not trip.invite_enabled
    trip.save()
    verb = 'enabled the invite link' if trip.invite_enabled else 'disabled the invite link'
    log_activity(trip, request.user, verb)
    messages.info(
        request,
        'Invite link turned on.' if trip.invite_enabled else 'Invite link turned off.',
    )
    return redirect('trip_detail', pk=trip.pk)


def join_trip(request, code):
    """Show trip preview to anyone; confirm via POST (redirecting guests to login)."""
    trip = get_object_or_404(Trip, join_code=code, invite_enabled=True)

    if request.user.is_authenticated and Member.objects.filter(trip=trip, user=request.user).exists():
        return redirect('trip_detail', pk=trip.pk)

    if request.method == 'POST':
        if not request.user.is_authenticated:
            login_url = reverse('login')
            return redirect(f'{login_url}?next={request.path}')

        Member.objects.get_or_create(
            trip=trip,
            user=request.user,
            defaults={'role': Member.ROLE_MEMBER, 'rsvp': Member.RSVP_GOING},
        )
        log_activity(trip, request.user, 'joined the trip')
        messages.success(request, f'Joined "{trip.name}".')
        return redirect('trip_detail', pk=trip.pk)

    return render(
        request,
        'trips/join_confirm.html',
        {
            'trip': trip,
            'member_count': trip.members.count(),
            'organizer': trip.created_by,
        },
    )


def contact_view(request):
    """Public contact page with session-based rate limiting and honeypot check."""
    if request.method == 'POST':
        form = ContactForm(request.POST)
        now_ts = time.time()
        last_ts = request.session.get('last_contact_ts')
        throttled = last_ts is not None and (now_ts - float(last_ts)) < 30

        if form.is_valid():
            if throttled:
                form.add_error(None, 'Please wait a few seconds before sending another message.')
            elif form.cleaned_data.get('website', '').strip():
                # Honeypot field filled by a bot: ignore silently without saving.
                messages.success(request, "Thanks, your message is in. I'll reply soon.")
                return redirect('contact')
            else:
                contact_msg = form.save(commit=False)
                if request.user.is_authenticated:
                    contact_msg.user = request.user
                contact_msg.save()
                request.session['last_contact_ts'] = now_ts
                messages.success(request, "Thanks, your message is in. I'll reply soon.")
                return redirect('contact')
        elif throttled:
            form.add_error(None, 'Please wait a few seconds before sending another message.')
    else:
        initial = {}
        if request.user.is_authenticated:
            initial = {
                'name': request.user.get_full_name() or request.user.username,
                'email': request.user.email,
            }
        form = ContactForm(initial=initial)

    return render(
        request,
        'trips/contact.html',
        {
            'form': form,
            'contact_info': settings.CONTACT_INFO,
        },
    )


def custom_404(request, exception):
    """Render branded 404 page."""
    return render(request, '404.html', status=404)


def custom_403(request, exception):
    """Render branded 403 page."""
    return render(request, '403.html', status=403)
