from django.db import models
from django.utils import timezone

from .uuids import new_uuid


class UUIDPrimaryKeyModel(models.Model):
    """Abstract base model using a centralized UUIDv7 primary key."""

    id = models.UUIDField(primary_key=True, default=new_uuid, editable=False)

    class Meta:
        abstract = True


class TimestampedModel(UUIDPrimaryKeyModel):
    """Abstract base model for mutable entities with UTC created_at and updated_at."""

    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class AppendOnlyModel(UUIDPrimaryKeyModel):
    """Abstract base model for append-only event/revision tables without updated_at."""

    class Meta:
        abstract = True


class SoftDeleteQuerySet(models.QuerySet):
    """QuerySet helpers for soft-deletable models."""

    def active(self):
        return self.filter(deleted_at__isnull=True)

    def deleted(self):
        return self.filter(deleted_at__isnull=False)

    def soft_delete(self, at=None):
        return self.update(deleted_at=at or timezone.now())

    def restore(self):
        return self.update(deleted_at=None)


class SoftDeleteManager(models.Manager):
    """Default manager excluding soft-deleted rows."""

    def get_queryset(self):
        return SoftDeleteQuerySet(self.model, using=self._db).active()


class AllObjectsManager(models.Manager):
    """Unfiltered manager including soft-deleted rows for restore and purge paths."""

    def get_queryset(self):
        return SoftDeleteQuerySet(self.model, using=self._db)


class SoftDeleteMixin(models.Model):
    """Adds deleted_at and soft-delete-aware managers (objects vs all_objects)."""

    deleted_at = models.DateTimeField(null=True, blank=True)

    objects = SoftDeleteManager()
    all_objects = AllObjectsManager()

    class Meta:
        abstract = True

    @property
    def is_deleted(self) -> bool:
        return self.deleted_at is not None

    def soft_delete(self, at=None, save=True):
        self.deleted_at = at or timezone.now()
        if save:
            self.save(update_fields=['deleted_at'])

    def restore(self, save=True):
        self.deleted_at = None
        if save:
            self.save(update_fields=['deleted_at'])
