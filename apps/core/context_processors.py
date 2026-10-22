from apps.accounts.models import IlorinNeighborhood


def global_context(request):
    """Provides global site-wide variables to all templates."""
    return {
        'SITE_NAME': 'FoodBridge Ilorin',
        'SITE_TAGLINE': 'Rescuing surplus food, nourishing communities across Ilorin',
        'ILORIN_NEIGHBORHOODS': IlorinNeighborhood.choices,
        'SUPPORT_EMAIL': 'support@foodbridge.ng',
    }

