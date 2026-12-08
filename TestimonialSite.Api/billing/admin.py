from django.contrib import admin

from .models import Plan, PlanPrice, StripeWebhookEvent, Subscription


@admin.register(Plan)
class PlanAdmin(admin.ModelAdmin):
    list_display = ('code', 'name', 'max_spaces', 'max_testimonials_per_space', 'is_active')


@admin.register(PlanPrice)
class PlanPriceAdmin(admin.ModelAdmin):
    list_display = ('plan', 'currency', 'interval', 'amount_minor', 'is_active')


@admin.register(Subscription)
class SubscriptionAdmin(admin.ModelAdmin):
    list_display = ('workspace', 'plan', 'status', 'provider', 'cancel_at_period_end')
    list_filter = ('status', 'provider')


@admin.register(StripeWebhookEvent)
class StripeWebhookEventAdmin(admin.ModelAdmin):
    list_display = ('provider_event_id', 'event_type', 'status', 'attempts', 'received_at')
    list_filter = ('status', 'event_type')
