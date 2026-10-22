from django.db import models
from django.db.models import Q, F, CheckConstraint
from django.conf import settings
from django.core.exceptions import ValidationError
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from apps.accounts.models import IlorinNeighborhood


class FoodCategory(models.Model):
    name = models.CharField(max_length=100, unique=True, verbose_name=_('Category Name'))
    slug = models.SlugField(max_length=100, unique=True)
    icon_name = models.CharField(max_length=50, blank=True, help_text=_('Bootstrap/Lucide icon identifier'))
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        verbose_name = _('Food Category')
        verbose_name_plural = _('Food Categories')
        ordering = ['name']

    def __str__(self):
        return self.name


class FoodListing(models.Model):
    class ListingType(models.TextChoices):
        DONATION = 'DONATION', 'Free Donation (₦0.00)'
        DISCOUNTED_SALE = 'DISCOUNTED_SALE', 'Discounted Sale'

    class MeasurementUnit(models.TextChoices):
        KG = 'KG', 'Kilograms (Kg)'
        GRAMS = 'GRAMS', 'Grams (g)'
        PORTIONS = 'PORTIONS', 'Portions / Plates'
        LOAVES = 'LOAVES', 'Loaves'
        CRATES = 'CRATES', 'Crates'
        BASKETS = 'BASKETS', 'Baskets'
        TUBERS = 'TUBERS', 'Tubers'
        PACKS = 'PACKS', 'Packs / Pieces'
        PAINT_BUCKETS = 'PAINT_BUCKETS', 'Paint Buckets'

    class ConditionRating(models.TextChoices):
        FRESH_SURPLUS = 'FRESH_SURPLUS', 'Fresh Surplus (Prepared or harvested today)'
        NEAR_BEST_BEFORE = 'NEAR_BEST_BEFORE', 'Near Best-Before (Packaged food expiring in 1–7 days)'
        COSMETIC_IMPERFECTION = 'COSMETIC_IMPERFECTION', 'Cosmetic Imperfections (Edible farm produce with blemishes)'
        DAY_END_SURPLUS = 'DAY_END_SURPLUS', 'Day-End Surplus (Bakery/cooked food for same-day consumption)'

    class Status(models.TextChoices):
        DRAFT = 'DRAFT', 'Draft'
        ACTIVE = 'ACTIVE', 'Active & Accepting Reservations'
        FULLY_RESERVED = 'FULLY_RESERVED', 'Fully Reserved (Awaiting Collection)'
        COMPLETED = 'COMPLETED', 'Completed (All Collected)'
        EXPIRED = 'EXPIRED', 'Expired'
        WITHDRAWN = 'WITHDRAWN', 'Withdrawn by Owner'
        SUSPENDED = 'SUSPENDED', 'Suspended by Moderator'

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='listings',
        verbose_name=_('Owner / Donor')
    )
    category = models.ForeignKey(
        FoodCategory,
        on_delete=models.PROTECT,
        related_name='listings',
        verbose_name=_('Category')
    )
    title = models.CharField(max_length=150, verbose_name=_('Listing Title'))
    description = models.TextField(verbose_name=_('Description & Condition Details'))
    listing_type = models.CharField(
        max_length=20,
        choices=ListingType.choices,
        default=ListingType.DISCOUNTED_SALE,
        verbose_name=_('Listing Type')
    )
    original_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0.00,
        verbose_name=_('Original Retail Price (₦)')
    )
    discounted_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0.00,
        verbose_name=_('Discounted Price (₦)')
    )
    total_quantity = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        verbose_name=_('Total Quantity')
    )
    available_quantity = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        verbose_name=_('Available Quantity')
    )
    unit = models.CharField(
        max_length=30,
        choices=MeasurementUnit.choices,
        default=MeasurementUnit.PORTIONS,
        verbose_name=_('Unit of Measurement')
    )
    condition_rating = models.CharField(
        max_length=30,
        choices=ConditionRating.choices,
        default=ConditionRating.FRESH_SURPLUS,
        verbose_name=_('Condition Rating')
    )
    storage_instructions = models.TextField(
        blank=True,
        verbose_name=_('Storage & Handling Instructions'),
        help_text=_('e.g., Keep refrigerated below 5°C, Reheat thoroughly to 75°C before eating.')
    )
    allergens = models.CharField(
        max_length=255,
        blank=True,
        verbose_name=_('Allergens'),
        help_text=_('e.g., Peanuts, Wheat/Gluten, Dairy, Eggs, Seafood, or None.')
    )
    bring_your_own_container = models.BooleanField(
        default=False,
        verbose_name=_('Bring Your Own Container (BYOC)'),
        help_text=_('Check if the recipient must bring their own bag, bowl, or container.')
    )
    collection_address = models.TextField(
        verbose_name=_('Private Collection Address'),
        help_text=_('Full street address or shop stall. Only disclosed to confirmed reservees.')
    )
    neighborhood = models.CharField(
        max_length=50,
        choices=IlorinNeighborhood.choices,
        default=IlorinNeighborhood.TANKE,
        verbose_name=_('Neighborhood / Area')
    )
    collection_start = models.DateTimeField(verbose_name=_('Collection Starts At'))
    collection_end = models.DateTimeField(verbose_name=_('Collection Ends At (Deadline)'))
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.ACTIVE,
        verbose_name=_('Listing Status')
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = _('Food Listing')
        verbose_name_plural = _('Food Listings')
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['status', 'collection_end'], name='idx_listing_status_end'),
            models.Index(fields=['category', 'status'], name='idx_listing_cat_status'),
            models.Index(fields=['neighborhood', 'status'], name='idx_listing_neigh_status'),
        ]
        constraints = [
            CheckConstraint(
                condition=Q(available_quantity__gte=0),
                name='chk_available_qty_non_negative'
            ),
            CheckConstraint(
                condition=Q(available_quantity__lte=F('total_quantity')),
                name='chk_available_lte_total'
            ),
            CheckConstraint(
                condition=Q(discounted_price__gte=0),
                name='chk_discount_price_non_negative'
            ),
            CheckConstraint(
                condition=Q(collection_end__gt=F('collection_start')),
                name='chk_collection_end_gt_start'
            ),
        ]

    def __str__(self):
        return f"{self.title} ({self.get_neighborhood_display()}) - {self.available_quantity} {self.get_unit_display()}"

    def clean(self):
        super().clean()
        # Enforce donation pricing rules
        if self.listing_type == self.ListingType.DONATION:
            self.discounted_price = 0.00
            self.original_price = 0.00
        elif self.listing_type == self.ListingType.DISCOUNTED_SALE:
            if self.discounted_price < 0:
                raise ValidationError({'discounted_price': _('Discounted price cannot be negative.')})
            if self.original_price <= 0:
                raise ValidationError({'original_price': _('Original price must be greater than zero for discounted sales.')})
            if self.discounted_price > self.original_price:
                raise ValidationError({'discounted_price': _('Discounted price cannot exceed the original retail price.')})

        # Enforce date order
        if self.collection_start and self.collection_end:
            if self.collection_end <= self.collection_start:
                raise ValidationError({'collection_end': _('Collection deadline must be strictly after the start time.')})
            if self.collection_end <= timezone.now() and self.status == self.Status.ACTIVE:
                self.status = self.Status.EXPIRED

        # Protect collection deadline if active holds exist
        if self.pk and self.collection_end:
            from apps.reservations.models import Reservation
            from django.db.models import Max
            active_holds = Reservation.objects.filter(
                listing=self,
                status=Reservation.Status.PENDING
            )
            latest_hold = active_holds.aggregate(latest=Max('expires_at'))['latest']
            if latest_hold and self.collection_end < latest_hold:
                raise ValidationError({
                    'collection_end': _(
                        f'Cannot shorten collection deadline earlier than active reservation hold expiration ({latest_hold.strftime("%Y-%m-%d %H:%M:%S")}).'
                    )
                })

        # Ensure available quantity defaults to total quantity if not set
        if self.available_quantity is None and self.total_quantity is not None:
            self.available_quantity = self.total_quantity

        if self.total_quantity is not None and self.total_quantity <= 0:
            raise ValidationError({'total_quantity': _('Total quantity must be greater than zero.')})

    def save(self, *args, **kwargs):
        if self.available_quantity is None:
            self.available_quantity = self.total_quantity
        self.full_clean()
        super().save(*args, **kwargs)

    @property
    def is_free(self):
        return self.listing_type == self.ListingType.DONATION

    @property
    def discount_percentage(self):
        if self.original_price > 0 and self.discounted_price < self.original_price:
            savings = self.original_price - self.discounted_price
            return int((savings / self.original_price) * 100)
        return 0

    @property
    def is_expired(self):
        return timezone.now() >= self.collection_end


class ListingImage(models.Model):
    listing = models.ForeignKey(
        FoodListing,
        on_delete=models.CASCADE,
        related_name='images',
        verbose_name=_('Listing')
    )
    image = models.ImageField(upload_to='listings/%Y/%m/', verbose_name=_('Food Photograph'))
    is_primary = models.BooleanField(default=False, verbose_name=_('Primary Display Image'))
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = _('Listing Image')
        verbose_name_plural = _('Listing Images')
        ordering = ['-is_primary', 'created_at']

    def __str__(self):
        return f"Image for {self.listing.title}"

