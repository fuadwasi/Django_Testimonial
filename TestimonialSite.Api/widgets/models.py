from django.db import models
from django.db.models import Q

from core.models import SoftDeleteMixin, TimestampedModel


class WidgetSourceMode(models.TextChoices):
    SPACES = 'SPACES', 'Spaces'
    CURATED = 'CURATED', 'Curated'


class Widget(SoftDeleteMixin, TimestampedModel):
    """Embeddable public testimonial widget per data-model §5.13."""

    workspace = models.ForeignKey(
        'workspaces.Workspace',
        on_delete=models.PROTECT,
        related_name='widgets',
    )
    name = models.CharField(max_length=120)
    public_key = models.CharField(max_length=40, unique=True)
    source_mode = models.CharField(
        max_length=8,
        choices=WidgetSourceMode.choices,
        default=WidgetSourceMode.SPACES,
    )
    config = models.JSONField(default=dict)
    config_schema_version = models.SmallIntegerField(default=1)
    is_active = models.BooleanField(default=True)
    last_rotated_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'widget'
        constraints = [
            models.CheckConstraint(
                condition=Q(source_mode__in=WidgetSourceMode.values),
                name='ck_widget_source_mode',
            ),
        ]
        indexes = [
            models.Index(fields=['workspace', 'deleted_at'], name='widget_ws_deleted_idx'),
            models.Index(fields=['workspace', 'is_active'], name='widget_ws_active_idx'),
        ]

    def __str__(self) -> str:
        return f'{self.name} ({self.public_key})'


class WidgetSpace(models.Model):
    """Composite-PK join table linking SPACES widgets to Spaces per data-model §5.14."""

    pk = models.CompositePrimaryKey('widget_id', 'space_id')
    widget = models.ForeignKey(Widget, on_delete=models.CASCADE, related_name='widget_spaces')
    space = models.ForeignKey(
        'spaces.Space',
        on_delete=models.CASCADE,
        related_name='widget_spaces',
    )

    class Meta:
        db_table = 'widget_space'

    def __str__(self) -> str:
        return f'{self.widget_id}:{self.space_id}'


class WidgetTestimonial(models.Model):
    """Composite-PK join table linking CURATED widgets to Testimonials per data-model §5.15."""

    pk = models.CompositePrimaryKey('widget_id', 'testimonial_id')
    widget = models.ForeignKey(
        Widget,
        on_delete=models.CASCADE,
        related_name='widget_testimonials',
    )
    testimonial = models.ForeignKey(
        'testimonials.Testimonial',
        on_delete=models.CASCADE,
        related_name='widget_testimonials',
    )
    position = models.SmallIntegerField(default=0)

    class Meta:
        db_table = 'widget_testimonial'
        indexes = [
            models.Index(fields=['widget', 'position'], name='wt_widget_pos_idx'),
        ]

    def __str__(self) -> str:
        return f'{self.widget_id}:{self.testimonial_id}@{self.position}'
