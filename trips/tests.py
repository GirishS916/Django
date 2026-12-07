from datetime import date, time, timedelta

from django.contrib.auth.models import User
from django.db import IntegrityError
from django.test import TestCase, override_settings
from django.urls import reverse

from .forms import ExpenseForm, ItineraryItemForm
from .models import ChecklistItem, Expense, IdeaStop, ItineraryItem, Member, Trip, TripIdea
from .services import calculate_settle_up


class ModelTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='aman_test', password='demo12345')
        self.idea = TripIdea.objects.create(
            title='Test Ridge',
            slug='test-ridge',
            region='Himachal',
            category='treks',
            nights=1,
            days=2,
            difficulty='easy',
            summary='Short ridge walk.',
            typical_budget=3000,
            shape='peak',
        )

    def test_trip_join_code_and_computed_helpers(self):
        today = date.today()
        trip = Trip.objects.create(
            name='Ridge Run',
            idea=self.idea,
            destination='Kasol',
            start_date=today + timedelta(days=5),
            end_date=today + timedelta(days=7),
            budget=5000,
            created_by=self.user,
        )
        self.assertEqual(len(trip.join_code), 6)
        self.assertTrue(trip.join_code.isalnum())
        self.assertEqual(trip.day_count(), 3)
        self.assertEqual(trip.days_to_go(), 5)
        self.assertEqual(trip.status(), 'upcoming')

    def test_member_initials_and_unique_together(self):
        trip = Trip.objects.create(
            name='Lake Camp',
            destination='Tirthan',
            start_date=date.today(),
            end_date=date.today() + timedelta(days=1),
            budget=2000,
            created_by=self.user,
        )
        member = Member.objects.create(trip=trip, user=self.user, role=Member.ROLE_ORGANIZER)
        self.assertEqual(member.initials(), 'AT')
        with self.assertRaises(IntegrityError):
            Member.objects.create(trip=trip, user=self.user, role=Member.ROLE_MEMBER)

    def test_itinerary_ordering(self):
        trip = Trip.objects.create(
            name='Order Check',
            destination='Spiti',
            start_date=date.today(),
            end_date=date.today() + timedelta(days=2),
            budget=4000,
            created_by=self.user,
        )
        later = ItineraryItem.objects.create(
            trip=trip, day=1, start_time=time(14, 0), duration_minutes=60, title='Lunch'
        )
        earlier = ItineraryItem.objects.create(
            trip=trip, day=1, start_time=time(8, 30), duration_minutes=90, title='Start'
        )
        self.assertEqual(list(trip.itinerary_items.all()), [earlier, later])


class AuthAndDiscoverTests(TestCase):
    def setUp(self):
        self.trek = TripIdea.objects.create(
            title='Kasol weekend trek',
            slug='kasol-weekend-trek',
            region='Himachal Pradesh',
            category='treks',
            nights=2,
            days=3,
            difficulty='easy',
            summary='Pine trails along Parvati river.',
            typical_budget=4500,
            shape='peak',
        )
        self.beach = TripIdea.objects.create(
            title='Gokarna beach escape',
            slug='gokarna-beach-escape',
            region='Karnataka',
            category='beaches',
            nights=2,
            days=3,
            difficulty='easy',
            summary='Coastal cliff walk.',
            typical_budget=5200,
            shape='sun',
        )

    def test_signup_login_logout_flow(self):
        self.assertEqual(self.client.get(reverse('login')).status_code, 200)
        self.assertEqual(self.client.get(reverse('signup')).status_code, 200)
        res = self.client.post(
            reverse('signup'),
            {
                'username': 'newtraveler',
                'email': 'traveler@example.com',
                'password1': 'StrongPass123!',
                'password2': 'StrongPass123!',
            },
        )
        self.assertEqual(res.status_code, 302)
        self.assertTrue(User.objects.filter(username='newtraveler').exists())
        self.assertEqual(self.client.post(reverse('logout')).status_code, 302)

    def test_discover_search_and_category_cookie(self):
        res = self.client.get(reverse('discover') + '?category=treks')
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, 'Kasol weekend trek')
        self.assertNotContains(res, 'Gokarna beach escape')
        self.assertEqual(res.cookies['last_category'].value, 'treks')

        res2 = self.client.get(reverse('discover'))
        self.assertContains(res2, 'Kasol weekend trek')
        self.assertNotContains(res2, 'Gokarna beach escape')

        res3 = self.client.get(reverse('discover') + '?q=cliff&category=')
        self.assertContains(res3, 'Gokarna beach escape')


