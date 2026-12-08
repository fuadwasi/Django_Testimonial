from django.conf import settings
from django.db import models
from django.db.models import Q

from core.models import SoftDeleteMixin, TimestampedModel
from core.validators import normalize_slug


class WorkspaceRole(models.TextChoices):
    OWNER = 'OWNER', 'Owner'
    ADMIN = 'ADMIN', 'Admin'
    EDITOR = 'EDITOR', 'Editor'
    BILLING = 'BILLING', 'Billing'
    VIEWER = 'VIEWER', 'Viewer'


class Workspace(SoftDeleteMixin, TimestampedModel):
    """Multi-tenant workspace and billing boundary per data-model §5.2."""

    name = models.CharField(max_length=120)
    slug = models.CharField(max_length=80, unique=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = 'workspace'
        indexes = [
            models.Index(fields=['deleted_at'], name='workspace_deleted_at_idx'),
        ]

    def save(self, *args, **kwargs):
        self.slug = normalize_slug(self.slug)
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f'{self.name} ({self.slug})'


class WorkspaceMembership(TimestampedModel):
    """Links users to workspaces with a role per data-model §5.3."""

    workspace = models.ForeignKey(
        Workspace,
        on_delete=models.CASCADE,
        related_name='memberships',
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='workspace_memberships',
    )
    role = models.CharField(
        max_length=16,
        choices=WorkspaceRole.choices,
        default=WorkspaceRole.OWNER,
    )

    class Meta:
        db_table = 'workspace_membership'
        constraints = [
            models.UniqueConstraint(
                fields=['workspace', 'user'],
                name='uq_membership_workspace_user',
            ),
            models.CheckConstraint(
                condition=Q(role__in=WorkspaceRole.values),
                name='ck_membership_role',
            ),
        ]
        indexes = [
            models.Index(fields=['workspace', 'role'], name='membership_ws_role_idx'),
        ]

    def __str__(self) -> str:
        return f'{self.user_id} -> {self.workspace_id} ({self.role})'
