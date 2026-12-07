from datetime import date, time, timedelta

from django.contrib.auth.models import Group, Permission, User
from django.contrib.contenttypes.models import ContentType
from django.core.management.base import BaseCommand

from trips.models import (
    Activity,
    ChecklistItem,
    Expense,
    IdeaStop,
    ItineraryItem,
    Member,
    Trip,
    TripIdea,
)


class Command(BaseCommand):
    help = 'Seed 12 TripIdeas with stops, demo users, 8 trips with mixed dates, expenses, pack list, and activity.'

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
            {
                'title': 'Coorg coffee trails',
                'slug': 'coorg-coffee-trails',
                'region': 'Karnataka',
                'category': 'weekends',
                'nights': 2,
                'days': 3,
                'difficulty': 'easy',
                'summary': 'Misty estate walks, Abbey Falls, and homestay filter coffee in Kodagu.',
                'typical_budget': 5600,
                'shape': 'sphere',
                'is_active': True,
            },
            {
                'title': 'Varkala cliff retreat',
                'slug': 'varkala-cliff-retreat',
                'region': 'Kerala',
                'category': 'beaches',
                'nights': 2,
                'days': 3,
                'difficulty': 'easy',
                'summary': 'Laterite red cliffs, morning surf lessons, and quiet backwater kayaks.',
                'typical_budget': 6000,
                'shape': 'sun',
                'is_active': True,
            },
            {
                'title': 'Sandakphu ridge trek',
                'slug': 'sandakphu-ridge-trek',
                'region': 'West Bengal',
                'category': 'treks',
                'nights': 4,
                'days': 5,
                'difficulty': 'moderate',
                'summary': 'Singalila ridge trail facing Everest and Kanchenjunga peaks.',
                'typical_budget': 11000,
                'shape': 'peak',
                'is_active': True,
            },
            {
                'title': 'Munnar tea camps',
                'slug': 'munnar-tea-camps',
                'region': 'Kerala',
                'category': 'camps',
                'nights': 2,
                'days': 3,
                'difficulty': 'easy',
                'summary': 'Highland shola grasslands, sunrise peaks, and hillside tent camps.',
                'typical_budget': 5400,
                'shape': 'dome',
                'is_active': True,
            },
            {
                'title': 'Zanskar valley roadtrip',
                'slug': 'zanskar-valley-roadtrip',
                'region': 'Ladakh',
                'category': 'mountains',
                'nights': 5,
                'days': 6,
                'difficulty': 'hard',
                'summary': 'Remote canyon drives past Pensi La, Padum, and Phugtal cliff monastery.',
                'typical_budget': 21000,
                'shape': 'peak',
                'is_active': True,
            },
            {
                'title': 'Rishikesh river weekend',
                'slug': 'rishikesh-river-weekend',
                'region': 'Uttarakhand',
                'category': 'weekends',
                'nights': 1,
                'days': 2,
                'difficulty': 'easy',
                'summary': 'Morning rapids on the Ganga, waterfall walks, and riverside bonfires.',
                'typical_budget': 3600,
                'shape': 'lantern',
                'is_active': True,
            },
        ]

        ideas = {}
        for item in ideas_data:
            idea, _ = TripIdea.objects.update_or_create(slug=item['slug'], defaults=item)
            ideas[item['slug']] = idea

        # Seed IdeaStops (3-5 per day) for all 12 ideas.
        custom_stops = {
            'kasol-weekend-trek': [
                (1, time(8, 0), 90, 'Arrive in Kasol & riverside breakfast', 'food', 'Meet by the Parvati bridge.'),
                (1, time(10, 30), 150, 'Chalal pine forest trail', 'trek', 'Easy warm-up walk along the river.'),
                (1, time(14, 0), 90, 'Israeli cafe lunch', 'food', 'Try shakshuka and lemon-mint.'),
                (1, time(17, 0), 120, 'Set up riverside camp', 'stay', 'Pitch tents before dusk.'),
                (2, time(7, 30), 270, 'Barshaini to Kheerganga climb', 'trek', 'Pack 2L water and light fleece.'),
                (2, time(13, 0), 90, 'Trailside dhaba lunch', 'food', 'Hot maggi and rajma chawal.'),
                (2, time(16, 0), 120, 'Hot springs soak & sunset', 'other', 'Relax at the meadow springs.'),
                (2, time(19, 30), 90, 'Bonfire dinner at camp', 'stay', 'Early rest under clear skies.'),
                (3, time(8, 30), 180, 'Descend to Barshaini', 'trek', 'Steady knee-friendly pace down.'),
                (3, time(12, 30), 90, 'Manikaran market stop', 'food', 'Lunch and quick souvenir stroll.'),
                (3, time(16, 0), 120, 'Board overnight bus back', 'travel', 'Keep warm layer handy.'),
            ],
            'triund-day-hike': [
                (1, time(7, 0), 60, 'Meet at McLeod Ganj square', 'travel', 'Grab tea and check trail permits.'),
                (1, time(8, 30), 210, 'Climb via Gallu Devi temple', 'trek', 'Final 22 curves are steepest.'),
                (1, time(12, 30), 75, 'Ridge lunch with Dhauladhar view', 'food', 'Cafe stop at the summit meadow.'),
                (1, time(14, 30), 150, 'Descend back to Dharamkot', 'trek', 'Watch sunset from a hilltop cafe.'),
            ],
        }

        for slug, idea in ideas.items():
            if idea.stops.exists():
                continue
            if slug in custom_stops:
                IdeaStop.objects.bulk_create([
                    IdeaStop(
                        idea=idea,
                        day=d,
                        start_time=st,
                        duration_minutes=dur,
                        title=title,
                        category=cat,
                        notes=notes,
                    )
                    for d, st, dur, title, cat, notes in custom_stops[slug]
                ])
            else:
                generated = []
                for day_num in range(1, idea.days + 1):
                    generated.extend([
                        IdeaStop(
                            idea=idea, day=day_num, start_time=time(7, 30), duration_minutes=120,
                            title=f'{idea.region} morning route (Day {day_num})', category='travel',
                            notes='Start early for clear views.',
                        ),
                        IdeaStop(
                            idea=idea, day=day_num, start_time=time(10, 30), duration_minutes=165,
                            title=f'{idea.title} main trail segment', category='trek',
                            notes='Carry water and sun protection.',
                        ),
                        IdeaStop(
                            idea=idea, day=day_num, start_time=time(13, 45), duration_minutes=75,
                            title='Local trail lunch stop', category='food',
                            notes='Refuel with regional dishes.',
                        ),
                        IdeaStop(
                            idea=idea, day=day_num, start_time=time(17, 0), duration_minutes=120,
                            title='Camp / homestay unwind', category='stay',
                            notes='Evening debrief and route check.',
                        ),
                    ])
                IdeaStop.objects.bulk_create(generated)

        # Create demo users idempotently.
        users = {}
        for username in ('aman', 'riya', 'karan', 'meera'):
            user, created = User.objects.get_or_create(username=username)
            if created:
                user.set_password('demo12345')
                user.save()
            users[username] = user

        # Save a couple ideas to aman's wishlist.
        users['aman'].saved_ideas.add(ideas['spiti-circuit'], ideas['gokarna-beach-escape'])

        today = date.today()
        start = today + timedelta(days=14)
        end = start + timedelta(days=2)

        main_trip, trip_created = Trip.objects.get_or_create(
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
            trip=main_trip, user=users['aman'],
            defaults={'role': Member.ROLE_ORGANIZER, 'rsvp': Member.RSVP_GOING},
        )
        riya_m, _ = Member.objects.get_or_create(
            trip=main_trip, user=users['riya'],
            defaults={'role': Member.ROLE_MEMBER, 'rsvp': Member.RSVP_GOING},
        )
        karan_m, _ = Member.objects.get_or_create(
            trip=main_trip, user=users['karan'],
            defaults={'role': Member.ROLE_MEMBER, 'rsvp': Member.RSVP_GOING},
        )
        meera_m, _ = Member.objects.get_or_create(
            trip=main_trip, user=users['meera'],
            defaults={'role': Member.ROLE_MEMBER, 'rsvp': Member.RSVP_MAYBE},
        )

        if trip_created or not main_trip.expenses.exists():
            bus_exp = Expense.objects.create(
                trip=main_trip, paid_by=aman_m, category='travel',
                amount=4800, description='Overnight Volvo tickets', date=start,
            )
            stay_exp = Expense.objects.create(
                trip=main_trip, paid_by=riya_m, category='stay',
                amount=2400, description='Riverside camp stay', date=start,
            )
            food_exp = Expense.objects.create(
                trip=main_trip, paid_by=meera_m, category='food',
                amount=1200, description='Cafe lunch and trail snacks', date=start + timedelta(days=1),
            )
            Expense.objects.create(
                trip=main_trip, paid_by=karan_m, category='activity',
                amount=800, description='Local forest guide fee', date=start + timedelta(days=1),
            )
        else:
            bus_exp = main_trip.expenses.filter(description='Overnight Volvo tickets').first()
            stay_exp = main_trip.expenses.filter(description='Riverside camp stay').first()
            food_exp = main_trip.expenses.filter(description='Cafe lunch and trail snacks').first()

        if trip_created or not main_trip.itinerary_items.exists():
            ItineraryItem.objects.create(
                trip=main_trip, day=1, start_time=time(7, 30), duration_minutes=120,
                title='Reach Kasol & drop bags', category='travel',
                notes='Meet near the main bridge and grab morning chai.', expense=bus_exp,
            )
            ItineraryItem.objects.create(
                trip=main_trip, day=1, start_time=time(11, 0), duration_minutes=150,
                title='Chalal pine forest walk', category='trek',
                notes='Easy warm-up walk along the Parvati river.',
            )
            ItineraryItem.objects.create(
                trip=main_trip, day=1, start_time=time(16, 30), duration_minutes=180,
                title='Check in to riverside camp', category='stay',
                notes='Pitch tents before sunset.', expense=stay_exp,
            )
            ItineraryItem.objects.create(
                trip=main_trip, day=2, start_time=time(8, 0), duration_minutes=270,
                title='Trek to Kheerganga ridge', category='trek',
                notes='Carry 2L water and light fleece.',
            )
            ItineraryItem.objects.create(
                trip=main_trip, day=2, start_time=time(13, 30), duration_minutes=90,
                title='Trailside lunch stop', category='food',
                notes='Hot maggi and rajma chawal at mid-point dhaba.', expense=food_exp,
            )
            ItineraryItem.objects.create(
                trip=main_trip, day=3, start_time=time(9, 30), duration_minutes=150,
                title='Descend to Barshaini & bus back', category='travel',
                notes='Board evening bus back to Delhi.',
            )

        if trip_created or not main_trip.checklist_items.exists():
            ChecklistItem.objects.create(trip=main_trip, item='2-person dome tent', packed=True, assigned_to=aman_m)
            ChecklistItem.objects.create(trip=main_trip, item='First-aid & blister kit', packed=True, assigned_to=riya_m)
            ChecklistItem.objects.create(trip=main_trip, item='Headlamps + spare batteries', packed=False, assigned_to=karan_m)
            ChecklistItem.objects.create(trip=main_trip, item='Rain ponchos (x4)', packed=False, assigned_to=meera_m)
            ChecklistItem.objects.create(trip=main_trip, item='Power bank', packed=False, assigned_to=None)

        if trip_created or not main_trip.activities.exists():
            Activity.objects.create(trip=main_trip, actor=users['aman'], verb='created the trip', detail=main_trip.name)
            Activity.objects.create(trip=main_trip, actor=users['riya'], verb='added an expense', detail='₹2,400 Stay')
            Activity.objects.create(trip=main_trip, actor=users['karan'], verb='joined the trip')
            Activity.objects.create(trip=main_trip, actor=users['meera'], verb='changed RSVP to maybe')

        # Add 7 more trips (total 8+) with mixed upcoming, ongoing, and past dates for tabs & pagination.
        extra_trips = [
            ('Triund Day Hike', 'Dharamshala', today + timedelta(days=5), today + timedelta(days=5), 2500, 'triund-day-hike'),
            ('Chopta Star Camp', 'Uttarakhand', today + timedelta(days=22), today + timedelta(days=24), 6000, 'chopta-star-camp'),
            ('Gokarna Beach Escape', 'Karnataka', today + timedelta(days=30), today + timedelta(days=32), 7500, 'gokarna-beach-escape'),
            ('Coorg Coffee Trails', 'Karnataka', today + timedelta(days=40), today + timedelta(days=42), 8000, 'coorg-coffee-trails'),
            ('Hampta Pass Camp', 'Manali', today + timedelta(days=52), today + timedelta(days=56), 14000, 'hampta-pass-camp'),
            ('Sandakphu Ridge', 'West Bengal', today + timedelta(days=65), today + timedelta(days=69), 15000, 'sandakphu-ridge-trek'),
            ('Rishikesh Weekend (Live)', 'Uttarakhand', today - timedelta(days=1), today + timedelta(days=1), 4500, 'rishikesh-river-weekend'),
            ('Munnar Past Camp', 'Kerala', today - timedelta(days=20), today - timedelta(days=18), 6500, 'munnar-tea-camps'),
        ]
        for t_name, dest, s_date, e_date, bud, idea_slug in extra_trips:
            t_obj, _ = Trip.objects.get_or_create(
                name=t_name,
                created_by=users['aman'],
                defaults={
                    'idea': ideas.get(idea_slug),
                    'destination': dest,
                    'start_date': s_date,
                    'end_date': e_date,
                    'budget': bud,
                },
            )
            Member.objects.get_or_create(
                trip=t_obj, user=users['aman'],
                defaults={'role': Member.ROLE_ORGANIZER, 'rsvp': Member.RSVP_GOING},
            )
            Member.objects.get_or_create(
                trip=t_obj, user=users['riya'],
                defaults={'role': Member.ROLE_MEMBER, 'rsvp': Member.RSVP_GOING},
            )

        self.stdout.write(
            self.style.SUCCESS(
                f'Seeded {TripIdea.objects.count()} TripIdeas, {Trip.objects.count()} Trips, 4 users (pw: demo12345). Join code for {main_trip.name}: {main_trip.join_code}'
            )
        )
