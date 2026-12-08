import logging
from datetime import datetime, timedelta

from django.contrib.auth import get_user_model
from django.core.files.storage import default_storage
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from billing.models import StripeWebhookEvent, Subscription
from files.models import FileAsset
from spaces.models import Space
from testimonials.models import Testimonial
from widgets.models import Widget
from workspaces.models import Workspace

from .models import AuditActorType, AuditLog, EmailOutbox, EmailOutboxStatus

logger = logging.getLogger(__name__)
User = get_user_model()


def _default_storage_deleter(storage_key: str) -> None:
    if default_storage.exists(storage_key):
        default_storage.delete(storage_key)


def _purge_file_asset(file_asset: FileAsset, storage_deleter) -> bool:
    """
    Delete object from storage first; if storage fails, keep the DB row for retry.

    Returns True if purged, False if storage deletion failed.
    """
    try:
        storage_deleter(file_asset.storage_key)
    except Exception:
        logger.exception('Failed to delete storage object %s; retaining FileAsset', file_asset.pk)
        return False

    with transaction.atomic():
        file_asset.delete()
    return True


def _purge_testimonial_tree(testimonial: Testimonial, storage_deleter) -> None:
    avatar = testimonial.avatar_file
    with transaction.atomic():
        workspace = testimonial.space.workspace
        tid = testimonial.pk
        testimonial.delete()
        AuditLog.objects.create(
            workspace=workspace if workspace.deleted_at is None else None,
            actor_user_id=None,
            actor_type=AuditActorType.SYSTEM,
            action='testimonial.purged',
            entity_type='testimonial',
            entity_id=tid,
        )
    if avatar is not None and avatar.deleted_at is not None:
        _purge_file_asset(avatar, storage_deleter)


def _purge_space_tree(space: Space, storage_deleter) -> None:
    for testimonial in Testimonial.all_objects.filter(space=space):
        _purge_testimonial_tree(testimonial, storage_deleter)

    logo = space.logo_file
    with transaction.atomic():
        workspace = space.workspace
        sid = space.pk
        space.delete()
        AuditLog.objects.create(
            workspace=workspace if workspace.deleted_at is None else None,
            actor_user_id=None,
            actor_type=AuditActorType.SYSTEM,
            action='space.purged',
            entity_type='space',
            entity_id=sid,
        )
    if logo is not None and logo.deleted_at is not None:
        _purge_file_asset(logo, storage_deleter)


def purge_soft_deleted_entities(
    *,
    now: datetime | None = None,
    storage_deleter=None,
) -> dict[str, int]:
    """
    Purge soft-deleted records past the 30-day grace window in child-to-parent order (§8).
    """
    current_time = now or timezone.now()
    cutoff = current_time - timedelta(days=30)
    deleter = storage_deleter or _default_storage_deleter
    counts = {
        'testimonials': 0,
        'widgets': 0,
        'spaces': 0,
        'workspaces': 0,
        'files': 0,
        'users': 0,
    }

    for testimonial in Testimonial.all_objects.filter(
        deleted_at__isnull=False, deleted_at__lte=cutoff
    ).select_related('space__workspace', 'avatar_file'):
        _purge_testimonial_tree(testimonial, deleter)
        counts['testimonials'] += 1

    for widget in Widget.all_objects.filter(
        deleted_at__isnull=False, deleted_at__lte=cutoff
    ).select_related('workspace'):
        with transaction.atomic():
            wid = widget.pk
            ws = widget.workspace
            widget.delete()
            AuditLog.objects.create(
                workspace=ws if ws.deleted_at is None else None,
                actor_user_id=None,
                actor_type=AuditActorType.SYSTEM,
                action='widget.purged',
                entity_type='widget',
                entity_id=wid,
            )
        counts['widgets'] += 1

    for space in Space.all_objects.filter(
        deleted_at__isnull=False, deleted_at__lte=cutoff
    ).select_related('workspace', 'logo_file'):
        _purge_space_tree(space, deleter)
        counts['spaces'] += 1

    for workspace in Workspace.all_objects.filter(
        deleted_at__isnull=False, deleted_at__lte=cutoff
    ):
        for widget in Widget.all_objects.filter(workspace=workspace):
            widget.delete()
        for space in Space.all_objects.filter(workspace=workspace):
            _purge_space_tree(space, deleter)

        files_ok = True
        for asset in FileAsset.all_objects.filter(workspace=workspace):
            if _purge_file_asset(asset, deleter):
                counts['files'] += 1
            else:
                files_ok = False
        if not files_ok:
            continue

        with transaction.atomic():
            ws_id = workspace.pk
            Subscription.objects.filter(workspace=workspace).delete()
            workspace.delete()
            AuditLog.objects.create(
                workspace=None,
                actor_user_id=None,
                actor_type=AuditActorType.SYSTEM,
                action='workspace.purged',
                entity_type='workspace',
                entity_id=ws_id,
            )
        counts['workspaces'] += 1

    for asset in FileAsset.all_objects.filter(deleted_at__isnull=False, deleted_at__lte=cutoff):
        if _purge_file_asset(asset, deleter):
            counts['files'] += 1

    for user in User.all_objects.filter(deleted_at__isnull=False, deleted_at__lte=cutoff):
        with transaction.atomic():
            uid = user.pk
            user.delete()
            AuditLog.objects.create(
                workspace=None,
                actor_user_id=None,
                actor_type=AuditActorType.SYSTEM,
                action='user.purged',
                entity_type='user',
                entity_id=uid,
            )
        counts['users'] += 1

    return counts