class WorkspaceFeatureTests(TestCase):
    def setUp(self):
        self.aman = User.objects.create_user(username='aman', password='demo12345')
        self.riya = User.objects.create_user(username='riya', password='demo12345')
        self.karan = User.objects.create_user(username='karan', password='demo12345')
        self.outsider = User.objects.create_user(username='outsider', password='demo12345')

        start = date.today() + timedelta(days=10)
        self.trip = Trip.objects.create(
            name='Hampta Pass',
            destination='Manali',
            start_date=start,
            end_date=start + timedelta(days=2),
            budget=10000,
            created_by=self.aman,
        )
        self.aman_m = Member.objects.create(trip=self.trip, user=self.aman, role=Member.ROLE_ORGANIZER)
        self.riya_m = Member.objects.create(trip=self.trip, user=self.riya, role=Member.ROLE_MEMBER)
        self.karan_m = Member.objects.create(trip=self.trip, user=self.karan, role=Member.ROLE_MEMBER)

    def test_non_member_gets_404_on_trip(self):
        self.client.force_login(self.outsider)
        for url in (
            reverse('trip_detail', args=[self.trip.pk]),
            reverse('trip_edit', args=[self.trip.pk]),
            reverse('trip_delete', args=[self.trip.pk]),
            reverse('stop_create', args=[self.trip.pk]),
            reverse('expense_create', args=[self.trip.pk]),
            reverse('checklist_create', args=[self.trip.pk]),
        ):
            self.assertEqual(self.client.get(url).status_code, 404)

    def test_negative_expense_rejected(self):
        self.client.force_login(self.riya)
        res = self.client.post(
            reverse('expense_create', args=[self.trip.pk]),
            {
                'paid_by': self.riya_m.pk,
                'amount': -100,
                'description': 'Invalid',
                'date': str(date.today()),
            },
        )
        self.assertEqual(res.status_code, 200)
        self.assertFalse(Expense.objects.filter(trip=self.trip).exists())

        other_trip = Trip.objects.create(
            name='Other',
            destination='Goa',
            start_date=date.today(),
            end_date=date.today() + timedelta(days=1),
            budget=3000,
            created_by=self.outsider,
        )
        other_m = Member.objects.create(trip=other_trip, user=self.outsider, role=Member.ROLE_ORGANIZER)
        form = ExpenseForm(
            data={
                'paid_by': other_m.pk,
                'amount': 500,
                'description': 'Cross trip',
                'date': str(date.today()),
            },
            trip=self.trip,
        )
        self.assertFalse(form.is_valid())
        self.assertIn('paid_by', form.errors)

    def test_settle_up_balances_sum_to_zero(self):
        Expense.objects.create(
            trip=self.trip,
            paid_by=self.aman_m,
            amount=1000,
            description='Bus',
            date=date.today(),
        )
        Expense.objects.create(
            trip=self.trip,
            paid_by=self.riya_m,
            amount=200,
            description='Snacks',
            date=date.today(),
        )
        summary = calculate_settle_up(self.trip)
        self.assertEqual(sum(row['net'] for row in summary['balances']), 0)

        nets = {row['member'].pk: row['net'] for row in summary['balances']}
        for transfer in summary['transfers']:
            nets[transfer['from_member'].pk] += transfer['amount']
            nets[transfer['to_member'].pk] -= transfer['amount']
        for net in nets.values():
            self.assertEqual(net, 0)

    def test_rsvp_out_changes_the_split(self):
        self.karan_m.rsvp = Member.RSVP_OUT
        self.karan_m.save()

        Expense.objects.create(
            trip=self.trip,
            paid_by=self.aman_m,
            amount=1000,
            description='Camp stay',
            date=date.today(),
        )
        summary = calculate_settle_up(self.trip)
        by_user = {row['member'].user.username: row for row in summary['balances']}
        self.assertEqual(by_user['karan']['owed'], 0)
        self.assertEqual(by_user['karan']['net'], 0)
        self.assertEqual(by_user['riya']['owed'], 500)
        self.assertEqual(by_user['aman']['net'], 500)

    def test_non_organizer_cannot_edit_delete_or_remove_member(self):
        self.client.force_login(self.riya)
        edit_res = self.client.post(
            reverse('trip_edit', args=[self.trip.pk]),
            {
                'name': 'Renamed',
                'destination': 'Manali',
                'start_date': str(self.trip.start_date),
                'end_date': str(self.trip.end_date),
                'budget': 10000,
            },
        )
        self.assertEqual(edit_res.status_code, 403)
        self.assertEqual(self.client.post(reverse('trip_delete', args=[self.trip.pk])).status_code, 403)
        self.assertEqual(self.client.post(reverse('member_remove', args=[self.karan_m.pk])).status_code, 403)
        self.assertTrue(Trip.objects.filter(pk=self.trip.pk).exists())

    def test_duplicate_stop_time_rejected_and_optional_cost_creates_expense(self):
        self.client.force_login(self.aman)
        res = self.client.post(
            reverse('stop_create', args=[self.trip.pk]),
            {
                'day': 1,
                'start_time': '09:00',
                'duration_minutes': 90,
                'title': 'Check in',
                'category': 'stay',
                'notes': 'Front desk',
                'cost': 1500,
                'paid_by': self.aman_m.pk,
            },
        )
        self.assertEqual(res.status_code, 302)
        item = ItineraryItem.objects.get(trip=self.trip, title='Check in')
        self.assertIsNotNone(item.expense)
        self.assertEqual(item.expense.amount, 1500)

        dup_form = ItineraryItemForm(
            data={
                'day': 1,
                'start_time': '09:00',
                'duration_minutes': 45,
                'title': 'Overlap',
                'category': 'food',
            },
            trip=self.trip,
        )
        self.assertFalse(dup_form.is_valid())

    def test_join_code_adds_user_as_member(self):
        self.client.force_login(self.outsider)
        join_url = reverse('join_trip', args=[self.trip.join_code])
        self.assertEqual(self.client.get(join_url).status_code, 200)
        res = self.client.post(join_url)
        self.assertEqual(res.status_code, 302)
        self.assertTrue(Member.objects.filter(trip=self.trip, user=self.outsider).exists())

    def test_session_remembers_last_trip_tab_and_day(self):
        self.client.force_login(self.aman)
        self.client.get(reverse('trip_detail', args=[self.trip.pk]) + '?tab=timeline&day=2')
        discover_res = self.client.get(reverse('discover'))
        self.assertContains(discover_res, 'Continue planning: Hampta Pass')

        reopen_res = self.client.get(reverse('trip_detail', args=[self.trip.pk]))
        self.assertEqual(reopen_res.context['active_tab'], 'timeline')
        self.assertEqual(reopen_res.context['selected_day'], 2)

        split_res = self.client.get(reverse('trip_detail', args=[self.trip.pk]) + '?tab=split')
        self.assertEqual(split_res.status_code, 200)

    def test_checklist_toggle_post(self):
        item = ChecklistItem.objects.create(trip=self.trip, item='Torch', packed=False)
        self.client.force_login(self.riya)
        url = reverse('checklist_toggle', args=[item.pk])
        self.assertEqual(self.client.get(url).status_code, 405)
        self.assertEqual(self.client.post(url).status_code, 302)
        item.refresh_from_db()
        self.assertTrue(item.packed)

    @override_settings(DEBUG=False, ALLOWED_HOSTS=['testserver', 'localhost'])
    def test_custom_404_and_403_templates(self):
        self.client.force_login(self.outsider)
        res_404 = self.client.get(reverse('trip_detail', args=[self.trip.pk]))
        self.assertEqual(res_404.status_code, 404)
        self.assertTemplateUsed(res_404, '404.html')

        self.client.force_login(self.riya)
        res_403 = self.client.post(reverse('trip_delete', args=[self.trip.pk]))
        self.assertEqual(res_403.status_code, 403)
        self.assertTemplateUsed(res_403, '403.html')

    def test_creating_trip_from_idea_copies_all_ideastops(self):
        idea = TripIdea.objects.create(
            title='Chopta Star Camp',
            slug='chopta-copy-test',
            region='Uttarakhand',
            category='weekends',
            nights=2,
            days=3,
            difficulty='easy',
            summary='Stargazing trek.',
            typical_budget=4800,
            shape='lantern',
        )
        IdeaStop.objects.create(
            idea=idea, day=1, start_time=time(8, 0), duration_minutes=120,
            title='Drive to Chopta', category='travel', notes='Meet at 8am',
        )
        IdeaStop.objects.create(
            idea=idea, day=2, start_time=time(6, 30), duration_minutes=180,
            title='Summit Chandrashila', category='trek', notes='Carry headlamp',
        )

        self.client.force_login(self.aman)
        res = self.client.post(
            reverse('trip_create') + f'?idea={idea.pk}',
            {
                'name': 'Our Chopta Trip',
                'destination': 'Uttarakhand',
                'start_date': str(date.today() + timedelta(days=5)),
                'end_date': str(date.today() + timedelta(days=7)),
                'budget': 5000,
            },
            follow=True,
        )
        self.assertEqual(res.status_code, 200)
        created_trip = Trip.objects.get(name='Our Chopta Trip')
        self.assertEqual(created_trip.itinerary_items.count(), 2)
        self.assertContains(res, 'We copied 2 stops from the idea. Edit them anytime.')
