from django.core.management.base import BaseCommand
from django.utils import timezone
from apps.listings.models import FoodListing
from apps.reservations.services import expire_stale_reservations


class Command(BaseCommand):
    help = 'Sweeps expired food listings and uncollected 2-hour reservation holds'

    def handle(self, *args, **options):
        now = timezone.now()
        self.stdout.write(self.style.NOTICE(f'Running FoodBridge expiration sweeper at {now}...'))

        # 1. Sweep uncollected reservation timeouts (2-hour hold expired)
        restocked_res_count = expire_stale_reservations()
        self.stdout.write(self.style.SUCCESS(f'  + Swept {restocked_res_count} uncollected reservations and restored inventory.'))

        # 2. Sweep expired active and fully reserved listings past collection deadline
        stale_listings = FoodListing.objects.filter(
            status__in=[FoodListing.Status.ACTIVE, FoodListing.Status.FULLY_RESERVED],
            collection_end__lte=now
        )
        expired_listings_count = stale_listings.update(status=FoodListing.Status.EXPIRED)
        self.stdout.write(self.style.SUCCESS(f'  + Marked {expired_listings_count} past-deadline listings as EXPIRED.'))

        self.stdout.write(self.style.SUCCESS('Expiration sweeper cycle complete.'))

