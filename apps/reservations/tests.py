import concurrent.futures
from decimal import Decimal
from datetime import timedelta
from django.test import TestCase, TransactionTestCase
from django.utils import timezone
from django.core.exceptions import ValidationError, PermissionDenied
from .models import Reservation
from .services import (
    create_reservation_service,
    confirm_collection_service,
    cancel_reservation_service,
    expire_stale_reservations
)
from apps.listings.models import FoodListing, FoodCategory
from apps.accounts.models import CustomUser, IlorinNeighborhood


class ReservationsServiceTests(TestCase):
    def setUp(self):
        self.category = FoodCategory.objects.create(name='Cooked Meals', slug='cooked-meals')
        self.donor = CustomUser.objects.create_user(
            email='donor@foodbridge.ng',
            password='Password123!',
            first_name='Chef',
            phone='08011223344',
            role=CustomUser.Role.DONOR_SELLER,
            primary_neighborhood=IlorinNeighborhood.GRA
        )
        self.recipient = CustomUser.objects.create_user(
            email='recipient@foodbridge.ng',
            password='Password123!',
            first_name='Student',
            phone='08055667788',
            role=CustomUser.Role.RECIPIENT_BUYER,
            primary_neighborhood=IlorinNeighborhood.TANKE
        )
        self.ngo = CustomUser.objects.create_user(
            email='ngo@foodbridge.ng',
            password='Password123!',
            first_name='Hope Foundation',
            phone='08099887766',
            role=CustomUser.Role.CHARITY_NGO,
            primary_neighborhood=IlorinNeighborhood.POST_OFFICE
        )

        now = timezone.now()
        self.listing = FoodListing.objects.create(
            owner=self.donor,
            category=self.category,
            title='10 Portions of Jollof Rice with Chicken',
            description='Freshly cooked at dinner, surplus from banquet.',
            listing_type=FoodListing.ListingType.DISCOUNTED_SALE,
            original_price=Decimal('2500.00'),
            discounted_price=Decimal('1000.00'),
            total_quantity=Decimal('10.00'),
            available_quantity=Decimal('10.00'),
            unit=FoodListing.MeasurementUnit.PORTIONS,
            condition_rating=FoodListing.ConditionRating.DAY_END_SURPLUS,
            collection_address='GRA Junction, Ilorin',
            neighborhood=IlorinNeighborhood.GRA,
            collection_start=now,
            collection_end=now + timedelta(hours=3),
            status=FoodListing.Status.ACTIVE
        )

    def test_successful_reservation_creation(self):
        res = create_reservation_service(self.recipient, self.listing.id, Decimal('3.00'))
        self.listing.refresh_from_db()

        self.assertEqual(res.quantity_reserved, Decimal('3.00'))
        self.assertEqual(res.total_price, Decimal('3000.00'))
        self.assertEqual(res.status, Reservation.Status.PENDING)
        self.assertTrue(res.verification_code.startswith('FB-'))
        # Inventory decremented
        self.assertEqual(self.listing.available_quantity, Decimal('7.00'))
        self.assertEqual(self.listing.status, FoodListing.Status.ACTIVE)

    def test_reservation_full_allocation_flips_status(self):
        res = create_reservation_service(self.recipient, self.listing.id, Decimal('10.00'))
        self.listing.refresh_from_db()
        self.assertEqual(self.listing.available_quantity, Decimal('0.00'))
        self.assertEqual(self.listing.status, FoodListing.Status.FULLY_RESERVED)

    def test_prevent_over_reservation(self):
        with self.assertRaises(ValidationError) as ctx:
            create_reservation_service(self.recipient, self.listing.id, Decimal('12.00'))
        self.assertIn('exceeds the available', str(ctx.exception))
        self.listing.refresh_from_db()
        self.assertEqual(self.listing.available_quantity, Decimal('10.00'))

    def test_prevent_self_reservation(self):
        with self.assertRaises(ValidationError) as ctx:
            create_reservation_service(self.donor, self.listing.id, Decimal('2.00'))
        self.assertIn('cannot reserve food from your own listing', str(ctx.exception))

    def test_active_reservation_concurrency_limit(self):
        # Regular user cap is 3
        # Create 3 active reservations on 3 different listings
        now = timezone.now()
        for i in range(3):
            l = FoodListing.objects.create(
                owner=self.donor,
                category=self.category,
                title=f'Meal {i}',
                description='Test',
                listing_type=FoodListing.ListingType.DONATION,
                total_quantity=Decimal('5.00'),
                available_quantity=Decimal('5.00'),
                collection_address='GRA',
                neighborhood=IlorinNeighborhood.GRA,
                collection_start=now,
                collection_end=now + timedelta(hours=2)
            )
            create_reservation_service(self.recipient, l.id, Decimal('1.00'))

        # 4th reservation must fail limit check
        with self.assertRaises(ValidationError) as ctx:
            create_reservation_service(self.recipient, self.listing.id, Decimal('1.00'))
        self.assertIn('reached your active reservation limit', str(ctx.exception))

    def test_unverified_ngo_capped_at_three_reservations(self):
        """Unverified NGO account must be treated like an ordinary buyer (capped at 3)."""
        now = timezone.now()
        for i in range(3):
            l = FoodListing.objects.create(
                owner=self.donor,
                category=self.category,
                title=f'NGO Meal {i}',
                description='Test',
                listing_type=FoodListing.ListingType.DONATION,
                total_quantity=Decimal('5.00'),
                available_quantity=Decimal('5.00'),
                collection_address='GRA',
                neighborhood=IlorinNeighborhood.GRA,
                collection_start=now,
                collection_end=now + timedelta(hours=2)
            )
            create_reservation_service(self.ngo, l.id, Decimal('1.00'))

        # 4th reservation must fail because self.ngo is unverified
        self.assertFalse(self.ngo.is_verified)
        with self.assertRaises(ValidationError) as ctx:
            create_reservation_service(self.ngo, self.listing.id, Decimal('1.00'))
        self.assertIn('reached your active reservation limit (3 pending pickups)', str(ctx.exception))

    def test_verified_ngo_allowed_up_to_ten_reservations(self):
        """Verified NGO is granted up to 10 active reservations."""
        self.ngo.is_verified = True
        self.ngo.save()
        self.assertTrue(self.ngo.is_verified_ngo)

        now = timezone.now()
        # Create 4 reservations (exceeding regular limit of 3)
        for i in range(4):
            l = FoodListing.objects.create(
                owner=self.donor,
                category=self.category,
                title=f'Verified NGO Meal {i}',
                description='Test',
                listing_type=FoodListing.ListingType.DONATION,
                total_quantity=Decimal('5.00'),
                available_quantity=Decimal('5.00'),
                collection_address='GRA',
                neighborhood=IlorinNeighborhood.GRA,
                collection_start=now,
                collection_end=now + timedelta(hours=2)
            )
            res = create_reservation_service(self.ngo, l.id, Decimal('1.00'))
            self.assertEqual(res.status, Reservation.Status.PENDING)

    def test_handshake_confirmation_success(self):
        res = create_reservation_service(self.recipient, self.listing.id, Decimal('2.00'))
        code = res.verification_code

        # Confirm with correct code
        confirmed = confirm_collection_service(self.donor, res.id, code)
        self.assertEqual(confirmed.status, Reservation.Status.COMPLETED)
        self.assertIsNotNone(confirmed.collected_at)
        self.assertEqual(confirmed.failed_verification_attempts, 0)
        self.assertIsNone(confirmed.locked_until)

    def test_handshake_confirmation_unauthorized_user_forbidden(self):
        """Only the listing owner (or staff) can verify and confirm collection."""
        res = create_reservation_service(self.recipient, self.listing.id, Decimal('2.00'))
        with self.assertRaises(PermissionDenied):
            confirm_collection_service(self.recipient, res.id, res.verification_code)

    def test_handshake_confirmation_wrong_pin_increments_attempts(self):
        res = create_reservation_service(self.recipient, self.listing.id, Decimal('2.00'))
        with self.assertRaises(ValidationError) as ctx:
            confirm_collection_service(self.donor, res.id, 'FB-WRONG')
        self.assertIn('4 attempt(s) remaining before lockout', str(ctx.exception))
        res.refresh_from_db()
        self.assertEqual(res.failed_verification_attempts, 1)

    def test_handshake_confirmation_lockout_after_five_attempts(self):
        res = create_reservation_service(self.recipient, self.listing.id, Decimal('2.00'))
        for _ in range(4):
            with self.assertRaises(ValidationError):
                confirm_collection_service(self.donor, res.id, 'FB-WRONG')

        res.refresh_from_db()
        self.assertEqual(res.failed_verification_attempts, 4)
        self.assertIsNone(res.locked_until)

        # 5th failed attempt triggers lockout
        with self.assertRaises(ValidationError) as ctx:
            confirm_collection_service(self.donor, res.id, 'FB-WRONG')
        self.assertIn('Maximum failed attempts reached; verification is locked', str(ctx.exception))

        res.refresh_from_db()
        self.assertEqual(res.failed_verification_attempts, 5)
        self.assertIsNotNone(res.locked_until)
        self.assertTrue(res.locked_until > timezone.now())

        # Further attempts while locked are blocked immediately
        with self.assertRaises(ValidationError) as ctx_locked:
            confirm_collection_service(self.donor, res.id, res.verification_code)
        self.assertIn('Verification is locked', str(ctx_locked.exception))

    def test_handshake_confirmation_expired_reservation_rejected(self):
        res = create_reservation_service(self.recipient, self.listing.id, Decimal('2.00'))
        # Simulate expiry
        res.expires_at = timezone.now() - timedelta(minutes=1)
        res.save(update_fields=['expires_at'])

        with self.assertRaises(ValidationError) as ctx:
            confirm_collection_service(self.donor, res.id, res.verification_code)
        self.assertIn('expired and can no longer be confirmed', str(ctx.exception))

        res.refresh_from_db()
        self.assertEqual(res.status, Reservation.Status.EXPIRED)
        self.listing.refresh_from_db()
        # Inventory restored
        self.assertEqual(self.listing.available_quantity, Decimal('10.00'))

    def test_handshake_confirmation_already_terminal_rejected(self):
        res = create_reservation_service(self.recipient, self.listing.id, Decimal('2.00'))
        confirm_collection_service(self.donor, res.id, res.verification_code)
        res.refresh_from_db()
        self.assertEqual(res.status, Reservation.Status.COMPLETED)

        # Attempt to confirm already completed reservation
        with self.assertRaises(ValidationError) as ctx:
            confirm_collection_service(self.donor, res.id, res.verification_code)
        self.assertIn('already completed', str(ctx.exception))

    def test_handshake_confirmation_on_suspended_listing_rejected(self):
        """Suspended listing blocks physical collection confirmation for food safety."""
        res = create_reservation_service(self.recipient, self.listing.id, Decimal('2.00'))
        self.listing.status = FoodListing.Status.SUSPENDED
        self.listing.save(update_fields=['status'])

        with self.assertRaises(ValidationError) as ctx:
            confirm_collection_service(self.donor, res.id, res.verification_code)
        self.assertIn('suspended by moderation', str(ctx.exception))
        # Reservation status is not silently corrupted or deleted
        res.refresh_from_db()
        self.assertEqual(res.status, Reservation.Status.PENDING)

    def test_handshake_confirmation_on_withdrawn_listing_rejected(self):
        """Withdrawn listing blocks collection confirmation."""
        res = create_reservation_service(self.recipient, self.listing.id, Decimal('2.00'))
        self.listing.status = FoodListing.Status.WITHDRAWN
        self.listing.save(update_fields=['status'])

        with self.assertRaises(ValidationError) as ctx:
            confirm_collection_service(self.donor, res.id, res.verification_code)
        self.assertIn('withdrawn by the provider', str(ctx.exception))
        res.refresh_from_db()
        self.assertEqual(res.status, Reservation.Status.PENDING)

    def test_handshake_confirmation_on_expired_listing_rejected(self):
        """Listing past collection deadline blocks collection confirmation."""
        res = create_reservation_service(self.recipient, self.listing.id, Decimal('2.00'))
        # Simulate time moving past collection deadline
        past = timezone.now() - timedelta(minutes=5)
        FoodListing.objects.filter(pk=self.listing.pk).update(
            collection_start=past - timedelta(hours=2),
            collection_end=past,
            status=FoodListing.Status.EXPIRED
        )
        self.listing.refresh_from_db()

        with self.assertRaises(ValidationError) as ctx:
            confirm_collection_service(self.donor, res.id, res.verification_code)
        self.assertIn('deadline has expired', str(ctx.exception))

    def test_handshake_confirmation_on_fully_reserved_listing_succeeds(self):
        """Listing in FULLY_RESERVED status allows valid confirmation of holds."""
        # Reserve all 10 units -> listing becomes FULLY_RESERVED
        res = create_reservation_service(self.recipient, self.listing.id, Decimal('10.00'))
        self.listing.refresh_from_db()
        self.assertEqual(self.listing.status, FoodListing.Status.FULLY_RESERVED)

        confirmed = confirm_collection_service(self.donor, res.id, res.verification_code)
        self.assertEqual(confirmed.status, Reservation.Status.COMPLETED)
        self.listing.refresh_from_db()
        self.assertEqual(self.listing.status, FoodListing.Status.COMPLETED)

    def test_verification_code_csprng_entropy_and_format(self):
        from .models import generate_verification_code, VERIFICATION_CHARS
        codes = set()
        for _ in range(50):
            code = generate_verification_code()
            self.assertTrue(code.startswith('FB-'))
            self.assertEqual(len(code), 9)  # 'FB-' + 6 chars
            raw_pin = code[3:]
            for char in raw_pin:
                self.assertIn(char, VERIFICATION_CHARS)
            codes.add(code)
        # Check high uniqueness / no collisions in 50 samples
        self.assertEqual(len(codes), 50)

    def test_cancellation_restocks_inventory(self):
        # Reserve all 10 units -> listing becomes FULLY_RESERVED
        res = create_reservation_service(self.recipient, self.listing.id, Decimal('10.00'))
        self.listing.refresh_from_db()
        self.assertEqual(self.listing.status, FoodListing.Status.FULLY_RESERVED)
        self.assertEqual(self.listing.available_quantity, Decimal('0.00'))

        # Recipient cancels reservation
        cancel_reservation_service(self.recipient, res.id, reason="Unable to find transport to GRA")
        self.listing.refresh_from_db()
        res.refresh_from_db()

        self.assertEqual(res.status, Reservation.Status.CANCELLED_BY_RECIPIENT)
        # Listing restored to ACTIVE and available_quantity returned to 10
        self.assertEqual(self.listing.available_quantity, Decimal('10.00'))
        self.assertEqual(self.listing.status, FoodListing.Status.ACTIVE)


