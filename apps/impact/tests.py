from datetime import timedelta
from decimal import Decimal
from django.test import TestCase, Client
from django.urls import reverse
from django.utils import timezone
from apps.listings.models import FoodListing, FoodCategory
from apps.reservations.models import Reservation
from apps.accounts.models import CustomUser, IlorinNeighborhood


class ImpactTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.category = FoodCategory.objects.create(name='Bakery', slug='bakery')
        self.donor = CustomUser.objects.create_user(
            email='donor_imp@foodbridge.ng',
            password='Password123!',
            first_name='Baker',
            phone='08011223344',
            role=CustomUser.Role.DONOR_SELLER,
            primary_neighborhood=IlorinNeighborhood.FATE
        )
        self.buyer = CustomUser.objects.create_user(
            email='buyer_imp@foodbridge.ng',
            password='Password123!',
            first_name='Buyer',
            phone='08055667788',
            role=CustomUser.Role.RECIPIENT_BUYER,
            primary_neighborhood=IlorinNeighborhood.TANKE
        )

        now = timezone.now()
        # Listing 1: 10 loaves listed @ ₦1000 orig, ₦400 disc
        self.listing1 = FoodListing.objects.create(
            owner=self.donor,
            category=self.category,
            title='10 Loaves of Bread',
            description='Freshly baked bread',
            listing_type=FoodListing.ListingType.DISCOUNTED_SALE,
            original_price=Decimal('1000.00'),
            discounted_price=Decimal('400.00'),
            total_quantity=Decimal('10.00'),
            available_quantity=Decimal('4.00'),
            unit=FoodListing.MeasurementUnit.LOAVES,
            collection_address='Fate',
            neighborhood=IlorinNeighborhood.FATE,
            collection_start=now,
            collection_end=now + timedelta(hours=3),
            status=FoodListing.Status.ACTIVE
        )

        # Completed reservation: 4 loaves collected
        self.res_completed = Reservation.objects.create(
            listing=self.listing1,
            recipient=self.buyer,
            quantity_reserved=Decimal('4.00'),
            total_price=Decimal('1600.00'),
            expires_at=now + timedelta(hours=2),
            collected_at=now,
            status=Reservation.Status.COMPLETED
        )

        # Pending reservation: 2 loaves
        self.res_pending = Reservation.objects.create(
            listing=self.listing1,
            recipient=self.buyer,
            quantity_reserved=Decimal('2.00'),
            total_price=Decimal('800.00'),
            expires_at=now + timedelta(hours=2),
            status=Reservation.Status.PENDING
        )

    def test_impact_dashboard_calculations(self):
        # Add donation listing to test unit breakdown and donation separation
        listing_donation = FoodListing.objects.create(
            owner=self.donor,
            category=self.category,
            title='5 Kg Fresh Tomatoes',
            description='Surplus harvest',
            listing_type=FoodListing.ListingType.DONATION,
            original_price=Decimal('0.00'),
            discounted_price=Decimal('0.00'),
            total_quantity=Decimal('5.00'),
            available_quantity=Decimal('2.00'),
            unit=FoodListing.MeasurementUnit.KG,
            collection_address='Fate',
            neighborhood=IlorinNeighborhood.FATE,
            collection_start=timezone.now(),
            collection_end=timezone.now() + timedelta(hours=3),
            status=FoodListing.Status.ACTIVE
        )
        # Completed donation: 3 kg collected
        Reservation.objects.create(
            listing=listing_donation,
            recipient=self.buyer,
            quantity_reserved=Decimal('3.00'),
            total_price=Decimal('0.00'),
            expires_at=timezone.now() + timedelta(hours=2),
            collected_at=timezone.now(),
            status=Reservation.Status.COMPLETED
        )

        url = reverse('impact:dashboard')
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)

        # Listed = 10.00 + 5.00 = 15.00
        self.assertEqual(response.context['total_listed'], Decimal('15.00'))

        # Reserved (pending + completed) = 4 + 2 + 3 = 9.00
        self.assertEqual(response.context['total_reserved'], Decimal('9.00'))

        # Confirmed Rescued (completed only) = 4 (loaves) + 3 (kg) = 7.00
        self.assertEqual(response.context['total_collected'], Decimal('7.00'))

        # Donations collected = 3.00, Discounted collected = 4.00
        self.assertEqual(response.context['donations_collected'], Decimal('3.00'))
        self.assertEqual(response.context['discounted_collected'], Decimal('4.00'))

        # Naira saved = (1000 - 400) * 4 = ₦2,400.00 (donations do not distort savings)
        self.assertEqual(response.context['total_naira_saved'], Decimal('2400.00'))

        # Unit breakdown contains both units
        unit_names = [u['unit_name'] for u in response.context['unit_stats']]
        self.assertIn('Loaves', unit_names)
        self.assertIn('Kilograms (Kg)', unit_names)

        # Meals equivalent = 7 * 2.5 = 17 meals
        self.assertEqual(response.context['total_meals'], 17)

