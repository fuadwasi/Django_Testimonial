from datetime import UTC, date, datetime

import pytest
from django.http import Http404

from accounts.services import register_user_with_workspace
from billing.models import (
    BillingInterval,
    BillingProvider,
    Plan,
    PlanCode,
    PlanPrice,
    StripeWebhookEvent,
    WebhookEventStatus,
)
from files.models import FileAsset, FileAssetStatus, FilePurpose
from operations.models import AuditActorType, AuditLog, EmailOutboxStatus, SpaceDailyStat
from operations.services import enqueue_email, recompute_space_daily_stats, record_audit_event
from spaces.models import FormFieldType, Space, SpaceStatus
from spaces.services import (
    create_custom_form_field,
    create_space,
    transition_space_status,
    update_space_slug,
)
from testimonials.models import RevisionChangeType, Testimonial, TestimonialStatus
from testimonials.services import (
    edit_testimonial,
    moderate_testimonial,
    submit_testimonial,
)
from widgets.models import Widget, WidgetSourceMode
from widgets.selectors import eligible_testimonials_for_widget, serialize_public_widget_payload
from widgets.services import (
    create_widget,
    set_widget_spaces,
    set_widget_testimonials,
)
from workspaces.services import get_tenant_object_or_404, get_workspace_for_user_or_404


