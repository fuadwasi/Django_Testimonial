import re
import secrets
import string

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from billing.services import check_space_quota
from core.validators import normalize_slug, validate_space_public_slug
from workspaces.services import RESERVED_WORKSPACE_SLUGS

from .models import FormFieldType, Space, SpaceFormField, SpaceStatus

_SLUG_CLEAN_RE = re.compile(r'[^a-z0-9]+')
_RANDOM_ALPHABET = string.ascii_lowercase + string.digits

LOCKED_REQUIRED_SYSTEM_KEYS = frozenset({'full_name', 'email', 'content'})

SYSTEM_FORM_FIELDS = (
    {
        'field_key': 'full_name',
        'system_key': 'full_name',
        'label': 'Full name',
        'field_type': FormFieldType.TEXT,
        'is_required': True,
        'is_enabled': True,
        'sort_order': 10,
        'options': None,
    },
    {
        'field_key': 'email',
        'system_key': 'email',
        'label': 'Email',
        'field_type': FormFieldType.EMAIL,
        'is_required': True,
        'is_enabled': True,
        'sort_order': 20,
        'options': None,
    },
    {
        'field_key': 'content',
        'system_key': 'content',
        'label': 'Your testimonial',
        'field_type': FormFieldType.LONG_TEXT,
        'is_required': True,
        'is_enabled': True,
        'sort_order': 30,
        'options': None,
    },
    {
        'field_key': 'company',
        'system_key': 'company',
        'label': 'Company',
        'field_type': FormFieldType.TEXT,
        'is_required': False,
        'is_enabled': False,
        'sort_order': 40,
        'options': None,
    },
    {
        'field_key': 'job_title',
        'system_key': 'job_title',
        'label': 'Job title',
        'field_type': FormFieldType.TEXT,
        'is_required': False,
        'is_enabled': False,
        'sort_order': 50,
        'options': None,
    },
    {
        'field_key': 'website',
        'system_key': 'website',
        'label': 'Website',
        'field_type': FormFieldType.URL,
        'is_required': False,
        'is_enabled': False,
        'sort_order': 60,
        'options': None,
    },
    {
        'field_key': 'social_url',
        'system_key': 'social_url',
        'label': 'Social profile URL',
        'field_type': FormFieldType.URL,
        'is_required': False,
        'is_enabled': False,
        'sort_order': 70,
        'options': None,
    },
    {
        'field_key': 'photo',
        'system_key': 'photo',
        'label': 'Photo',
        'field_type': FormFieldType.PHOTO,
        'is_required': False,
        'is_enabled': False,
        'sort_order': 80,
        'options': None,
    },
    {
        'field_key': 'rating',
        'system_key': 'rating',
        'label': 'Rating',
        'field_type': FormFieldType.RATING,
        'is_required': False,
        'is_enabled': False,
        'sort_order': 90,
        'options': {'min': 1, 'max': 5},
    },
)

ALLOWED_SPACE_TRANSITIONS = {
    SpaceStatus.DRAFT: {SpaceStatus.ACTIVE, SpaceStatus.ARCHIVED},
    SpaceStatus.ACTIVE: {SpaceStatus.PAUSED, SpaceStatus.ARCHIVED},
    SpaceStatus.PAUSED: {SpaceStatus.ACTIVE, SpaceStatus.ARCHIVED},
    SpaceStatus.ARCHIVED: set(),
}


def validate_space_slug_available(slug: str, exclude_space_id=None) -> str:
    """Validate format, reserved names, and global uniqueness across all_objects."""
    normalized = validate_space_public_slug(slug)
    if normalized in RESERVED_WORKSPACE_SLUGS:
        raise ValidationError({'public_slug': f"The slug '{normalized}' is reserved."})
    qs = Space.all_objects.filter(public_slug=normalized)
    if exclude_space_id is not None:
        qs = qs.exclude(pk=exclude_space_id)
    if qs.exists():
        raise ValidationError({'public_slug': 'A space with this public slug already exists.'})
    return normalized


def derive_space_public_slug(name: str) -> str:
    """Generate `<name>-<5 random chars>` lowercase global-unique public slug."""
    base = _SLUG_CLEAN_RE.sub('-', normalize_slug(name)).strip('-')[:74]
    if not base:
        base = 'space'
    while True:
        suffix = ''.join(secrets.choice(_RANDOM_ALPHABET) for _ in range(5))
        candidate = f'{base}-{suffix}'
        if (
            candidate not in RESERVED_WORKSPACE_SLUGS
            and len(candidate) >= 3
            and not Space.all_objects.filter(public_slug=candidate).exists()
        ):
            return candidate


