from datetime import date
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand

from trips.models import ChecklistItem, Expense, Member, Stop, Trip


class Command(BaseCommand):
    help = 'Seed demo users, a sample trek, expenses, and checklist items.'

    def handle(self, *args, **options):
        # Create demo users idempotently.
        demo_users = {}
        for username in ('alice', 'bob', 'charlie'):
            user, created = User.objects.get_or_create(username=username)
            if created:
                user.set_password('demo1234')
                user.save()
            demo_users[username] = user

        trip, trip_created = Trip.objects.get_or_create(
            name='Hampta Pass Trek',
            created_by=demo_users['alice'],
            defaults={
                'destination': 'Manali, Himachal Pradesh',
                'start_date': date(2026, 6, 10),
                'end_date': date(2026, 6, 15),
                'budget': Decimal('15000.00'),
            },
        )

        alice_member, _ = Member.objects.get_or_create(
            trip=trip,
            user=demo_users['alice'],
            defaults={'role': Member.ROLE_ORGANIZER},
        )
        bob_member, _ = Member.objects.get_or_create(
            trip=trip,
            user=demo_users['bob'],
            defaults={'role': Member.ROLE_MEMBER},
        )
        charlie_member, _ = Member.objects.get_or_create(
            trip=trip,
            user=demo_users['charlie'],
            defaults={'role': Member.ROLE_MEMBER},
        )

        if trip_created or not trip.expenses.exists():
            Expense.objects.create(
                trip=trip,
                paid_by=alice_member,
                amount=Decimal('4500.00'),
                description='Bus tickets from Delhi to Manali',
                date=date(2026, 6, 10),
            )
            Expense.objects.create(
                trip=trip,
                paid_by=bob_member,
                amount=Decimal('2100.00'),
                description='Camping gear and tent rental',
                date=date(2026, 6, 11),
            )
            Expense.objects.create(
                trip=trip,
                paid_by=charlie_member,
                amount=Decimal('900.00'),
                description='Trail snacks and first-aid kit',
                date=date(2026, 6, 11),
            )

        if trip_created or not trip.checklist_items.exists():
            ChecklistItem.objects.create(
                trip=trip,
                item='Trekking poles',
                packed=True,
                assigned_to=alice_member,
            )
            ChecklistItem.objects.create(
                trip=trip,
                item='Rain ponchos',
                packed=False,
                assigned_to=bob_member,
            )
            ChecklistItem.objects.create(
                trip=trip,
                item='Headlamps + extra batteries',
                packed=False,
                assigned_to=charlie_member,
            )
            ChecklistItem.objects.create(
                trip=trip,
                item='First-aid kit',
                packed=True,
                assigned_to=None,
            )

        if trip_created or not trip.stops.exists():
            Stop.objects.create(
                trip=trip,
                day=1,
                title='Arrive at Manali Basecamp',
                duration_minutes=90,
                notes='Check in, pick up permits, and meet the trek lead.',
                is_next_up=False,
            )
            Stop.objects.create(
                trip=trip,
                day=1,
                title='Acclimatization Walk to Hadimba',
                duration_minutes=150,
                notes='Easy forest walk to warm up legs and test boots.',
                is_next_up=True,
            )
            Stop.objects.create(
                trip=trip,
                day=2,
                title='Drive to Jobra & Hike to Chika',
                duration_minutes=240,
                notes='Carry 2L water and rain shell; camp beside Rani Nallah.',
                is_next_up=False,
            )
            Stop.objects.create(
                trip=trip,
                day=3,
                title='Chika to Balu Ka Ghera',
                duration_minutes=300,
                notes='Stream crossings along the valley floor.',
                is_next_up=False,
            )

        self.stdout.write(
            self.style.SUCCESS(
                'Demo data ready! Users: alice (organizer), bob, charlie | Password: demo1234'
            )
        )
