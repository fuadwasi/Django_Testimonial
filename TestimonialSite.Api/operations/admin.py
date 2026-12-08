from django.contrib import admin

from .models import AuditLog, EmailOutbox


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ('action', 'actor_type', 'workspace', 'entity_type', 'occurred_at')
    list_filter = ('actor_type', 'action')


@admin.register(EmailOutbox)
class EmailOutboxAdmin(admin.ModelAdmin):
    list_display = ('template_code', 'to_email', 'status', 'attempts', 'scheduled_at', 'sent_at')
    list_filter = ('status', 'template_code')
