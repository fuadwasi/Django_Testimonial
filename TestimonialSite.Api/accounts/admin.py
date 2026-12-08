from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    """Admin configuration for the email-only UUIDv7 User model."""

    ordering = ('email_normalized',)
    list_display = (
        'email',
        'email_normalized',
        'is_active',
        'is_staff',
        'email_verified_at',
        'deleted_at',
    )
    list_filter = ('is_active', 'is_staff', 'is_superuser')
    search_fields = ('email', 'email_normalized')
    readonly_fields = ('id', 'email_normalized', 'last_login', 'created_at', 'updated_at')

    fieldsets = (
        (None, {'fields': ('id', 'email', 'email_normalized', 'password')}),
        ('Verification & Preferences', {'fields': ('email_verified_at', 'timezone', 'locale')}),
        (
            'Permissions',
            {'fields': ('is_active', 'is_staff', 'is_superuser', 'groups', 'user_permissions')},
        ),
        ('Lifecycle & Audit', {'fields': ('last_login', 'deleted_at', 'created_at', 'updated_at')}),
    )

    add_fieldsets = (
        (
            None,
            {
                'classes': ('wide',),
                'fields': ('email', 'password1', 'password2', 'is_active', 'is_staff'),
            },
        ),
    )

    def get_queryset(self, request):
        return self.model.all_objects.get_queryset()
