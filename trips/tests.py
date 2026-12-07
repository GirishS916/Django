from datetime import date, time, timedelta

from django.contrib.auth.models import User
from django.db import IntegrityError
from django.test import TestCase
from django.urls import reverse

from .models import ItineraryItem, Member, Trip, TripIdea


class Step1ModelTests(TestCase):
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

    def test_trip_generates_join_code_and_computes_dates(self):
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


class Step2AuthTests(TestCase):
    def test_signup_login_logout_render_and_flow(self):
        self.assertEqual(self.client.get(reverse('login')).status_code, 200)
        self.assertEqual(self.client.get(reverse('signup')).status_code, 200)

        res = self.client.post(
            reverse('signup'),
            {
                'username': 'step2user',
                'email': 'step2@example.com',
                'password1': 'StrongPass123!',
                'password2': 'StrongPass123!',
            },
        )
        self.assertEqual(res.status_code, 302)
        self.assertTrue(User.objects.filter(username='step2user').exists())

        logout_res = self.client.post(reverse('logout'))
        self.assertEqual(logout_res.status_code, 302)


class Step3DiscoverTests(TestCase):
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

    def test_discover_search_and_category_cookie(self):
        res = self.client.get(reverse('discover') + '?category=treks')
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, 'Kasol weekend trek')
        self.assertNotContains(res, 'Gokarna beach escape')
        self.assertEqual(res.cookies['last_category'].value, 'treks')

        # Subsequent visit without ?category= uses cookie default.
        res2 = self.client.get(reverse('discover'))
        self.assertEqual(res2.status_code, 200)
        self.assertContains(res2, 'Kasol weekend trek')
        self.assertNotContains(res2, 'Gokarna beach escape')

        # Search query with Q objects.
        res3 = self.client.get(reverse('discover') + '?q=cliff&category=')
        self.assertEqual(res3.status_code, 200)
        self.assertContains(res3, 'Gokarna beach escape')

    def test_idea_detail_renders(self):
        res = self.client.get(reverse('idea_detail', args=[self.trek.slug]))
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, 'Start a trip')
