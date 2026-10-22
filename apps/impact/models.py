from django.db import models
from django.utils.translation import gettext_lazy as _


class ImpactSnapshot(models.Model):
    snapshot_date = models.DateField(unique=True, verbose_name=_('Snapshot Date'))
    total_kg_listed = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0.00,
        verbose_name=_('Total Food Listed (Kg/Portions)')
    )
    total_kg_reserved = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0.00,
        verbose_name=_('Total Food Reserved (Kg/Portions)')
    )
    total_kg_collected = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0.00,
        verbose_name=_('Total Confirmed Rescued (Kg/Portions)')
    )
    total_naira_saved = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=0.00,
        verbose_name=_('Total Community Savings (₦)')
    )
    total_completed_transactions = models.PositiveIntegerField(
        default=0,
        verbose_name=_('Completed Handshakes')
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = _('Impact Metric Snapshot')
        verbose_name_plural = _('Impact Metric Snapshots')
        ordering = ['-snapshot_date']

    def __str__(self):
        return f"Impact Snapshot {self.snapshot_date}: {self.total_kg_collected} rescued (₦{self.total_naira_saved:,.2f} saved)"

