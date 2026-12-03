from datetime import date
from decimal import Decimal

from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.urls import reverse

from .forms import ExpenseForm
from .models import ChecklistItem, Expense, Member, Trip
from .utils import calculate_settle_up


class WhereToTests(TestCase):
    def setUp(self):
        self.organizer_user = User.objects.create_user(username='alice', password='password123')
        self.member_user = User.objects.create_user(username='bob', password='password123')
        self.outsider_user = User.objects.create_user(username='eve', password='password123')

        self.trip = Trip.objects.create(
            name='Valley of Flowers',
            destination='Uttarakhand',
            start_date=date(2026, 7, 1),
            end_date=date(2026, 7, 5),
            budget=Decimal('12000.00'),
            created_by=self.organizer_user,
        )
        self.organizer = Member.objects.create(
            trip=self.trip,
            user=self.organizer_user,
            role=Member.ROLE_ORGANIZER,
        )
        self.member = Member.objects.create(
            trip=self.trip,
            user=self.member_user,
            role=Member.ROLE_MEMBER,
        )

    def test_non_member_cannot_open_trip(self):
        """Users who do not belong to a trip receive 404 on trip endpoints."""
        self.client.force_login(self.outsider_user)

        for url_name in ('trip_detail', 'trip_edit', 'trip_delete', 'expense_create', 'settle_up'):
            response = self.client.get(reverse(url_name, args=[self.trip.pk]))
            self.assertEqual(response.status_code, 404)

    @override_settings(DEBUG=False)
    def test_custom_404_template_used_when_debug_false(self):
        """Custom 404.html template is rendered for non-members when DEBUG=False."""
        self.client.force_login(self.outsider_user)
        response = self.client.get(reverse('trip_detail', args=[self.trip.pk]))
        self.assertEqual(response.status_code, 404)
        self.assertTemplateUsed(response, '404.html')

    def test_negative_expense_rejected(self):
        """Negative or zero expenses and non-trip payers are rejected."""
        self.client.force_login(self.member_user)
        url = reverse('expense_create', args=[self.trip.pk])

        response = self.client.post(
            url,
            {
                'paid_by': self.member.pk,
                'amount': '-50.00',
                'description': 'Invalid negative expense',
                'date': '2026-07-02',
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Expense.objects.filter(trip=self.trip).exists())

        # Also reject a payer from a different trip at the form validation layer.
        other_trip = Trip.objects.create(
            name='Other Trek',
            destination='Kasol',
            start_date=date(2026, 8, 1),
            end_date=date(2026, 8, 3),
            budget=Decimal('5000.00'),
            created_by=self.outsider_user,
        )
        other_member = Member.objects.create(
            trip=other_trip,
            user=self.outsider_user,
            role=Member.ROLE_ORGANIZER,
        )
        form = ExpenseForm(
            data={
                'paid_by': other_member.pk,
                'amount': '100.00',
                'description': 'Cross-trip payer',
                'date': '2026-07-02',
            },
            trip=self.trip,
        )
        self.assertFalse(form.is_valid())
        self.assertIn('paid_by', form.errors)

    def test_settle_up_balances_sum_to_zero(self):
        """Net balances always sum to zero, even with uneven 3-way splits."""
        third_user = User.objects.create_user(username='charlie', password='password123')
        third_member = Member.objects.create(
            trip=self.trip,
            user=third_user,
            role=Member.ROLE_MEMBER,
        )

        # 100.00 split among 3 members -> 33.34 + 33.33 + 33.33
        Expense.objects.create(
            trip=self.trip,
            paid_by=self.organizer,
            amount=Decimal('100.00'),
            description='Group dinner',
            date=date(2026, 7, 2),
        )
        Expense.objects.create(
            trip=self.trip,
            paid_by=self.member,
            amount=Decimal('20.00'),
            description='Water bottles',
            date=date(2026, 7, 2),
        )

        summary = calculate_settle_up(self.trip)
        total_net = sum(row['net'] for row in summary['balances'])
        self.assertEqual(total_net, Decimal('0.00'))

        # Verify applying all suggested transfers brings every net balance to 0.
        nets = {row['member'].pk: row['net'] for row in summary['balances']}
        for transfer in summary['transfers']:
            nets[transfer['from_member'].pk] += transfer['amount']
            nets[transfer['to_member'].pk] -= transfer['amount']

        for net in nets.values():
            self.assertEqual(net, Decimal('0.00'))

        self.assertIn(third_member.pk, nets)

    def test_non_organizer_cannot_edit_or_delete_trip(self):
        """Regular members get 403 Forbidden when trying to edit or delete a trip."""
        self.client.force_login(self.member_user)

        edit_response = self.client.post(
            reverse('trip_edit', args=[self.trip.pk]),
            {
                'name': 'Hacked Name',
                'destination': 'Uttarakhand',
                'start_date': '2026-07-01',
                'end_date': '2026-07-05',
                'budget': '12000.00',
            },
        )
        self.assertEqual(edit_response.status_code, 403)
        self.trip.refresh_from_db()
        self.assertEqual(self.trip.name, 'Valley of Flowers')

        delete_response = self.client.post(reverse('trip_delete', args=[self.trip.pk]))
        self.assertEqual(delete_response.status_code, 403)
        self.assertTrue(Trip.objects.filter(pk=self.trip.pk).exists())

    def test_checklist_toggle_requires_post_and_flips_packed(self):
        """Checklist toggle requires POST and flips the packed flag."""
        item = ChecklistItem.objects.create(
            trip=self.trip,
            item='Sleeping bag',
            packed=False,
            assigned_to=self.member,
        )
        self.client.force_login(self.member_user)
        toggle_url = reverse('checklist_toggle', args=[self.trip.pk, item.pk])

        get_response = self.client.get(toggle_url)
        self.assertEqual(get_response.status_code, 405)

        post_response = self.client.post(toggle_url)
        self.assertEqual(post_response.status_code, 302)
        item.refresh_from_db()
        self.assertTrue(item.packed)
