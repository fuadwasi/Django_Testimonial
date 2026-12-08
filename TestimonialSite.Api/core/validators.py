import re

from django.core.exceptions import ValidationError

HTML_TAG_RE = re.compile(r'<\s*/?\s*[a-zA-Z!/?][^>]*>')
SLUG_FORMAT_RE = re.compile(r'^[a-z0-9](?:[a-z0-9-]{0,78}[a-z0-9])?$')
SPACE_PUBLIC_SLUG_RE = re.compile(r'^[a-z0-9](?:[a-z0-9-]{1,78}[a-z0-9])$')


def normalize_email(email: str) -> tuple[str, str]:
    """Return (trimmed_display_email, lowercased_normalized_email)."""
    trimmed = (email or '').strip()
    return trimmed, trimmed.lower()


def normalize_slug(slug: str) -> str:
    """Return a trimmed, lowercased slug."""
    return (slug or '').strip().lower()


def validate_workspace_slug(slug: str) -> str:
    """Validate lowercase URL-safe workspace slug format."""
    normalized = normalize_slug(slug)
    if not SLUG_FORMAT_RE.match(normalized):
        raise ValidationError(
            'Slug must be 1-80 characters of lowercase letters, digits, or hyphens, '
            'with no leading or trailing hyphen.'
        )
    return normalized


def validate_space_public_slug(slug: str) -> str:
    """Validate space public_slug per data-model §5.8 (3-80 chars, no leading/trailing hyphen)."""
    normalized = normalize_slug(slug)
    if not SPACE_PUBLIC_SLUG_RE.match(normalized):
        raise ValidationError(
            'Public slug must be 3-80 characters of lowercase letters, digits, or hyphens, '
            'with no leading or trailing hyphen.'
        )
    return normalized


def reject_html(value: str, field_name: str = 'content') -> str:
    """Reject raw HTML or script tags in plain-text fields."""
    if value is None:
        return value
    if HTML_TAG_RE.search(value):
        raise ValidationError({field_name: 'HTML tags are not permitted in plain-text fields.'})
    return value
