from datetime import timedelta

from django.db import models
from django.db.models import Q
from django.utils import timezone

from core.models import AppendOnlyModel, SoftDeleteMixin, TimestampedModel
from core.validators import normalize_email, reject_html


class TestimonialStatus(models.TextChoices):
    PENDING = 'PENDING', 'Pending'
    PUBLISHED = 'PUBLISHED', 'Published'
    HIDDEN = 'HIDDEN', 'Hidden'


class RevisionChangeType(models.TextChoices):
    SUBMISSION = 'SUBMISSION', 'Submission'
    CONTENT = 'CONTENT', 'Content'
    ATTRIBUTION = 'ATTRIBUTION', 'Attribution'
    MODERATION = 'MODERATION', 'Moderation'
    CONSENT = 'CONSENT', 'Consent'


class Testimonial(SoftDeleteMixin, TimestampedModel):
    """Submitted testimonial with consent, moderation, and abuse metadata per data-model §5.10."""

    space = models.ForeignKey(
        'spaces.Space',
        on_delete=models.PROTECT,
        related_name='testimonials',
    )
    contributor_name = models.CharField(max_length=120)
    contributor_email = models.EmailField(max_length=254)
    contributor_email_normalized = models.EmailField(max_length=254)
    company_name = models.CharField(max_length=120, null=True, blank=True)  # noqa: DJ001
    job_title = models.CharField(max_length=120, null=True, blank=True)  # noqa: DJ001
    website_url = models.URLField(max_length=500, null=True, blank=True)  # noqa: DJ001
    social_url = models.URLField(max_length=500, null=True, blank=True)  # noqa: DJ001
    avatar_file = models.ForeignKey(
        'files.FileAsset',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='avatar_testimonials',
    )
    content = models.TextField()
    rating = models.SmallIntegerField(null=True, blank=True)
    public_display_consent = models.BooleanField(default=False)
    public_display_consent_at = models.DateTimeField(null=True, blank=True)
    social_sharing_consent = models.BooleanField(default=False)
    social_sharing_consent_at = models.DateTimeField(null=True, blank=True)
    consent_policy_version = models.CharField(max_length=32)
    consented_content_hash = models.CharField(  # noqa: DJ001
        max_length=64, null=True, blank=True
    )
    consent_renewal_required = models.BooleanField(default=False)
    status = models.CharField(
        max_length=16,
        choices=TestimonialStatus.choices,
        default=TestimonialStatus.PENDING,
    )
    is_favorite = models.BooleanField(default=False)
    is_wall_of_love = models.BooleanField(default=False)
    submitted_ip_hash = models.CharField(  # noqa: DJ001
        max_length=64, null=True, blank=True
    )
    submitted_user_agent = models.CharField(  # noqa: DJ001
        max_length=255, null=True, blank=True
    )
    abuse_data_expires_at = models.DateTimeField(null=True, blank=True)
    published_at = models.DateTimeField(null=True, blank=True)
    submitted_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = 'testimonial'
        constraints = [
            models.CheckConstraint(
                condition=Q(status__in=TestimonialStatus.values),
                name='ck_testimonial_status',
            ),
            models.CheckConstraint(
                condition=~Q(status=TestimonialStatus.PUBLISHED) | Q(public_display_consent=True),
                name='ck_testimonial_pub_requires_consent',
            ),
            models.CheckConstraint(
                condition=Q(public_display_consent=False)
                | Q(public_display_consent_at__isnull=False),
                name='ck_testimonial_pub_consent_at',
            ),
            models.CheckConstraint(
                condition=Q(social_sharing_consent=False)
                | Q(social_sharing_consent_at__isnull=False),
                name='ck_testimonial_soc_consent_at',
            ),
            models.CheckConstraint(
                condition=Q(public_display_consent=False)
                | Q(consented_content_hash__isnull=False),
                name='ck_testimonial_consent_hash',
            ),
        ]
        indexes = [
            models.Index(fields=['space', '-submitted_at'], name='test_space_sub_idx'),
            models.Index(
                fields=['space', 'status', '-submitted_at'],
                name='test_space_status_sub_idx',
            ),
            models.Index(
                fields=['space', 'is_favorite', '-submitted_at'],
                name='test_space_fav_sub_idx',
            ),
            models.Index(
                fields=['space', 'is_wall_of_love', '-submitted_at'],
                name='test_space_wol_sub_idx',
            ),
            models.Index(
                fields=['space', 'contributor_email_normalized'],
                name='test_space_email_idx',
            ),
            models.Index(
                fields=[
                    'space',
                    'status',
                    'public_display_consent',
                    'consent_renewal_required',
                ],
                name='test_widget_elig_idx',
            ),
            models.Index(fields=['deleted_at'], name='test_deleted_at_idx'),
        ]

    def clean(self):
        super().clean()
        reject_html(self.content, 'content')

    def save(self, *args, **kwargs):
        display_email, normalized_email = normalize_email(self.contributor_email)
        self.contributor_email = display_email
        self.contributor_email_normalized = normalized_email
        if self._state.adding and self.abuse_data_expires_at is None:
            base_time = self.submitted_at or timezone.now()
            self.abuse_data_expires_at = base_time + timedelta(days=90)
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f'{self.contributor_name} ({self.status})'


class TestimonialAnswer(TimestampedModel):
    """Custom form field answer for a Testimonial per data-model §5.11."""

    testimonial = models.ForeignKey(
        Testimonial,
        on_delete=models.CASCADE,
        related_name='answers',
    )
    field = models.ForeignKey(
        'spaces.SpaceFormField',
        on_delete=models.PROTECT,
        related_name='answers',
    )
    value_text = models.TextField()

    class Meta:
        db_table = 'testimonial_answer'
        constraints = [
            models.UniqueConstraint(
                fields=['testimonial', 'field'],
                name='uq_ta_testimonial_field',
            ),
        ]

    def __str__(self) -> str:
        return f'{self.testimonial_id}:{self.field_id}'


class TestimonialRevision(AppendOnlyModel):
    """Append-only edit/moderation/consent revision history per data-model §5.12."""

    testimonial = models.ForeignKey(
        Testimonial,
        on_delete=models.CASCADE,
        related_name='revisions',
    )
    revision_number = models.IntegerField()
    snapshot = models.JSONField()
    change_type = models.CharField(max_length=16, choices=RevisionChangeType.choices)
    is_material = models.BooleanField(default=False)
    edited_by_user_id = models.UUIDField(null=True, blank=True)
    note = models.CharField(max_length=240, null=True, blank=True)  # noqa: DJ001
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = 'testimonial_revision'
        constraints = [
            models.UniqueConstraint(
                fields=['testimonial', 'revision_number'],
                name='uq_tr_testimonial_rev',
            ),
            models.CheckConstraint(
                condition=Q(change_type__in=RevisionChangeType.values),
                name='ck_tr_change_type',
            ),
        ]
        indexes = [
            models.Index(
                fields=['testimonial', '-revision_number'],
                name='tr_testimonial_rev_desc_idx',
            ),
            models.Index(fields=['edited_by_user_id'], name='tr_edited_by_idx'),
        ]

    def __str__(self) -> str:
        return f'{self.testimonial_id} rev {self.revision_number} ({self.change_type})'
