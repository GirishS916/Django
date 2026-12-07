from datetime import date, time, timedelta

from django.contrib.auth.models import Group, Permission, User
from django.contrib.contenttypes.models import ContentType
from django.core.management.base import BaseCommand

from trips.models import ChecklistItem, Expense, ItineraryItem, Member, Trip, TripIdea


class Command(BaseCommand):
    help = 'Seed 6 TripIdeas, demo users (aman, riya, karan, meera), and a sample trip.'

    def handle(self, *args, **options):
        # Create the "Catalogue editors" admin group with change_tripidea only.
        catalogue_group, _ = Group.objects.get_or_create(name='Catalogue editors')
        idea_ct = ContentType.objects.get_for_model(TripIdea)
        change_perm = Permission.objects.filter(
            content_type=idea_ct,
            codename='change_tripidea',
        ).first()
        if change_perm:
            catalogue_group.permissions.set([change_perm])

        # 6 curated TripIdeas covering all categories and CSS glow shapes.
        ideas_data = [
            {
                'title': 'Kasol weekend trek',
                'slug': 'kasol-weekend-trek',
                'region': 'Himachal Pradesh',
                'category': 'treks',
                'nights': 2,
                'days': 3,
                'difficulty': 'easy',
                'summary': 'Pine-forest trails along the Parvati river with a hike up to Chalal and Kheerganga.',
                'typical_budget': 4500,
                'shape': 'peak',
                'is_active': True,
            },
            {
                'title': 'Triund day hike',
                'slug': 'triund-day-hike',
                'region': 'Dharamshala',
                'category': 'treks',
                'nights': 0,
                'days': 1,
                'difficulty': 'easy',
                'summary': 'Crisp ridge climb from McLeod Ganj overlooking the Dhauladhar snow wall.',
                'typical_budget': 1800,
                'shape': 'peak',
                'is_active': True,
            },
            {
                'title': 'Spiti circuit',
                'slug': 'spiti-circuit',
                'region': 'Himachal Pradesh',
                'category': 'mountains',
                'nights': 6,
                'days': 7,
                'difficulty': 'hard',
                'summary': 'High-altitude road loop across Kunzum Pass, Kaza, Key Monastery, and Chandratal.',
                'typical_budget': 18000,
                'shape': 'sphere',
                'is_active': True,
            },
            {
                'title': 'Gokarna beach escape',
                'slug': 'gokarna-beach-escape',
                'region': 'Karnataka',
                'category': 'beaches',
                'nights': 2,
                'days': 3,
                'difficulty': 'easy',
                'summary': 'Coastal cliff walk linking Kudle, Om, Half Moon, and Paradise beaches.',
                'typical_budget': 5200,
                'shape': 'sun',
                'is_active': True,
            },
            {
                'title': 'Hampta pass camp',
                'slug': 'hampta-pass-camp',
                'region': 'Manali',
                'category': 'camps',
                'nights': 4,
                'days': 5,
                'difficulty': 'moderate',
                'summary': 'Crossover valley trek from lush Kullu meadows to arid Lahaul alpine camps.',
                'typical_budget': 9500,
                'shape': 'dome',
                'is_active': True,
            },
            {
                'title': 'Chopta star camp',
                'slug': 'chopta-star-camp',
                'region': 'Uttarakhand',
                'category': 'weekends',
                'nights': 2,
                'days': 3,
                'difficulty': 'easy',
                'summary': 'Rhododendron ridges, Tungnath trail, and clear Himalayan night skies.',
                'typical_budget': 4800,
                'shape': 'lantern',
                'is_active': True,
            },
        ]

        ideas = {}
        for item in ideas_data:
            idea, _ = TripIdea.objects.update_or_create(
                slug=item['slug'],
                defaults=item,
            )
            ideas[item['slug']] = idea

        # Create demo users idempotently.
        users = {}
        for username in ('aman', 'riya', 'karan', 'meera'):
            user, created = User.objects.get_or_create(username=username)
            if created:
                user.set_password('demo12345')
                user.save()
            users[username] = user

        start = date.today() + timedelta(days=14)
        end = start + timedelta(days=2)

        trip, trip_created = Trip.objects.get_or_create(
            name='Kasol Weekend Trek',
            created_by=users['aman'],
            defaults={
                'idea': ideas['kasol-weekend-trek'],
                'destination': 'Kasol, Himachal Pradesh',
                'start_date': start,
                'end_date': end,
                'budget': 12000,
            },
        )

        aman_m, _ = Member.objects.get_or_create(
            trip=trip,
            user=users['aman'],
            defaults={'role': Member.ROLE_ORGANIZER, 'rsvp': Member.RSVP_GOING},
        )
        riya_m, _ = Member.objects.get_or_create(
            trip=trip,
            user=users['riya'],
            defaults={'role': Member.ROLE_MEMBER, 'rsvp': Member.RSVP_GOING},
        )
        karan_m, _ = Member.objects.get_or_create(
            trip=trip,
            user=users['karan'],
            defaults={'role': Member.ROLE_MEMBER, 'rsvp': Member.RSVP_GOING},
        )
        meera_m, _ = Member.objects.get_or_create(
            trip=trip,
            user=users['meera'],
            defaults={'role': Member.ROLE_MEMBER, 'rsvp': Member.RSVP_GOING},
        )

        if trip_created or not trip.expenses.exists():
            bus_exp = Expense.objects.create(
                trip=trip,
                paid_by=aman_m,
                amount=4800,
                description='Overnight Volvo tickets',
                date=start,
            )
            stay_exp = Expense.objects.create(
                trip=trip,
                paid_by=riya_m,
                amount=2400,
                description='Riverside camp stay',
                date=start,
            )
            food_exp = Expense.objects.create(
                trip=trip,
                paid_by=meera_m,
                amount=1200,
                description='Cafe lunch and trail snacks',
                date=start + timedelta(days=1),
            )
        else:
            bus_exp = trip.expenses.filter(description='Overnight Volvo tickets').first()
            stay_exp = trip.expenses.filter(description='Riverside camp stay').first()
            food_exp = trip.expenses.filter(description='Cafe lunch and trail snacks').first()

        if trip_created or not trip.itinerary_items.exists():
            ItineraryItem.objects.create(
                trip=trip,
                day=1,
                start_time=time(7, 30),
                duration_minutes=120,
                title='Reach Kasol & drop bags',
                category='travel',
                notes='Meet near the main bridge and grab morning chai.',
                expense=bus_exp,
            )
            ItineraryItem.objects.create(
                trip=trip,
                day=1,
                start_time=time(11, 0),
                duration_minutes=150,
                title='Chalal pine forest walk',
                category='trek',
                notes='Easy warm-up walk along the Parvati river.',
            )
            ItineraryItem.objects.create(
                trip=trip,
                day=1,
                start_time=time(16, 30),
                duration_minutes=180,
                title='Check in to riverside camp',
                category='stay',
                notes='Pitch tents before sunset.',
                expense=stay_exp,
            )
            ItineraryItem.objects.create(
                trip=trip,
                day=2,
                start_time=time(8, 0),
                duration_minutes=270,
                title='Trek to Kheerganga ridge',
                category='trek',
                notes='Carry 2L water and light fleece.',
            )
            ItineraryItem.objects.create(
                trip=trip,
                day=2,
                start_time=time(13, 30),
                duration_minutes=90,
                title='Trailside lunch stop',
                category='food',
                notes='Hot maggi and rajma chawal at mid-point dhaba.',
                expense=food_exp,
            )
            ItineraryItem.objects.create(
                trip=trip,
                day=3,
                start_time=time(9, 30),
                duration_minutes=150,
                title='Descend to Barshaini & bus back',
                category='travel',
                notes='Board evening bus back to Delhi.',
            )

        if trip_created or not trip.checklist_items.exists():
            ChecklistItem.objects.create(trip=trip, item='2-person dome tent', packed=True, assigned_to=aman_m)
            ChecklistItem.objects.create(trip=trip, item='First-aid & blister kit', packed=True, assigned_to=riya_m)
            ChecklistItem.objects.create(trip=trip, item='Headlamps + spare batteries', packed=False, assigned_to=karan_m)
            ChecklistItem.objects.create(trip=trip, item='Rain ponchos (x4)', packed=False, assigned_to=meera_m)
            ChecklistItem.objects.create(trip=trip, item='Power bank', packed=False, assigned_to=None)

        self.stdout.write(
            self.style.SUCCESS(
                f'Seeded 6 TripIdeas, 4 users (aman/riya/karan/meera, pw: demo12345), and trip "{trip.name}" (join code: {trip.join_code}).'
            )
        )
