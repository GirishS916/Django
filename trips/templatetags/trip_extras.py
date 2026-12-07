from django import template

register = template.Library()


@register.filter
def avatar_slot(user_id):
    """Return 0-3 for the 4 muted avatar color classes."""
    try:
        return int(user_id) % 4
    except (TypeError, ValueError):
        return 0


@register.filter
def rupees(amount):
    """Format an integer amount with comma separators and rupee symbol."""
    try:
        return f'₹{int(amount):,}'
    except (TypeError, ValueError):
        return f'₹{amount}'
