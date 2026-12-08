from datetime import UTC, date, datetime, timedelta

import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from accounts.services import register_user_with_workspace
from billing.models import StripeWebhookEvent
from files.models import FileAsset, FileAssetStatus, FilePurpose
from operations.models import (
    AuditActorType,
    AuditLog,
    EmailOutbox,
    EmailOutboxStatus,
    SpaceDailyStat,
)
from operations.retention import (
    cleanup_orphan_files,
    purge_expired_audit_logs,
    purge_expired_webhook_payloads,
    purge_soft_deleted_entities,
    redact_expired_email_outbox,
    scrub_expired_abuse_data,
)
from operations.services import (
    RETRY_BACKOFF_SECONDS,
    dispatch_due_emails,
    enqueue_email,
    recompute_space_daily_stats,
    record_audit_event,
)
from spaces.models import Space, SpaceStatus
from spaces.services import create_space, transition_space_status
from testimonials.models import Testimonial
from testimonials.services import submit_testimonial

User = get_user_model()


@pytest.mark.django_db
def test_audit_log_pii_guard_and_survival_on_workspace_user_purge():
    user, workspace, _ = register_user_with_workspace(
        email='amina@acme.test', password='Str0ngPass!2026'
    )
    with pytest.raises(ValidationError):
        record_audit_event(
            workspace=workspace,
            actor_user_id=user.pk,
            action='testimonial.published',
            metadata={'contributor_email': 'leak@example.com'},
        )

    log = record_audit_event(
        workspace=workspace,
        actor_user_id=user.pk,
        actor_type=AuditActorType.USER,
        action='workspace.custom',
        entity_type='workspace',
        entity_id=workspace.pk,
        metadata={'from': 'DRAFT', 'to': 'ACTIVE'},
    )
    assert AuditLog.objects.filter(pk=log.pk).exists()

    old = timezone.now() - timedelta(days=31)
    workspace.soft_delete(at=old)
    user.soft_delete(at=old)
    purge_soft_deleted_entities(now=timezone.now())

    log.refresh_from_db()
    assert log.workspace is None
    assert log.actor_user_id == user.pk
    assert AuditLog.objects.filter(action='workspace.purged', entity_id=workspace.pk).exists()


@pytest.mark.django_db
def test_email_outbox_transaction_rollback_dedupe_retry_and_stale_reclaim():
    _, workspace, _ = register_user_with_workspace(
        email='amina@acme.test', password='Str0ngPass!2026'
    )

    # Transaction rollback cancels enqueue
    with pytest.raises(RuntimeError), transaction.atomic():
        enqueue_email(
            workspace=workspace,
            template_code='welcome',
            to_email='amina@acme.test',
            dedupe_key='welcome-1',
        )
        raise RuntimeError('abort tx')
    assert EmailOutbox.objects.count() == 0

    row = enqueue_email(
        workspace=workspace,
        template_code='welcome',
        to_email='amina@acme.test',
        dedupe_key='welcome-1',
    )
    with pytest.raises(IntegrityError), transaction.atomic():
        enqueue_email(
            workspace=workspace,
            template_code='welcome',
            to_email='amina@acme.test',
            dedupe_key='welcome-1',
        )

    # Retry with backoff then succeed
    t0 = timezone.now()

    def failing_sender(_row):
        raise RuntimeError('smtp down')

    res1 = dispatch_due_emails(sender=failing_sender, now=t0)
    assert res1 == {'claimed': 1, 'sent': 0, 'retried': 1, 'failed': 0}
    row.refresh_from_db()
    assert row.attempts == 1
    assert row.status == EmailOutboxStatus.PENDING
    assert row.scheduled_at == t0 + timedelta(seconds=RETRY_BACKOFF_SECONDS[0])

    # Not due before backoff expires
    not_due = dispatch_due_emails(sender=failing_sender, now=t0 + timedelta(seconds=30))
    assert not_due['claimed'] == 0

    # Stale PROCESSING row is reclaimed after lock timeout
    stale_row = enqueue_email(
        workspace=workspace,
        template_code='testimonial_received',
        to_email='amina@acme.test',
    )
    stale_time = t0 - timedelta(minutes=15)
    EmailOutbox.objects.filter(pk=stale_row.pk).update(
        status=EmailOutboxStatus.PROCESSING,
        locked_at=stale_time,
        locked_by='dead-worker',
    )

    res2 = dispatch_due_emails(
        sender=lambda r: f'msg-{r.pk}',
        now=t0 + timedelta(seconds=RETRY_BACKOFF_SECONDS[0] + 1),
    )
    assert res2 == {'claimed': 2, 'sent': 2, 'retried': 0, 'failed': 0}
    row.refresh_from_db()
    stale_row.refresh_from_db()
    assert row.status == EmailOutboxStatus.SENT
    assert stale_row.status == EmailOutboxStatus.SENT


