from unittest.mock import patch

import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.urls import reverse
from django.utils import timezone

from billing.models import PlanCode, Subscription, SubscriptionStatus
from workspaces.models import Workspace, WorkspaceMembership, WorkspaceRole

from .services import register_user_with_workspace, soft_delete_user

User = get_user_model()


@pytest.mark.django_db
def test_builtin_login_url_renders(client):
    response = client.get(reverse('login'))
    assert response.status_code == 200


@pytest.mark.django_db
def test_email_only_auth_and_case_insensitive_login(client):
    password = 'Str0ngPass!2026'
    user, workspace, membership = register_user_with_workspace(
        email='  Amina@Acme.Test  ',
        password=password,
        timezone='Asia/Dhaka',
    )
    assert user.id.version == 7
    assert user.email == 'Amina@Acme.Test'
    assert user.email_normalized == 'amina@acme.test'
    assert user.timezone == 'Asia/Dhaka'
    assert user.locale == 'en'
    assert membership.role == WorkspaceRole.OWNER
    assert workspace.subscription.plan.code == PlanCode.FREE
    assert workspace.subscription.status == SubscriptionStatus.ACTIVE

    unauth_me = client.get(reverse('accounts:me'))
    assert unauth_me.status_code == 403

    login_resp = client.post(
        reverse('accounts:login'),
        {'email': 'amina@ACME.test', 'password': password},
        content_type='application/json',
    )
    assert login_resp.status_code == 200
    assert login_resp.json()['email'] == 'Amina@Acme.Test'

    me_resp = client.get(reverse('accounts:me'))
    assert me_resp.status_code == 200
    assert me_resp.json()['id'] == str(user.pk)

    logout_resp = client.post(reverse('accounts:logout'))
    assert logout_resp.status_code == 200

    after_logout = client.get(reverse('accounts:me'))
    assert after_logout.status_code == 403


@pytest.mark.django_db
def test_api_register_provisions_workspace_and_blocks_duplicate_email(client):
    password = 'Str0ngPass!2026'
    resp = client.post(
        reverse('accounts:register'),
        {'email': 'Rafi@Beta.Test', 'password': password},
        content_type='application/json',
    )
    assert resp.status_code == 201
    user = User.objects.get(email_normalized='rafi@beta.test')
    assert WorkspaceMembership.objects.filter(user=user, role=WorkspaceRole.OWNER).count() == 1
    assert Subscription.objects.filter(workspace__memberships__user=user).count() == 1

    dup_resp = client.post(
        reverse('accounts:register'),
        {'email': 'rafi@beta.test', 'password': password},
        content_type='application/json',
    )
    assert dup_resp.status_code == 400


@pytest.mark.django_db
def test_email_change_resets_email_verified_at():
    user = User.objects.create_user(email='amina@acme.test', password='Str0ngPass!2026')
    user.email_verified_at = timezone.now()
    user.save(update_fields=['email_verified_at'])
    assert user.email_verified_at is not None

    user.email = 'new.amina@acme.test'
    user.save()
    user.refresh_from_db()
    assert user.email_normalized == 'new.amina@acme.test'
    assert user.email_verified_at is None


@pytest.mark.django_db
def test_signup_rollback_when_provisioning_fails():
    with (
        patch('accounts.services.create_workspace', side_effect=RuntimeError('boom')),
        pytest.raises(RuntimeError, match='boom'),
    ):
        register_user_with_workspace(email='broken@acme.test', password='Str0ngPass!2026')

    assert not User.all_objects.filter(email_normalized='broken@acme.test').exists()
    assert not Workspace.all_objects.exists()


@pytest.mark.django_db
def test_soft_delete_user_blocked_for_sole_owner_and_blocks_login(client):
    password = 'Str0ngPass!2026'
    user, workspace, _ = register_user_with_workspace(email='amina@acme.test', password=password)

    with pytest.raises(ValidationError):
        soft_delete_user(user=user)

    workspace.soft_delete()
    soft_delete_user(user=user)

    assert User.objects.filter(pk=user.pk).count() == 0
    assert User.all_objects.filter(pk=user.pk).count() == 1

    login_resp = client.post(
        reverse('accounts:login'),
        {'email': 'amina@acme.test', 'password': password},
        content_type='application/json',
    )
    assert login_resp.status_code == 401
