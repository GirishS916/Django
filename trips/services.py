from trips.models import Member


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
