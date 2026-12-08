import logging
from datetime import UTC, date, datetime, time, timedelta

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.db import connections, transaction
from django.db.models import Count, Q, Sum
from django.db.models.functions import Coalesce
from django.utils import timezone

from spaces.models import Space
from testimonials.models import Testimonial

from .models import AuditActorType, AuditLog, EmailOutbox, EmailOutboxStatus, SpaceDailyStat

logger = logging.getLogger(__name__)

RETRY_BACKOFF_SECONDS = (60, 300, 900, 3600, 21600)

FORBIDDEN_AUDIT_METADATA_KEYS = frozenset(
    {
        'content',
        'contributor_email',
        'contributor_email_normalized',
        'contributor_name',
        'email',
        'password',
        'token',
        'secret',
        'card_number',
    }
)


def record_audit_event(
    *,
    action: str,
    actor_type: str = AuditActorType.USER,
    workspace=None,
    actor_user_id=None,
    entity_type: str | None = None,
    entity_id=None,
    metadata: dict | None = None,
    occurred_at=None,
) -> AuditLog:
    """Append an audit log entry after ensuring metadata contains no PII/secrets."""
    if metadata is not None:
        bad_keys = FORBIDDEN_AUDIT_METADATA_KEYS & set(metadata.keys())
        if bad_keys:
            raise ValidationError(
                {'metadata': f'Forbidden PII/secret metadata keys: {sorted(bad_keys)}'}
            )
    return AuditLog.objects.create(
        workspace=workspace,
        actor_user_id=actor_user_id,
        actor_type=actor_type,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        metadata=metadata,
        occurred_at=occurred_at or timezone.now(),
    )


def enqueue_email(
    *,
    template_code: str,
    to_email: str,
    context: dict | None = None,
    workspace=None,
    user=None,
    scheduled_at=None,
    dedupe_key: str | None = None,
    max_attempts: int = 5,
) -> EmailOutbox:
    """Enqueue an EmailOutbox row inside the caller's active database transaction."""
    return EmailOutbox.objects.create(
        workspace=workspace,
        user=user,
        template_code=template_code,
        to_email=to_email.strip(),
        context=context if context is not None else {},
        status=EmailOutboxStatus.PENDING,
        scheduled_at=scheduled_at or timezone.now(),
        dedupe_key=dedupe_key,
        max_attempts=max_attempts,
    )


def _claim_due_emails(*, worker_id: str, batch_size: int, now: datetime) -> list[EmailOutbox]:
    """Atomically claim due PENDING rows and stale PROCESSING rows past the lock timeout."""
    lock_timeout = getattr(settings, 'EMAIL_LOCK_TIMEOUT_SECONDS', 600)
    stale_cutoff = now - timedelta(seconds=lock_timeout)
    due_filter = Q(status=EmailOutboxStatus.PENDING, scheduled_at__lte=now) | Q(
        status=EmailOutboxStatus.PROCESSING, locked_at__lte=stale_cutoff
    )

    vendor = connections['default'].vendor
    claimed_ids: list = []

    with transaction.atomic():
        if vendor in ('postgresql', 'mysql'):
            rows = list(
                EmailOutbox.objects.select_for_update(skip_locked=True)
                .filter(due_filter)
                .order_by('scheduled_at', 'created_at')[:batch_size]
            )
            claimed_ids = [row.pk for row in rows]
            if claimed_ids:
                EmailOutbox.objects.filter(pk__in=claimed_ids).update(
                    status=EmailOutboxStatus.PROCESSING,
                    locked_at=now,
                    locked_by=worker_id,
                )
        else:
            candidate_ids = list(
                EmailOutbox.objects.filter(due_filter)
                .order_by('scheduled_at', 'created_at')
                .values_list('id', flat=True)[:batch_size]
            )
            for row_id in candidate_ids:
                updated = (
                    EmailOutbox.objects.filter(pk=row_id)
                    .filter(due_filter)
                    .update(
                        status=EmailOutboxStatus.PROCESSING,
                        locked_at=now,
                        locked_by=worker_id,
                    )
                )
                if updated == 1:
                    claimed_ids.append(row_id)

    if not claimed_ids:
        return []
    return list(EmailOutbox.objects.filter(pk__in=claimed_ids).order_by('scheduled_at'))


def _default_email_sender(outbox_row: EmailOutbox) -> str:
    send_mail(
        subject=f'[TestimonialHub] {outbox_row.template_code}',
        message=str(outbox_row.context),
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[outbox_row.to_email],
        fail_silently=False,
    )
    return f'django-{outbox_row.pk}'


