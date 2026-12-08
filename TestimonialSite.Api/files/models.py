from django.db import models
from django.db.models import Q

from core.models import SoftDeleteMixin, TimestampedModel


class FilePurpose(models.TextChoices):
    TESTIMONIAL_AVATAR = 'TESTIMONIAL_AVATAR', 'Testimonial Avatar'
    SPACE_LOGO = 'SPACE_LOGO', 'Space Logo'
    WORKSPACE_LOGO = 'WORKSPACE_LOGO', 'Workspace Logo'


class FileAssetStatus(models.TextChoices):
    PENDING_UPLOAD = 'PENDING_UPLOAD', 'Pending Upload'
    QUARANTINED = 'QUARANTINED', 'Quarantined'
    READY = 'READY', 'Ready'
    REJECTED = 'REJECTED', 'Rejected'
    DELETED = 'DELETED', 'Deleted'


class FileAsset(SoftDeleteMixin, TimestampedModel):
    """Workspace-scoped uploaded media metadata per data-model §5.16."""

    workspace = models.ForeignKey(
        'workspaces.Workspace',
        on_delete=models.PROTECT,
        related_name='file_assets',
    )
    purpose = models.CharField(max_length=24, choices=FilePurpose.choices)
    storage_key = models.CharField(max_length=500, unique=True)
    content_type = models.CharField(max_length=100)
    size_bytes = models.BigIntegerField()
    checksum_sha256 = models.CharField(max_length=64)
    width = models.IntegerField(null=True, blank=True)
    height = models.IntegerField(null=True, blank=True)
    status = models.CharField(
        max_length=16,
        choices=FileAssetStatus.choices,
        default=FileAssetStatus.PENDING_UPLOAD,
    )
    created_by_user_id = models.UUIDField(null=True, blank=True)

    class Meta:
        db_table = 'file_asset'
        constraints = [
            models.CheckConstraint(
                condition=Q(purpose__in=FilePurpose.values),
                name='ck_file_asset_purpose',
            ),
            models.CheckConstraint(
                condition=Q(status__in=FileAssetStatus.values),
                name='ck_file_asset_status',
            ),
            models.CheckConstraint(
                condition=Q(size_bytes__gt=0),
                name='ck_file_asset_size_pos',
            ),
        ]
        indexes = [
            models.Index(fields=['workspace', 'purpose'], name='fa_workspace_purpose_idx'),
            models.Index(fields=['status', 'created_at'], name='fa_status_created_idx'),
        ]

    @property
    def is_publicly_servable(self) -> bool:
        return self.status == FileAssetStatus.READY and self.deleted_at is None

    def __str__(self) -> str:
        return f'{self.storage_key} ({self.status})'
