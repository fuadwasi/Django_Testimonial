from spaces.models import SpaceStatus
from testimonials.models import Testimonial, TestimonialStatus

from .models import Widget, WidgetSourceMode, WidgetSpace


def eligible_testimonials_for_widget(widget: Widget):
    """
    Single reusable queryset implementing the public widget eligibility predicate (§6.1).

    Requires:
    - widget is active and non-deleted
    - testimonial.status = PUBLISHED
    - testimonial.public_display_consent = True
    - testimonial.consent_renewal_required = False
    - testimonial.deleted_at IS NULL
    - space.deleted_at IS NULL
    - space.status IN ('ACTIVE', 'PAUSED')
    """
    if widget.deleted_at is not None or not widget.is_active:
        return Testimonial.objects.none()

    base_qs = Testimonial.objects.filter(
        status=TestimonialStatus.PUBLISHED,
        public_display_consent=True,
        consent_renewal_required=False,
        deleted_at__isnull=True,
        space__deleted_at__isnull=True,
        space__status__in=[SpaceStatus.ACTIVE, SpaceStatus.PAUSED],
        space__workspace_id=widget.workspace_id,
        space__workspace__deleted_at__isnull=True,
    ).select_related('avatar_file')

    if widget.source_mode == WidgetSourceMode.CURATED:
        return base_qs.filter(widget_testimonials__widget=widget).order_by(
            'widget_testimonials__position', 'id'
        )

    return base_qs.filter(
        space_id__in=WidgetSpace.objects.filter(widget=widget).values('space_id')
    ).order_by('-submitted_at', 'id')


def serialize_public_widget_payload(widget: Widget, url_builder=None) -> dict | None:
    """Serialize public widget config and eligible testimonials with zero private/PII fields."""
    if widget.deleted_at is not None or not widget.is_active:
        return None

    show_avatar = bool((widget.config or {}).get('showAvatar', False))
    max_items = (widget.config or {}).get('maxItems')
    qs = eligible_testimonials_for_widget(widget)
    if isinstance(max_items, int) and max_items > 0:
        qs = qs[:max_items]

    items = []
    for t in qs:
        avatar_url = None
        if show_avatar and t.avatar_file is not None and t.avatar_file.is_publicly_servable:
            avatar_url = (
                url_builder(t.avatar_file)
                if url_builder is not None
                else f'/media/{t.avatar_file.storage_key}'
            )
        items.append(
            {
                'id': str(t.pk),
                'content': t.content,
                'rating': t.rating,
                'contributor_name': t.contributor_name,
                'company_name': t.company_name,
                'job_title': t.job_title,
                'avatar_url': avatar_url,
                'submitted_at': t.submitted_at.date().isoformat(),
            }
        )

    return {
        'public_key': widget.public_key,
        'config': widget.config,
        'config_schema_version': widget.config_schema_version,
        'testimonials': items,
    }
