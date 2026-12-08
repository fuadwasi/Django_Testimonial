import pytest
from django.core.exceptions import ValidationError

from accounts.services import register_user_with_workspace
from files.models import FileAsset, FileAssetStatus, FilePurpose
from spaces.models import SpaceStatus
from spaces.services import create_space, transition_space_status
from testimonials.models import RevisionChangeType, TestimonialStatus
from testimonials.services import edit_testimonial, moderate_testimonial, submit_testimonial
from widgets.models import WidgetSourceMode, WidgetTestimonial
from widgets.selectors import eligible_testimonials_for_widget, serialize_public_widget_payload
from widgets.services import (
    create_widget,
    rotate_widget_public_key,
    set_widget_spaces,
    set_widget_testimonials,
)


@pytest.mark.django_db
def test_widget_eligibility_predicate_covers_all_cases():
    user, workspace, _ = register_user_with_workspace(
        email='amina@acme.test', password='Str0ngPass!2026'
    )
    active_space = create_space(workspace=workspace, name='Active Space')
    transition_space_status(space=active_space, new_status=SpaceStatus.ACTIVE)

    paused_space = create_space(workspace=workspace, name='Paused Space')
    transition_space_status(space=paused_space, new_status=SpaceStatus.ACTIVE)

    archived_space = create_space(workspace=workspace, name='Archived Space')
    transition_space_status(space=archived_space, new_status=SpaceStatus.ACTIVE)

    ready_avatar = FileAsset.objects.create(
        workspace=workspace,
        purpose=FilePurpose.TESTIMONIAL_AVATAR,
        storage_key='w_acme/avatars/ready.webp',
        content_type='image/webp',
        size_bytes=1200,
        checksum_sha256='1' * 64,
        status=FileAssetStatus.READY,
        created_by_user_id=user.pk,
    )
    quarantined_avatar = FileAsset.objects.create(
        workspace=workspace,
        purpose=FilePurpose.TESTIMONIAL_AVATAR,
        storage_key='w_acme/avatars/quarantined.webp',
        content_type='image/webp',
        size_bytes=1200,
        checksum_sha256='2' * 64,
        status=FileAssetStatus.QUARANTINED,
        created_by_user_id=user.pk,
    )

    t_pub = submit_testimonial(
        space=active_space,
        contributor_name='Nadia Karim',
        contributor_email='nadia@example.com',
        company_name='Northwind',
        job_title='COO',
        content='Published and consented.',
        rating=5,
        avatar_file=ready_avatar,
        consent_policy_version='v1',
        public_display_consent=True,
    )
    moderate_testimonial(testimonial=t_pub, target_status=TestimonialStatus.PUBLISHED)

    t_paused = submit_testimonial(
        space=paused_space,
        contributor_name='Sabrina Islam',
        contributor_email='sabrina@example.com',
        content='From paused space.',
        avatar_file=quarantined_avatar,
        consent_policy_version='v1',
        public_display_consent=True,
    )
    moderate_testimonial(testimonial=t_paused, target_status=TestimonialStatus.PUBLISHED)
    transition_space_status(space=paused_space, new_status=SpaceStatus.PAUSED)

    t_archived = submit_testimonial(
        space=archived_space,
        contributor_name='Archived Author',
        contributor_email='arch@example.com',
        content='From archived space.',
        consent_policy_version='v1',
        public_display_consent=True,
    )
    moderate_testimonial(testimonial=t_archived, target_status=TestimonialStatus.PUBLISHED)
    transition_space_status(space=archived_space, new_status=SpaceStatus.ARCHIVED)

    t_hidden = submit_testimonial(
        space=active_space,
        contributor_name='Hidden Author',
        contributor_email='hidden@example.com',
        content='Hidden item.',
        consent_policy_version='v1',
        public_display_consent=True,
    )
    moderate_testimonial(testimonial=t_hidden, target_status=TestimonialStatus.HIDDEN)

    t_reconsent = submit_testimonial(
        space=active_space,
        contributor_name='Omar Hossain',
        contributor_email='omar@example.com',
        content='Reconsent needed.',
        consent_policy_version='v1',
        public_display_consent=True,
    )
    moderate_testimonial(testimonial=t_reconsent, target_status=TestimonialStatus.PUBLISHED)
    edit_testimonial(
        testimonial=t_reconsent,
        edited_by_user_id=user.pk,
        change_type=RevisionChangeType.ATTRIBUTION,
        is_material=True,
        job_title='CEO',
    )

    t_noconsent = submit_testimonial(
        space=active_space,
        contributor_name='Imran Ali',
        contributor_email='imran@example.com',
        content='No public consent.',
        consent_policy_version='v1',
        public_display_consent=False,
    )

    t_deleted = submit_testimonial(
        space=active_space,
        contributor_name='Deleted Author',
        contributor_email='del@example.com',
        content='Soft deleted.',
        consent_policy_version='v1',
        public_display_consent=True,
    )
    moderate_testimonial(testimonial=t_deleted, target_status=TestimonialStatus.PUBLISHED)
    t_deleted.soft_delete()

    spaces_widget = create_widget(
        workspace=workspace,
        name='Homepage Grid',
        source_mode=WidgetSourceMode.SPACES,
        config={'showAvatar': True, 'maxItems': 10},
    )
    set_widget_spaces(
        widget=spaces_widget,
        spaces=[active_space, paused_space, archived_space],
    )

    eligible_ids = set(
        eligible_testimonials_for_widget(spaces_widget).values_list('id', flat=True)
    )
    assert eligible_ids == {t_pub.pk, t_paused.pk}

    payload = serialize_public_widget_payload(spaces_widget)
    assert payload is not None
    by_id = {item['id']: item for item in payload['testimonials']}
    assert set(by_id.keys()) == {str(t_pub.pk), str(t_paused.pk)}
    assert by_id[str(t_pub.pk)]['avatar_url'] == '/media/w_acme/avatars/ready.webp'
    assert by_id[str(t_paused.pk)]['avatar_url'] is None  # quarantined asset falls back

    forbidden_keys = {
        'contributor_email',
        'contributor_email_normalized',
        'submitted_ip_hash',
        'submitted_user_agent',
        'public_display_consent',
        'public_display_consent_at',
        'status',
        'is_favorite',
        'is_wall_of_love',
        'space_id',
    }
    for item in payload['testimonials']:
        assert not (forbidden_keys & set(item.keys()))

    # Curated widget never overrides eligibility, and orders deterministically by position ties
    curated_widget = create_widget(
        workspace=workspace,
        name='Pricing Carousel',
        source_mode=WidgetSourceMode.CURATED,
    )
    with pytest.raises(ValidationError):
        set_widget_spaces(widget=curated_widget, spaces=[active_space])
    with pytest.raises(ValidationError):
        set_widget_testimonials(widget=spaces_widget, ordered_testimonials=[t_pub])

    WidgetTestimonial.objects.create(widget=curated_widget, testimonial=t_paused, position=1)
    WidgetTestimonial.objects.create(widget=curated_widget, testimonial=t_pub, position=1)
    WidgetTestimonial.objects.create(widget=curated_widget, testimonial=t_hidden, position=2)
    WidgetTestimonial.objects.create(widget=curated_widget, testimonial=t_reconsent, position=3)
    WidgetTestimonial.objects.create(widget=curated_widget, testimonial=t_noconsent, position=4)

    curated_ids = list(
        eligible_testimonials_for_widget(curated_widget).values_list('id', flat=True)
    )
    assert curated_ids == sorted([t_pub.pk, t_paused.pk])

    # Inactive widget & key rotation
    old_key = curated_widget.public_key
    rotate_widget_public_key(widget=curated_widget, actor_user_id=user.pk)
    assert curated_widget.public_key != old_key
    assert curated_widget.last_rotated_at is not None

    curated_widget.is_active = False
    curated_widget.save(update_fields=['is_active'])
    assert serialize_public_widget_payload(curated_widget) is None