def scrub_expired_abuse_data(*, now: datetime | None = None) -> int:
    """Null submitted_ip_hash and submitted_user_agent past 90-day abuse_data_expires_at."""
    current_time = now or timezone.now()
    return (
        Testimonial.all_objects.filter(abuse_data_expires_at__lte=current_time)
        .filter(Q(submitted_ip_hash__isnull=False) | Q(submitted_user_agent__isnull=False))
        .update(submitted_ip_hash=None, submitted_user_agent=None)
    )


def purge_expired_webhook_payloads(*, now: datetime | None = None) -> int:
    """Replace raw Stripe webhook payload with {} after 180 days."""
    cutoff = (now or timezone.now()) - timedelta(days=180)
    return (
        StripeWebhookEvent.objects.filter(received_at__lte=cutoff)
        .exclude(payload={})
        .update(payload={})
    )


def redact_expired_email_outbox(*, now: datetime | None = None) -> int:
    """Redact recipient PII and context on completed outbox rows older than 30 days."""
    cutoff = (now or timezone.now()) - timedelta(days=30)
    return (
        EmailOutbox.objects.filter(
            created_at__lte=cutoff,
            status__in=[
                EmailOutboxStatus.SENT,
                EmailOutboxStatus.FAILED,
                EmailOutboxStatus.CANCELED,
            ],
        )
        .exclude(to_email='redacted@invalid', context={})
        .update(to_email='redacted@invalid', context={})
    )


def purge_expired_audit_logs(*, now: datetime | None = None) -> int:
    """Purge AuditLog rows older than 12 months (365 days)."""
    cutoff = (now or timezone.now()) - timedelta(days=365)
    deleted, _ = AuditLog.objects.filter(occurred_at__lte=cutoff).delete()
    return deleted


def cleanup_orphan_files(*, now: datetime | None = None, storage_deleter=None) -> int:
    """Delete unreferenced FileAsset objects older than 7 days."""
    cutoff = (now or timezone.now()) - timedelta(days=7)
    deleter = storage_deleter or _default_storage_deleter
    candidates = FileAsset.all_objects.filter(
        created_at__lte=cutoff,
        logo_spaces__isnull=True,
        avatar_testimonials__isnull=True,
    )
    purged = 0
    for asset in candidates:
        # Re-check references before deleting storage
        still_orphan = (
            not Space.all_objects.filter(logo_file_id=asset.pk).exists()
            and not Testimonial.all_objects.filter(avatar_file_id=asset.pk).exists()
        )
        if still_orphan and _purge_file_asset(asset, deleter):
            purged += 1
    return purged
