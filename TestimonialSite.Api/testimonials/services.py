import hashlib
import hmac
import json
from datetime import timedelta

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Max
from django.utils import timezone

from billing.services import check_testimonial_quota
from core.validators import reject_html
from spaces.models import FormFieldType, Space, SpaceFormField, SpaceStatus

from .models import (
    RevisionChangeType,
    Testimonial,
    TestimonialAnswer,
    TestimonialRevision,
    TestimonialStatus,
)


def compute_consented_content_hash(
    *,
    content: str,
    contributor_name: str,
    company_name: str | None = None,
    job_title: str | None = None,
    rating: int | None = None,
) -> str:
    """Return canonical SHA-256 hex digest of content + attribution at consent time."""
    payload = {
        'content': content,
        'contributor_name': contributor_name,
        'company_name': company_name,
        'job_title': job_title,
        'rating': rating,
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(',', ':')).encode('utf-8')
    return hashlib.sha256(encoded).hexdigest()


def compute_ip_hmac(raw_ip: str | None) -> str | None:
    """Hash raw client IP with HMAC-SHA256 so raw IPs are never persisted."""
    if not raw_ip:
        return None
    secret = getattr(settings, 'ABUSE_IP_HMAC_SECRET', settings.SECRET_KEY).encode('utf-8')
    return hmac.new(secret, raw_ip.strip().encode('utf-8'), hashlib.sha256).hexdigest()


def build_revision_snapshot(testimonial: Testimonial) -> dict:
    """Return the validated snapshot shape defined in data-model §5.12."""
    return {
        'content': testimonial.content,
        'contributor_name': testimonial.contributor_name,
        'company_name': testimonial.company_name,
        'job_title': testimonial.job_title,
        'rating': testimonial.rating,
    }


def _validate_rating(space: Space, rating: int | None) -> None:
    if rating is None:
        return
    rating_field = space.form_fields.filter(system_key='rating').first()
    options = (rating_field.options if rating_field and rating_field.options else None) or {
        'min': 1,
        'max': 5,
    }
    min_val = options.get('min', 1)
    max_val = options.get('max', 5)
    if (
        not isinstance(rating, int)
        or isinstance(rating, bool)
        or not (min_val <= rating <= max_val)
    ):
        raise ValidationError(
            {'rating': f'Rating must be an integer between {min_val} and {max_val}.'}
        )


def _next_revision_number(testimonial: Testimonial) -> int:
    current = (
        TestimonialRevision.objects.filter(testimonial=testimonial).aggregate(
            max_rev=Max('revision_number')
        )['max_rev']
        or 0
    )
    return current + 1


@transaction.atomic
def submit_testimonial(
    *,
    space: Space,
    contributor_name: str,
    contributor_email: str,
    content: str,
    consent_policy_version: str,
    public_display_consent: bool,
    social_sharing_consent: bool = False,
    company_name: str | None = None,
    job_title: str | None = None,
    website_url: str | None = None,
    social_url: str | None = None,
    avatar_file=None,
    rating: int | None = None,
    custom_answers: dict[str, str] | None = None,
    raw_ip: str | None = None,
    user_agent: str | None = None,
    submitted_at=None,
) -> Testimonial:
    """Submit a testimonial into an ACTIVE space, enforcing quota, field validation, and consent."""
    if space.deleted_at is not None or space.status != SpaceStatus.ACTIVE:
        raise ValidationError({'space': 'This space is not currently accepting submissions.'})

    check_testimonial_quota(space.pk, lock=True)

    reject_html(content, 'content')
    reject_html(contributor_name, 'contributor_name')
    reject_html(company_name, 'company_name')
    reject_html(job_title, 'job_title')
    _validate_rating(space, rating)

    custom_fields = {
        f.field_key: f
        for f in SpaceFormField.objects.filter(
            space=space, system_key__isnull=True, is_enabled=True
        )
    }
    provided_answers = custom_answers or {}
    for key in provided_answers:
        if key not in custom_fields:
            raise ValidationError({'custom_answers': f"Unknown or disabled field '{key}'."})

    validated_answer_rows = []
    for field_key, field in custom_fields.items():
        val = provided_answers.get(field_key)
        if val is None or str(val).strip() == '':
            if field.is_required:
                raise ValidationError(
                    {'custom_answers': f"Field '{field_key}' is required."}
                )
            continue
        val_str = str(val).strip()
        reject_html(val_str, field_key)
        if field.field_type == FormFieldType.CHOICE:
            allowed_keys = {c['key'] for c in (field.options or {}).get('choices', [])}
            if val_str not in allowed_keys:
                raise ValidationError(
                    {'custom_answers': f"Invalid choice key '{val_str}' for '{field_key}'."}
                )
        validated_answer_rows.append((field, val_str))

    now = submitted_at or timezone.now()
    pub_consent_at = now if public_display_consent else None
    soc_consent_at = now if social_sharing_consent else None
    consent_hash = (
        compute_consented_content_hash(
            content=content,
            contributor_name=contributor_name.strip(),
            company_name=company_name.strip() if company_name else None,
            job_title=job_title.strip() if job_title else None,
            rating=rating,
        )
        if public_display_consent
        else None
    )

    testimonial = Testimonial.objects.create(
        space=space,
        contributor_name=contributor_name.strip(),
        contributor_email=contributor_email,
        company_name=company_name.strip() if company_name else None,
        job_title=job_title.strip() if job_title else None,
        website_url=website_url,
        social_url=social_url,
        avatar_file=avatar_file,
        content=content.strip(),
        rating=rating,
        public_display_consent=public_display_consent,
        public_display_consent_at=pub_consent_at,
        social_sharing_consent=social_sharing_consent,
        social_sharing_consent_at=soc_consent_at,
        consent_policy_version=consent_policy_version,
        consented_content_hash=consent_hash,
        consent_renewal_required=False,
        status=TestimonialStatus.PENDING,
        submitted_ip_hash=compute_ip_hmac(raw_ip),
        submitted_user_agent=user_agent[:255] if user_agent else None,
        abuse_data_expires_at=now + timedelta(days=90),
        submitted_at=now,
    )

    if validated_answer_rows:
        TestimonialAnswer.objects.bulk_create(
            [
                TestimonialAnswer(testimonial=testimonial, field=field, value_text=value_text)
                for field, value_text in validated_answer_rows
            ]
        )

    TestimonialRevision.objects.create(
        testimonial=testimonial,
        revision_number=1,
        snapshot=build_revision_snapshot(testimonial),
        change_type=RevisionChangeType.SUBMISSION,
        is_material=False,
        edited_by_user_id=None,
        note='Original submission',
    )
    return testimonial


