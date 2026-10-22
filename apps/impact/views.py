from decimal import Decimal
from django.shortcuts import render
from django.db.models import Sum, Count, Q, F, ExpressionWrapper, DecimalField
from apps.listings.models import FoodListing, FoodCategory
from apps.reservations.models import Reservation
from apps.accounts.models import IlorinNeighborhood


def impact_dashboard(request):
    """Public transparency and community impact dashboard with database-level aggregations."""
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
    )
    total_collected = completed_res.aggregate(total=Sum('quantity_reserved'))['total'] or Decimal('0.00')

    # 4. Total Community Naira Savings (Database-level O(1) aggregation for discounted sales)
    savings_expr = ExpressionWrapper(
        (F('listing__original_price') - F('listing__discounted_price')) * F('quantity_reserved'),
        output_field=DecimalField(max_digits=12, decimal_places=2)
    )
    total_naira_saved = completed_res.filter(
        listing__listing_type=FoodListing.ListingType.DISCOUNTED_SALE,
        listing__original_price__gt=F('listing__discounted_price')
    ).aggregate(total_saved=Sum(savings_expr))['total_saved'] or Decimal('0.00')

    # 5. Distinct Donation vs Discounted Sale collection
    donations_collected = completed_res.filter(
        listing__listing_type=FoodListing.ListingType.DONATION
    ).aggregate(total=Sum('quantity_reserved'))['total'] or Decimal('0.00')

    discounted_collected = completed_res.filter(
        listing__listing_type=FoodListing.ListingType.DISCOUNTED_SALE
    ).aggregate(total=Sum('quantity_reserved'))['total'] or Decimal('0.00')

    # 6. Breakdown by explicit measurement unit (prevents mixed unit distortion)
    unit_counts = completed_res.values('listing__unit').annotate(
        total_qty=Sum('quantity_reserved')
    ).order_by('-total_qty')
    unit_display_map = dict(FoodListing.MeasurementUnit.choices)
    unit_stats = [
        {
            'unit_name': unit_display_map.get(u['listing__unit'], u['listing__unit']),
            'total_qty': u['total_qty']
        }
        for u in unit_counts
    ]

    # 7. Nutritional equivalent (approx 2.5 meals per portion/kg)
    total_meals = int(float(total_collected) * 2.5) if total_collected else 0

    # 8. Breakdown by category
    categories_impact = FoodCategory.objects.annotate(
        rescued_qty=Sum('listings__reservations__quantity_reserved', filter=Q(listings__reservations__status=Reservation.Status.COMPLETED)),
        listings_count=Count('listings', distinct=True)
    ).order_by('-rescued_qty')

    # 9. Neighborhood participation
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
        'donations_collected': donations_collected,
        'discounted_collected': discounted_collected,
        'total_naira_saved': total_naira_saved,
        'unit_stats': unit_stats,
        'total_meals': total_meals,
        'total_handshakes': completed_res.count(),
        'categories_impact': categories_impact,
        'neighborhood_stats': neighborhood_stats,
    }
    return render(request, 'impact/dashboard.html', context)

