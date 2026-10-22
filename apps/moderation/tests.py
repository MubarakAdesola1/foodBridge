from datetime import timedelta
from decimal import Decimal
from django.test import TestCase, Client
from django.urls import reverse
from django.utils import timezone
from .models import ListingReport, ModerationAuditLog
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
        self.moderator = CustomUser.objects.create_superuser(
            email='moderator@foodbridge.ng',
            password='AdminPassword123!',
            first_name='Moderator',
            phone='08000000001'
        )
        self.category, _ = FoodCategory.objects.get_or_create(
            slug='fruits-vegetables-mod',
            defaults={'name': 'Fruits & Vegetables Mod'}
        )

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
        self.assertEqual(self.listing.status, FoodListing.Status.ACTIVE)

    def test_duplicate_report_by_same_user_prevented(self):
        """User cannot submit duplicate reports for the same listing to artificially inflate flags."""
        self.client.login(username='reporter1@foodbridge.ng', password='Password123!')
        url = reverse('moderation:report_listing', kwargs={'listing_id': self.listing.id})

        # First report
        self.client.post(url, {
            'reason': ListingReport.ReportReason.SPOILED_FOOD,
            'details': 'First report'
        })
        self.assertEqual(ListingReport.objects.filter(listing=self.listing).count(), 1)

        # Attempt second report by same user
        response = self.client.post(url, {
            'reason': ListingReport.ReportReason.SPOILED_FOOD,
            'details': 'Second attempt to report'
        })
        # Graceful redirect with informational flash message
        self.assertEqual(response.status_code, 302)
        # Count remains 1, listing is NOT suspended
        self.assertEqual(ListingReport.objects.filter(listing=self.listing).count(), 1)
        self.listing.refresh_from_db()
        self.assertEqual(self.listing.status, FoodListing.Status.ACTIVE)

    def test_two_distinct_reports_trigger_auto_suspension_with_audit_trail(self):
        """Two distinct reporters trigger quarantine and record an audit log."""
        # Report 1 from User 1
        self.client.login(username='reporter1@foodbridge.ng', password='Password123!')
        self.client.post(reverse('moderation:report_listing', kwargs={'listing_id': self.listing.id}), {
            'reason': ListingReport.ReportReason.SPOILED_FOOD,
            'details': 'Unsafe food'
        })

        # Report 2 from User 2
        self.client.login(username='reporter2@foodbridge.ng', password='Password123!')
        self.client.post(reverse('moderation:report_listing', kwargs={'listing_id': self.listing.id}), {
            'reason': ListingReport.ReportReason.PRICING_SCAM,
            'details': 'Asking for upfront deposit'
        })

        self.listing.refresh_from_db()
        self.assertEqual(self.listing.status, FoodListing.Status.SUSPENDED)

        # Verify audit log exists
        audit = ModerationAuditLog.objects.filter(listing=self.listing).first()
        self.assertIsNotNone(audit)
        self.assertEqual(audit.action, ModerationAuditLog.Action.AUTO_QUARANTINE)

    def test_moderator_reinstatement_action(self):
        """A suspended listing can be reinstated by a moderator."""
        # Manually suspend listing
        self.listing.status = FoodListing.Status.SUSPENDED
        self.listing.save()

        report = ListingReport.objects.create(
            listing=self.listing,
            reported_by=self.user1,
            reason=ListingReport.ReportReason.MISREPRESENTATION,
            details='Wrong photo'
        )

        from .admin import ListingReportAdmin
        from django.contrib.admin.sites import AdminSite
        from django.test import RequestFactory
        from django.contrib.messages.storage.fallback import FallbackStorage

        admin_instance = ListingReportAdmin(ListingReport, AdminSite())
        rf = RequestFactory()
        request = rf.post('/admin/')
        request.user = self.moderator

        from django.contrib.sessions.middleware import SessionMiddleware
        from django.contrib.messages.middleware import MessageMiddleware

        SessionMiddleware(lambda req: None).process_request(request)
        request.session.save()
        MessageMiddleware(lambda req: None).process_request(request)

        # Simulate admin reinstatement action
        admin_instance.reinstate_selected_listings(request, ListingReport.objects.filter(id=report.id))

        self.listing.refresh_from_db()
        report.refresh_from_db()

        self.assertEqual(self.listing.status, FoodListing.Status.ACTIVE)
        self.assertEqual(report.status, ListingReport.Status.DISMISSED)
        self.assertEqual(report.resolved_by, self.moderator)

        # Verify reinstatement audit log
        log = ModerationAuditLog.objects.filter(
            listing=self.listing,
            action=ModerationAuditLog.Action.REINSTATE
        ).first()
        self.assertIsNotNone(log)
        self.assertEqual(log.moderator, self.moderator)
