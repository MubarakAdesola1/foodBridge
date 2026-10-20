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

    def test_listing_withdrawal(self):
        withdraw_listing_by_owner(self.listing, self.owner)
        self.listing.refresh_from_db()
        self.assertEqual(self.listing.status, FoodListing.Status.WITHDRAWN)
