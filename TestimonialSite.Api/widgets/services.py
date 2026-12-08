import base64
import secrets

from django.core.exceptions import ValidationError
from django.db import connection, transaction
from django.utils import timezone

from .models import Widget, WidgetSourceMode, WidgetSpace, WidgetTestimonial


def generate_widget_public_key() -> str:
    """Generate a unique public widget key (`wk_` + 22 base32 chars)."""
    while True:
        raw = secrets.token_bytes(14)
        token = base64.b32encode(raw).decode('ascii').rstrip('=')[:22].lower()
        key = f'wk_{token}'
        if not Widget.all_objects.filter(public_key=key).exists():
            return key


@transaction.atomic
def create_widget(
    *,
    workspace,
    name: str,
    source_mode: str = WidgetSourceMode.SPACES,
    config: dict | None = None,
    config_schema_version: int = 1,
    is_active: bool = True,
    public_key: str | None = None,
) -> Widget:
    """Create a widget for a workspace."""
    if source_mode not in WidgetSourceMode.values:
        raise ValidationError({'source_mode': f"Invalid source_mode '{source_mode}'."})
    return Widget.objects.create(
        workspace=workspace,
        name=name.strip(),
        public_key=public_key or generate_widget_public_key(),
        source_mode=source_mode,
        config=config if config is not None else {},
        config_schema_version=config_schema_version,
        is_active=is_active,
    )


@transaction.atomic
def set_widget_spaces(*, widget: Widget, spaces: list) -> list[WidgetSpace]:
    """Replace WidgetSpace rows for a SPACES widget; reject for CURATED widgets."""
    if widget.source_mode != WidgetSourceMode.SPACES:
        raise ValidationError({'source_mode': 'Only SPACES widgets can attach spaces.'})
    for space in spaces:
        if space.workspace_id != widget.workspace_id:
            raise ValidationError({'spaces': 'All spaces must belong to the widget workspace.'})

    WidgetSpace.objects.filter(widget=widget).delete()
    rows = [WidgetSpace(widget=widget, space=space) for space in spaces]
    WidgetSpace.objects.bulk_create(rows)
    return rows


@transaction.atomic
def set_widget_testimonials(
    *, widget: Widget, ordered_testimonials: list
) -> list[WidgetTestimonial]:
    """Replace WidgetTestimonial rows for a CURATED widget; reject for SPACES widgets."""
    if widget.source_mode != WidgetSourceMode.CURATED:
        raise ValidationError(
            {'source_mode': 'Only CURATED widgets can curate individual testimonials.'}
        )
    for t in ordered_testimonials:
        if t.space.workspace_id != widget.workspace_id:
            raise ValidationError(
                {'testimonials': 'All testimonials must belong to the widget workspace.'}
            )

    WidgetTestimonial.objects.filter(widget=widget).delete()
    rows = [
        WidgetTestimonial(widget=widget, testimonial=t, position=idx + 1)
        for idx, t in enumerate(ordered_testimonials)
    ]
    WidgetTestimonial.objects.bulk_create(rows)
    return rows


@transaction.atomic
def rotate_widget_public_key(*, widget: Widget, actor_user_id=None) -> Widget:
    """Immediately replace widget.public_key, update last_rotated_at, and audit the rotation."""
    widget.public_key = generate_widget_public_key()
    widget.last_rotated_at = timezone.now()
    widget.save(update_fields=['public_key', 'last_rotated_at', 'updated_at'])

    if 'audit_log' in connection.introspection.table_names():
        from operations.models import AuditActorType, AuditLog

        AuditLog.objects.create(
            workspace=widget.workspace,
            actor_user_id=actor_user_id,
            actor_type=AuditActorType.USER if actor_user_id else AuditActorType.SYSTEM,
            action='widget.key_rotated',
            entity_type='widget',
            entity_id=widget.pk,
        )
    return widget
