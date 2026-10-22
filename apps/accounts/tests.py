from django.test import TestCase, Client
from django.urls import reverse
from .models import CustomUser, UserProfile, IlorinNeighborhood


class AccountsTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.user = CustomUser.objects.create_user(
            email='testbaker@foodbridge.ng',
            password='SecurePassword123!',
            first_name='Mubarak',
            last_name='Baker',
            phone='08012345678',
            role=CustomUser.Role.DONOR_SELLER,
            primary_neighborhood=IlorinNeighborhood.FATE
        )
        UserProfile.objects.create(
            user=self.user,
            organization_name='Fate Golden Bakery',
            business_type=UserProfile.BusinessType.BAKERY
        )

    def test_user_creation_and_properties(self):
        self.assertEqual(self.user.email, 'testbaker@foodbridge.ng')
        self.assertTrue(self.user.is_donor)
        self.assertFalse(self.user.is_ngo)
        self.assertEqual(str(self.user), 'Mubarak Baker (testbaker@foodbridge.ng)')

    def test_email_login_success(self):
        login_url = reverse('accounts:login')
        response = self.client.post(login_url, {
            'username': 'testbaker@foodbridge.ng',
            'password': 'SecurePassword123!',
        })
        self.assertEqual(response.status_code, 302)
        self.assertTrue('_auth_user_id' in self.client.session)

    def test_email_login_invalid_credentials(self):
        login_url = reverse('accounts:login')
        response = self.client.post(login_url, {
            'username': 'testbaker@foodbridge.ng',
            'password': 'WrongPassword!',
        })
        self.assertEqual(response.status_code, 200)
        self.assertFalse('_auth_user_id' in self.client.session)
        self.assertContains(response, 'Invalid email or password')

    def test_user_registration(self):
        register_url = reverse('accounts:register')
        post_data = {
            'first_name': 'Ali',
            'last_name': 'Student',
            'email': 'ali@unilorin.edu.ng',
            'phone': '09087654321',
            'role': CustomUser.Role.RECIPIENT_BUYER,
            'primary_neighborhood': IlorinNeighborhood.TANKE,
            'password1': 'StrongSecret123$',
            'password2': 'StrongSecret123$',
            'terms_agreed': True,
        }
        response = self.client.post(register_url, post_data)
        self.assertEqual(response.status_code, 302)
        self.assertTrue(CustomUser.objects.filter(email='ali@unilorin.edu.ng').exists())
        new_user = CustomUser.objects.get(email='ali@unilorin.edu.ng')
        self.assertTrue(hasattr(new_user, 'profile'))

    def test_dashboard_requires_login(self):
        dashboard_url = reverse('accounts:dashboard')
        response = self.client.get(dashboard_url)
        self.assertEqual(response.status_code, 302)
        self.assertIn('/accounts/login/', response.url)

    def test_dashboard_authenticated(self):
        self.client.login(username='testbaker@foodbridge.ng', password='SecurePassword123!')
        response = self.client.get(reverse('accounts:dashboard'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Mubarak')
        self.assertContains(response, 'Fate / Basin')

    def test_registration_unverified_by_default(self):
        """Users registering as NGOs cannot self-verify upon registration."""
        post_data = {
            'first_name': 'Grace',
            'last_name': 'NGO Leader',
            'email': 'grace@ilorinngo.org',
            'phone': '08022223333',
            'role': CustomUser.Role.CHARITY_NGO,
            'primary_neighborhood': IlorinNeighborhood.POST_OFFICE,
            'password1': 'StrongSecret123$',
            'password2': 'StrongSecret123$',
            'terms_agreed': True,
        }
        response = self.client.post(reverse('accounts:register'), post_data)
        self.assertEqual(response.status_code, 302)
        ngo_user = CustomUser.objects.get(email='grace@ilorinngo.org')
        self.assertFalse(ngo_user.is_verified)
        self.assertFalse(ngo_user.is_verified_ngo)

    def test_profile_update_cannot_self_verify(self):
        """User cannot tamper with is_verified via the profile form."""
        self.client.login(username='testbaker@foodbridge.ng', password='SecurePassword123!')
        self.client.post(reverse('accounts:profile'), {
            'first_name': 'Mubarak',
            'last_name': 'Baker',
            'phone': '08012345678',
            'primary_neighborhood': IlorinNeighborhood.FATE,
            'is_verified': True,  # Attacker attempt
            'organization_name': 'Fate Bakery',
            'business_type': UserProfile.BusinessType.BAKERY,
            'preferred_contact': UserProfile.ContactMethod.PHONE_CALL,
        })
        self.user.refresh_from_db()
        self.assertFalse(self.user.is_verified)

    def test_ndpa_deactivate_and_anonymize(self):
        """NDPA 2023 compliance: Sanitizes PII and disables login without breaking relational integrity."""
        user_id = self.user.id
        self.user.profile.organization_name = "Secret Baker Ltd"
        self.user.profile.bio = "Private personal bio"
        self.user.profile.save()

        self.user.deactivate_and_anonymize()
        self.user.refresh_from_db()

        self.assertFalse(self.user.is_active)
        self.assertFalse(self.user.has_usable_password())
        self.assertEqual(self.user.first_name, "Former")
        self.assertEqual(self.user.last_name, "User")
        self.assertEqual(self.user.email, f"anonymized_{user_id}@privacy.foodbridge.ng")
        self.assertEqual(self.user.phone, f"0800000{user_id:04d}")
        self.assertEqual(self.user.profile.organization_name, "")
        self.assertEqual(self.user.profile.bio, "")

    def test_ndpa_deactivate_blocked_with_active_holds_or_listings(self):
        """Account deactivation is blocked when user has active listings or pending reservations."""
        from django.core.exceptions import ValidationError
        from apps.listings.models import FoodListing, FoodCategory
        from apps.reservations.models import Reservation
        from django.utils import timezone
        from datetime import timedelta
        from decimal import Decimal

        category = FoodCategory.objects.create(name='Snacks', slug='snacks-deact')
        now = timezone.now()

        # 1. User has an active listing -> deactivation must be blocked
        active_listing = FoodListing.objects.create(
            owner=self.user,
            category=category,
            title='Active Batch',
            description='Test batch',
            listing_type=FoodListing.ListingType.DONATION,
            total_quantity=Decimal('5.00'),
            available_quantity=Decimal('5.00'),
            collection_address='Fate',
            neighborhood=IlorinNeighborhood.FATE,
            collection_start=now,
            collection_end=now + timedelta(hours=3),
            status=FoodListing.Status.ACTIVE
        )

        with self.assertRaises(ValidationError) as ctx:
            self.user.deactivate_and_anonymize()
        self.assertIn("active food listings", str(ctx.exception))

        # Withdraw the listing
        active_listing.status = FoodListing.Status.WITHDRAWN
        active_listing.save()

        # 2. User has an active pending reservation as recipient -> blocked
        buyer = CustomUser.objects.create_user(
            email='recipient_buyer@foodbridge.ng',
            password='Password123!',
            first_name='Buyer',
            phone='08099887766',
            role=CustomUser.Role.RECIPIENT_BUYER
        )
        res = Reservation.objects.create(
            listing=active_listing,
            recipient=buyer,
            quantity_reserved=Decimal('1.00'),
            expires_at=now + timedelta(hours=2),
            status=Reservation.Status.PENDING
        )

        with self.assertRaises(ValidationError) as ctx:
            buyer.deactivate_and_anonymize()
        self.assertIn("active pending reservations", str(ctx.exception))

        # Cancel the reservation
        res.status = Reservation.Status.CANCELLED_BY_RECIPIENT
        res.save()

        # Now buyer deactivation succeeds
        buyer.deactivate_and_anonymize()
        buyer.refresh_from_db()
        self.assertFalse(buyer.is_active)
        self.assertEqual(buyer.first_name, "Former")

