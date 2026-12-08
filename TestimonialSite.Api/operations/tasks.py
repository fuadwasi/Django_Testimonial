from datetime import UTC, timedelta

from celery import shared_task
from django.utils import timezone

from .retention import (
    cleanup_orphan_files,
    purge_expired_audit_logs,
    purge_expired_webhook_payloads,
    purge_soft_deleted_entities,
    redact_expired_email_outbox,
    scrub_expired_abuse_data,
)
from .services import dispatch_due_emails, recompute_space_daily_stats


@shared_task(name='operations.dispatch_email_outbox')
def dispatch_email_outbox_task():
    return dispatch_due_emails()


@shared_task(name='operations.refresh_space_daily_stats')
def refresh_space_daily_stats_task():
    return recompute_space_daily_stats()


@shared_task(name='operations.nightly_space_daily_stats')
def nightly_space_daily_stats_task():
    today_utc = timezone.now().astimezone(UTC).date()
    return recompute_space_daily_stats(
        target_dates=[today_utc - timedelta(days=2), today_utc - timedelta(days=1)]
    )


@shared_task(name='operations.purge_soft_deleted')
def purge_soft_deleted_task():
    return purge_soft_deleted_entities()


@shared_task(name='operations.scrub_abuse_data')
def scrub_abuse_data_task():
    return scrub_expired_abuse_data()


@shared_task(name='operations.purge_webhook_payloads')
def purge_webhook_payloads_task():
    return purge_expired_webhook_payloads()


@shared_task(name='operations.redact_email_outbox')
def redact_email_outbox_task():
    return redact_expired_email_outbox()


@shared_task(name='operations.purge_audit_logs')
def purge_audit_logs_task():
    return purge_expired_audit_logs()


@shared_task(name='operations.cleanup_orphan_files')
def cleanup_orphan_files_task():
    return cleanup_orphan_files()
