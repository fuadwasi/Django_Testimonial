from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.utils import timezone

from accounts.services import register_user_with_workspace, soft_delete_user
from billing.services import PlanLimitExceeded
from files.models import FileAsset, FileAssetStatus, FilePurpose
from spaces.models import FormFieldType, SpaceStatus
from spaces.services import create_custom_form_field, create_space, transition_space_status
from testimonials.models import (
    RevisionChangeType,
    Testimonial,
    TestimonialRevision,
    TestimonialStatus,
)
from testimonials.services import (
    edit_testimonial,
    moderate_testimonial,
    renew_testimonial_consent,
    restore_testimonial,
    submit_testimonial,
)


def _make_active_space(email='amina@acme.test', name='Customer Stories'):
    user, workspace, _ = register_user_with_workspace(email=email, password='Str0ngPass!2026')
    space = create_space(workspace=workspace, name=name)
    transition_space_status(space=space, new_status=SpaceStatus.ACTIVE)
    return user, workspace, space


@pytest.mark.django_db
def test_db_constraints_and_non_unique_contributor_email():
    _, _, space_a = _make_active_space(email='amina@acme.test', name='Acme Stories')
    _, _, space_b = _make_active_space(email='rafi@beta.test', name='Beta Stories')

    t_a = submit_testimonial(
        space=space_a,
        contributor_name='Nadia Karim',
        contributor_email='Nadia@Example.com',
        content='Great tool!',
        consent_policy_version='v1',
        public_display_consent=True,
    )
    t_b = submit_testimonial(
        space=space_b,
        contributor_name='Nadia Karim',
        contributor_email='nadia@example.com',
        content='Awesome service!',
        consent_policy_version='v1',
        public_display_consent=True,
    )
    assert t_a.contributor_email_normalized == 'nadia@example.com'
    assert t_b.contributor_email_normalized == 'nadia@example.com'

    # DB CheckConstraint blocks publishing without public_display_consent
    with pytest.raises(IntegrityError), transaction.atomic():
        Testimonial.objects.create(
            space=space_a,
            contributor_name='Imran Ali',
            contributor_email='imran@example.com',
            content='Private note',
            consent_policy_version='v1',
            public_display_consent=False,
            status=TestimonialStatus.PUBLISHED,
        )

    # DB CheckConstraint blocks public_display_consent=True without timestamp/hash
    with pytest.raises(IntegrityError), transaction.atomic():
        Testimonial.objects.create(
            space=space_a,
            contributor_name='Bad Consent',
            contributor_email='bad@example.com',
            content='Missing hash',
            consent_policy_version='v1',
            public_display_consent=True,
            public_display_consent_at=None,
            consented_content_hash=None,
        )


@pytest.mark.django_db
def test_submission_validation_custom_answers_and_abuse_expiry():
    user, workspace, space = _make_active_space()
    q_role = create_custom_form_field(
        space=space,
        field_key='q_role',
        label='Role',
        field_type=FormFieldType.CHOICE,
        options={'choices': [{'key': 'founder', 'label': 'Founder'}]},
    )

    with pytest.raises(ValidationError):
        submit_testimonial(
            space=space,
            contributor_name='Nadia',
            contributor_email='nadia@example.com',
            content='<script>alert(1)</script>',
            consent_policy_version='v1',
            public_display_consent=True,
        )

    with pytest.raises(ValidationError):
        submit_testimonial(
            space=space,
            contributor_name='Nadia',
            contributor_email='nadia@example.com',
            content='Solid',
            rating=6,
            consent_policy_version='v1',
            public_display_consent=True,
        )

    with pytest.raises(ValidationError):
        submit_testimonial(
            space=space,
            contributor_name='Nadia',
            contributor_email='nadia@example.com',
            content='Solid',
            consent_policy_version='v1',
            public_display_consent=True,
            custom_answers={'q_role': 'invalid_key'},
        )

    avatar = FileAsset.objects.create(
        workspace=workspace,
        purpose=FilePurpose.TESTIMONIAL_AVATAR,
        storage_key='w_acme/avatars/nadia.webp',
        content_type='image/webp',
        size_bytes=1024,
        checksum_sha256='c' * 64,
        status=FileAssetStatus.READY,
        created_by_user_id=user.pk,
    )
    now = timezone.now()
    t = submit_testimonial(
        space=space,
        contributor_name='Nadia Karim',
        contributor_email='nadia@example.com',
        content='We cut onboarding time by 40%.',
        rating=5,
        avatar_file=avatar,
        consent_policy_version='v1',
        public_display_consent=True,
        custom_answers={'q_role': 'founder'},
        raw_ip='203.0.113.10',
        user_agent='Mozilla/5.0',
        submitted_at=now,
    )
    assert t.submitted_ip_hash and t.submitted_ip_hash != '203.0.113.10'
    assert t.abuse_data_expires_at == now + timedelta(days=90)
    assert t.answers.get(field=q_role).value_text == 'founder'

    # Deleting answered SpaceFormField is blocked by PROTECT
    with pytest.raises(ProtectedError), transaction.atomic():
        q_role.delete()

    # Deleting avatar sets avatar_file to NULL
    avatar.delete()
    t.refresh_from_db()
    assert t.avatar_file is None


