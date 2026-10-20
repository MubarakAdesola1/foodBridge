from datetime import timedelta
from decimal import Decimal
from django.test import TestCase, Client
from django.urls import reverse
from django.utils import timezone
from .models import ListingReport
from apps.listings.models import FoodListing, FoodCategory
from apps.accounts.models import CustomUser, IlorinNeighborhood


class ModerationTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.owner = CustomUser.objects.create_user(
            email='seller_mod@foodbridge.ng',
            password='Password123!',
            first_name='Seller',
            phone='08011223344',
            role=CustomUser.Role.DONOR_SELLER,
            primary_neighborhood=IlorinNeighborhood.TAIWO
        )
        self.user1 = CustomUser.objects.create_user(
            email='reporter1@foodbridge.ng',
            password='Password123!',
            first_name='Reporter1',
            phone='08055667788',
            role=CustomUser.Role.RECIPIENT_BUYER,
            primary_neighborhood=IlorinNeighborhood.TANKE
        )
        self.user2 = CustomUser.objects.create_user(
            email='reporter2@foodbridge.ng',
            password='Password123!',
            first_name='Reporter2',
            phone='08099887766',
            role=CustomUser.Role.RECIPIENT_BUYER,
            primary_neighborhood=IlorinNeighborhood.FATE
        )
        self.category = FoodCategory.objects.create(name='Fruits & Fresh Vegetables', slug='fruits-vegetables')

        now = timezone.now()
        self.listing = FoodListing.objects.create(
            owner=self.owner,
            category=self.category,
            title='2 Baskets of Tomatoes',
            description='Tomatoes at Mandate Market',
            listing_type=FoodListing.ListingType.DONATION,
            total_quantity=Decimal('2.00'),
            available_quantity=Decimal('2.00'),
            collection_address='Mandate Market Stall 45',
            neighborhood=IlorinNeighborhood.MANDATE,
            collection_start=now,
            collection_end=now + timedelta(hours=3),
            status=FoodListing.Status.ACTIVE
        )

    def test_single_report_logs_pending(self):
        self.client.login(username='reporter1@foodbridge.ng', password='Password123!')
        url = reverse('moderation:report_listing', kwargs={'listing_id': self.listing.id})
        response = self.client.post(url, {
            'reason': ListingReport.ReportReason.SPOILED_FOOD,
            'details': 'Tomatoes were severely crushed and moldy upon inspection.'
        })
        self.assertEqual(response.status_code, 302)
        self.assertEqual(ListingReport.objects.filter(listing=self.listing).count(), 1)
        self.listing.refresh_from_db()
        # Single report leaves listing ACTIVE but flagged in admin
        self.assertEqual(self.listing.status, FoodListing.Status.ACTIVE)

    def test_two_reports_trigger_auto_suspension(self):
        # Report 1
        ListingReport.objects.create(
            listing=self.listing,
            reported_by=self.user1,
            reason=ListingReport.ReportReason.SPOILED_FOOD,
            details='Unsafe food'
        )

        # Report 2 via view
        self.client.login(username='reporter2@foodbridge.ng', password='Password123!')
        url = reverse('moderation:report_listing', kwargs={'listing_id': self.listing.id})
        response = self.client.post(url, {
            'reason': ListingReport.ReportReason.PRICING_SCAM,
            'details': 'Seller requested bank transfer deposit prior to meeting.'
        })
        self.assertEqual(response.status_code, 302)

        self.listing.refresh_from_db()
        # 2-report threshold reached -> status must become SUSPENDED
        self.assertEqual(self.listing.status, FoodListing.Status.SUSPENDED)
