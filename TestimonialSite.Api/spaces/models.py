from django.db import models
from django.db.models import Q

from core.models import SoftDeleteMixin, TimestampedModel
from core.validators import normalize_slug


class SpaceStatus(models.TextChoices):
    DRAFT = 'DRAFT', 'Draft'
    ACTIVE = 'ACTIVE', 'Active'
    PAUSED = 'PAUSED', 'Paused'
    ARCHIVED = 'ARCHIVED', 'Archived'


class FormFieldType(models.TextChoices):
    TEXT = 'TEXT', 'Text'
    LONG_TEXT = 'LONG_TEXT', 'Long Text'
    EMAIL = 'EMAIL', 'Email'
    URL = 'URL', 'URL'
    PHOTO = 'PHOTO', 'Photo'
    RATING = 'RATING', 'Rating'
    CHOICE = 'CHOICE', 'Choice'


class Space(SoftDeleteMixin, TimestampedModel):
    """Testimonial collection space per data-model §5.8."""

    workspace = models.ForeignKey(
        'workspaces.Workspace',
        on_delete=models.PROTECT,
        related_name='spaces',
    )
    name = models.CharField(max_length=120)
    title = models.CharField(max_length=160)
    subtitle = models.CharField(max_length=240, null=True, blank=True)  # noqa: DJ001
    description = models.TextField(null=True, blank=True)  # noqa: DJ001
    confirmation_message = models.TextField(null=True, blank=True)  # noqa: DJ001
    public_slug = models.CharField(max_length=80, unique=True)
    slug_frozen_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(
        max_length=16,
        choices=SpaceStatus.choices,
        default=SpaceStatus.DRAFT,
    )
    logo_file = models.ForeignKey(
        'files.FileAsset',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='logo_spaces',
    )
    theme_config = models.JSONField(default=dict)
    theme_schema_version = models.SmallIntegerField(default=1)

    class Meta:
        db_table = 'space'
        constraints = [
            models.CheckConstraint(
                condition=Q(status__in=SpaceStatus.values),
                name='ck_space_status',
            ),
            models.CheckConstraint(
                condition=~Q(status__in=[SpaceStatus.ACTIVE, SpaceStatus.PAUSED])
                | Q(slug_frozen_at__isnull=False),
                name='ck_space_frozen_slug_when_live',
            ),
        ]
        indexes = [
            models.Index(
                fields=['workspace', 'status', 'deleted_at'],
                name='space_ws_status_del_idx',
            ),
            models.Index(fields=['workspace', 'created_at'], name='space_ws_created_idx'),
        ]

    def save(self, *args, **kwargs):
        self.public_slug = normalize_slug(self.public_slug)
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f'{self.name} ({self.public_slug})'


class SpaceFormField(TimestampedModel):
    """Form field definition belonging to a Space per data-model §5.9."""

    space = models.ForeignKey(Space, on_delete=models.CASCADE, related_name='form_fields')
    field_key = models.CharField(max_length=40)
    system_key = models.CharField(max_length=40, null=True, blank=True)  # noqa: DJ001
    label = models.CharField(max_length=120)
    field_type = models.CharField(max_length=16, choices=FormFieldType.choices)
    placeholder = models.CharField(max_length=160, null=True, blank=True)  # noqa: DJ001
    help_text = models.CharField(max_length=240, null=True, blank=True)  # noqa: DJ001
    is_required = models.BooleanField(default=False)
    is_enabled = models.BooleanField(default=True)
    sort_order = models.SmallIntegerField(default=0)
    options = models.JSONField(null=True, blank=True)

    class Meta:
        db_table = 'space_form_field'
        constraints = [
            models.UniqueConstraint(fields=['space', 'field_key'], name='uq_sff_space_field_key'),
            models.UniqueConstraint(
                fields=['space', 'system_key'],
                name='uq_sff_space_system_key',
            ),
            models.CheckConstraint(
                condition=Q(field_type__in=FormFieldType.values),
                name='ck_sff_field_type',
            ),
        ]
        indexes = [
            models.Index(fields=['space', 'sort_order'], name='sff_space_sort_idx'),
        ]

    def __str__(self) -> str:
        return f'{self.space_id}:{self.field_key} ({self.field_type})'
