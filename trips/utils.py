from decimal import Decimal


def calculate_settle_up(trip):
    """Calculate per-member net balances and a minimal list of who pays whom."""
    members = list(trip.members.select_related('user').order_by('id'))
    expenses = trip.expenses.select_related('paid_by')

    # Work in integer cents so rounding never causes balances to drift from zero.
    paid_cents = {member.id: 0 for member in members}
    total_cents = 0
    for expense in expenses:
        cents = int((expense.amount * 100).quantize(Decimal('1')))
        paid_cents[expense.paid_by_id] = paid_cents.get(expense.paid_by_id, 0) + cents
        total_cents += cents

    count = len(members)
    balances = []
    creditors = []
    debtors = []

    if count > 0:
        # Divide total cents evenly; give any extra 1-cent remainders to the first members.
        base_share, remainder = divmod(total_cents, count)
        for index, member in enumerate(members):
            share_cents = base_share + (1 if index < remainder else 0)
            net_cents = paid_cents[member.id] - share_cents

            balances.append({
                'member': member,
                'paid': Decimal(paid_cents[member.id]) / Decimal('100'),
                'share': Decimal(share_cents) / Decimal('100'),
                'net': Decimal(net_cents) / Decimal('100'),
            })
            if net_cents > 0:
                creditors.append([member, net_cents])
            elif net_cents < 0:
                debtors.append([member, -net_cents])

    # Pair debtors with creditors greedily until all balances are settled.
    transfers = []
    debtor_idx = 0
    creditor_idx = 0
    while debtor_idx < len(debtors) and creditor_idx < len(creditors):
        debtor, owe_cents = debtors[debtor_idx]
        creditor, get_cents = creditors[creditor_idx]
        transfer_cents = min(owe_cents, get_cents)

        transfers.append({
            'from_member': debtor,
            'to_member': creditor,
            'amount': Decimal(transfer_cents) / Decimal('100'),
        })

        debtors[debtor_idx][1] -= transfer_cents
        creditors[creditor_idx][1] -= transfer_cents
        if debtors[debtor_idx][1] == 0:
            debtor_idx += 1
        if creditors[creditor_idx][1] == 0:
            creditor_idx += 1

    return {
        'total_spent': Decimal(total_cents) / Decimal('100'),
        'balances': balances,
        'transfers': transfers,
    }
