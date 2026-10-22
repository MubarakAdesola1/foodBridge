from decimal import Decimal
from django.shortcuts import render
from django.utils import timezone
from django.db.models import Sum, Q, Count, F, ExpressionWrapper, DecimalField
from apps.listings.models import FoodListing, FoodCategory
from apps.reservations.models import Reservation
from apps.accounts.models import IlorinNeighborhood


def home(request):
    """Homepage: surplus food discovery feed with search, filtering, and impact summary."""
    now = timezone.now()
    
    # Base query: only active, unexpired listings with inventory remaining
    listings = FoodListing.objects.filter(
        status=FoodListing.Status.ACTIVE,
        available_quantity__gt=0,
        collection_end__gt=now
    ).select_related('category', 'owner', 'owner__profile').prefetch_related('images')

    # Keyword search
    query = request.GET.get('q', '').strip()
    if query:
        listings = listings.filter(
            Q(title__icontains=query) |
            Q(description__icontains=query) |
            Q(category__name__icontains=query) |
            Q(neighborhood__icontains=query)
        )

    # Category filter
    selected_category = request.GET.get('category', '').strip()
    if selected_category:
        listings = listings.filter(category__slug=selected_category)

    # Neighborhood filter
    selected_neighborhood = request.GET.get('neighborhood', '').strip()
    if selected_neighborhood:
        listings = listings.filter(neighborhood=selected_neighborhood)

    # Listing type filter (DONATION vs DISCOUNTED_SALE)
    selected_type = request.GET.get('type', '').strip()
    if selected_type in [FoodListing.ListingType.DONATION, FoodListing.ListingType.DISCOUNTED_SALE]:
        listings = listings.filter(listing_type=selected_type)

    # Sort options
    sort_by = request.GET.get('sort', 'ending_soon')
    if sort_by == 'price_low':
        listings = listings.order_by('discounted_price', 'collection_end')
    elif sort_by == 'newest':
        listings = listings.order_by('-created_at')
    else:  # ending_soon is default
        listings = listings.order_by('collection_end')

    # Categories for filter chips
    categories = FoodCategory.objects.filter(is_active=True).annotate(
        active_count=Count('listings', filter=Q(listings__status=FoodListing.Status.ACTIVE, listings__collection_end__gt=now, listings__available_quantity__gt=0))
    )

    # Impact metrics computation: $O(1)$ database aggregations
    # Strict separation: Listed vs Reserved vs Confirmed Rescued
    completed_res = Reservation.objects.filter(status=Reservation.Status.COMPLETED)
    total_rescued_items = completed_res.aggregate(total=Sum('quantity_reserved'))['total'] or 0

    savings_expr = ExpressionWrapper(
        (F('listing__original_price') - F('listing__discounted_price')) * F('quantity_reserved'),
        output_field=DecimalField(max_digits=12, decimal_places=2)
    )
    total_naira_saved = completed_res.filter(
        listing__listing_type=FoodListing.ListingType.DISCOUNTED_SALE,
        listing__original_price__gt=F('listing__discounted_price')
    ).aggregate(total_saved=Sum(savings_expr))['total_saved'] or Decimal('0.00')

    total_meals_equivalent = int(float(total_rescued_items) * 2.5) if total_rescued_items else 0

    context = {
        'listings': listings,
        'categories': categories,
        'neighborhoods': IlorinNeighborhood.choices,
        'query': query,
        'selected_category': selected_category,
        'selected_neighborhood': selected_neighborhood,
        'selected_type': selected_type,
        'sort_by': sort_by,
        # Impact stats
        'impact_rescued_items': total_rescued_items,
        'impact_naira_saved': total_naira_saved,
        'impact_meals_equivalent': total_meals_equivalent,
        'active_listings_count': listings.count(),
    }
    return render(request, 'core/home.html', context)


def about(request):
    """About & Mission page: explains FoodBridge Ilorin, safety rules, and impact."""
    return render(request, 'core/about.html')


def terms_and_safety(request):
    """Food safety guidelines, legal disclaimers, and community code of conduct."""
    return render(request, 'core/terms_safety.html')