@pytest.mark.django_db
def test_space_daily_stat_idempotent_recompute_late_submission_and_soft_delete():
    _, workspace, _ = register_user_with_workspace(
        email='amina@acme.test', password='Str0ngPass!2026'
    )
    space = create_space(workspace=workspace, name='Customer Stories')
    transition_space_status(space=space, new_status=SpaceStatus.ACTIVE)

    day1 = date(2026, 12, 2)
    dt1 = datetime(2026, 12, 2, 10, 0, tzinfo=UTC)
    dt2 = datetime(2026, 12, 2, 15, 0, tzinfo=UTC)

    t1 = submit_testimonial(
        space=space,
        contributor_name='Nadia',
        contributor_email='nadia@example.com',
        content='Awesome!',
        rating=5,
        consent_policy_version='v1',
        public_display_consent=True,
        submitted_at=dt1,
    )
    submit_testimonial(
        space=space,
        contributor_name='Nadia Again',
        contributor_email='NADIA@example.com',
        content='Still awesome!',
        rating=4,
        consent_policy_version='v1',
        public_display_consent=True,
        submitted_at=dt2,
    )

    recompute_space_daily_stats(target_dates=[day1], space_id=space.pk)
    recompute_space_daily_stats(target_dates=[day1], space_id=space.pk)  # idempotent
    stat = SpaceDailyStat.objects.get(space=space, stat_date=day1)
    assert (stat.submissions, stat.rating_sum, stat.rating_count, stat.distinct_contributors) == (
        2,
        9,
        2,
        1,
    )

    # Soft delete t1 -> recompute reflects removal
    t1.soft_delete()
    recompute_space_daily_stats(target_dates=[day1], space_id=space.pk)
    stat = SpaceDailyStat.objects.get(space=space, stat_date=day1)
    assert (stat.submissions, stat.rating_sum, stat.rating_count, stat.distinct_contributors) == (
        1,
        4,
        1,
        1,
    )

    # Composite PK uniqueness rejects duplicate (space, stat_date)
    with pytest.raises(IntegrityError), transaction.atomic():
        SpaceDailyStat.objects.create(space=space, stat_date=day1, submissions=99)


