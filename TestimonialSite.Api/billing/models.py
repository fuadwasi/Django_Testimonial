from django.db import models
from django.db.models import Q
from django.utils import timezone

from core.models import AppendOnlyModel, TimestampedModel


class PlanCode(models.TextChoices):
    FREE = 'FREE', 'Free'
    PRO = 'PRO', 'Pro'


class BillingInterval(models.TextChoices):
    MONTH = 'MONTH', 'Month'
    YEAR = 'YEAR', 'Year'


class BillingProvider(models.TextChoices):
    STRIPE = 'STRIPE', 'Stripe'


class SubscriptionStatus(models.TextChoices):
    PENDING = 'PENDING', 'Pending'
    TRIALING = 'TRIALING', 'Trialing'
    ACTIVE = 'ACTIVE', 'Active'
    PAST_DUE = 'PAST_DUE', 'Past Due'
    CANCELED = 'CANCELED', 'Canceled'
    INCOMPLETE = 'INCOMPLETE', 'Incomplete'


class WebhookEventStatus(models.TextChoices):
    RECEIVED = 'RECEIVED', 'Received'
    PROCESSING = 'PROCESSING', 'Processing'
    PROCESSED = 'PROCESSED', 'Processed'
    FAILED = 'FAILED', 'Failed'
    IGNORED = 'IGNORED', 'Ignored'


class Plan(TimestampedModel):
    """Subscription plan defining entitlement limits per data-model §5.4."""

    code = models.CharField(max_length=16, unique=True)
    name = models.CharField(max_length=64)
    max_spaces = models.IntegerField()
    max_testimonials_per_space = models.IntegerField()
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = 'plan'
        constraints = [
            models.CheckConstraint(
                condition=Q(max_spaces__gt=0),
                name='ck_plan_max_spaces_pos',
            ),
            models.CheckConstraint(
                condition=Q(max_testimonials_per_space__gt=0),
                name='ck_plan_max_testimonials_pos',
            ),
        ]

    def __str__(self) -> str:
        return f'{self.code} ({self.name})'


class PlanPrice(TimestampedModel):
    """Minor-unit billing price for a Plan per data-model §5.5."""

    plan = models.ForeignKey(Plan, on_delete=models.CASCADE, related_name='prices')
    currency = models.CharField(max_length=3)
    interval = models.CharField(max_length=8, choices=BillingInterval.choices)
    amount_minor = models.IntegerField()
    stripe_price_id = models.CharField(max_length=255, null=True, blank=True, unique=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = 'plan_price'
        constraints = [
            models.UniqueConstraint(
                fields=['plan', 'currency', 'interval'],
                name='uq_plan_price_plan_curr_int',
            ),
            models.CheckConstraint(
                condition=Q(amount_minor__gte=0),
                name='ck_plan_price_amount_nonneg',
            ),
            models.CheckConstraint(
                condition=Q(interval__in=BillingInterval.values),
                name='ck_plan_price_interval',
            ),
        ]

    def save(self, *args, **kwargs):
        self.currency = (self.currency or '').strip().upper()
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f'{self.plan.code} {self.currency} {self.amount_minor}/{self.interval}'


class Subscription(TimestampedModel):
    """Single billing subscription per workspace per data-model §5.6."""

    workspace = models.OneToOneField(
        'workspaces.Workspace',
        on_delete=models.PROTECT,
        related_name='subscription',
    )
    plan = models.ForeignKey(Plan, on_delete=models.PROTECT, related_name='subscriptions')
    plan_price = models.ForeignKey(
        PlanPrice,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='subscriptions',
    )
    provider = models.CharField(  # noqa: DJ001
        max_length=16,
        choices=BillingProvider.choices,
        null=True,
        blank=True,
    )
    provider_customer_id = models.CharField(  # noqa: DJ001
        max_length=255, null=True, blank=True
    )
    provider_subscription_id = models.CharField(
        max_length=255,
        null=True,
        blank=True,
        unique=True,
    )
    status = models.CharField(
        max_length=16,
        choices=SubscriptionStatus.choices,
        default=SubscriptionStatus.ACTIVE,
    )
    current_period_start = models.DateTimeField(null=True, blank=True)
    current_period_end = models.DateTimeField(null=True, blank=True)
    cancel_at_period_end = models.BooleanField(default=False)
    canceled_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'subscription'
        constraints = [
            models.CheckConstraint(
                condition=Q(status__in=SubscriptionStatus.values),
                name='ck_subscription_status',
            ),
            models.CheckConstraint(
                condition=Q(provider__isnull=True) | Q(provider__in=BillingProvider.values),
                name='ck_subscription_provider',
            ),
        ]
        indexes = [
            models.Index(fields=['provider_customer_id'], name='sub_provider_customer_idx'),
            models.Index(fields=['status', 'current_period_end'], name='sub_status_period_end_idx'),
        ]

    def __str__(self) -> str:
        return f'{self.workspace_id} -> {self.plan.code} ({self.status})'


class StripeWebhookEvent(AppendOnlyModel):
    """Idempotent Stripe webhook event delivery log per data-model §5.7."""

    provider_event_id = models.CharField(max_length=255, unique=True)
    event_type = models.CharField(max_length=120)
    api_version = models.CharField(max_length=32, null=True, blank=True)  # noqa: DJ001
    status = models.CharField(
        max_length=16,
        choices=WebhookEventStatus.choices,
        default=WebhookEventStatus.RECEIVED,
    )
    attempts = models.SmallIntegerField(default=0)
    last_error = models.TextField(null=True, blank=True)  # noqa: DJ001
    payload = models.JSONField()
    received_at = models.DateTimeField(default=timezone.now)
    processed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'stripe_webhook_event'
        constraints = [
            models.CheckConstraint(
                condition=Q(status__in=WebhookEventStatus.values),
                name='ck_stripe_webhook_status',
            ),
        ]
        indexes = [
            models.Index(fields=['status', 'received_at'], name='swe_status_received_idx'),
            models.Index(fields=['event_type'], name='swe_event_type_idx'),
        ]

    def __str__(self) -> str:
        return f'{self.provider_event_id} ({self.status})'
