from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.db import models
from django.utils import timezone

from core.models import AllObjectsManager, SoftDeleteQuerySet, TimestampedModel
from core.validators import normalize_email


class UserManager(BaseUserManager):
    """Custom manager for email-only, soft-delete-aware User accounts."""

    use_in_migrations = True

    def get_queryset(self):
        return SoftDeleteQuerySet(self.model, using=self._db).active()

    def get_by_natural_key(self, email):
        _, normalized = normalize_email(email)
        return self.get(**{self.model.USERNAME_FIELD: normalized})

    def _create_user(self, email, password, **extra_fields):
        if not email or not email.strip():
            raise ValueError('An email address is required.')
        display_email, normalized_email = normalize_email(email)
        user = self.model(
            email=display_email,
            email_normalized=normalized_email,
            **extra_fields,
        )
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', False)
        extra_fields.setdefault('is_superuser', False)
        extra_fields.setdefault('is_active', True)
        return self._create_user(email, password, **extra_fields)

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        extra_fields.setdefault('is_active', True)

        if extra_fields.get('is_staff') is not True:
            raise ValueError('Superuser must have is_staff=True.')
        if extra_fields.get('is_superuser') is not True:
            raise ValueError('Superuser must have is_superuser=True.')

        return self._create_user(email, password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin, TimestampedModel):
    """Custom UUIDv7 email-only user model per data-model §5.1."""

    email = models.EmailField(max_length=254)
    email_normalized = models.EmailField(max_length=254, unique=True)
    email_verified_at = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    timezone = models.CharField(max_length=64, default='UTC')
    locale = models.CharField(max_length=16, default='en')
    deleted_at = models.DateTimeField(null=True, blank=True)

    objects = UserManager()
    all_objects = AllObjectsManager()

    USERNAME_FIELD = 'email_normalized'
    EMAIL_FIELD = 'email'
    REQUIRED_FIELDS = []

    class Meta:
        db_table = 'user'
        indexes = [
            models.Index(fields=['deleted_at'], name='user_deleted_at_idx'),
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._loaded_email_normalized = self.email_normalized

    @classmethod
    def from_db(cls, db, field_names, values):
        instance = super().from_db(db, field_names, values)
        instance._loaded_email_normalized = instance.email_normalized
        return instance

    def save(self, *args, **kwargs):
        display_email, normalized_email = normalize_email(self.email)
        self.email = display_email
        self.email_normalized = normalized_email

        update_fields = kwargs.get('update_fields')
        if (
            not self._state.adding
            and self._loaded_email_normalized
            and self.email_normalized != self._loaded_email_normalized
        ):
            self.email_verified_at = None
            if update_fields is not None:
                update_fields = set(update_fields)
                update_fields.add('email_verified_at')
                update_fields.add('email_normalized')
                kwargs['update_fields'] = list(update_fields)

        super().save(*args, **kwargs)
        self._loaded_email_normalized = self.email_normalized

    def soft_delete(self, at=None, save=True):
        self.deleted_at = at or timezone.now()
        self.is_active = False
        if save:
            self.save(update_fields=['deleted_at', 'is_active'])

    def __str__(self) -> str:
        return self.email