class ConcurrencyReservationTest(TransactionTestCase):
    """
    Tests race condition where two simultaneous threads attempt to reserve the final remaining unit.
    """
    def setUp(self):
        self.category, _ = FoodCategory.objects.get_or_create(slug='bakery-race', defaults={'name': 'Bakery Race'})
        self.donor, _ = CustomUser.objects.get_or_create(
            email='donor_race@foodbridge.ng',
            defaults={
                'first_name': 'Donor',
                'phone': '08011223344',
                'role': CustomUser.Role.DONOR_SELLER,
                'primary_neighborhood': IlorinNeighborhood.GRA
            }
        )
        self.buyer1, _ = CustomUser.objects.get_or_create(
            email='buyer1@foodbridge.ng',
            defaults={
                'first_name': 'Buyer1',
                'phone': '08055667788',
                'role': CustomUser.Role.RECIPIENT_BUYER,
                'primary_neighborhood': IlorinNeighborhood.TANKE
            }
        )
        self.buyer2, _ = CustomUser.objects.get_or_create(
            email='buyer2@foodbridge.ng',
            defaults={
                'first_name': 'Buyer2',
                'phone': '08099887766',
                'role': CustomUser.Role.RECIPIENT_BUYER,
                'primary_neighborhood': IlorinNeighborhood.FATE
            }
        )

        now = timezone.now()
        # Listing with ONLY 1 unit available!
        self.listing = FoodListing.objects.create(
            owner=self.donor,
            category=self.category,
            title='Last 1 Loaf of Sweet Bread',
            description='Only 1 loaf left!',
            listing_type=FoodListing.ListingType.DONATION,
            total_quantity=Decimal('1.00'),
            available_quantity=Decimal('1.00'),
            unit=FoodListing.MeasurementUnit.LOAVES,
            condition_rating=FoodListing.ConditionRating.DAY_END_SURPLUS,
            collection_address='Tanke',
            neighborhood=IlorinNeighborhood.TANKE,
            collection_start=now,
            collection_end=now + timedelta(hours=2),
            status=FoodListing.Status.ACTIVE
        )

    def test_concurrent_reservations_prevent_overbooking(self):
        """Simulate two concurrent threads attempting to claim the final unit."""
        import time
        results = []
        errors = []

        def attempt_reserve(user):
            from django.db import close_old_connections, OperationalError
            max_retries = 10
            for attempt in range(max_retries):
                close_old_connections()
                try:
                    res = create_reservation_service(user, self.listing.id, Decimal('1.00'))
                    results.append(res)
                    break
                except ValidationError as e:
                    errors.append(e)
                    break
                except OperationalError as e:
                    if 'locked' in str(e).lower() and attempt < max_retries - 1:
                        time.sleep(0.05 * (attempt + 1))
                        continue
                    errors.append(e)
                    break
                except Exception as e:
                    errors.append(e)
                    break
                finally:
                    close_old_connections()

        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
            f1 = executor.submit(attempt_reserve, self.buyer1)
            f2 = executor.submit(attempt_reserve, self.buyer2)
            concurrent.futures.wait([f1, f2])

        # Core safety invariant: No overbooking
        # Total reservations created in DB must be exactly 1
        created_reservations = Reservation.objects.filter(listing=self.listing)
        self.assertEqual(created_reservations.count(), 1, "Exactly one reservation must be recorded.")

        self.listing.refresh_from_db()
        # Available quantity must be 0, never negative
        self.assertEqual(self.listing.available_quantity, Decimal('0.00'))
        self.assertEqual(self.listing.status, FoodListing.Status.FULLY_RESERVED)
        self.assertEqual(len(results), 1, "Exactly one thread must successfully reserve the unit.")
        self.assertEqual(len(errors), 1, "The competing thread must receive an inventory error.")
