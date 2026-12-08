import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from accounts.services import register_user_with_workspace
from billing.models import Plan, PlanCode
from billing.services import PlanLimitExceeded
from files.models import FileAsset, FileAssetStatus, FilePurpose
from spaces.models import FormFieldType, Space, SpaceFormField, SpaceStatus
from spaces.services import (
    create_custom_form_field,
    create_space,
    restore_space,
    transition_space_status,
    update_space_form_field,
    update_space_slug,
)


@pytest.mark.django_db
def test_space_creation_seeds_nine_system_fields_and_slug_lifecycle():
    _, workspace, _ = register_user_with_workspace(
        email='amina@acme.test', password='Str0ngPass!2026'
    )
    space = create_space(workspace=workspace, name='Customer Stories')
    assert space.status == SpaceStatus.DRAFT
    assert space.slug_frozen_at is None
    assert space.public_slug.startswith('customer-stories-')

    fields = {f.system_key: f for f in space.form_fields.all()}
    assert len(fields) == 9
    assert fields['full_name'].is_required is True and fields['full_name'].is_enabled is True
    assert fields['email'].is_required is True and fields['email'].is_enabled is True
    assert fields['content'].is_required is True and fields['content'].is_enabled is True
    assert fields['company'].is_enabled is False
    assert fields['rating'].options == {'min': 1, 'max': 5}

    # Rename allowed while DRAFT
    update_space_slug(space=space, new_slug='customer-stories-a8f31')
    assert space.public_slug == 'customer-stories-a8f31'

    # First activation freezes slug
    transition_space_status(space=space, new_status=SpaceStatus.ACTIVE)
    assert space.status == SpaceStatus.ACTIVE
    assert space.slug_frozen_at is not None

    with pytest.raises(ValidationError):
        update_space_slug(space=space, new_slug='renamed-slug-12345')

    # Never-activated draft can be archived without freezing slug
    draft = create_space(workspace=workspace, name='Website Feedback')
    transition_space_status(space=draft, new_status=SpaceStatus.ARCHIVED)
    assert draft.status == SpaceStatus.ARCHIVED
    assert draft.slug_frozen_at is None

    # DB check constraint blocks ACTIVE/PAUSED with null slug_frozen_at
    with pytest.raises(IntegrityError), transaction.atomic():
        Space.objects.create(
            workspace=workspace,
            name='Bad',
            title='Bad',
            public_slug='bad-unfrozen-slug',
            status=SpaceStatus.ACTIVE,
            slug_frozen_at=None,
        )


@pytest.mark.django_db
def test_space_quota_soft_delete_restore_and_downgrade():
    _, workspace, _ = register_user_with_workspace(
        email='amina@acme.test', password='Str0ngPass!2026'
    )
    s1 = create_space(workspace=workspace, name='Space 1')
    create_space(workspace=workspace, name='Space 2')
    create_space(workspace=workspace, name='Space 3')

    with pytest.raises(PlanLimitExceeded):
        create_space(workspace=workspace, name='Space 4')

    # Soft delete releases quota immediately
    s1.soft_delete()
    s4 = create_space(workspace=workspace, name='Space 4')
    assert s4 is not None

    # Restore fails when workspace is already at limit
    with pytest.raises(PlanLimitExceeded):
        restore_space(space=s1)

    # Downgrade preserves existing spaces above new limit while blocking creation
    pro_plan = Plan.objects.get(code=PlanCode.PRO)
    free_plan = Plan.objects.get(code=PlanCode.FREE)
    workspace.subscription.plan = pro_plan
    workspace.subscription.save(update_fields=['plan'])
    create_space(workspace=workspace, name='Space 5')
    workspace.subscription.plan = free_plan
    workspace.subscription.save(update_fields=['plan'])

    assert Space.objects.filter(workspace=workspace).count() == 4
    with pytest.raises(PlanLimitExceeded):
        create_space(workspace=workspace, name='Space 6')


@pytest.mark.django_db
def test_form_field_protections_custom_fields_and_logo_set_null():
    user, workspace, _ = register_user_with_workspace(
        email='amina@acme.test', password='Str0ngPass!2026'
    )
    logo = FileAsset.objects.create(
        workspace=workspace,
        purpose=FilePurpose.SPACE_LOGO,
        storage_key='w_acme/logos/acme.svg',
        content_type='image/svg+xml',
        size_bytes=512,
        checksum_sha256='b' * 64,
        status=FileAssetStatus.READY,
        created_by_user_id=user.pk,
    )
    space = create_space(workspace=workspace, name='Customer Stories')
    space.logo_file = logo
    space.save(update_fields=['logo_file'])

    email_field = space.form_fields.get(system_key='email')
    with pytest.raises(ValidationError):
        update_space_form_field(field=email_field, is_enabled=False)

    q_result = create_custom_form_field(
        space=space,
        field_key='q_result',
        label='Biggest win?',
        field_type=FormFieldType.LONG_TEXT,
    )
    q_role = create_custom_form_field(
        space=space,
        field_key='q_role',
        label='Role',
        field_type=FormFieldType.CHOICE,
        options={'choices': [{'key': 'founder', 'label': 'Founder'}]},
    )
    assert q_result.system_key is None and q_role.system_key is None
    assert SpaceFormField.objects.filter(space=space).count() == 11

    with pytest.raises(ValidationError):
        create_custom_form_field(
            space=space,
            field_key='bad_choice',
            label='Bad',
            field_type=FormFieldType.CHOICE,
            options={},
        )

    logo.delete()
    space.refresh_from_db()
    assert space.logo_file is None
