from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone

from core.models import AppendOnlyModel, TimestampedModel


class AuditActorType(models.TextChoices):
    USER = 'USER', 'User'
    SYSTEM = 'SYSTEM', 'System'
    STRIPE = 'STRIPE', 'Stripe'


class EmailOutboxStatus(models.TextChoices):
    PENDING = 'PENDING', 'Pending'
    PROCESSING = 'PROCESSING', 'Processing'
    SENT = 'SENT', 'Sent'
    FAILED = 'FAILED', 'Failed'
    CANCELED = 'CANCELED', 'Canceled'


class AuditLog(AppendOnlyModel):
    """Append-only PII-free audit event log per data-model §5.17."""

    workspace = models.ForeignKey(
        'workspaces.Workspace',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='audit_logs',
    )
    actor_user_id = models.UUIDField(null=True, blank=True)
    actor_type = models.CharField(
        max_length=8,
        choices=AuditActorType.choices,
        default=AuditActorType.USER,
    )
    action = models.CharField(max_length=80)
    entity_type = models.CharField(max_length=40, null=True, blank=True)  # noqa: DJ001
    entity_id = models.UUIDField(null=True, blank=True)
    metadata = models.JSONField(null=True, blank=True)
    occurred_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = 'audit_log'
        constraints = [
            models.CheckConstraint(
                condition=Q(actor_type__in=AuditActorType.values),
                name='ck_audit_actor_type',
            ),
        ]
        indexes = [
            models.Index(fields=['workspace', '-occurred_at'], name='audit_ws_occurred_idx'),
            models.Index(
                fields=['entity_type', 'entity_id', '-occurred_at'],
                name='audit_entity_occ_idx',
            ),
            models.Index(
                fields=['actor_user_id', '-occurred_at'],
                name='audit_actor_occ_idx',
            ),
        ]

    def __str__(self) -> str:
        return f'{self.action} ({self.actor_type})'


class EmailOutbox(TimestampedModel):
    """Transactional email outbox per data-model §5.18."""

    workspace = models.ForeignKey(
        'workspaces.Workspace',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='email_outbox',
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='email_outbox',
    )
    template_code = models.CharField(max_length=64)
    to_email = models.EmailField(max_length=254)
    context = models.JSONField(default=dict)
    status = models.CharField(
        max_length=12,
        choices=EmailOutboxStatus.choices,
        default=EmailOutboxStatus.PENDING,
    )
    scheduled_at = models.DateTimeField(default=timezone.now)
    attempts = models.SmallIntegerField(default=0)
    max_attempts = models.SmallIntegerField(default=5)
    locked_at = models.DateTimeField(null=True, blank=True)
    locked_by = models.CharField(max_length=120, null=True, blank=True)  # noqa: DJ001
    provider_message_id = models.CharField(  # noqa: DJ001
        max_length=255, null=True, blank=True
    )
    last_error = models.TextField(null=True, blank=True)  # noqa: DJ001
    dedupe_key = models.CharField(max_length=160, null=True, blank=True, unique=True)
    sent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'email_outbox'
        constraints = [
            models.CheckConstraint(
                condition=Q(status__in=EmailOutboxStatus.values),
                name='ck_email_outbox_status',
            ),
        ]
        indexes = [
            models.Index(fields=['status', 'scheduled_at'], name='eo_status_sched_idx'),
            models.Index(fields=['workspace', 'created_at'], name='eo_ws_created_idx'),
            models.Index(fields=['provider_message_id'], name='eo_provider_msg_idx'),
        ]

    def __str__(self) -> str:
        return f'{self.template_code} -> {self.to_email} ({self.status})'


class SpaceDailyStat(models.Model):
    """Idempotent UTC daily analytics per Space per data-model §5.19."""

    pk = models.CompositePrimaryKey('space_id', 'stat_date')
    space = models.ForeignKey(
        'spaces.Space',
        on_delete=models.CASCADE,
        related_name='daily_stats',
    )
    stat_date = models.DateField()
    submissions = models.IntegerField(default=0)
    rating_sum = models.IntegerField(default=0)
    rating_count = models.IntegerField(default=0)
    distinct_contributors = models.IntegerField(default=0)
    computed_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = 'space_daily_stat'
        indexes = [
            models.Index(fields=['stat_date'], name='sds_stat_date_idx'),
        ]

    def __str__(self) -> str:
        return f'{self.space_id} @ {self.stat_date}'
