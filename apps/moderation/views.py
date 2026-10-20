from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from apps.listings.models import FoodListing
from .models import ListingReport


@login_required
def report_listing(request, listing_id):
    """File a report against a suspicious or unsafe food listing."""
    listing = get_object_or_404(FoodListing, pk=listing_id)

    if request.method == 'POST':
        reason = request.POST.get('reason', ListingReport.ReportReason.SPOILED_FOOD)
        details = request.POST.get('details', '').strip()

        if not details:
            messages.error(request, 'Please provide brief details explaining why you are reporting this listing.')
            return redirect('listings:detail', pk=listing_id)

        # Create report record
        report = ListingReport.objects.create(
            listing=listing,
            reported_by=request.user,
            reason=reason,
            details=details,
            status=ListingReport.Status.PENDING
        )

        # Automatic quarantine rule: if 2 or more reports exist on this listing, suspend it immediately
        total_reports = ListingReport.objects.filter(
            listing=listing,
            status=ListingReport.Status.PENDING
        ).count()

        if total_reports >= 2:
            listing.status = FoodListing.Status.SUSPENDED
            listing.save(update_fields=['status', 'updated_at'])
            messages.warning(
                request,
                'Thank you for reporting. This listing has received multiple community flags and has been temporarily suspended pending administrative review.'
            )
        else:
            messages.info(
                request,
                'Thank you for reporting. Your safety report has been logged and our moderation team will review this listing shortly.'
            )

        return redirect('core:home')

    return render(request, 'moderation/report_listing.html', {
        'listing': listing,
        'reasons': ListingReport.ReportReason.choices
    })
