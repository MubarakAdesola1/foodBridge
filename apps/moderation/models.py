from django.db import models
from django.conf import settings
from django.utils.translation import gettext_lazy as _
from apps.listings.models import FoodListing


class ListingReport(models.Model):
    class ReportReason(models.TextChoices):
        SPOILED_FOOD = 'SPOILED_FOOD', 'Spoiled, Damaged, or Unsafe Food'
        PRICING_SCAM = 'PRICING_SCAM', 'False Pricing or Financial Scam'
        INACCESSIBLE_LOCATION = 'INACCESSIBLE_LOCATION', 'Fake, Inaccessible, or Unsafe Location'
        MISREPRESENTATION = 'MISREPRESENTATION', 'Food Does Not Match Description / Photos'
        OTHER = 'OTHER', 'Other Safety or Community Concern'

    class Status(models.TextChoices):
        PENDING = 'PENDING', 'Pending Moderator Review'
        RESOLVED_REMOVED = 'RESOLVED_REMOVED', 'Resolved (Listing Suspended / Action Taken)'
        DISMISSED = 'DISMISSED', 'Dismissed (Listing Cleared)'

    listing = models.ForeignKey(
        FoodListing,
        on_delete=models.CASCADE,
        related_name='reports',
        verbose_name=_('Reported Listing')
    )
    reported_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='filed_reports',
        verbose_name=_('Reported By')
    )
    reason = models.CharField(
        max_length=40,
        choices=ReportReason.choices,
        default=ReportReason.SPOILED_FOOD,
        verbose_name=_('Reason for Report')
    )
    details = models.TextField(verbose_name=_('Details & Evidence'))
    status = models.CharField(
        max_length=30,
        choices=Status.choices,
        default=Status.PENDING,
        verbose_name=_('Moderation Status')
    )
    admin_notes = models.TextField(blank=True, verbose_name=_('Admin / Moderator Notes'))
    created_at = models.DateTimeField(auto_now_add=True)
    resolved_at = models.DateTimeField(null=True, blank=True)
    resolved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='resolved_reports',
        verbose_name=_('Resolved By')
    )

    class Meta:
        verbose_name = _('Listing Report')
        verbose_name_plural = _('Listing Reports')
        ordering = ['-created_at']
        constraints = [
            models.UniqueConstraint(
                fields=['listing', 'reported_by'],
                name='unique_listing_report_per_user'
            )
        ]

    def __str__(self):
        return f"Report #{self.id} on '{self.listing.title}' ({self.get_reason_display()})"


class ModerationAuditLog(models.Model):
    class Action(models.TextChoices):
        AUTO_QUARANTINE = 'AUTO_QUARANTINE', 'Automatic Quarantine (Threshold Exceeded)'
        MANUAL_SUSPEND = 'MANUAL_SUSPEND', 'Manual Suspension by Moderator'
        REINSTATE = 'REINSTATE', 'Listing Reinstated by Moderator'
        DISMISS = 'DISMISS', 'Report Dismissed by Moderator'

    listing = models.ForeignKey(
        FoodListing,
        on_delete=models.CASCADE,
        related_name='moderation_logs',
        verbose_name=_('Listing')
    )
    moderator = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='moderation_actions',
        verbose_name=_('Moderator / Actor')
    )
    action = models.CharField(max_length=30, choices=Action.choices, verbose_name=_('Action'))
    reason_notes = models.TextField(verbose_name=_('Action Notes / Reason'))
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = _('Moderation Audit Log')
        verbose_name_plural = _('Moderation Audit Logs')
        ordering = ['-created_at']

    def __str__(self):
        actor = self.moderator.email if self.moderator else 'SYSTEM'
        return f"[{self.created_at.strftime('%Y-%m-%d %H:%M')}] {actor} -> {self.get_action_display()} on '{self.listing.title}'"