@pytest.mark.django_db
def test_revisions_material_edit_consent_renewal_and_user_purge_survival():
    user, workspace, space = _make_active_space()
    t = submit_testimonial(
        space=space,
        contributor_name='Omar Hossain',
        contributor_email='omar@example.com',
        content='Great support.',
        rating=4,
        consent_policy_version='v1',
        public_display_consent=True,
    )
    moderate_testimonial(
        testimonial=t,
        target_status=TestimonialStatus.PUBLISHED,
        edited_by_user_id=user.pk,
        note='Approved',
    )
    assert t.status == TestimonialStatus.PUBLISHED

    # Non-material typo fix keeps PUBLISHED status
    edit_testimonial(
        testimonial=t,
        edited_by_user_id=user.pk,
        change_type=RevisionChangeType.CONTENT,
        is_material=False,
        note='Typo fix',
        content='Great support!',
    )
    assert t.status == TestimonialStatus.PUBLISHED
    assert t.consent_renewal_required is False

    # Material attribution edit forces consent_renewal_required and reverts to PENDING
    edit_testimonial(
        testimonial=t,
        edited_by_user_id=user.pk,
        change_type=RevisionChangeType.ATTRIBUTION,
        is_material=True,
        note='Added job title',
        job_title='COO',
    )
    assert t.status == TestimonialStatus.PENDING
    assert t.consent_renewal_required is True

    with pytest.raises(ValidationError):
        moderate_testimonial(
            testimonial=t,
            target_status=TestimonialStatus.PUBLISHED,
            edited_by_user_id=user.pk,
        )

    renew_testimonial_consent(
        testimonial=t,
        consent_policy_version='v2',
        public_display_consent=True,
        note='Contributor re-approved',
    )
    assert t.consent_renewal_required is False
    moderate_testimonial(
        testimonial=t,
        target_status=TestimonialStatus.PUBLISHED,
        edited_by_user_id=user.pk,
    )
    assert TestimonialRevision.objects.filter(testimonial=t).count() == 6

    # Revision edited_by_user_id survives user soft delete / purge
    workspace.soft_delete()
    soft_delete_user(user=user)
    user.delete()
    revs = TestimonialRevision.objects.filter(testimonial=t, edited_by_user_id=user.pk)
    assert revs.exists()


@pytest.mark.django_db
def test_testimonial_quota_and_paused_space_rejection():
    _, workspace, space = _make_active_space()
    workspace.subscription.plan.max_testimonials_per_space = 2
    workspace.subscription.plan.save(update_fields=['max_testimonials_per_space'])

    t1 = submit_testimonial(
        space=space,
        contributor_name='One',
        contributor_email='one@example.com',
        content='One',
        consent_policy_version='v1',
        public_display_consent=True,
    )
    submit_testimonial(
        space=space,
        contributor_name='Two',
        contributor_email='two@example.com',
        content='Two',
        consent_policy_version='v1',
        public_display_consent=True,
    )

    with pytest.raises(PlanLimitExceeded):
        submit_testimonial(
            space=space,
            contributor_name='Three',
            contributor_email='three@example.com',
            content='Three',
            consent_policy_version='v1',
            public_display_consent=True,
        )

    t1.soft_delete()
    submit_testimonial(
        space=space,
        contributor_name='Three',
        contributor_email='three@example.com',
        content='Three',
        consent_policy_version='v1',
        public_display_consent=True,
    )

    with pytest.raises(PlanLimitExceeded):
        restore_testimonial(testimonial=t1)

    transition_space_status(space=space, new_status=SpaceStatus.PAUSED)
    with pytest.raises(ValidationError):
        submit_testimonial(
            space=space,
            contributor_name='Four',
            contributor_email='four@example.com',
            content='Four',
            consent_policy_version='v1',
            public_display_consent=True,
        )