@pytest.mark.django_db
def test_retention_jobs_respect_grace_windows_and_storage_failure_retry():
    user, workspace, _ = register_user_with_workspace(
        email='amina@acme.test', password='Str0ngPass!2026'
    )
    space = create_space(workspace=workspace, name='Customer Stories')
    transition_space_status(space=space, new_status=SpaceStatus.ACTIVE)

    now = timezone.now()
    old_31 = now - timedelta(days=31)
    recent_10 = now - timedelta(days=10)

    t_old = submit_testimonial(
        space=space,
        contributor_name='Old',
        contributor_email='old@example.com',
        content='Old',
        consent_policy_version='v1',
        public_display_consent=True,
        raw_ip='198.51.100.1',
        user_agent='Agent/1.0',
        submitted_at=now - timedelta(days=91),
    )
    t_old.soft_delete(at=old_31)

    t_recent = submit_testimonial(
        space=space,
        contributor_name='Recent',
        contributor_email='recent@example.com',
        content='Recent',
        consent_policy_version='v1',
        public_display_consent=True,
        raw_ip='198.51.100.2',
        user_agent='Agent/2.0',
        submitted_at=now - timedelta(days=5),
    )
    t_recent.soft_delete(at=recent_10)

    # Storage failure preserves FileAsset row for retry
    asset = FileAsset.objects.create(
        workspace=workspace,
        purpose=FilePurpose.TESTIMONIAL_AVATAR,
        storage_key='w_acme/avatars/fail.webp',
        content_type='image/webp',
        size_bytes=500,
        checksum_sha256='d' * 64,
        status=FileAssetStatus.READY,
        created_by_user_id=user.pk,
    )
    asset.soft_delete(at=old_31)

    def failing_storage(_key):
        raise OSError('storage unavailable')

    deleted_keys = []
    purge_res = purge_soft_deleted_entities(now=now, storage_deleter=failing_storage)
    assert purge_res['testimonials'] == 1
    assert not Testimonial.all_objects.filter(pk=t_old.pk).exists()
    assert Testimonial.all_objects.filter(pk=t_recent.pk).exists()
    assert FileAsset.all_objects.filter(pk=asset.pk).exists()

    # Retry succeeds
    purge_res2 = purge_soft_deleted_entities(now=now, storage_deleter=deleted_keys.append)
    assert purge_res2['files'] == 1
    assert deleted_keys == ['w_acme/avatars/fail.webp']
    assert not FileAsset.all_objects.filter(pk=asset.pk).exists()

    # Abuse scrub (90 days)
    t_expired_abuse = submit_testimonial(
        space=space,
        contributor_name='Expired IP',
        contributor_email='exp@example.com',
        content='Abuse check',
        consent_policy_version='v1',
        public_display_consent=True,
        raw_ip='198.51.100.3',
        user_agent='Agent/3.0',
        submitted_at=now - timedelta(days=91),
    )
    assert scrub_expired_abuse_data(now=now) >= 1
    t_expired_abuse.refresh_from_db()
    assert t_expired_abuse.submitted_ip_hash is None
    assert t_expired_abuse.submitted_user_agent is None
    t_recent.refresh_from_db()
    assert t_recent.submitted_ip_hash is not None

    # Webhook payload purge (180 days)
    evt_old = StripeWebhookEvent.objects.create(
        provider_event_id='evt_old_180',
        event_type='invoice.paid',
        payload={'secret': 'raw'},
        received_at=now - timedelta(days=181),
    )
    assert purge_expired_webhook_payloads(now=now) == 1
    evt_old.refresh_from_db()
    assert evt_old.payload == {}

    # Email outbox redaction (30 days)
    eo_old = EmailOutbox.objects.create(
        workspace=workspace,
        template_code='welcome',
        to_email='secret@example.com',
        context={'name': 'Amina'},
        status=EmailOutboxStatus.SENT,
    )
    EmailOutbox.objects.filter(pk=eo_old.pk).update(created_at=old_31)
    assert redact_expired_email_outbox(now=now) == 1
    eo_old.refresh_from_db()
    assert eo_old.to_email == 'redacted@invalid'
    assert eo_old.context == {}

    # Audit log purge (365 days)
    old_audit = AuditLog.objects.create(
        actor_type=AuditActorType.SYSTEM,
        action='old.event',
        occurred_at=now - timedelta(days=366),
    )
    assert purge_expired_audit_logs(now=now) >= 1
    assert not AuditLog.objects.filter(pk=old_audit.pk).exists()

    # Orphan file cleanup (7 days)
    orphan = FileAsset.objects.create(
        workspace=workspace,
        purpose=FilePurpose.SPACE_LOGO,
        storage_key='w_acme/logos/orphan.svg',
        content_type='image/svg+xml',
        size_bytes=300,
        checksum_sha256='e' * 64,
        status=FileAssetStatus.READY,
    )
    FileAsset.all_objects.filter(pk=orphan.pk).update(created_at=now - timedelta(days=8))
    orphan_deleted = []
    assert cleanup_orphan_files(now=now, storage_deleter=orphan_deleted.append) == 1
    assert orphan_deleted == ['w_acme/logos/orphan.svg']
    assert Space.objects.filter(pk=space.pk).exists()