def validate_field_options(field_type: str, options: dict | None) -> dict | None:
    """Validate SpaceFormField.options JSON shape for RATING and CHOICE fields."""
    if field_type == FormFieldType.RATING:
        if options is None:
            return {'min': 1, 'max': 5}
        if not isinstance(options, dict):
            raise ValidationError({'options': 'RATING options must be an object.'})
        min_val = options.get('min')
        max_val = options.get('max')
        if (
            not isinstance(min_val, int)
            or not isinstance(max_val, int)
            or isinstance(min_val, bool)
            or isinstance(max_val, bool)
            or min_val >= max_val
        ):
            raise ValidationError({'options': 'RATING options require integer min < max.'})
        return {'min': min_val, 'max': max_val}

    if field_type == FormFieldType.CHOICE:
        if not isinstance(options, dict) or not isinstance(options.get('choices'), list):
            raise ValidationError({'options': 'CHOICE options must include a choices list.'})
        choices = options['choices']
        if not choices:
            raise ValidationError({'options': 'CHOICE options must have at least one choice.'})
        seen_keys = set()
        for item in choices:
            if (
                not isinstance(item, dict)
                or not isinstance(item.get('key'), str)
                or not item['key'].strip()
                or not isinstance(item.get('label'), str)
                or not item['label'].strip()
            ):
                raise ValidationError(
                    {'options': 'Each choice must have non-empty string key and label.'}
                )
            if item['key'] in seen_keys:
                raise ValidationError({'options': f"Duplicate choice key '{item['key']}'."})
            seen_keys.add(item['key'])
        return options

    return options


@transaction.atomic
def create_space(
    *,
    workspace,
    name: str,
    title: str | None = None,
    public_slug: str | None = None,
    subtitle: str | None = None,
    description: str | None = None,
    confirmation_message: str | None = None,
    theme_config: dict | None = None,
) -> Space:
    """Create a DRAFT space (enforcing plan quota) and seed its nine system form fields."""
    check_space_quota(workspace.pk, lock=True)

    resolved_slug = (
        validate_space_slug_available(public_slug)
        if public_slug is not None
        else derive_space_public_slug(name)
    )
    space = Space.objects.create(
        workspace=workspace,
        name=name.strip(),
        title=(title or name).strip(),
        subtitle=subtitle,
        description=description,
        confirmation_message=confirmation_message,
        public_slug=resolved_slug,
        status=SpaceStatus.DRAFT,
        theme_config=theme_config if theme_config is not None else {},
    )
    SpaceFormField.objects.bulk_create(
        [SpaceFormField(space=space, **spec) for spec in SYSTEM_FORM_FIELDS]
    )
    return space


@transaction.atomic
def update_space_slug(*, space: Space, new_slug: str) -> Space:
    """Rename a space's public_slug only while in DRAFT and before slug_frozen_at is set."""
    if space.status != SpaceStatus.DRAFT or space.slug_frozen_at is not None:
        raise ValidationError({'public_slug': 'Public slug is frozen and cannot be changed.'})
    space.public_slug = validate_space_slug_available(new_slug, exclude_space_id=space.pk)
    space.save(update_fields=['public_slug', 'updated_at'])
    return space


@transaction.atomic
def transition_space_status(*, space: Space, new_status: str) -> Space:
    """Transition a space across lifecycle statuses, freezing public_slug on first activation."""
    if new_status == space.status:
        return space
    allowed = ALLOWED_SPACE_TRANSITIONS.get(space.status, set())
    if new_status not in allowed:
        raise ValidationError(
            {'status': f'Cannot transition space from {space.status} to {new_status}.'}
        )

    update_fields = ['status', 'updated_at']
    space.status = new_status
    if new_status == SpaceStatus.ACTIVE and space.slug_frozen_at is None:
        space.slug_frozen_at = timezone.now()
        update_fields.append('slug_frozen_at')

    space.save(update_fields=update_fields)
    return space


@transaction.atomic
def restore_space(*, space: Space) -> Space:
    """Restore a soft-deleted space after re-checking workspace plan quota."""
    if space.deleted_at is None:
        return space
    check_space_quota(space.workspace_id, lock=True)
    space.restore()
    return space


def update_space_form_field(
    *,
    field: SpaceFormField,
    label: str | None = None,
    is_required: bool | None = None,
    is_enabled: bool | None = None,
    options: dict | None = None,
    sort_order: int | None = None,
) -> SpaceFormField:
    """Update a form field while protecting locked required system fields."""
    if field.system_key in LOCKED_REQUIRED_SYSTEM_KEYS:
        if is_enabled is False:
            raise ValidationError(
                {'is_enabled': f"System field '{field.system_key}' cannot be disabled."}
            )
        if is_required is False:
            raise ValidationError(
                {'is_required': f"System field '{field.system_key}' must remain required."}
            )

    if label is not None:
        field.label = label
    if is_required is not None:
        field.is_required = is_required
    if is_enabled is not None:
        field.is_enabled = is_enabled
    if sort_order is not None:
        field.sort_order = sort_order
    if options is not None:
        field.options = validate_field_options(field.field_type, options)

    field.save()
    return field


def create_custom_form_field(
    *,
    space: Space,
    field_key: str,
    label: str,
    field_type: str,
    is_required: bool = False,
    is_enabled: bool = True,
    sort_order: int = 100,
    options: dict | None = None,
) -> SpaceFormField:
    """Create a custom (system_key=None) form field on a space with validated options."""
    validated_options = validate_field_options(field_type, options)
    return SpaceFormField.objects.create(
        space=space,
        field_key=field_key.strip(),
        system_key=None,
        label=label.strip(),
        field_type=field_type,
        is_required=is_required,
        is_enabled=is_enabled,
        sort_order=sort_order,
        options=validated_options,
    )
