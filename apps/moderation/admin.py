from django.contrib import admin
from django.utils import timezone
from .models import ListingReport, ModerationAuditLog
from apps.listings.models import FoodListing


@admin.register(ListingReport)
class ListingReportAdmin(admin.ModelAdmin):
    list_display = ('id', 'listing', 'reason', 'reported_by', 'status', 'created_at', 'resolved_by')
    list_filter = ('status', 'reason', 'created_at')
    search_fields = ('listing__title', 'details', 'reported_by__email')
    readonly_fields = ('created_at', 'resolved_at', 'resolved_by')
    actions = ['suspend_selected_listings', 'reinstate_selected_listings', 'dismiss_selected_reports']

    @admin.action(description='Suspend reported listings and mark reports resolved')
    def suspend_selected_listings(self, request, queryset):
        count = 0
        now = timezone.now()
        for report in queryset:
            listing = report.listing
            listing.status = FoodListing.Status.SUSPENDED
            listing.save(update_fields=['status', 'updated_at'])

            report.status = ListingReport.Status.RESOLVED_REMOVED
            report.resolved_at = now
            report.resolved_by = request.user
            report.admin_notes = f"Suspended by admin {request.user.email} on {now.strftime('%Y-%m-%d %H:%M')}"
            report.save()

            ModerationAuditLog.objects.create(
                listing=listing,
                moderator=request.user,
                action=ModerationAuditLog.Action.MANUAL_SUSPEND,
                reason_notes=f"Listing manually suspended following report #{report.id} by {request.user.email}."
            )
            count += 1
        self.message_user(request, f"{count} listings suspended and logged in audit trail.")

    @admin.action(description='Reinstate suspended listings (reverse quarantine)')
    def reinstate_selected_listings(self, request, queryset):
        now = timezone.now()
        count = 0
        for report in queryset:
            listing = report.listing
            # Reinstate to ACTIVE if unexpired and available_quantity > 0, else FULLY_RESERVED / EXPIRED
            if listing.collection_end <= now:
                new_status = FoodListing.Status.EXPIRED
            elif listing.available_quantity == 0:
                new_status = FoodListing.Status.FULLY_RESERVED
            else:
                new_status = FoodListing.Status.ACTIVE

            listing.status = new_status
            listing.save(update_fields=['status', 'updated_at'])

            report.status = ListingReport.Status.DISMISSED
            report.resolved_at = now
            report.resolved_by = request.user
            report.admin_notes = f"Reinstated to {new_status} by admin {request.user.email} on {now.strftime('%Y-%m-%d %H:%M')}"
            report.save()

            ModerationAuditLog.objects.create(
                listing=listing,
                moderator=request.user,
                action=ModerationAuditLog.Action.REINSTATE,
                reason_notes=f"Listing reinstated to status '{new_status}' by {request.user.email} after clearing report #{report.id}."
            )
            count += 1
        self.message_user(request, f"{count} listings reinstated to active status.")

    @admin.action(description='Dismiss selected reports (clear listing)')
    def dismiss_selected_reports(self, request, queryset):
        now = timezone.now()
        for report in queryset:
            report.status = ListingReport.Status.DISMISSED
            report.resolved_at = now
            report.resolved_by = request.user
            report.admin_notes = f"Dismissed as non-actionable by admin {request.user.email}"
            report.save()

            ModerationAuditLog.objects.create(
                listing=report.listing,
                moderator=request.user,
                action=ModerationAuditLog.Action.DISMISS,
                reason_notes=f"Report #{report.id} dismissed by {request.user.email}."
            )
        self.message_user(request, f"{queryset.count()} reports dismissed.")


@admin.register(ModerationAuditLog)
class ModerationAuditLogAdmin(admin.ModelAdmin):
    list_display = ('created_at', 'listing', 'action', 'moderator')
    list_filter = ('action', 'created_at')
    search_fields = ('listing__title', 'reason_notes', 'moderator__email')
    readonly_fields = ('listing', 'moderator', 'action', 'reason_notes', 'created_at')

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
