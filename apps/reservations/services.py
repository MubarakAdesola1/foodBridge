from decimal import Decimal
from datetime import timedelta
from django.db import transaction
from django.utils import timezone
from django.core.exceptions import ValidationError, PermissionDenied
from .models import Reservation
from apps.listings.models import FoodListing
from apps.accounts.models import CustomUser


def create_reservation_service(user, listing_id, requested_quantity):
    """
    Atomic reservation creation with row-level locking (select_for_update)
    and user concurrency limits.
    """
    try:
        qty = Decimal(str(requested_quantity))
    except Exception:
        raise ValidationError("Invalid reservation quantity specified.")

    if qty <= 0:
        raise ValidationError("Reservation quantity must be strictly greater than zero.")

    # Concurrency limit check: max 3 active pending for regular users, 10 for verified NGOs
    max_active = 10 if user.is_ngo else 3
    active_count = Reservation.objects.filter(recipient=user, status=Reservation.Status.PENDING).count()
    if active_count >= max_active:
        raise ValidationError(
            f"You have reached your active reservation limit ({max_active} pending pickups). "
            "Please collect or cancel an existing reservation before booking another."
        )

    with transaction.atomic():
        # Acquire row-level lock on listing to prevent race conditions
        try:
            listing = FoodListing.objects.select_for_update().get(id=listing_id)
        except FoodListing.DoesNotExist:
            raise ValidationError("The requested food listing does not exist.")

        # Business rule checks
        if listing.owner == user:
            raise ValidationError("You cannot reserve food from your own listing.")

        now = timezone.now()
        if listing.status != FoodListing.Status.ACTIVE:
            raise ValidationError("This listing is no longer active or accepting reservations.")

        if listing.collection_end <= now:
            listing.status = FoodListing.Status.EXPIRED
            listing.save(update_fields=['status', 'updated_at'])
            raise ValidationError("The collection deadline for this listing has expired.")

        if qty > listing.available_quantity:
            raise ValidationError(
                f"Requested {qty} {listing.get_unit_display()} exceeds the available {listing.available_quantity} remaining."
            )

        # Atomic decrement
        listing.available_quantity -= qty
        if listing.available_quantity == 0:
            listing.status = FoodListing.Status.FULLY_RESERVED
        listing.save(update_fields=['available_quantity', 'status', 'updated_at'])

        # Compute price & hold deadline (2-hour hold or collection_end, whichever is shorter)
        total_price = qty * listing.discounted_price if not listing.is_free else Decimal('0.00')
        hold_deadline = min(now + timedelta(hours=2), listing.collection_end)

        reservation = Reservation.objects.create(
            listing=listing,
            recipient=user,
            quantity_reserved=qty,
            total_price=total_price,
            expires_at=hold_deadline,
            status=Reservation.Status.PENDING
        )

    return reservation


def confirm_collection_service(donor_user, reservation_id, verification_code):
    """
    Donor/Seller confirms pickup by verifying the recipient's 6-character PIN.
    """
    with transaction.atomic():
        try:
            reservation = Reservation.objects.select_for_update().select_related('listing').get(id=reservation_id)
        except Reservation.DoesNotExist:
            raise ValidationError("Reservation not found.")

        # Authorization check: only the listing owner or staff can confirm collection
        if reservation.listing.owner != donor_user and not donor_user.is_staff:
            raise PermissionDenied("Only the listing owner can verify this collection.")

        if reservation.status != Reservation.Status.PENDING:
            raise ValidationError(f"This reservation is already {reservation.get_status_display().lower()}.")

        clean_code = verification_code.strip().upper()
        if reservation.verification_code.upper() != clean_code:
            raise ValidationError("The provided Verification PIN does not match. Please re-check with the recipient.")

        reservation.status = Reservation.Status.COMPLETED
        reservation.collected_at = timezone.now()
        reservation.save(update_fields=['status', 'collected_at'])

        # Check if listing is now fully completed
        listing = reservation.listing
        if listing.available_quantity == 0:
            uncompleted = Reservation.objects.filter(
                listing=listing,
                status=Reservation.Status.PENDING
            ).exists()
            if not uncompleted:
                listing.status = FoodListing.Status.COMPLETED
                listing.save(update_fields=['status', 'updated_at'])

    return reservation


def cancel_reservation_service(user, reservation_id, reason=""):
    """
    Cancels a pending reservation and atomically restores inventory to the listing pool.
    """
    with transaction.atomic():
        try:
            reservation = Reservation.objects.select_for_update().select_related('listing').get(id=reservation_id)
            listing = FoodListing.objects.select_for_update().get(id=reservation.listing_id)
        except (Reservation.DoesNotExist, FoodListing.DoesNotExist):
            raise ValidationError("Reservation or associated listing not found.")

        # Authorization check
        is_recipient = (user == reservation.recipient)
        is_donor = (user == listing.owner)
        if not (is_recipient or is_donor or user.is_staff):
            raise PermissionDenied("You are not authorized to cancel this reservation.")

        if reservation.status != Reservation.Status.PENDING:
            raise ValidationError("Only pending reservations can be cancelled.")

        # Determine cancellation status
        if is_recipient:
            reservation.status = Reservation.Status.CANCELLED_BY_RECIPIENT
        else:
            reservation.status = Reservation.Status.CANCELLED_BY_DONOR

        reservation.cancelled_at = timezone.now()
        reservation.cancellation_reason = reason
        reservation.save(update_fields=['status', 'cancelled_at', 'cancellation_reason'])

        # Restock inventory back to listing
        listing.available_quantity += reservation.quantity_reserved
        now = timezone.now()
        if listing.status == FoodListing.Status.FULLY_RESERVED and listing.collection_end > now:
            listing.status = FoodListing.Status.ACTIVE
        listing.save(update_fields=['available_quantity', 'status', 'updated_at'])

    return reservation


def expire_stale_reservations():
    """
    Sweeper function: Finds uncollected reservations past expires_at and marks them EXPIRED.
    """
    now = timezone.now()
    expired_reservations = Reservation.objects.filter(
        status=Reservation.Status.PENDING,
        expires_at__lte=now
    ).select_related('listing')

    count = 0
    for r in expired_reservations:
        with transaction.atomic():
            res = Reservation.objects.select_for_update().get(id=r.id)
            listing = FoodListing.objects.select_for_update().get(id=res.listing_id)
            if res.status == Reservation.Status.PENDING:
                res.status = Reservation.Status.EXPIRED
                res.save(update_fields=['status'])
                # If listing is still unexpired, restock inventory
                if listing.collection_end > now:
                    listing.available_quantity += res.quantity_reserved
                    if listing.status == FoodListing.Status.FULLY_RESERVED:
                        listing.status = FoodListing.Status.ACTIVE
                    listing.save(update_fields=['available_quantity', 'status', 'updated_at'])
                count += 1
    return count
