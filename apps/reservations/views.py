from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.exceptions import ValidationError, PermissionDenied
from .models import Reservation
from .services import create_reservation_service, confirm_collection_service, cancel_reservation_service
from apps.listings.models import FoodListing


@login_required
def create_reservation(request, listing_id):
    """Handles reservation creation request."""
    if request.method != 'POST':
        return redirect('listings:detail', pk=listing_id)

    qty = request.POST.get('quantity', '1')
    try:
        reservation = create_reservation_service(request.user, listing_id, qty)
        messages.success(
            request,
            f'Success! You have reserved {reservation.quantity_reserved} {reservation.listing.get_unit_display()} of {reservation.listing.title}. '
            f'Your Collection PIN is {reservation.verification_code}.'
        )
        return redirect('reservations:my_reservations')
    except ValidationError as e:
        messages.error(request, str(e.message if hasattr(e, 'message') else e))
        return redirect('listings:detail', pk=listing_id)


@login_required
def confirm_collection(request, pk):
    """Donor verifies the recipient's Collection Verification Code."""
    reservation = get_object_or_404(
        Reservation.objects.select_related('listing', 'recipient'),
        pk=pk
    )

    if request.method == 'POST':
        code = request.POST.get('verification_code', '').strip()
        try:
            confirm_collection_service(request.user, reservation.id, code)
            messages.success(
                request,
                f'Handshake confirmed! {reservation.quantity_reserved} {reservation.listing.get_unit_display()} marked as collected by {reservation.recipient.first_name}.'
            )
        except (ValidationError, PermissionDenied) as e:
            messages.error(request, str(e))

    return redirect('accounts:dashboard')


@login_required
def cancel_reservation(request, pk):
    """Cancels a pending reservation and returns items to inventory."""
    reservation = get_object_or_404(Reservation, pk=pk)

    if request.method == 'POST':
        reason = request.POST.get('reason', '').strip()
        try:
            cancel_reservation_service(request.user, reservation.id, reason)
            messages.info(request, f'Reservation {reservation.verification_code} has been cancelled and items returned to the surplus pool.')
        except (ValidationError, PermissionDenied) as e:
            messages.error(request, str(e))

    return redirect('reservations:my_reservations')


@login_required
def my_reservations(request):
    """View all reservations placed by the logged-in recipient."""
    reservations = Reservation.objects.filter(
        recipient=request.user
    ).select_related('listing', 'listing__owner', 'listing__owner__profile').order_by('-reserved_at')

    active = reservations.filter(status=Reservation.Status.PENDING)
    past = reservations.exclude(status=Reservation.Status.PENDING)

    return render(request, 'reservations/my_reservations.html', {
        'active_reservations': active,
        'past_reservations': past,
    })

