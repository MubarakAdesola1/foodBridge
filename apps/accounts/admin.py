from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import CustomUser, UserProfile


class UserProfileInline(admin.StackedInline):
    model = UserProfile
    can_delete = False
    extra = 0


@admin.register(CustomUser)
class CustomUserAdmin(UserAdmin):
    model = CustomUser
    list_display = ('email', 'first_name', 'last_name', 'role', 'primary_neighborhood', 'is_verified', 'is_staff')
    list_filter = ('role', 'is_verified', 'primary_neighborhood', 'is_staff', 'is_active')
    search_fields = ('email', 'first_name', 'last_name', 'phone')
    ordering = ('-date_joined',)
    inlines = [UserProfileInline]

    fieldsets = (
        (None, {'fields': ('email', 'password')}),
        ('Personal Info', {'fields': ('first_name', 'last_name', 'phone', 'primary_neighborhood')}),
        ('Role & Verification', {'fields': ('role', 'is_verified')}),
        ('Permissions', {'fields': ('is_active', 'is_staff', 'is_superuser', 'groups', 'user_permissions')}),
        ('Important dates', {'fields': ('last_login', 'date_joined')}),
    )

    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('email', 'first_name', 'last_name', 'phone', 'role', 'primary_neighborhood', 'password1', 'password2'),
        }),
    )

    actions = ['verify_selected_accounts', 'unverify_selected_accounts']

    @admin.action(description='Verify selected accounts (accredit NGO or business)')
    def verify_selected_accounts(self, request, queryset):
        count = queryset.update(is_verified=True)
        self.message_user(request, f"{count} accounts successfully verified.")

    @admin.action(description='Revoke verification on selected accounts')
    def unverify_selected_accounts(self, request, queryset):
        count = queryset.update(is_verified=False)
        self.message_user(request, f"Verification revoked for {count} accounts.")

