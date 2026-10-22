from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.utils import timezone
from .models import FoodListing, FoodCategory
from .forms import FoodListingForm
from .services import save_listing_image, withdraw_listing_by_owner
from apps.reservations.models import Reservation


def listing_list(request):
    """Redirects to main discovery feed."""
    return redirect('core:home')


@login_required
def listing_create(request):
    """Create a new food listing with image upload."""
    if request.method == 'POST':
        form = FoodListingForm(request.POST, request.FILES)
        if form.is_valid():
            listing = form.save(commit=False)
            listing.owner = request.user
            listing.available_quantity = listing.total_quantity
            listing.save()

            # Process and attach image if uploaded
            image_file = form.cleaned_data.get('image')
            if image_file:
                save_listing_image(listing, image_file, is_primary=True)

            messages.success(request, f'Listing "{listing.title}" is now active and ready for reservations!')
            return redirect('listings:detail', pk=listing.pk)
        else:
            messages.error(request, 'Please check the form for errors.')
    else:
        # Default collection window: starts now, ends in 4 hours
        now = timezone.now()
        initial_data = {
            'collection_start': now.strftime('%Y-%m-%dT%H:%M'),
            'collection_end': (now + timezone.timedelta(hours=4)).strftime('%Y-%m-%dT%H:%M'),
            'neighborhood': request.user.primary_neighborhood,
        }
        form = FoodListingForm(initial=initial_data)

    return render(request, 'listings/create.html', {'form': form})


def listing_detail(request, pk):
    """
    Listing detail page with Privacy Firewall:
    Full address and phone number are ONLY visible to the owner or users with an active reservation.
    """
    listing = get_object_or_404(
        FoodListing.objects.select_related('owner', 'owner__profile', 'category').prefetch_related('images'),
        pk=pk
    )

    user = request.user
    has_active_reservation = False
    user_reservation = None

    if user.is_authenticated:
        # Check if user has an active reservation for this item
        user_reservation = Reservation.objects.filter(
            listing=listing,
            recipient=user,
            status=Reservation.Status.PENDING
        ).first()
        if user_reservation:
            has_active_reservation = True

    # Privacy firewall rule
    can_view_private_address = (
        user.is_authenticated and (user == listing.owner or has_active_reservation or user.is_staff)
    )

    context = {
        'listing': listing,
        'can_view_private_address': can_view_private_address,
        'has_active_reservation': has_active_reservation,
        'user_reservation': user_reservation,
        'is_owner': user.is_authenticated and (user == listing.owner),
    }
    return render(request, 'listings/detail.html', context)


@login_required
def listing_edit(request, pk):
    """Edit listing details (Owner only)."""
    listing = get_object_or_404(FoodListing, pk=pk)

    if listing.owner != request.user and not request.user.is_staff:
        raise PermissionDenied("You can only edit your own listings.")

    if request.method == 'POST':
        form = FoodListingForm(request.POST, request.FILES, instance=listing)
        if form.is_valid():
            listing = form.save()
            image_file = form.cleaned_data.get('image')
            if image_file:
                save_listing_image(listing, image_file, is_primary=True)
            messages.success(request, f'Listing "{listing.title}" updated successfully.')
            return redirect('listings:detail', pk=listing.pk)
    else:
        form = FoodListingForm(instance=listing)

    return render(request, 'listings/edit.html', {'form': form, 'listing': listing})


@login_required
def listing_withdraw(request, pk):
    """Withdraw a listing (Owner only)."""
    listing = get_object_or_404(FoodListing, pk=pk)

    if request.method == 'POST':
        withdraw_listing_by_owner(listing, request.user)
        messages.warning(request, f'Listing "{listing.title}" has been withdrawn from public discovery.')
        return redirect('listings:my_listings')

    return render(request, 'listings/withdraw_confirm.html', {'listing': listing})


@login_required
def my_listings(request):
    """Dashboard view of all listings created by the logged-in user."""
    listings = FoodListing.objects.filter(owner=request.user).select_related('category').prefetch_related('images')
    return render(request, 'listings/my_listings.html', {'listings': listings})

