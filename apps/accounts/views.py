from django.shortcuts import render, redirect
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import timezone
from .forms import CustomUserCreationForm, CustomUserLoginForm, CustomUserUpdateForm, UserProfileForm
from .models import UserProfile
from apps.listings.models import FoodListing
from apps.reservations.models import Reservation


def register_view(request):
    """User registration view with role and neighborhood selection."""
    if request.user.is_authenticated:
        return redirect('accounts:dashboard')

    if request.method == 'POST':
        form = CustomUserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            messages.success(request, f'Welcome to FoodBridge Ilorin, {user.first_name}! Your account has been created.')
            login(request, user)
            return redirect('accounts:dashboard')
        else:
            messages.error(request, 'Please correct the errors below to complete your registration.')
    else:
        form = CustomUserCreationForm()

    return render(request, 'accounts/register.html', {'form': form})


def login_view(request):
    """Email-based login view."""
    if request.user.is_authenticated:
        return redirect('accounts:dashboard')

    next_url = request.GET.get('next', 'accounts:dashboard')

    if request.method == 'POST':
        form = CustomUserLoginForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            messages.success(request, f'Welcome back, {user.first_name or user.email}!')
            return redirect(next_url if next_url and next_url != '/' else 'accounts:dashboard')
        else:
            messages.error(request, 'Invalid email or password. Please check your credentials.')
    else:
        form = CustomUserLoginForm(request)

    return render(request, 'accounts/login.html', {'form': form, 'next': next_url})


def logout_view(request):
    """User logout."""
    logout(request)
    messages.info(request, 'You have been signed out safely. Come back soon!')
    return redirect('core:home')


@login_required
def dashboard_view(request):
    """Role-aware user dashboard."""
    user = request.user
    now = timezone.now()

    # User Profile assurance
    profile, _ = UserProfile.objects.get_or_create(user=user)

    # Active reservations for this user as a recipient
    my_reservations = Reservation.objects.filter(recipient=user).select_related(
        'listing', 'listing__owner', 'listing__owner__profile'
    ).order_by('-reserved_at')

    active_reservations = my_reservations.filter(status=Reservation.Status.PENDING)
    past_reservations = my_reservations.exclude(status=Reservation.Status.PENDING)[:10]

    # If user is a donor/seller: listings created and pending pickups
    my_listings = FoodListing.objects.filter(owner=user).select_related('category').prefetch_related('images')
    active_listings = my_listings.filter(status=FoodListing.Status.ACTIVE, collection_end__gt=now)
    
    # Incoming reservations on this user's listings
    incoming_reservations = Reservation.objects.filter(
        listing__owner=user
    ).select_related('recipient', 'listing').order_by('-reserved_at')
    
    pending_pickups = incoming_reservations.filter(status=Reservation.Status.PENDING)
    completed_pickups = incoming_reservations.filter(status=Reservation.Status.COMPLETED)

    # Calculate donor metrics
    total_food_redistributed = 0
    for r in completed_pickups:
        total_food_redistributed += r.quantity_reserved

    context = {
        'profile': profile,
        'my_reservations': my_reservations,
        'active_reservations': active_reservations,
        'past_reservations': past_reservations,
        'my_listings': my_listings,
        'active_listings': active_listings,
        'pending_pickups': pending_pickups,
        'completed_pickups_count': completed_pickups.count(),
        'total_food_redistributed': total_food_redistributed,
    }
    return render(request, 'accounts/dashboard.html', context)


@login_required
def profile_view(request):
    """Edit user details and profile preferences."""
    user = request.user
    profile, _ = UserProfile.objects.get_or_create(user=user)

    if request.method == 'POST':
        user_form = CustomUserUpdateForm(request.POST, instance=user)
        profile_form = UserProfileForm(request.POST, instance=profile)

        if user_form.is_valid() and profile_form.is_valid():
            user_form.save()
            profile_form.save()
            messages.success(request, 'Your profile details have been successfully updated.')
            return redirect('accounts:profile')
        else:
            messages.error(request, 'Please resolve the errors below.')
    else:
        user_form = CustomUserUpdateForm(instance=user)
        profile_form = UserProfileForm(instance=profile)

    return render(request, 'accounts/profile.html', {
        'user_form': user_form,
        'profile_form': profile_form
    })