@pytest.mark.django_db
def test_data_model_section_7_end_to_end_walkthrough():
    # 7.1 Users and tenancy
    u_amina, w_acme, _ = register_user_with_workspace(
        email='amina@acme.test',
        password='Str0ngPass!2026',
        timezone='Asia/Dhaka',
        workspace_name='Acme Studio',
    )
    w_acme.slug = 'acme-studio'
    w_acme.save(update_fields=['slug'])

    u_rafi, w_beta, _ = register_user_with_workspace(
        email='Rafi@Beta.test',
        password='Str0ngPass!2026',
        timezone='Asia/Dhaka',
        workspace_name='Beta Labs',
    )
    w_beta.slug = 'beta-labs'
    w_beta.save(update_fields=['slug'])

    assert u_rafi.email == 'Rafi@Beta.test'
    assert u_rafi.email_normalized == 'rafi@beta.test'

    pro_plan = Plan.objects.get(code=PlanCode.PRO)
    pro_price = PlanPrice.objects.create(
        plan=pro_plan,
        currency='USD',
        interval=BillingInterval.MONTH,
        amount_minor=999,
        stripe_price_id='price_pro_usd_month',
    )
    sub_beta = w_beta.subscription
    sub_beta.plan = pro_plan
    sub_beta.plan_price = pro_price
    sub_beta.provider = BillingProvider.STRIPE
    sub_beta.provider_customer_id = 'cus_beta'
    sub_beta.provider_subscription_id = 'sub_beta'
    sub_beta.cancel_at_period_end = True
    sub_beta.current_period_end = datetime(2027, 1, 3, tzinfo=UTC)
    sub_beta.save()

    # 7.2 Spaces + 7.7 FileAssets
    fa_1 = FileAsset.objects.create(
        workspace=w_acme,
        purpose=FilePurpose.TESTIMONIAL_AVATAR,
        storage_key='w_acme/avatars/9f2c.webp',
        content_type='image/webp',
        size_bytes=2048,
        checksum_sha256='1' * 64,
        status=FileAssetStatus.READY,
        created_by_user_id=u_amina.pk,
    )
    fa_2 = FileAsset.objects.create(
        workspace=w_acme,
        purpose=FilePurpose.SPACE_LOGO,
        storage_key='w_acme/logos/acme.svg',
        content_type='image/svg+xml',
        size_bytes=1024,
        checksum_sha256='2' * 64,
        status=FileAssetStatus.READY,
        created_by_user_id=u_amina.pk,
    )
    fa_3 = FileAsset.objects.create(
        workspace=w_beta,
        purpose=FilePurpose.TESTIMONIAL_AVATAR,
        storage_key='w_beta/avatars/4be1.jpg',
        content_type='image/jpeg',
        size_bytes=4096,
        checksum_sha256='3' * 64,
        status=FileAssetStatus.QUARANTINED,
        created_by_user_id=u_rafi.pk,
    )

    s_acme_cs = create_space(workspace=w_acme, name='Customer Stories')
    update_space_slug(space=s_acme_cs, new_slug='customer-stories-a8f31')
    s_acme_cs.logo_file = fa_2
    s_acme_cs.save(update_fields=['logo_file'])
    transition_space_status(space=s_acme_cs, new_status=SpaceStatus.ACTIVE)

    s_acme_wf = create_space(workspace=w_acme, name='Website Feedback')
    update_space_slug(space=s_acme_wf, new_slug='website-feedback-2c9d1')

    s_beta_cr = create_space(workspace=w_beta, name='Client Reviews')
    update_space_slug(space=s_beta_cr, new_slug='client-reviews-7b2e4')
    transition_space_status(space=s_beta_cr, new_status=SpaceStatus.ACTIVE)

    s_beta_ws = create_space(workspace=w_beta, name='Workshop Feedback')
    update_space_slug(space=s_beta_ws, new_slug='workshop-feedback-9f0c3')
    transition_space_status(space=s_beta_ws, new_status=SpaceStatus.ACTIVE)

    # 7.3 Form fields (Customer Stories)
    create_custom_form_field(
        space=s_acme_cs,
        field_key='q_result',
        label='Result',
        field_type=FormFieldType.LONG_TEXT,
    )
    create_custom_form_field(
        space=s_acme_cs,
        field_key='q_role',
        label='Role',
        field_type=FormFieldType.CHOICE,
        options={
            'choices': [
                {'key': 'founder', 'label': 'Founder'},
                {'key': 'marketer', 'label': 'Marketer'},
            ]
        },
    )

    # 7.4 & 7.5 Testimonials, answers, revisions
    d_dec2 = datetime(2026, 12, 2, 12, 0, tzinfo=UTC)
    d_dec3 = datetime(2026, 12, 3, 12, 0, tzinfo=UTC)
    d_dec4 = datetime(2026, 12, 4, 12, 0, tzinfo=UTC)
    d_dec5 = datetime(2026, 12, 5, 12, 0, tzinfo=UTC)

    t_acme_1 = submit_testimonial(
        space=s_acme_cs,
        contributor_name='Nadia Karim',
        contributor_email='nadia@example.com',
        content='We cut onboarding time by 40%.',
        rating=5,
        avatar_file=fa_1,
        consent_policy_version='v1',
        public_display_consent=True,
        custom_answers={
            'q_result': 'We cut onboarding time by 40%.',
            'q_role': 'founder',
        },
        submitted_at=d_dec2,
    )
    t_acme_1.is_favorite = True
    t_acme_1.is_wall_of_love = True
    t_acme_1.save(update_fields=['is_favorite', 'is_wall_of_love'])
    moderate_testimonial(
        testimonial=t_acme_1,
        target_status=TestimonialStatus.PUBLISHED,
        edited_by_user_id=u_amina.pk,
    )

    t_acme_2 = submit_testimonial(
        space=s_acme_cs,
        contributor_name='Omar Hossain',
        contributor_email='omar@example.com',
        content='Support replies in minutes now.',
        rating=4,
        consent_policy_version='v1',
        public_display_consent=True,
        custom_answers={'q_result': 'Support replies in minutes now.'},
        submitted_at=d_dec2,
    )
    moderate_testimonial(
        testimonial=t_acme_2,
        target_status=TestimonialStatus.PUBLISHED,
        edited_by_user_id=u_amina.pk,
    )
    edit_testimonial(
        testimonial=t_acme_2,
        edited_by_user_id=u_amina.pk,
        change_type=RevisionChangeType.CONTENT,
        is_material=False,
        note='Typo fix',
        content='Support replies in minutes now!',
    )
    edit_testimonial(
        testimonial=t_acme_2,
        edited_by_user_id=u_amina.pk,
        change_type=RevisionChangeType.ATTRIBUTION,
        is_material=True,
        note='Added job title',
        job_title='COO',
    )
    assert t_acme_2.status == TestimonialStatus.PENDING
    assert t_acme_2.consent_renewal_required is True

    t_acme_3 = submit_testimonial(
        space=s_acme_cs,
        contributor_name='Sana Chowdhury',
        contributor_email='sana@example.com',
        content='Helpful.',
        consent_policy_version='v1',
        public_display_consent=True,
        submitted_at=d_dec3,
    )
    moderate_testimonial(testimonial=t_acme_3, target_status=TestimonialStatus.HIDDEN)

    t_acme_4 = submit_testimonial(
        space=s_acme_cs,
        contributor_name='Imran Ali',
        contributor_email='imran@example.com',
        content='Internal praise.',
        rating=5,
        consent_policy_version='v1',
        public_display_consent=False,
        submitted_at=d_dec3,
    )
    t_acme_4.is_favorite = True
    t_acme_4.save(update_fields=['is_favorite'])

    t_acme_5 = submit_testimonial(
        space=s_acme_cs,
        contributor_name='Priya Das',
        contributor_email='priya@example.com',
        content='Transformed our workflow.',
        rating=5,
        consent_policy_version='v1',
        public_display_consent=True,
        submitted_at=d_dec4,
    )
    t_acme_5.is_wall_of_love = True
    t_acme_5.save(update_fields=['is_wall_of_love'])
    moderate_testimonial(testimonial=t_acme_5, target_status=TestimonialStatus.PUBLISHED)

    # Website Feedback (DRAFT) seed testimonials (t_acme_6..8)
    for name, email, rating, consent, dt in [
        ('Tanvir Ahmed', 'tanvir@example.com', 4, True, d_dec2),
        ('Meghna Roy', 'meghna@example.com', 5, True, d_dec3),
        ('Farhan Kabir', 'farhan@example.com', None, False, d_dec3),
    ]:
        Testimonial.objects.create(
            space=s_acme_wf,
            contributor_name=name,
            contributor_email=email,
            content=f'Feedback from {name}',
            rating=rating,
            consent_policy_version='v1',
            public_display_consent=consent,
            public_display_consent_at=dt if consent else None,
            consented_content_hash='f' * 64 if consent else None,
            submitted_at=dt,
        )

    # Beta Client Reviews (t_beta_1..5)
    t_beta_1 = submit_testimonial(
        space=s_beta_cr,
        contributor_name='Nadia Karim',
        contributor_email='nadia@example.com',
        content='Beta works great too.',
        rating=5,
        avatar_file=fa_3,
        consent_policy_version='v1',
        public_display_consent=True,
        submitted_at=d_dec4,
    )
    t_beta_1.is_favorite = True
    t_beta_1.is_wall_of_love = True
    t_beta_1.save(update_fields=['is_favorite', 'is_wall_of_love'])
    moderate_testimonial(testimonial=t_beta_1, target_status=TestimonialStatus.PUBLISHED)

    t_beta_2 = submit_testimonial(
        space=s_beta_cr,
        contributor_name='Rashed Khan',
        contributor_email='rashed@example.com',
        content='Reliable.',
        rating=4,
        consent_policy_version='v1',
        public_display_consent=True,
        submitted_at=d_dec4,
    )
    moderate_testimonial(testimonial=t_beta_2, target_status=TestimonialStatus.PUBLISHED)

    submit_testimonial(
        space=s_beta_cr,
        contributor_name='Lina Haque',
        contributor_email='lina@example.com',
        content='Pending review.',
        rating=5,
        consent_policy_version='v1',
        public_display_consent=True,
        submitted_at=d_dec5,
    )

    t_beta_4 = submit_testimonial(
        space=s_beta_cr,
        contributor_name='Mahir Chowdhury',
        contributor_email='mahir@example.com',
        content='Love it.',
        rating=5,
        consent_policy_version='v1',
        public_display_consent=True,
        submitted_at=d_dec5,
    )
    t_beta_4.is_wall_of_love = True
    t_beta_4.save(update_fields=['is_wall_of_love'])
    moderate_testimonial(testimonial=t_beta_4, target_status=TestimonialStatus.PUBLISHED)

    t_beta_5 = submit_testimonial(
        space=s_beta_cr,
        contributor_name='Nusrat Jahan',
        contributor_email='nusrat@example.com',
        content='Hidden.',
        consent_policy_version='v1',
        public_display_consent=True,
        submitted_at=d_dec5,
    )
    moderate_testimonial(testimonial=t_beta_5, target_status=TestimonialStatus.HIDDEN)

    # Beta Workshop Feedback (ACTIVE -> PAUSED after submission)
    t_beta_6 = submit_testimonial(
        space=s_beta_ws,
        contributor_name='Sabrina Islam',
        contributor_email='sabrina@example.com',
        content='Great workshop.',
        rating=5,
        consent_policy_version='v1',
        public_display_consent=True,
        submitted_at=d_dec4,
    )
    moderate_testimonial(testimonial=t_beta_6, target_status=TestimonialStatus.PUBLISHED)

    t_beta_7 = submit_testimonial(
        space=s_beta_ws,
        contributor_name='Arif Mahmud',
        contributor_email='arif@example.com',
        content='Very practical.',
        rating=4,
        consent_policy_version='v1',
        public_display_consent=True,
        submitted_at=d_dec4,
    )
    moderate_testimonial(testimonial=t_beta_7, target_status=TestimonialStatus.PUBLISHED)
    transition_space_status(space=s_beta_ws, new_status=SpaceStatus.PAUSED)

    assert Testimonial.objects.count() == 15

    # 7.6 Widgets
    w_acme_home = create_widget(
        workspace=w_acme,
        name='Homepage grid',
        source_mode=WidgetSourceMode.SPACES,
        config={'showAvatar': True},
    )
    set_widget_spaces(widget=w_acme_home, spaces=[s_acme_cs])

    w_acme_pricing = create_widget(
        workspace=w_acme,
        name='Pricing carousel',
        source_mode=WidgetSourceMode.CURATED,
    )
    set_widget_testimonials(widget=w_acme_pricing, ordered_testimonials=[t_acme_1, t_acme_5])

    w_beta_wall = create_widget(
        workspace=w_beta,
        name='Client wall',
        source_mode=WidgetSourceMode.SPACES,
        is_active=False,
    )
    set_widget_spaces(widget=w_beta_wall, spaces=[s_beta_cr, s_beta_ws])

    assert set(eligible_testimonials_for_widget(w_acme_home).values_list('id', flat=True)) == {
        t_acme_1.pk,
        t_acme_5.pk,
    }
    assert list(eligible_testimonials_for_widget(w_acme_pricing).values_list('id', flat=True)) == [
        t_acme_1.pk,
        t_acme_5.pk,
    ]
    assert serialize_public_widget_payload(w_beta_wall) is None
    w_beta_wall.is_active = True
    w_beta_wall.save(update_fields=['is_active'])
    assert set(eligible_testimonials_for_widget(w_beta_wall).values_list('id', flat=True)) == {
        t_beta_1.pk,
        t_beta_2.pk,
        t_beta_4.pk,
        t_beta_6.pk,
        t_beta_7.pk,
    }

    # 7.7 Events, outbox, audit, stats
    StripeWebhookEvent.objects.create(
        provider_event_id='evt_1PqWalkthrough',
        event_type='checkout.session.completed',
        status=WebhookEventStatus.PROCESSED,
        payload={'id': 'evt_1PqWalkthrough'},
    )
    eo = enqueue_email(
        workspace=w_acme,
        user=u_amina,
        template_code='testimonial_received',
        to_email=u_amina.email,
    )
    assert eo.status == EmailOutboxStatus.PENDING
    record_audit_event(
        workspace=w_acme,
        actor_user_id=u_amina.pk,
        actor_type=AuditActorType.USER,
        action='testimonial.published',
        entity_type='testimonial',
        entity_id=t_acme_1.pk,
    )
    assert AuditLog.objects.filter(workspace=w_acme, action='testimonial.published').exists()

    recompute_space_daily_stats(
        target_dates=[date(2026, 12, 2), date(2026, 12, 3), date(2026, 12, 4)],
        space_id=s_acme_cs.pk,
    )
    stat_d2 = SpaceDailyStat.objects.get(space=s_acme_cs, stat_date=date(2026, 12, 2))
    stat_d3 = SpaceDailyStat.objects.get(space=s_acme_cs, stat_date=date(2026, 12, 3))
    stat_d4 = SpaceDailyStat.objects.get(space=s_acme_cs, stat_date=date(2026, 12, 4))
    assert (stat_d2.submissions, stat_d2.rating_sum, stat_d2.rating_count) == (2, 9, 2)
    assert (stat_d3.submissions, stat_d3.rating_sum, stat_d3.rating_count) == (2, 5, 1)
    assert (stat_d4.submissions, stat_d4.rating_sum, stat_d4.rating_count) == (1, 5, 1)

    # Cross-tenant 404 isolation across all tenant-owned models
    with pytest.raises(Http404):
        get_workspace_for_user_or_404(user=u_amina, workspace_id=w_beta.pk)
    with pytest.raises(Http404):
        get_tenant_object_or_404(Space, user=u_amina, pk=s_beta_cr.pk)
    with pytest.raises(Http404):
        get_tenant_object_or_404(
            Testimonial, user=u_amina, workspace_field='space__workspace', pk=t_beta_1.pk
        )
    with pytest.raises(Http404):
        get_tenant_object_or_404(Widget, user=u_amina, pk=w_beta_wall.pk)
    with pytest.raises(Http404):
        get_tenant_object_or_404(FileAsset, user=u_amina, pk=fa_3.pk)
