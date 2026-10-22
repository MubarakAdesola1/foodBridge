import logging
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.conf import settings
from django.db import transaction, IntegrityError
from apps.listings.models import FoodListing
from .models import ListingReport, ModerationAuditLog

security_logger = logging.getLogger('foodbridge.security')

# Configurable threshold for distinct reporting users before auto-quarantine
DEFAULT_REPORT_THRESHOLD = 2


@login_required
def report_listing(request, listing_id):
    """File a safety or scam report against a food listing."""
    listing = get_object_or_404(FoodListing, pk=listing_id)

    # Check if user already reported this listing
    existing_report = ListingReport.objects.filter(
        listing=listing,
        reported_by=request.user
    ).first()

    if existing_report:
        messages.info(
            request,
            'You have already submitted a report for this listing. Our moderation team is currently reviewing it.'
        )
        return redirect('listings:detail', pk=listing_id)

    if request.method == 'POST':
        reason = request.POST.get('reason', ListingReport.ReportReason.SPOILED_FOOD)
        details = request.POST.get('details', '').strip()

        if not details:
            messages.error(request, 'Please provide brief details explaining why you are reporting this listing.')
            return redirect('listings:detail', pk=listing_id)

        threshold = getattr(settings, 'MODERATION_REPORT_THRESHOLD', DEFAULT_REPORT_THRESHOLD)

        try:
            with transaction.atomic():
                # Lock listing row during report evaluation
                locked_listing = FoodListing.objects.select_for_update().get(id=listing.id)

                # Create report record
                ListingReport.objects.create(
                    listing=locked_listing,
                    reported_by=request.user,
                    reason=reason,
                    details=details,
                    status=ListingReport.Status.PENDING
                )
                security_logger.info(
                    "Safety report filed on listing %s by user %s (reason: %s)",
                    locked_listing.id, request.user.id, reason
                )

                # Count distinct users who filed pending reports on this listing
                distinct_reporters_count = ListingReport.objects.filter(
                    listing=locked_listing,
                    status=ListingReport.Status.PENDING
                ).values('reported_by').distinct().count()

                if distinct_reporters_count >= threshold and locked_listing.status != FoodListing.Status.SUSPENDED:
                    locked_listing.status = FoodListing.Status.SUSPENDED
                    locked_listing.save(update_fields=['status', 'updated_at'])

                    # Audit trail log for auto-quarantine
                    ModerationAuditLog.objects.create(
                        listing=locked_listing,
                        moderator=None,  # Automated system action
                        action=ModerationAuditLog.Action.AUTO_QUARANTINE,
                        reason_notes=(
                            f"Automatically suspended: received reports from {distinct_reporters_count} "
                            f"distinct community members (threshold: {threshold})."
                        )
                    )
                    security_logger.warning(
                        "Listing %s auto-quarantined after reaching %s distinct reports (threshold %s)",
                        locked_listing.id, distinct_reporters_count, threshold
                    )
                    messages.warning(
                        request,
                        'Thank you for reporting. This listing has received multiple community flags and '
                        'has been quarantined pending administrative review.'
                    )
                else:
                    messages.info(
                        request,
                        'Thank you for reporting. Your safety report has been logged and our moderation '
                        'team will review this listing shortly.'
                    )

        except IntegrityError:
            security_logger.info(
                "Duplicate report by user %s on listing %s blocked",
                request.user.id, listing.id
            )
            messages.info(
                request,
                'You have already submitted a report for this listing.'
            )

        return redirect('core:home')

    return render(request, 'moderation/report_listing.html', {
        'listing': listing,
        'reasons': ListingReport.ReportReason.choices
    })
