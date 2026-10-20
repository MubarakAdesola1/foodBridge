from decimal import Decimal
from django.shortcuts import render
from django.db.models import Sum, Count, Q
from apps.listings.models import FoodListing, FoodCategory
from apps.reservations.models import Reservation
from apps.accounts.models import IlorinNeighborhood


def impact_dashboard(request):
    """Public transparency and community impact dashboard."""
    # 1. Total Food Listed
    total_listed = FoodListing.objects.exclude(
        status__in=[FoodListing.Status.DRAFT, FoodListing.Status.WITHDRAWN]
    ).aggregate(total=Sum('total_quantity'))['total'] or Decimal('0.00')

    # 2. Total Food Reserved (Pending + Completed)
    all_active_or_done_res = Reservation.objects.filter(
        status__in=[Reservation.Status.PENDING, Reservation.Status.COMPLETED]
    )
    total_reserved = all_active_or_done_res.aggregate(total=Sum('quantity_reserved'))['total'] or Decimal('0.00')

    # 3. Total Food Confirmed Rescued (Strictly Completed Only)
    completed_res = Reservation.objects.filter(
        status=Reservation.Status.COMPLETED
    ).select_related('listing')
    total_collected = completed_res.aggregate(total=Sum('quantity_reserved'))['total'] or Decimal('0.00')

    # 4. Total Community Naira Savings
    total_naira_saved = Decimal('0.00')
    for r in completed_res:
        if r.listing.original_price > r.listing.discounted_price:
            savings_per_unit = r.listing.original_price - r.listing.discounted_price
            total_naira_saved += (savings_per_unit * r.quantity_reserved)

    # 5. Nutritional equivalent (approx 2.5 meals per kg/portion)
    total_meals = int(float(total_collected) * 2.5) if total_collected else 0

    # 6. Breakdown by category
    categories_impact = FoodCategory.objects.annotate(
        rescued_qty=Sum('listings__reservations__quantity_reserved', filter=Q(listings__reservations__status=Reservation.Status.COMPLETED)),
        listings_count=Count('listings', distinct=True)
    ).order_by('-rescued_qty')

    # 7. Neighborhood participation
    neighborhood_counts = FoodListing.objects.values('neighborhood').annotate(
        count=Count('id')
    ).order_by('-count')

    neighborhood_display_map = dict(IlorinNeighborhood.choices)
    neighborhood_stats = []
    for item in neighborhood_counts:
        name = neighborhood_display_map.get(item['neighborhood'], item['neighborhood'])
        neighborhood_stats.append({
            'name': name,
            'count': item['count']
        })

    context = {
        'total_listed': total_listed,
        'total_reserved': total_reserved,
        'total_collected': total_collected,
        'total_naira_saved': total_naira_saved,
        'total_meals': total_meals,
        'total_handshakes': completed_res.count(),
        'categories_impact': categories_impact,
        'neighborhood_stats': neighborhood_stats,
    }
    return render(request, 'impact/dashboard.html', context)
