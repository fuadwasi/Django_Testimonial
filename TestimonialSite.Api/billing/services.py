from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from billing.models import (
    Plan,
    PlanCode,
    StripeWebhookEvent,
    Subscription,
    SubscriptionStatus,
    WebhookEventStatus,
)
from core.db import lock_subscription_for_workspace


class PlanLimitExceeded(ValidationError):
    """Raised when a workspace or space reaches its subscription plan limit."""

DEFAULT_PLANS = (
    {
        'code': PlanCode.FREE,
        'name': 'Free',
        'max_spaces': 3,
        'max_testimonials_per_space': 100,
        'is_active': True,
    },
    {
        'code': PlanCode.PRO,
        'name': 'Pro',
        'max_spaces': 25,
        'max_testimonials_per_space': 1000,
        'is_active': True,
    },
)


def seed_plans() -> list[Plan]:
    """Idempotently ensure FREE (3/100) and PRO (25/1000) plans exist."""
    plans = []
    for spec in DEFAULT_PLANS:
        plan, _ = Plan.objects.update_or_create(
            code=spec['code'],
            defaults={
                'name': spec['name'],
                'max_spaces': spec['max_spaces'],
                'max_testimonials_per_space': spec['max_testimonials_per_space'],
                'is_active': spec['is_active'],
            },
        )
        plans.append(plan)
    return plans


def ensure_free_subscription(workspace) -> Subscription:
    """Ensure a workspace has its initial active FREE subscription row."""
    existing = Subscription.objects.filter(workspace=workspace).first()
    if existing is not None:
        return existing

    free_plan = Plan.objects.filter(code=PlanCode.FREE).first()
    if free_plan is None:
        seed_plans()
        free_plan = Plan.objects.get(code=PlanCode.FREE)

    return Subscription.objects.create(
        workspace=workspace,
        plan=free_plan,
        plan_price=None,
        provider=None,
        provider_customer_id=None,
        provider_subscription_id=None,
        status=SubscriptionStatus.ACTIVE,
    )


def record_stripe_webhook_event(
    *,
    provider_event_id: str,
    event_type: str,
    payload: dict,
    api_version: str | None = None,
) -> tuple[StripeWebhookEvent | None, bool]:
    """
    Insert a StripeWebhookEvent idempotently.

    Returns (event, created). If provider_event_id already exists, returns (None, False).
    """
    try:
        with transaction.atomic():
            event = StripeWebhookEvent.objects.create(
                provider_event_id=provider_event_id,
                event_type=event_type,
                api_version=api_version,
                status=WebhookEventStatus.RECEIVED,
                payload=payload,
            )
            return event, True
    except IntegrityError:
        return None, False


def check_space_quota(workspace_id, *, lock: bool = True) -> Subscription:
    """
    Verify workspace has remaining space quota under its plan.

    Must be called inside transaction.atomic() when lock=True.
    """
    from spaces.models import Space

    subscription = (
        lock_subscription_for_workspace(workspace_id)
        if lock
        else Subscription.objects.select_related('plan').get(workspace_id=workspace_id)
    )
    active_spaces = Space.objects.filter(workspace_id=workspace_id).count()
    if active_spaces >= subscription.plan.max_spaces:
        raise PlanLimitExceeded(
            f'Space limit reached ({active_spaces}/{subscription.plan.max_spaces}) '
            f'for plan {subscription.plan.code}.'
        )
    return subscription


def check_testimonial_quota(space_id, *, lock: bool = True) -> Subscription:
    """
    Verify space has remaining testimonial quota under its workspace's plan.

    Must be called inside transaction.atomic() when lock=True.
    """
    from spaces.models import Space
    from testimonials.models import Testimonial

    workspace_id = Space.all_objects.values_list('workspace_id', flat=True).get(pk=space_id)
    subscription = (
        lock_subscription_for_workspace(workspace_id)
        if lock
        else Subscription.objects.select_related('plan').get(workspace_id=workspace_id)
    )
    active_testimonials = Testimonial.objects.filter(space_id=space_id).count()
    if active_testimonials >= subscription.plan.max_testimonials_per_space:
        raise PlanLimitExceeded(
            f'Testimonial limit reached '
            f'({active_testimonials}/{subscription.plan.max_testimonials_per_space}) '
            f'for plan {subscription.plan.code}.'
        )
    return subscription
