import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.http import Http404

from workspaces.models import Workspace, WorkspaceMembership, WorkspaceRole
from workspaces.services import (
    RESERVED_WORKSPACE_SLUGS,
    add_workspace_member,
    create_workspace,
    get_workspace_for_user_or_404,
    validate_workspace_slug_available,
)

User = get_user_model()


@pytest.mark.django_db
def test_workspace_creation_assigns_single_owner_and_blocks_second_owner():
    owner = User.objects.create_user(email='amina@acme.test', password='Password123!')
    other = User.objects.create_user(email='rafi@beta.test', password='Password123!')

    workspace, membership = create_workspace(owner=owner, name='Acme Studio', slug='acme-studio')
    assert workspace.id.version == 7
    assert membership.role == WorkspaceRole.OWNER
    assert (
        WorkspaceMembership.objects.filter(
            workspace=workspace, role=WorkspaceRole.OWNER
        ).count()
        == 1
    )

    with pytest.raises(ValidationError):
        add_workspace_member(workspace=workspace, user=other, role=WorkspaceRole.OWNER)

    editor_membership = add_workspace_member(
        workspace=workspace, user=other, role=WorkspaceRole.EDITOR
    )
    assert editor_membership.role == WorkspaceRole.EDITOR


@pytest.mark.django_db
def test_duplicate_membership_and_invalid_role_blocked_by_db():
    owner = User.objects.create_user(email='amina@acme.test', password='Password123!')
    workspace, _ = create_workspace(owner=owner, name='Acme Studio', slug='acme-studio')

    with pytest.raises(IntegrityError), transaction.atomic():
        WorkspaceMembership.objects.create(
            workspace=workspace, user=owner, role=WorkspaceRole.ADMIN
        )

    other = User.objects.create_user(email='rafi@beta.test', password='Password123!')
    with pytest.raises(IntegrityError), transaction.atomic():
        WorkspaceMembership.objects.create(workspace=workspace, user=other, role='SUPERADMIN')


@pytest.mark.django_db
def test_reserved_slugs_and_soft_delete_slug_retention():
    owner = User.objects.create_user(email='amina@acme.test', password='Password123!')

    for reserved in sorted(RESERVED_WORKSPACE_SLUGS):
        with pytest.raises(ValidationError):
            validate_workspace_slug_available(reserved)

    workspace, _ = create_workspace(owner=owner, name='Acme Studio', slug='Acme-Studio')
    assert workspace.slug == 'acme-studio'

    workspace.soft_delete()
    assert Workspace.objects.filter(pk=workspace.pk).count() == 0
    assert Workspace.all_objects.filter(pk=workspace.pk).count() == 1

    with pytest.raises(ValidationError):
        validate_workspace_slug_available('acme-studio')

    with pytest.raises(IntegrityError), transaction.atomic():
        Workspace.objects.create(name='Duplicate', slug='acme-studio')


@pytest.mark.django_db
def test_cross_tenant_and_soft_deleted_workspace_return_404():
    amina = User.objects.create_user(email='amina@acme.test', password='Password123!')
    rafi = User.objects.create_user(email='rafi@beta.test', password='Password123!')

    ws_acme, _ = create_workspace(owner=amina, name='Acme Studio', slug='acme-studio')

    assert get_workspace_for_user_or_404(user=amina, workspace_id=ws_acme.pk) == ws_acme

    with pytest.raises(Http404):
        get_workspace_for_user_or_404(user=rafi, workspace_id=ws_acme.pk)

    ws_acme.soft_delete()
    with pytest.raises(Http404):
        get_workspace_for_user_or_404(user=amina, workspace_id=ws_acme.pk)