@transaction.atomic
def edit_testimonial(
    *,
    testimonial: Testimonial,
    edited_by_user_id,
    change_type: str,
    is_material: bool = False,
    note: str | None = None,
    **updates,
) -> Testimonial:
    """Apply a content or attribution edit, append a revision, and unpublish on material edits."""
    if change_type not in (RevisionChangeType.CONTENT, RevisionChangeType.ATTRIBUTION):
        raise ValidationError({'change_type': 'Edit change_type must be CONTENT or ATTRIBUTION.'})

    allowed_fields = {
        'content',
        'contributor_name',
        'company_name',
        'job_title',
        'website_url',
        'social_url',
        'rating',
    }
    unknown = set(updates.keys()) - allowed_fields
    if unknown:
        raise ValidationError(f'Unsupported update fields: {sorted(unknown)}')

    for text_field in ('content', 'contributor_name', 'company_name', 'job_title'):
        if text_field in updates:
            reject_html(updates[text_field], text_field)

    if 'rating' in updates:
        _validate_rating(testimonial.space, updates['rating'])

    for field_name, value in updates.items():
        setattr(testimonial, field_name, value)

    if is_material:
        testimonial.consent_renewal_required = True
        if testimonial.status == TestimonialStatus.PUBLISHED:
            testimonial.status = TestimonialStatus.PENDING

    testimonial.save()

    TestimonialRevision.objects.create(
        testimonial=testimonial,
        revision_number=_next_revision_number(testimonial),
        snapshot=build_revision_snapshot(testimonial),
        change_type=change_type,
        is_material=is_material,
        edited_by_user_id=edited_by_user_id,
        note=note,
    )
    return testimonial


@transaction.atomic
def moderate_testimonial(
    *,
    testimonial: Testimonial,
    target_status: str,
    edited_by_user_id=None,
    note: str | None = None,
) -> Testimonial:
    """Transition testimonial moderation status and record an append-only MODERATION revision."""
    if target_status not in TestimonialStatus.values:
        raise ValidationError({'status': f"Unsupported testimonial status '{target_status}'."})

    if target_status == TestimonialStatus.PUBLISHED:
        if not testimonial.public_display_consent:
            raise ValidationError(
                {'status': 'Cannot publish a testimonial without public display consent.'}
            )
        if testimonial.consent_renewal_required:
            raise ValidationError(
                {'status': 'Cannot publish while consent_renewal_required is true.'}
            )
        testimonial.published_at = timezone.now()

    testimonial.status = target_status
    testimonial.save()

    TestimonialRevision.objects.create(
        testimonial=testimonial,
        revision_number=_next_revision_number(testimonial),
        snapshot=build_revision_snapshot(testimonial),
        change_type=RevisionChangeType.MODERATION,
        is_material=False,
        edited_by_user_id=edited_by_user_id,
        note=note,
    )
    return testimonial


@transaction.atomic
def renew_testimonial_consent(
    *,
    testimonial: Testimonial,
    consent_policy_version: str,
    public_display_consent: bool = True,
    social_sharing_consent: bool | None = None,
    edited_by_user_id=None,
    note: str | None = None,
) -> Testimonial:
    """Record renewed contributor consent, refresh hash, and clear consent_renewal_required."""
    now = timezone.now()
    testimonial.public_display_consent = public_display_consent
    testimonial.consent_policy_version = consent_policy_version
    if public_display_consent:
        testimonial.public_display_consent_at = now
        testimonial.consented_content_hash = compute_consented_content_hash(
            content=testimonial.content,
            contributor_name=testimonial.contributor_name,
            company_name=testimonial.company_name,
            job_title=testimonial.job_title,
            rating=testimonial.rating,
        )
        testimonial.consent_renewal_required = False
    else:
        testimonial.public_display_consent_at = None
        testimonial.consented_content_hash = None
        if testimonial.status == TestimonialStatus.PUBLISHED:
            testimonial.status = TestimonialStatus.PENDING

    if social_sharing_consent is not None:
        testimonial.social_sharing_consent = social_sharing_consent
        testimonial.social_sharing_consent_at = now if social_sharing_consent else None

    testimonial.save()

    TestimonialRevision.objects.create(
        testimonial=testimonial,
        revision_number=_next_revision_number(testimonial),
        snapshot=build_revision_snapshot(testimonial),
        change_type=RevisionChangeType.CONSENT,
        is_material=False,
        edited_by_user_id=edited_by_user_id,
        note=note,
    )
    return testimonial


@transaction.atomic
def restore_testimonial(*, testimonial: Testimonial) -> Testimonial:
    """Restore a soft-deleted testimonial after re-checking space testimonial quota."""
    if testimonial.deleted_at is None:
        return testimonial
    check_testimonial_quota(testimonial.space_id, lock=True)
    testimonial.restore()
    return testimonial
