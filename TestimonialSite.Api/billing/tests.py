import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError

from billing.models import (
    BillingInterval,
    Plan,
    PlanCode,
    PlanPrice,
    StripeWebhookEvent,
    SubscriptionStatus,
)
from billing.services import ensure_free_subscription, record_stripe_webhook_event
from workspaces.services import create_workspace

User = get_user_model()


@pytest.mark.django_db
def test_seeded_plans_exist_and_seed_command_is_idempotent():
    free = Plan.objects.get(code=PlanCode.FREE)
    pro = Plan.objects.get(code=PlanCode.PRO)
    assert (free.max_spaces, free.max_testimonials_per_space) == (3, 100)
    assert (pro.max_spaces, pro.max_testimonials_per_space) == (25, 1000)

    call_command('seed_plans')
    assert Plan.objects.filter(code__in=[PlanCode.FREE, PlanCode.PRO]).count() == 2


@pytest.mark.django_db
def test_plan_and_price_check_constraints_and_protect_on_delete():
    with pytest.raises(IntegrityError), transaction.atomic():
        Plan.objects.create(code='BAD', name='Bad', max_spaces=0, max_testimonials_per_space=10)

    pro = Plan.objects.get(code=PlanCode.PRO)
    with pytest.raises(IntegrityError), transaction.atomic():
        PlanPrice.objects.create(
            plan=pro,
            currency='usd',
            interval=BillingInterval.MONTH,
            amount_minor=-1,
        )

    price = PlanPrice.objects.create(
        plan=pro,
        currency='usd',
        interval=BillingInterval.MONTH,
        amount_minor=999,
        stripe_price_id='price_pro_usd_m',
    )
    assert price.currency == 'USD'

    owner = User.objects.create_user(email='amina@acme.test', password='Password123!')
    workspace, _ = create_workspace(owner=owner, name='Acme Studio', slug='acme-studio')
    sub = ensure_free_subscription(workspace)
    assert sub.plan == Plan.objects.get(code=PlanCode.FREE)
    assert sub.status == SubscriptionStatus.ACTIVE
    assert sub.plan_price is None

    with pytest.raises(ProtectedError):
        sub.plan.delete()


@pytest.mark.django_db
def test_stripe_webhook_event_deduplication_and_status_constraint():
    event, created = record_stripe_webhook_event(
        provider_event_id='evt_1PqTest',
        event_type='invoice.paid',
        payload={'id': 'evt_1PqTest'},
    )
    assert created is True
    assert event is not None

    dup_event, dup_created = record_stripe_webhook_event(
        provider_event_id='evt_1PqTest',
        event_type='invoice.paid',
        payload={'id': 'evt_1PqTest'},
    )
    assert dup_created is False
    assert dup_event is None

    with pytest.raises(IntegrityError), transaction.atomic():
        StripeWebhookEvent.objects.create(
            provider_event_id='evt_bad_status',
            event_type='invoice.paid',
            status='UNKNOWN',
            payload={},
        )


@pytest.mark.django_db(transaction=True)
def test_concurrent_space_quota_enforcement_under_threads():
    import threading

    from django.db import close_old_connections

    from accounts.services import register_user_with_workspace
    from spaces.services import create_space

    _, workspace, _ = register_user_with_workspace(
        email='concurrent@acme.test', password='Str0ngPass!2026'
    )
    # Fill 2 of 3 FREE spaces; only 1 slot remains
    create_space(workspace=workspace, name='Slot 1')
    create_space(workspace=workspace, name='Slot 2')

    results = []
    barrier = threading.Barrier(2)

    def worker(idx: int):
        close_old_connections()
        try:
            barrier.wait(timeout=5)
            create_space(workspace=workspace, name=f'Race {idx}')
            results.append('ok')
        except Exception as exc:  # noqa: BLE001
            results.append(type(exc).__name__)
        finally:
            close_old_connections()

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=10)

    from spaces.models import Space

    assert Space.objects.filter(workspace=workspace).count() == 3
    assert results.count('ok') == 1