def dispatch_due_emails(
    *,
    worker_id: str = 'outbox-dispatcher',
    batch_size: int = 50,
    sender=None,
    now: datetime | None = None,
) -> dict[str, int]:
    """Claim and dispatch due EmailOutbox rows with retry backoff and dead-letter FAILED state."""
    current_time = now or timezone.now()
    send_fn = sender or _default_email_sender
    claimed = _claim_due_emails(worker_id=worker_id, batch_size=batch_size, now=current_time)

    sent_count = 0
    retried_count = 0
    failed_count = 0

    for row in claimed:
        try:
            receipt = send_fn(row)
            EmailOutbox.objects.filter(pk=row.pk).update(
                status=EmailOutboxStatus.SENT,
                sent_at=current_time,
                provider_message_id=receipt or None,
                locked_at=None,
                locked_by=None,
                last_error=None,
            )
            sent_count += 1
        except Exception as exc:  # noqa: BLE001
            next_attempts = row.attempts + 1
            if next_attempts >= row.max_attempts:
                EmailOutbox.objects.filter(pk=row.pk).update(
                    attempts=next_attempts,
                    status=EmailOutboxStatus.FAILED,
                    last_error=str(exc)[:2000],
                    locked_at=None,
                    locked_by=None,
                )
                failed_count += 1
            else:
                backoff_idx = min(next_attempts - 1, len(RETRY_BACKOFF_SECONDS) - 1)
                next_schedule = current_time + timedelta(seconds=RETRY_BACKOFF_SECONDS[backoff_idx])
                EmailOutbox.objects.filter(pk=row.pk).update(
                    attempts=next_attempts,
                    status=EmailOutboxStatus.PENDING,
                    scheduled_at=next_schedule,
                    last_error=str(exc)[:2000],
                    locked_at=None,
                    locked_by=None,
                )
                retried_count += 1

    return {
        'claimed': len(claimed),
        'sent': sent_count,
        'retried': retried_count,
        'failed': failed_count,
    }


def recompute_space_daily_stats(
    *,
    target_dates: list[date] | None = None,
    space_id=None,
    now: datetime | None = None,
) -> int:
    """
    Idempotently recompute SpaceDailyStat rows for target UTC dates (default today + yesterday).
    """
    current_time = now or timezone.now()
    today_utc = current_time.astimezone(UTC).date()
    dates = target_dates if target_dates is not None else [today_utc - timedelta(days=1), today_utc]

    spaces_qs = Space.objects.all()
    if space_id is not None:
        spaces_qs = spaces_qs.filter(pk=space_id)
    space_ids = list(spaces_qs.values_list('id', flat=True))
    if not space_ids or not dates:
        return 0

    upserted = 0
    for stat_date in dates:
        day_start = datetime.combine(stat_date, time.min, tzinfo=UTC)
        day_end = day_start + timedelta(days=1)

        aggregates = {
            row['space_id']: row
            for row in (
                Testimonial.objects.filter(
                    space_id__in=space_ids,
                    submitted_at__gte=day_start,
                    submitted_at__lt=day_end,
                )
                .values('space_id')
                .annotate(
                    submissions=Count('id'),
                    rating_sum=Coalesce(Sum('rating'), 0),
                    rating_count=Count('rating'),
                    distinct_contributors=Count('contributor_email_normalized', distinct=True),
                )
            )
        }

        with transaction.atomic():
            for sid in space_ids:
                metrics = aggregates.get(sid)
                if metrics is None:
                    # Zero out existing row if soft-deletes reduced count to 0
                    updated = SpaceDailyStat.objects.filter(
                        space_id=sid, stat_date=stat_date
                    ).update(
                        submissions=0,
                        rating_sum=0,
                        rating_count=0,
                        distinct_contributors=0,
                        computed_at=current_time,
                    )
                    if updated:
                        upserted += 1
                    continue

                values = {
                    'submissions': metrics['submissions'],
                    'rating_sum': metrics['rating_sum'],
                    'rating_count': metrics['rating_count'],
                    'distinct_contributors': metrics['distinct_contributors'],
                    'computed_at': current_time,
                }
                updated = SpaceDailyStat.objects.filter(
                    space_id=sid, stat_date=stat_date
                ).update(**values)
                if not updated:
                    SpaceDailyStat.objects.create(space_id=sid, stat_date=stat_date, **values)
                upserted += 1

    return upserted
