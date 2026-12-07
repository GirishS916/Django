from datetime import date, time, timedelta

from django.contrib.auth.models import Group, Permission, User
from django.contrib.contenttypes.models import ContentType
from django.core.management.base import BaseCommand

from trips.models import ChecklistItem, Expense, IdeaStop, ItineraryItem, Member, Trip, TripIdea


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

        # Give each of the 6 ideas 3 to 5 IdeaStops per day.
        idea_stops_map = {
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
            'spiti-circuit': [
                (1, time(6, 30), 300, 'Shimla to Narkanda drive', 'travel', 'Early start through apple orchards.'),
                (1, time(12, 30), 75, 'Hatu Peak detour & lunch', 'food', 'Panoramic Himalayan ridge views.'),
                (1, time(15, 0), 180, 'Continue to Sangla valley', 'stay', 'Check in beside the Baspa river.'),
                (2, time(8, 0), 120, 'Chitkul last village walk', 'trek', 'Morning stroll along the riverbed.'),
                (2, time(11, 0), 240, 'Drive to Kalpa', 'travel', 'Kinner Kailash massif viewpoints.'),
                (2, time(17, 0), 90, 'Apple orchard sunset & dinner', 'stay', 'Warm homestay meal.'),
                (3, time(7, 30), 300, 'Kalpa to Nako via Khab', 'travel', 'Dramatic Sutlej-Spiti confluence.'),
                (3, time(13, 30), 90, 'Nako lake loop walk', 'trek', 'Gentle acclimatization stroll.'),
                (3, time(16, 0), 120, 'Nako monastery evening visit', 'stay', 'Quiet prayer wheels before dark.'),
                (4, time(8, 30), 180, 'Drive Nako to Tabo & Dhankar', 'travel', 'Ancient mud-brick monasteries.'),
                (4, time(12, 30), 90, 'Dhankar cliffside lunch', 'food', 'Thukpa and butter tea.'),
                (4, time(15, 30), 120, 'Arrive in Kaza', 'stay', 'Base town for central Spiti.'),
                (5, time(9, 0), 150, 'Key Monastery & Kibber drive', 'travel', 'Iconic hilltop monastery tour.'),
                (5, time(13, 0), 90, 'Hikkim & Langza fossil walk', 'trek', 'Send a postcard from 4,400m.'),
                (5, time(17, 30), 90, 'Kaza bakery dinner', 'food', 'Sea buckthorn tea and momos.'),
                (6, time(8, 0), 270, 'Cross Kunzum Pass to Chandratal', 'travel', 'High-altitude glacier lake road.'),
                (6, time(13, 30), 120, 'Chandratal lake perimeter walk', 'trek', 'Turquoise water at 4,250m.'),
                (6, time(17, 0), 150, 'Chandratal camp night', 'stay', 'Stargazing under cold mountain air.'),
                (7, time(7, 0), 240, 'Drive via Atal Tunnel to Manali', 'travel', 'Batal dhaba breakfast stop.'),
                (7, time(12, 30), 90, 'Old Manali farewell lunch', 'food', 'Celebrate finishing the circuit.'),
                (7, time(16, 0), 90, 'Evening bus departure', 'travel', 'Wrap up and head home.'),
            ],
            'gokarna-beach-escape': [
                (1, time(9, 0), 90, 'Arrive & check in at Kudle', 'stay', 'Drop bags at sea-view shack.'),
                (1, time(11, 30), 120, 'Swim & beach volleyball', 'other', 'Chill morning on Kudle sands.'),
                (1, time(16, 30), 120, 'Sunset cliff walk to Om Beach', 'trek', 'Rocky headland trail above surf.'),
                (2, time(7, 30), 180, 'Five-beach coastal trek', 'trek', 'Om to Half Moon and Paradise beach.'),
                (2, time(12, 30), 90, 'Beach shack seafood lunch', 'food', 'Fresh catch and cold kokum juice.'),
                (2, time(17, 0), 120, 'Kayaking & golden hour', 'other', 'Calm evening bay paddle.'),
                (3, time(8, 30), 90, 'Mahabaleshwar temple & town walk', 'other', 'Morning filter coffee in town.'),
                (3, time(11, 0), 120, 'Mirjan Fort detour', 'travel', 'Moss-covered laterite walls.'),
                (3, time(15, 0), 120, 'Catch evening train/bus back', 'travel', 'Head to Gokarna Road station.'),
            ],
            'hampta-pass-camp': [
                (1, time(9, 0), 120, 'Manali to Jobra & hike to Chika', 'trek', 'Cross wooden bridges in pine forest.'),
                (1, time(13, 0), 75, 'Camp lunch by Rani Nallah', 'food', 'Warm soup and rice.'),
                (1, time(16, 0), 120, 'Boulder walk & tent setup', 'stay', 'Acclimatize at 3,100m.'),
                (2, time(8, 0), 240, 'Chika to Balu Ka Ghera', 'trek', 'Dhauladhar peaks open ahead.'),
                (2, time(13, 30), 75, 'Riverbed packed lunch', 'food', 'Refill bottles at clear streams.'),
                (2, time(16, 30), 120, 'Rest at sandy river camp', 'stay', 'Gear check for pass day.'),
                (3, time(6, 30), 330, 'Cross Hampta Pass to Shea Goru', 'trek', 'Snow patches up to 4,270m.'),
                (3, time(13, 30), 90, 'Hot lunch in Lahaul valley', 'food', 'Contrast from green to barren peaks.'),
                (3, time(16, 30), 120, 'Cold desert riverside camp', 'stay', 'Extra layers for chilly night.'),
                (4, time(8, 30), 180, 'Descend to Chatru & Chandratal drive', 'travel', 'Cross glacial stream early.'),
                (4, time(13, 0), 120, 'Chandratal lake visit', 'trek', 'Short walk along crescent shore.'),
                (4, time(17, 0), 120, 'Base camp dinner in Chatru', 'stay', 'Warm dining tent meal.'),
                (5, time(8, 0), 180, 'Drive back via Rohtang / Atal Tunnel', 'travel', 'Scenic return to Manali.'),
                (5, time(12, 0), 90, 'Mall Road celebration lunch', 'food', 'Momos and hot chocolate.'),
                (5, time(15, 30), 90, 'Pack gear & depart', 'travel', 'Wrap up trek.'),
            ],
            'chopta-star-camp': [
                (1, time(7, 30), 240, 'Rishikesh to Chopta drive', 'travel', 'Follow Alaknanda and Mandakini valleys.'),
                (1, time(13, 0), 75, 'Dugalbitta pahadi lunch', 'food', 'Rajma, mandua roti, and chutney.'),
                (1, time(16, 0), 120, 'Meadow camp & sunset walk', 'stay', 'Golden light on Chaukhamba.'),
                (1, time(20, 30), 90, 'Night sky stargazing session', 'other', 'Milky Way over rhododendron ridges.'),
                (2, time(6, 0), 240, 'Tungnath & Chandrashila sunrise trek', 'trek', 'Highest Shiva temple + 360 summit.'),
                (2, time(12, 30), 90, 'Return to Chopta for lunch', 'food', 'Warm soup and parathas.'),
                (2, time(16, 0), 120, 'Drive to Sari village base', 'travel', 'Prepare for morning lake hike.'),
                (3, time(7, 30), 150, 'Deoria Tal morning reflection hike', 'trek', 'Chaukhamba mirrored in still lake.'),
                (3, time(11, 0), 75, 'Village breakfast at Sari', 'food', 'Aloo paratha and ginger chai.'),
                (3, time(13, 0), 210, 'Drive back down to Rishikesh', 'travel', 'Evening Ganga aarti optional.'),
            ],
        }

        for slug, stops_list in idea_stops_map.items():
            idea = ideas[slug]
            if not idea.stops.exists():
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
                    for d, st, dur, title, cat, notes in stops_list
                ])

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
