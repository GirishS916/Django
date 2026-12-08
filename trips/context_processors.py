from django.conf import settings


def contact_info(request):
    """Expose CONTACT_INFO from settings so footer links avoid hardcoded details."""
    return {'contact_info': settings.CONTACT_INFO}
