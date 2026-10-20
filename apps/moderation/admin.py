from django.contrib import admin
from django.utils import timezone
from .models import ListingReport
from apps.listings.models import FoodListing


@admin.register(ListingReport)
class ListingReportAdmin(admin.ModelAdmin):
    list_display = ('id', 'listing', 'reason', 'reported_by', 'status', 'created_at')
    list_filter = ('status', 'reason', 'created_at')
    search_fields = ('listing__title', 'details', 'reported_by__email')
    readonly_fields = ('created_at',)
    actions = ['suspend_selected_listings', 'dismiss_selected_reports']

    @admin.action(description='Suspend reported listings and mark reports resolved')
    def suspend_selected_listings(self, request, queryset):
        for report in queryset:
            report.listing.status = FoodListing.Status.SUSPENDED
            report.listing.save(update_fields=['status', 'updated_at'])
            report.status = ListingReport.Status.RESOLVED_REMOVED
            report.resolved_at = timezone.now()
            report.admin_notes = f"Suspended by admin {request.user.email} on {timezone.now().strftime('%Y-%m-%d %H:%M')}"
            report.save()
        self.message_user(request, f"{queryset.count()} reports resolved and associated listings suspended.")

    @admin.action(description='Dismiss selected reports (clear listing)')
    def dismiss_selected_reports(self, request, queryset):
        queryset.update(
            status=ListingReport.Status.DISMISSED,
            resolved_at=timezone.now(),
            admin_notes=f"Dismissed as non-actionable by admin {request.user.email}"
        )
        self.message_user(request, f"{queryset.count()} reports dismissed.")
