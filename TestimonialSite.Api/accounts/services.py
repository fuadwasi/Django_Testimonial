from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import connection, transaction

from core.validators import normalize_email
from workspaces.models import WorkspaceMembership, WorkspaceRole
from workspaces.services import create_workspace

User = get_user_model()


def _operations_table_exists(table_name: str) -> bool:
    return table_name in connection.introspection.table_names()


@transaction.atomic
def register_user_with_workspace(
    *,
    email: str,
    password: str,
    timezone: str = 'UTC',
    locale: str = 'en',
    workspace_name: str | None = None,
):
    """
    Atomically create a User, personal Workspace, OWNER membership, and FREE Subscription.
    """
    display_email, normalized_email = normalize_email(email)
    if not display_email or not password:
        raise ValidationError('Email and password are required.')

    if User.all_objects.filter(email_normalized=normalized_email).exists():
        raise ValidationError('A user with that email already exists.')

    candidate = User(
        email=display_email,
        email_normalized=normalized_email,
        timezone=timezone or 'UTC',
        locale=locale or 'en',
    )
    validate_password(password, user=candidate)

    user = User.objects.create_user(
        email=display_email,
        password=password,
        timezone=timezone or 'UTC',
        locale=locale or 'en',
    )

    local_part = normalized_email.split('@', 1)[0] or 'Personal'
    ws_name = (workspace_name or '').strip() or f'{local_part} Workspace'
    workspace, membership = create_workspace(
        owner=user,
        name=ws_name,
        with_free_subscription=True,
    )

    if _operations_table_exists('audit_log'):
        from operations.models import AuditActorType, AuditLog

        AuditLog.objects.create(
            workspace=workspace,
            actor_user_id=user.pk,
            actor_type=AuditActorType.USER,
            action='user.registered',
            entity_type='user',
            entity_id=user.pk,
        )
        AuditLog.objects.create(
            workspace=workspace,
            actor_user_id=user.pk,
            actor_type=AuditActorType.USER,
            action='workspace.created',
            entity_type='workspace',
            entity_id=workspace.pk,
        )

    return user, workspace, membership


@transaction.atomic
def soft_delete_user(*, user) -> None:
    """Soft-delete a user unless they are the sole OWNER of an active workspace."""
    owned_active_workspaces = WorkspaceMembership.objects.filter(
        user=user,
        role=WorkspaceRole.OWNER,
        workspace__deleted_at__isnull=True,
    )
    for membership in owned_active_workspaces:
        other_owner_exists = (
            WorkspaceMembership.objects.filter(
                workspace=membership.workspace,
                role=WorkspaceRole.OWNER,
            )
            .exclude(user=user)
            .exists()
        )
        if not other_owner_exists:
            raise ValidationError(
                'Cannot delete account while you are the sole OWNER of an active workspace. '
                'Delete or transfer the workspace first.'
            )

    user.soft_delete()
