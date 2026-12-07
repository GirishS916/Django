from django.db.models import Count, Sum
from django.db.models.functions import Coalesce

from trips.models import Activity, Expense, Member


def log_activity(trip, user, verb, detail=''):
    """Record a lightweight activity entry for the trip feed."""
    return Activity.objects.create(
        trip=trip,
        actor=user if (user and user.is_authenticated) else None,
        verb=verb,
        detail=(detail or '')[:200],
    )


def calculate_split_stats(trip):
    """Aggregate expense totals, category shares, per-member paid sums, and biggest expense."""
    agg = trip.expenses.aggregate(
        total_spent=Sum('amount'),
        expense_count=Count('id'),
    )
    total_spent = agg['total_spent'] or 0
    remaining_budget = trip.budget - total_spent
    percent_used = round((total_spent / trip.budget) * 100) if trip.budget > 0 else 0
    bar_percent = min(100, percent_used)

    category_labels = dict(Expense.CATEGORY_CHOICES)
    raw_categories = (
        trip.expenses.values('category')
        .annotate(total=Sum('amount'), count=Count('id'))
        .order_by('-total')
    )
    by_category = []
    for row in raw_categories:
        cat_total = row['total'] or 0
        width_pct = round((cat_total / total_spent) * 100) if total_spent > 0 else 0
        by_category.append({
            'category': row['category'],
            'label': category_labels.get(row['category'], row['category'].title()),
            'total': cat_total,
            'count': row['count'],
            'width_pct': width_pct,
        })

    paid_by_member = list(
        trip.members.select_related('user')
        .annotate(paid_total=Coalesce(Sum('expenses_paid__amount'), 0))
        .order_by('-paid_total', 'id')
    )

    biggest_expense = (
        trip.expenses.select_related('paid_by__user')
        .order_by('-amount', '-date', '-id')
        .first()
    )

    return {
        'total_spent': total_spent,
        'expense_count': agg['expense_count'] or 0,
        'remaining_budget': remaining_budget,
        'percent_used': percent_used,
        'bar_percent': bar_percent,
        'by_category': by_category,
        'paid_by_member': paid_by_member,
        'biggest_expense': biggest_expense,
    }


def calculate_settle_up(trip):
    """Calculate per-member net balances and minimal greedy 'A pays B' transfers.

    Each expense is split equally among members whose RSVP is not 'out'.
    Remainders of 1 rupee are distributed deterministically so balances always sum to 0.
    """
    members = list(trip.members.select_related('user').order_by('id'))
    expenses = list(trip.expenses.select_related('paid_by__user'))

    paid_by_member = {m.pk: 0 for m in members}
    owed_by_member = {m.pk: 0 for m in members}
    eligible_members = [m for m in members if m.rsvp != Member.RSVP_OUT]

    total_spent = 0
    for expense in expenses:
        amount = int(expense.amount)
        total_spent += amount
        paid_by_member[expense.paid_by_id] = paid_by_member.get(expense.paid_by_id, 0) + amount

        split_group = eligible_members if eligible_members else [expense.paid_by]
        base_share, remainder = divmod(amount, len(split_group))
        for index, member in enumerate(split_group):
            share = base_share + (1 if index < remainder else 0)
            owed_by_member[member.pk] = owed_by_member.get(member.pk, 0) + share

    balances = []
    creditors = []
    debtors = []
    for member in members:
        paid = paid_by_member[member.pk]
        owed = owed_by_member[member.pk]
        net = paid - owed
        balances.append({
            'member': member,
            'paid': paid,
            'owed': owed,
            'net': net,
        })
        if net > 0:
            creditors.append([member, net])
        elif net < 0:
            debtors.append([member, -net])

    # Sort largest balances first for a clean, minimal greedy settlement.
    creditors.sort(key=lambda item: item[1], reverse=True)
    debtors.sort(key=lambda item: item[1], reverse=True)

    transfers = []
    debtor_idx = 0
    creditor_idx = 0
    while debtor_idx < len(debtors) and creditor_idx < len(creditors):
        debtor, owes = debtors[debtor_idx]
        creditor, gets = creditors[creditor_idx]
        transfer_amount = min(owes, gets)

        transfers.append({
            'from_member': debtor,
            'to_member': creditor,
            'amount': transfer_amount,
        })

        debtors[debtor_idx][1] -= transfer_amount
        creditors[creditor_idx][1] -= transfer_amount
        if debtors[debtor_idx][1] == 0:
            debtor_idx += 1
        if creditors[creditor_idx][1] == 0:
            creditor_idx += 1

    return {
        'total_spent': total_spent,
        'balances': balances,
        'transfers': transfers,
    }
