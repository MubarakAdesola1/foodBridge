import secrets
from django.db import models
from django.db.models import Q, CheckConstraint
from django.conf import settings
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from apps.listings.models import FoodListing

# Unambiguous character set for 6-character Verification Codes
VERIFICATION_CHARS = '23456789ABCDEFGHJKMNPQRSTUVWXYZ'


def generate_verification_code():
    """Generates an unambiguous 6-character verification code prefixed with FB- using CSPRNG."""
    code = ''.join(secrets.choice(VERIFICATION_CHARS) for _ in range(6))
    return f"FB-{code}"


class Reservation(models.Model):
    class Status(models.TextChoices):
        PENDING = 'PENDING', 'Pending Collection'
        COMPLETED = 'COMPLETED', 'Completed & Collected'
        CANCELLED_BY_RECIPIENT = 'CANCELLED_BY_RECIPIENT', 'Cancelled by Recipient'
        CANCELLED_BY_DONOR = 'CANCELLED_BY_DONOR', 'Cancelled by Donor / Seller'
        EXPIRED = 'EXPIRED', 'Expired (Unclaimed)'

    listing = models.ForeignKey(
        FoodListing,
        on_delete=models.PROTECT,
        related_name='reservations',
        verbose_name=_('Food Listing')
    )
    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='reservations',
        verbose_name=_('Recipient / Buyer')
    )
    quantity_reserved = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        verbose_name=_('Quantity Reserved')
    )
    total_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0.00,
        verbose_name=_('Total Price Due (₦)')
    )
    status = models.CharField(
        max_length=30,
        choices=Status.choices,
        default=Status.PENDING,
        verbose_name=_('Status')
    )
    verification_code = models.CharField(
        max_length=10,
        unique=True,
        db_index=True,
        default=generate_verification_code,
        verbose_name=_('Collection Verification Code')
    )
    reserved_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField(
        verbose_name=_('Reservation Expiry'),
        help_text=_('Deadline to collect; defaults to 2 hours or listing collection end, whichever is shorter.')
    )
    collected_at = models.DateTimeField(null=True, blank=True, verbose_name=_('Collected At'))
    failed_verification_attempts = models.PositiveIntegerField(
        default=0,
        verbose_name=_('Failed Verification Attempts')
    )
    locked_until = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name=_('Verification Locked Until')
    )
    cancelled_at = models.DateTimeField(null=True, blank=True, verbose_name=_('Cancelled At'))
    cancellation_reason = models.TextField(blank=True, verbose_name=_('Reason for Cancellation'))

    class Meta:
        verbose_name = _('Reservation')
        verbose_name_plural = _('Reservations')
        ordering = ['-reserved_at']
        indexes = [
            models.Index(fields=['status', 'expires_at'], name='idx_res_status_expires'),
            models.Index(fields=['recipient', 'status'], name='idx_res_user_status'),
        ]
        constraints = [
            CheckConstraint(
                condition=Q(quantity_reserved__gt=0),
                name='chk_res_qty_positive'
            ),
            CheckConstraint(
                condition=Q(total_price__gte=0),
                name='chk_res_total_non_negative'
            ),
        ]

    def __str__(self):
        return f"{self.verification_code} - {self.quantity_reserved} {self.listing.get_unit_display()} of {self.listing.title}"

    @property
    def is_pending(self):
        return self.status == self.Status.PENDING

    @property
    def is_completed(self):
        return self.status == self.Status.COMPLETED

    @property
    def is_expired(self):
        if self.status == self.Status.EXPIRED:
            return True
        return self.status == self.Status.PENDING and timezone.now() >= self.expires_at

