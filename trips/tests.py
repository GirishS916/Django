from datetime import date, time, timedelta

from django.conf import settings
from django.contrib.auth.models import User
from django.db import IntegrityError
from django.test import TestCase, override_settings
from django.urls import reverse

from .forms import ExpenseForm, ItineraryItemForm
from .models import (
    Activity,
    ChecklistItem,
    ContactMessage,
    Expense,
    IdeaStop,
    ItineraryItem,
    Member,
    Trip,
    TripIdea,
)
from .services import calculate_settle_up, calculate_split_stats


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


class AuthDiscoverAndWishlistTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='riya_test', password='demo12345')
        self.ideas = []
        for idx in range(11):
            cat = 'treks' if idx % 2 == 0 else 'beaches'
            self.ideas.append(
                TripIdea.objects.create(
                    title=f'Idea {idx:02d}',
                    slug=f'idea-{idx:02d}',
                    region='Himachal Pradesh' if cat == 'treks' else 'Karnataka',
                    category=cat,
                    nights=2,
                    days=3,
                    difficulty='easy',
                    summary='Scenic route.',
                    typical_budget=4000 + idx * 100,
                    shape='peak' if cat == 'treks' else 'sun',
                )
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

    def test_discover_search_cookie_and_pagination_preserves_params(self):
        res = self.client.get(reverse('discover') + '?category=treks')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.cookies['last_category'].value, 'treks')

        res2 = self.client.get(reverse('discover'))
        self.assertContains(res2, 'Idea 00')
        self.assertNotContains(res2, 'Idea 01')

        # All categories -> 11 ideas -> 2 pages (9 per page), preserves ?q=Idea
        page2 = self.client.get(reverse('discover') + '?q=Idea&category=&page=2')
        self.assertEqual(page2.status_code, 200)
        self.assertContains(page2, 'q=Idea')

    def test_wishlist_toggle_and_anonymous_redirect(self):
        idea = self.ideas[0]
        save_url = reverse('idea_save', args=[idea.slug])

        anon_res = self.client.post(save_url)
        self.assertEqual(anon_res.status_code, 302)
        self.assertIn('/accounts/login/', anon_res.url)

        self.client.force_login(self.user)
        add_res = self.client.post(save_url, {'next': reverse('saved_ideas')})
        self.assertEqual(add_res.status_code, 302)
        self.assertTrue(idea.saved_by.filter(pk=self.user.pk).exists())
        self.assertContains(self.client.get(reverse('saved_ideas')), idea.title)

        remove_res = self.client.post(save_url, {'next': reverse('saved_ideas')})
        self.assertEqual(remove_res.status_code, 302)
        self.assertFalse(idea.saved_by.filter(pk=self.user.pk).exists())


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

    def test_non_member_gets_404_on_trip_and_activity_feed(self):
        self.client.force_login(self.outsider)
        for url in (
            reverse('trip_detail', args=[self.trip.pk]),
            reverse('trip_detail', args=[self.trip.pk]) + '?tab=activity',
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
                'category': 'food',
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
                'category': 'travel',
                'amount': 500,
                'description': 'Cross trip',
                'date': str(date.today()),
            },
            trip=self.trip,
        )
        self.assertFalse(form.is_valid())
        self.assertIn('paid_by', form.errors)

    def test_split_stats_and_empty_trip_do_not_crash(self):
        empty_stats = calculate_split_stats(self.trip)
        self.assertEqual(empty_stats['total_spent'], 0)
        self.assertEqual(empty_stats['remaining_budget'], 10000)
        self.assertIsNone(empty_stats['biggest_expense'])

        Expense.objects.create(
            trip=self.trip, paid_by=self.aman_m, category='travel',
            amount=3000, description='Bus', date=date.today(),
        )
        Expense.objects.create(
            trip=self.trip, paid_by=self.riya_m, category='food',
            amount=1000, description='Lunch', date=date.today(),
        )
        stats = calculate_split_stats(self.trip)
        self.assertEqual(stats['total_spent'], 4000)
        self.assertEqual(stats['remaining_budget'], 6000)
        self.assertEqual(stats['percent_used'], 40)
        self.assertEqual(stats['biggest_expense'].amount, 3000)
        cat_totals = {c['category']: c['total'] for c in stats['by_category']}
        self.assertEqual(cat_totals, {'travel': 3000, 'food': 1000})

    def test_expense_filter_by_category_and_member(self):
        Expense.objects.create(
            trip=self.trip, paid_by=self.aman_m, category='travel',
            amount=2500, description='Volvo Bus', date=date.today(),
        )
        Expense.objects.create(
            trip=self.trip, paid_by=self.riya_m, category='food',
            amount=900, description='Cafe Lunch', date=date.today(),
        )
        self.client.force_login(self.aman)
        res = self.client.get(
            reverse('trip_detail', args=[self.trip.pk]) + f'?tab=split&cat=food&member={self.riya_m.pk}'
        )
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, 'Cafe Lunch')
        self.assertEqual([e.description for e in res.context['expenses']], ['Cafe Lunch'])

    def test_settle_up_balances_sum_to_zero_and_rsvp_out_changes_split(self):
        self.karan_m.rsvp = Member.RSVP_OUT
        self.karan_m.save()
        Expense.objects.create(
            trip=self.trip, paid_by=self.aman_m, category='stay',
            amount=1000, description='Camp stay', date=date.today(),
        )
        summary = calculate_settle_up(self.trip)
        self.assertEqual(sum(row['net'] for row in summary['balances']), 0)
        by_user = {row['member'].user.username: row for row in summary['balances']}
        self.assertEqual(by_user['karan']['owed'], 0)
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
        self.assertEqual(self.client.post(reverse('invite_reset', args=[self.trip.pk])).status_code, 403)
        self.assertEqual(self.client.post(reverse('invite_toggle', args=[self.trip.pk])).status_code, 403)

    def test_duplicate_stop_time_rejected_and_optional_cost_creates_expense_and_activity(self):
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
        self.assertEqual(item.expense.category, 'stay')
        self.assertTrue(Activity.objects.filter(trip=self.trip, verb='added a stop').exists())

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

    def test_invite_links_join_reset_toggle_anonymous_and_idempotent(self):
        join_url = reverse('join', args=[self.trip.join_code])

        # Anonymous GET shows preview; anonymous POST redirects to login with ?next=.
        self.assertEqual(self.client.get(join_url).status_code, 200)
        anon_post = self.client.post(join_url)
        self.assertEqual(anon_post.status_code, 302)
        self.assertIn(f'?next={join_url}', anon_post.url)

        # Logged-in outsider joins cleanly and activity is logged.
        self.client.force_login(self.outsider)
        self.assertEqual(self.client.post(join_url).status_code, 302)
        self.assertEqual(Member.objects.filter(trip=self.trip, user=self.outsider).count(), 1)
        self.assertTrue(Activity.objects.filter(trip=self.trip, verb='joined the trip').exists())

        # Joining twice does not duplicate membership.
        self.assertEqual(self.client.post(join_url).status_code, 302)
        self.assertEqual(Member.objects.filter(trip=self.trip, user=self.outsider).count(), 1)

        # Organizer resets link -> old code returns 404, new code works.
        old_code = self.trip.join_code
        self.client.force_login(self.aman)
        self.assertEqual(self.client.post(reverse('invite_reset', args=[self.trip.pk])).status_code, 302)
        self.trip.refresh_from_db()
        self.assertNotEqual(self.trip.join_code, old_code)
        self.assertEqual(self.client.get(reverse('join', args=[old_code])).status_code, 404)

        # Organizer toggles link off -> new code returns 404.
        self.assertEqual(self.client.post(reverse('invite_toggle', args=[self.trip.pk])).status_code, 302)
        self.assertEqual(self.client.get(reverse('join', args=[self.trip.join_code])).status_code, 404)

    def test_my_trips_tabs_and_pagination_preserve_show(self):
        today = date.today()
        past_trip = Trip.objects.create(
            name='Past Trek', destination='Goa',
            start_date=today - timedelta(days=10), end_date=today - timedelta(days=8),
            budget=2000, created_by=self.aman,
        )
        Member.objects.create(trip=past_trip, user=self.aman, role=Member.ROLE_ORGANIZER)

        ongoing_trip = Trip.objects.create(
            name='Live Camp', destination='Rishikesh',
            start_date=today - timedelta(days=1), end_date=today + timedelta(days=1),
            budget=3000, created_by=self.aman,
        )
        Member.objects.create(trip=ongoing_trip, user=self.aman, role=Member.ROLE_ORGANIZER)

        for idx in range(6):
            extra = Trip.objects.create(
                name=f'Future {idx}', destination='Manali',
                start_date=today + timedelta(days=20 + idx), end_date=today + timedelta(days=22 + idx),
                budget=3000, created_by=self.aman,
            )
            Member.objects.create(trip=extra, user=self.aman, role=Member.ROLE_ORGANIZER)

        self.client.force_login(self.aman)
        upcoming_res = self.client.get(reverse('trip_list') + '?show=upcoming')
        self.assertContains(upcoming_res, 'Hampta Pass')
        self.assertContains(upcoming_res, 'show=upcoming&page=2')
        self.assertNotContains(upcoming_res, 'Past Trek')

        past_res = self.client.get(reverse('trip_list') + '?show=past')
        self.assertContains(past_res, 'Past Trek')
        self.assertNotContains(past_res, 'Hampta Pass')

        ongoing_res = self.client.get(reverse('trip_list') + '?show=ongoing')
        self.assertContains(ongoing_res, 'Live Camp')

    def test_activity_logged_on_expense(self):
        self.client.force_login(self.riya)
        self.client.post(
            reverse('expense_create', args=[self.trip.pk]),
            {
                'paid_by': self.riya_m.pk,
                'category': 'food',
                'amount': 1600,
                'description': 'Dinner',
                'date': str(date.today()),
            },
        )
        self.assertTrue(Activity.objects.filter(trip=self.trip, verb='added an expense').exists())
        feed_res = self.client.get(reverse('trip_detail', args=[self.trip.pk]) + '?tab=activity')
        self.assertContains(feed_res, 'added an expense')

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


