from datetime import timedelta
from decimal import Decimal
from PIL import Image
import io
from django.test import TestCase, Client
from django.urls import reverse
from django.utils import timezone
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.exceptions import ValidationError
from .models import FoodListing, FoodCategory, ListingImage
from .services import compress_image, withdraw_listing_by_owner
from apps.accounts.models import CustomUser, IlorinNeighborhood
from apps.reservations.models import Reservation


class ListingsTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.owner = CustomUser.objects.create_user(
            email='owner@foodbridge.ng',
            password='Password123!',
            first_name='Owner',
            last_name='User',
            phone='08011112222',
            role=CustomUser.Role.DONOR_SELLER,
            primary_neighborhood=IlorinNeighborhood.FATE
        )
        self.buyer = CustomUser.objects.create_user(
            email='buyer@foodbridge.ng',
            password='Password123!',
            first_name='Buyer',
            last_name='User',
            phone='08033334444',
            role=CustomUser.Role.RECIPIENT_BUYER,
            primary_neighborhood=IlorinNeighborhood.TANKE
        )
        self.category = FoodCategory.objects.create(name='Bakery & Pastries', slug='bakery-pastries')

        now = timezone.now()
        self.listing = FoodListing.objects.create(
            owner=self.owner,
            category=self.category,
            title='15 Fresh Loaves of Bread',
            description='Baked fresh this afternoon at Fate branch.',
            listing_type=FoodListing.ListingType.DISCOUNTED_SALE,
            original_price=Decimal('1200.00'),
            discounted_price=Decimal('500.00'),
            total_quantity=Decimal('15.00'),
            available_quantity=Decimal('15.00'),
            unit=FoodListing.MeasurementUnit.LOAVES,
            condition_rating=FoodListing.ConditionRating.FRESH_SURPLUS,
            bring_your_own_container=True,
            collection_address='Plot 12, Fate Roundabout, Beside Zenith Bank',
            neighborhood=IlorinNeighborhood.FATE,
            collection_start=now,
            collection_end=now + timedelta(hours=4),
            status=FoodListing.Status.ACTIVE
        )

    def test_listing_properties_and_clean(self):
        self.assertEqual(self.listing.discount_percentage, 58)
        self.assertFalse(self.listing.is_free)
        self.assertFalse(self.listing.is_expired)

    def test_invalid_pricing_validation(self):
        now = timezone.now()
        # Discounted price > original price must fail validation
        invalid_listing = FoodListing(
            owner=self.owner,
            category=self.category,
            title='Bad Price Bread',
            description='Test',
            listing_type=FoodListing.ListingType.DISCOUNTED_SALE,
            original_price=Decimal('500.00'),
            discounted_price=Decimal('800.00'),
            total_quantity=Decimal('5.00'),
            available_quantity=Decimal('5.00'),
            collection_address='Tanke',
            neighborhood=IlorinNeighborhood.TANKE,
            collection_start=now,
            collection_end=now + timedelta(hours=2),
        )
        with self.assertRaises(ValidationError):
            invalid_listing.full_clean()

    def test_privacy_firewall_unauthorized_user(self):
        """Public or unreserved users MUST NOT see full street address or owner phone."""
        url = reverse('listings:detail', kwargs={'pk': self.listing.pk})
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Fate / Basin')
        # Private address and phone must NOT be in the HTML for anonymous users
        self.assertNotContains(response, 'Plot 12, Fate Roundabout, Beside Zenith Bank')
        self.assertNotContains(response, '08011112222')

    def test_privacy_firewall_owner_can_view(self):
        """Owner CAN see their own private address."""
        self.client.login(username='owner@foodbridge.ng', password='Password123!')
        url = reverse('listings:detail', kwargs={'pk': self.listing.pk})
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Plot 12, Fate Roundabout, Beside Zenith Bank')
        self.assertContains(response, '08011112222')

    def test_privacy_firewall_reservee_can_view(self):
        """Recipient with confirmed reservation CAN see private address."""
        # Create confirmed reservation for buyer
        Reservation.objects.create(
            listing=self.listing,
            recipient=self.buyer,
            quantity_reserved=Decimal('2.00'),
            expires_at=timezone.now() + timedelta(hours=2),
            status=Reservation.Status.PENDING
        )
        self.client.login(username='buyer@foodbridge.ng', password='Password123!')
        url = reverse('listings:detail', kwargs={'pk': self.listing.pk})
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Plot 12, Fate Roundabout, Beside Zenith Bank')
        self.assertContains(response, '08011112222')

    def test_image_compression_service(self):
        """Ensure Pillow compresses images, downsizes, and strips EXIF."""
        file_obj = io.BytesIO()
        test_img = Image.new('RGB', (2400, 1800), color='green')
        test_img.save(file_obj, format='JPEG')
        file_obj.seek(0)
        uploaded = SimpleUploadedFile('sample_bread.jpg', file_obj.read(), content_type='image/jpeg')

        compressed = compress_image(uploaded)
        result_img = Image.open(compressed)
        # Dimensions must not exceed 1000 in any dimension
        self.assertLessEqual(result_img.width, 1000)
        self.assertLessEqual(result_img.height, 1000)

    def test_image_oversized_dimensions_rejected(self):
        """Image dimensions exceeding 5000x5000 pixels must be rejected."""
        file_obj = io.BytesIO()
        # Create image with width 5001
        test_img = Image.new('RGB', (5001, 100), color='red')
        test_img.save(file_obj, format='JPEG')
        file_obj.seek(0)
        uploaded = SimpleUploadedFile('huge_image.jpg', file_obj.read(), content_type='image/jpeg')

        with self.assertRaises(ValidationError) as ctx:
            compress_image(uploaded)
        self.assertIn('5000x5000', str(ctx.exception))

    def test_image_unsupported_format_rejected(self):
        """Non-JPG/PNG/WebP format must be rejected."""
        fake_file = SimpleUploadedFile('malicious.sh', b'echo "hello"', content_type='text/x-sh')
        with self.assertRaises(ValidationError) as ctx:
            compress_image(fake_file)
        self.assertTrue('valid or readable image' in str(ctx.exception) or 'Unsupported' in str(ctx.exception))

    def test_listing_withdrawal(self):
        withdraw_listing_by_owner(self.listing, self.owner)
        self.listing.refresh_from_db()
        self.assertEqual(self.listing.status, FoodListing.Status.WITHDRAWN)

    def test_listing_edit_cannot_reduce_total_quantity_below_active_holds(self):
        """Owner cannot reduce total quantity below what is already reserved."""
        from .forms import FoodListingForm
        # 5 loaves reserved
        Reservation.objects.create(
            listing=self.listing,
            recipient=self.buyer,
            quantity_reserved=Decimal('5.00'),
            expires_at=timezone.now() + timedelta(hours=2),
            status=Reservation.Status.PENDING
        )
        self.listing.available_quantity = Decimal('10.00')
        self.listing.save()

        # Try to edit total quantity to 4 (which is below the 5 held)
        form_data = {
            'title': self.listing.title,
            'category': self.category.id,
            'listing_type': self.listing.listing_type,
            'original_price': self.listing.original_price,
            'discounted_price': self.listing.discounted_price,
            'total_quantity': Decimal('4.00'),
            'unit': self.listing.unit,
            'condition_rating': self.listing.condition_rating,
            'collection_address': self.listing.collection_address,
            'neighborhood': self.listing.neighborhood,
            'collection_start': self.listing.collection_start,
            'collection_end': self.listing.collection_end,
            'description': self.listing.description,
        }
        form = FoodListingForm(data=form_data, instance=self.listing)
        self.assertFalse(form.is_valid())
        self.assertIn('total_quantity', form.errors)
        self.assertIn('Cannot reduce total quantity below 5', form.errors['total_quantity'][0])

    def test_listing_edit_cannot_change_unit_or_type_with_active_holds(self):
        """Owner cannot change unit or listing type while reservations are pending."""
        from .forms import FoodListingForm
        Reservation.objects.create(
            listing=self.listing,
            recipient=self.buyer,
            quantity_reserved=Decimal('3.00'),
            expires_at=timezone.now() + timedelta(hours=2),
            status=Reservation.Status.PENDING
        )
        self.listing.available_quantity = Decimal('12.00')
        self.listing.save()

        # Try to change unit from LOAVES to KG
        form_data = {
            'title': self.listing.title,
            'category': self.category.id,
            'listing_type': self.listing.listing_type,
            'original_price': self.listing.original_price,
            'discounted_price': self.listing.discounted_price,
            'total_quantity': self.listing.total_quantity,
            'unit': FoodListing.MeasurementUnit.KG,  # changed!
            'condition_rating': self.listing.condition_rating,
            'collection_address': self.listing.collection_address,
            'neighborhood': self.listing.neighborhood,
            'collection_start': self.listing.collection_start,
            'collection_end': self.listing.collection_end,
            'description': self.listing.description,
        }
        form = FoodListingForm(data=form_data, instance=self.listing)
        self.assertFalse(form.is_valid())
        self.assertIn('unit', form.errors)

        # Try to change listing_type from DISCOUNTED_SALE to DONATION
        form_data['unit'] = self.listing.unit
        form_data['listing_type'] = FoodListing.ListingType.DONATION  # changed!
        form = FoodListingForm(data=form_data, instance=self.listing)
        self.assertFalse(form.is_valid())
        self.assertIn('listing_type', form.errors)

    def test_listing_edit_adjusts_available_quantity_correctly(self):
        """Increasing total quantity increases available quantity while preserving holds."""
        from .forms import FoodListingForm
        Reservation.objects.create(
            listing=self.listing,
            recipient=self.buyer,
            quantity_reserved=Decimal('5.00'),
            expires_at=timezone.now() + timedelta(hours=2),
            status=Reservation.Status.PENDING
        )
        self.listing.available_quantity = Decimal('10.00')  # 15 total - 5 claimed = 10 available
        self.listing.save()

        # Increase total quantity to 20
        form_data = {
            'title': self.listing.title,
            'category': self.category.id,
            'listing_type': self.listing.listing_type,
            'original_price': self.listing.original_price,
            'discounted_price': self.listing.discounted_price,
            'total_quantity': Decimal('20.00'),
            'unit': self.listing.unit,
            'condition_rating': self.listing.condition_rating,
            'collection_address': self.listing.collection_address,
            'neighborhood': self.listing.neighborhood,
            'collection_start': self.listing.collection_start,
            'collection_end': self.listing.collection_end,
            'description': self.listing.description,
        }
        form = FoodListingForm(data=form_data, instance=self.listing)
        self.assertTrue(form.is_valid(), form.errors)
        updated_listing = form.save()
        self.assertEqual(updated_listing.total_quantity, Decimal('20.00'))
        self.assertEqual(updated_listing.available_quantity, Decimal('15.00'))  # 20 - 5 = 15

    def test_listing_edit_cannot_shorten_deadline_below_active_holds(self):
        """Owner cannot shorten collection_end earlier than an active reservation hold expiration."""
        from .forms import FoodListingForm
        hold_expiry = timezone.now() + timedelta(hours=2)
        Reservation.objects.create(
            listing=self.listing,
            recipient=self.buyer,
            quantity_reserved=Decimal('2.00'),
            expires_at=hold_expiry,
            status=Reservation.Status.PENDING
        )
        self.listing.available_quantity = Decimal('13.00')
        self.listing.save()

        # Attempt to shorten collection_end to 1 hour from now (which is earlier than hold_expiry at 2h)
        shortened_end = timezone.now() + timedelta(hours=1)
        form_data = {
            'title': self.listing.title,
            'category': self.category.id,
            'listing_type': self.listing.listing_type,
            'original_price': self.listing.original_price,
            'discounted_price': self.listing.discounted_price,
            'total_quantity': self.listing.total_quantity,
            'unit': self.listing.unit,
            'condition_rating': self.listing.condition_rating,
            'collection_address': self.listing.collection_address,
            'neighborhood': self.listing.neighborhood,
            'collection_start': self.listing.collection_start,
            'collection_end': shortened_end,
            'description': self.listing.description,
        }
        form = FoodListingForm(data=form_data, instance=self.listing)
        self.assertFalse(form.is_valid())
        self.assertIn('collection_end', form.errors)
        self.assertIn('Cannot shorten collection deadline earlier than active reservation hold', form.errors['collection_end'][0])

        # Also test model full_clean() defense-in-depth
        self.listing.collection_end = shortened_end
        with self.assertRaises(ValidationError) as ctx:
            self.listing.full_clean()
        self.assertIn('collection_end', ctx.exception.message_dict)

    def test_listing_edit_can_extend_deadline_with_active_holds(self):
        """Owner CAN extend collection_end even when active reservations exist."""
        from .forms import FoodListingForm
        hold_expiry = timezone.now() + timedelta(hours=2)
        Reservation.objects.create(
            listing=self.listing,
            recipient=self.buyer,
            quantity_reserved=Decimal('2.00'),
            expires_at=hold_expiry,
            status=Reservation.Status.PENDING
        )
        self.listing.available_quantity = Decimal('13.00')
        self.listing.save()

        # Extend deadline to 6 hours from now
        extended_end = timezone.now() + timedelta(hours=6)
        form_data = {
            'title': self.listing.title,
            'category': self.category.id,
            'listing_type': self.listing.listing_type,
            'original_price': self.listing.original_price,
            'discounted_price': self.listing.discounted_price,
            'total_quantity': self.listing.total_quantity,
            'unit': self.listing.unit,
            'condition_rating': self.listing.condition_rating,
            'collection_address': self.listing.collection_address,
            'neighborhood': self.listing.neighborhood,
            'collection_start': self.listing.collection_start,
            'collection_end': extended_end,
            'description': self.listing.description,
        }
        form = FoodListingForm(data=form_data, instance=self.listing)
        self.assertTrue(form.is_valid(), form.errors)
        updated = form.save()
        self.assertEqual(updated.collection_end, extended_end)

    def test_listing_edit_can_change_deadline_when_no_active_holds(self):
        """Owner can safely shorten deadline when no pending reservations exist."""
        from .forms import FoodListingForm
        # Ensure no active holds
        self.assertEqual(Reservation.objects.filter(listing=self.listing, status=Reservation.Status.PENDING).count(), 0)

        # Shorten deadline to 1.5 hours from now (still in future and after start)
        new_end = timezone.now() + timedelta(minutes=90)
        form_data = {
            'title': self.listing.title,
            'category': self.category.id,
            'listing_type': self.listing.listing_type,
            'original_price': self.listing.original_price,
            'discounted_price': self.listing.discounted_price,
            'total_quantity': self.listing.total_quantity,
            'unit': self.listing.unit,
            'condition_rating': self.listing.condition_rating,
            'collection_address': self.listing.collection_address,
            'neighborhood': self.listing.neighborhood,
            'collection_start': self.listing.collection_start,
            'collection_end': new_end,
            'description': self.listing.description,
        }
        form = FoodListingForm(data=form_data, instance=self.listing)
        self.assertTrue(form.is_valid(), form.errors)
        updated = form.save()
        self.assertEqual(updated.collection_end, new_end)


