import uuid

import uuid6


def new_uuid() -> uuid.UUID:
    """Return a time-ordered UUIDv7 as a standard library UUID instance."""
    return uuid.UUID(bytes=uuid6.uuid7().bytes)