class ContactTests(TestCase):
    def setUp(self):
        self.url = reverse('contact')
        self.user = User.objects.create_user(
            username='meera_contact',
            password='demo12345',
            email='meera@example.com',
            first_name='Meera',
            last_name='Nair',
        )
        self.admin = User.objects.create_superuser(
            username='admin_contact',
            password='demo12345',
            email='admin@example.com',
        )

    def test_get_contact_renders_info(self):
        res = self.client.get(self.url)
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, settings.CONTACT_INFO['name'])
        self.assertContains(res, settings.CONTACT_INFO['phone'])
        self.assertContains(res, settings.CONTACT_INFO['email'])

    def test_valid_post_creates_message_and_redirects(self):
        res = self.client.post(
            self.url,
            {
                'name': 'Riya Sharma',
                'email': 'riya@example.com',
                'subject': 'feedback',
                'message': 'Love how easy the settle-up calculator is!',
            },
            follow=True,
        )
        self.assertRedirects(res, self.url)
        self.assertEqual(ContactMessage.objects.count(), 1)
        msg = ContactMessage.objects.first()
        self.assertIsNone(msg.user)
        self.assertEqual(msg.name, 'Riya Sharma')
        self.assertEqual(msg.subject, 'feedback')
        self.assertContains(res, "Thanks, your message is in. I&#x27;ll reply soon.")

    def test_invalid_post_saves_nothing_and_shows_errors(self):
        res = self.client.post(
            self.url,
            {
                'name': 'A',
                'email': 'not-an-email',
                'subject': 'bug',
                'message': 'Too short',
            },
        )
        self.assertEqual(res.status_code, 200)
        self.assertEqual(ContactMessage.objects.count(), 0)
        form = res.context['form']
        self.assertIn('name', form.errors)
        self.assertIn('email', form.errors)
        self.assertIn('message', form.errors)

    def test_honeypot_filled_ignores_without_saving(self):
        res = self.client.post(
            self.url,
            {
                'name': 'Bot User',
                'email': 'bot@example.com',
                'subject': 'other',
                'message': 'Automated spam submission long enough to pass length.',
                'website': 'https://spam.example.com',
            },
        )
        self.assertRedirects(res, self.url)
        self.assertEqual(ContactMessage.objects.count(), 0)

    def test_second_post_within_30_seconds_throttled(self):
        first = self.client.post(
            self.url,
            {
                'name': 'Karan',
                'email': 'karan@example.com',
                'subject': 'question',
                'message': 'How do I invite friends who lost the old link?',
            },
        )
        self.assertRedirects(first, self.url)
        self.assertEqual(ContactMessage.objects.count(), 1)

        second = self.client.post(
            self.url,
            {
                'name': 'Karan',
                'email': 'karan@example.com',
                'subject': 'question',
                'message': 'Sending another message right away inside 30 seconds.',
            },
        )
        self.assertEqual(second.status_code, 200)
        self.assertEqual(ContactMessage.objects.count(), 1)
        self.assertContains(
            second,
            'Please wait a few seconds before sending another message.',
        )

    def test_logged_in_user_prefills_and_attaches_user(self):
        self.client.force_login(self.user)
        get_res = self.client.get(self.url)
        self.assertEqual(get_res.status_code, 200)
        self.assertEqual(get_res.context['form'].initial['name'], 'Meera Nair')
        self.assertEqual(get_res.context['form'].initial['email'], 'meera@example.com')

        post_res = self.client.post(
            self.url,
            {
                'name': 'Meera Nair',
                'email': 'meera@example.com',
                'subject': 'question',
                'message': 'Can we export the packing list before leaving?',
            },
        )
        self.assertRedirects(post_res, self.url)
        msg = ContactMessage.objects.get()
        self.assertEqual(msg.user, self.user)

    def test_admin_actions_mark_read_and_unread(self):
        msg = ContactMessage.objects.create(
            name='Aman',
            email='aman@example.com',
            subject='other',
            message='Checking the admin read and unread bulk actions.',
        )
        self.assertFalse(msg.is_read)

        self.client.force_login(self.admin)
        changelist_url = reverse('admin:trips_contactmessage_changelist')

        res_read = self.client.post(
            changelist_url,
            {'action': 'mark_as_read', '_selected_action': [str(msg.pk)]},
            follow=True,
        )
        self.assertEqual(res_read.status_code, 200)
        msg.refresh_from_db()
        self.assertTrue(msg.is_read)

        res_unread = self.client.post(
            changelist_url,
            {'action': 'mark_as_unread', '_selected_action': [str(msg.pk)]},
            follow=True,
        )
        self.assertEqual(res_unread.status_code, 200)
        msg.refresh_from_db()
        self.assertFalse(msg.is_read)
