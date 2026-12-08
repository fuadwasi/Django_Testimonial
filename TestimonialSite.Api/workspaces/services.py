import re
import secrets
import string

from django.core.exceptions import ValidationError
from django.db import transaction
from django.http import Http404

from core.validators import normalize_slug, validate_workspace_slug

from .models import Workspace, WorkspaceMembership, WorkspaceRole

RESERVED_WORKSPACE_SLUGS = frozenset(
    {
        'api',
        'admin',
        'app',
        's',
        'widgets',
        'static',
        'media',
        'public',
        'health',
    }
)

_SLUG_CLEAN_RE = re.compile(r'[^a-z0-9]+')
_RANDOM_ALPHABET = string.ascii_lowercase + string.digits


def validate_workspace_slug_available(slug: str, exclude_workspace_id=None) -> str:
    """Normalize, validate format, reject reserved slugs, and check global uniqueness."""
    normalized = validate_workspace_slug(slug)
    if normalized in RESERVED_WORKSPACE_SLUGS:
        raise ValidationError({'slug': f"The slug '{normalized}' is reserved."})
    qs = Workspace.all_objects.filter(slug=normalized)
    if exclude_workspace_id is not None:
        qs = qs.exclude(pk=exclude_workspace_id)
    if qs.exists():
        raise ValidationError({'slug': 'A workspace with this slug already exists.'})
    return normalized


def derive_workspace_slug(seed_text: str) -> str:
    """Generate a unique non-reserved workspace slug from seed text."""
    base = _SLUG_CLEAN_RE.sub('-', normalize_slug(seed_text)).strip('-')[:60]
    if not base or base in RESERVED_WORKSPACE_SLUGS:
        base = 'workspace'
    candidate = base
    while (
        candidate in RESERVED_WORKSPACE_SLUGS
        or Workspace.all_objects.filter(slug=candidate).exists()
    ):
        suffix = ''.join(secrets.choice(_RANDOM_ALPHABET) for _ in range(5))
        candidate = f'{base[:74]}-{suffix}'
    return candidate


@transaction.atomic
def create_workspace(
    *,
    owner,
    name: str,
    slug: str | None = None,
    with_free_subscription: bool = False,
) -> tuple[Workspace, WorkspaceMembership]:
    """Create a workspace with exactly one OWNER membership (and optionally FREE subscription)."""
    resolved_slug = (
        validate_workspace_slug_available(slug)
        if slug is not None
        else derive_workspace_slug(name)
    )
    workspace = Workspace.objects.create(name=name.strip(), slug=resolved_slug)
    membership = WorkspaceMembership.objects.create(
        workspace=workspace,
        user=owner,
        role=WorkspaceRole.OWNER,
    )
    if with_free_subscription:
        from billing.services import ensure_free_subscription

        ensure_free_subscription(workspace)
    return workspace, membership


@transaction.atomic
def add_workspace_member(*, workspace: Workspace, user, role: str) -> WorkspaceMembership:
    """Add a member while enforcing the single-OWNER-per-workspace invariant."""
    if role == WorkspaceRole.OWNER:
        has_owner = WorkspaceMembership.objects.filter(
            workspace=workspace, role=WorkspaceRole.OWNER
        ).exists()
        if has_owner:
            raise ValidationError({'role': 'A workspace can have only one OWNER.'})
    return WorkspaceMembership.objects.create(workspace=workspace, user=user, role=role)


def get_workspace_for_user_or_404(*, user, workspace_id) -> Workspace:
    """Return an active workspace if the user is a member, else raise a non-revealing 404."""
    if not user or not getattr(user, 'is_authenticated', False):
        raise Http404('Workspace not found.')
    try:
        return Workspace.objects.get(
            pk=workspace_id,
            memberships__user=user,
        )
    except Workspace.DoesNotExist as exc:
        raise Http404('Workspace not found.') from exc


def get_tenant_object_or_404(
    model_or_queryset, *, user, workspace_field: str = 'workspace', **lookup
):
    """
    Fetch a tenant-owned entity scoped to the user's active workspaces, or raise Http404.

    Soft-deleted entities and cross-tenant IDs both yield a uniform 404.
    """
    if not user or not getattr(user, 'is_authenticated', False):
        raise Http404('Resource not found.')

    qs = (
        model_or_queryset.objects.all()
        if hasattr(model_or_queryset, 'objects')
        else model_or_queryset
    )
    filters = {
        f'{workspace_field}__memberships__user': user,
        f'{workspace_field}__deleted_at__isnull': True,
        **lookup,
    }
    try:
        return qs.get(**filters)
    except qs.model.DoesNotExist as exc:
        raise Http404('Resource not found.') from exc