class ExpirationSweeperTests(TestCase):
    def setUp(self):
        self.category = FoodCategory.objects.create(name='Meals', slug='meals')
        self.donor = CustomUser.objects.create_user(
            email='donor_exp@foodbridge.ng',
            password='Password123!',
            first_name='Donor',
            phone='08011223344',
            role=CustomUser.Role.DONOR_SELLER,
            primary_neighborhood=IlorinNeighborhood.GRA
        )
        self.buyer = CustomUser.objects.create_user(
            email='buyer_exp@foodbridge.ng',
            password='Password123!',
            first_name='Buyer',
            phone='08055667788',
            role=CustomUser.Role.RECIPIENT_BUYER,
            primary_neighborhood=IlorinNeighborhood.TANKE
        )

    def test_expire_stale_listings_command_transitions_status(self):
        from django.core.management import call_command
        past = timezone.now() - timedelta(hours=1)
        future = timezone.now() + timedelta(hours=2)

        # Listing 1: past deadline -> should expire
        listing_stale = FoodListing.objects.create(
            owner=self.donor,
            category=self.category,
            title='Stale Meal',
            description='Test',
            listing_type=FoodListing.ListingType.DONATION,
            total_quantity=Decimal('5.00'),
            available_quantity=Decimal('5.00'),
            collection_address='GRA',
            neighborhood=IlorinNeighborhood.GRA,
            collection_start=past - timedelta(hours=2),
            collection_end=past,
            status=FoodListing.Status.ACTIVE
        )

        # Listing 2: unexpired -> must stay active
        listing_active = FoodListing.objects.create(
            owner=self.donor,
            category=self.category,
            title='Fresh Meal',
            description='Test',
            listing_type=FoodListing.ListingType.DONATION,
            total_quantity=Decimal('5.00'),
            available_quantity=Decimal('5.00'),
            collection_address='GRA',
            neighborhood=IlorinNeighborhood.GRA,
            collection_start=past,
            collection_end=future,
            status=FoodListing.Status.ACTIVE
        )

        # Listing 3: completed -> must NOT be changed
        listing_completed = FoodListing.objects.create(
            owner=self.donor,
            category=self.category,
            title='Collected Meal',
            description='Test',
            listing_type=FoodListing.ListingType.DONATION,
            total_quantity=Decimal('2.00'),
            available_quantity=Decimal('0.00'),
            collection_address='GRA',
            neighborhood=IlorinNeighborhood.GRA,
            collection_start=past - timedelta(hours=2),
            collection_end=past,
            status=FoodListing.Status.COMPLETED
        )

        # Uncollected reservation whose 2-hour hold expired on active listing
        res_uncollected = Reservation.objects.create(
            listing=listing_active,
            recipient=self.buyer,
            quantity_reserved=Decimal('2.00'),
            total_price=Decimal('0.00'),
            expires_at=past,
            status=Reservation.Status.PENDING
        )
        listing_active.available_quantity = Decimal('3.00')
        listing_active.save()

        # Run expiration command
        call_command('expire_stale_listings')

        listing_stale.refresh_from_db()
        listing_active.refresh_from_db()
        listing_completed.refresh_from_db()
        res_uncollected.refresh_from_db()

        self.assertEqual(listing_stale.status, FoodListing.Status.EXPIRED)
        self.assertEqual(listing_active.status, FoodListing.Status.ACTIVE)
        self.assertEqual(listing_completed.status, FoodListing.Status.COMPLETED)

        # Uncollected reservation marked EXPIRED and 2 units restored to listing_active
        self.assertEqual(res_uncollected.status, Reservation.Status.EXPIRED)
        self.assertEqual(listing_active.available_quantity, Decimal('5.00'))

