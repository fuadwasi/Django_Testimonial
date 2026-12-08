from django.db import connections
from django.db.models import F


def lock_subscription_for_workspace(workspace_id, using: str = 'default'):
    """
    Lock and return the workspace's Subscription row inside an active transaction.

    On MySQL and PostgreSQL this uses ``SELECT ... FOR UPDATE``.
    On SQLite, where ``select_for_update()`` is a no-op, a no-op ``UPDATE`` on the
    subscription row is issued first so SQLite acquires an immediate write lock.
    """
    from billing.models import Subscription

    connection = connections[using]
    if connection.vendor == 'sqlite':
        Subscription.objects.using(using).filter(workspace_id=workspace_id).update(
            workspace_id=F('workspace_id')
        )
        return (
            Subscription.objects.using(using)
            .select_related('plan', 'plan_price')
            .get(workspace_id=workspace_id)
        )

    return (
        Subscription.objects.using(using)
        .select_for_update()
        .select_related('plan', 'plan_price')
        .get(workspace_id=workspace_id)
    )
