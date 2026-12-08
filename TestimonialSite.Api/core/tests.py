import time
import uuid

import pytest
from django.core.exceptions import ValidationError

from core.models import AllObjectsManager, SoftDeleteManager, SoftDeleteMixin, TimestampedModel
from core.uuids import new_uuid
from core.validators import (
    normalize_email,
    normalize_slug,
    reject_html,
    validate_space_public_slug,
    validate_workspace_slug,
)


def test_new_uuid_returns_time_ordered_uuidv7():
    first = new_uuid()
    time.sleep(0.002)
    second = new_uuid()

    assert type(first) is uuid.UUID
    assert first.version == 7
    assert second.version == 7
    assert first < second


def test_normalize_email_trims_and_lowercases():
    display, normalized = normalize_email('  Amina.Karim@Acme.Test  ')
    assert display == 'Amina.Karim@Acme.Test'
    assert normalized == 'amina.karim@acme.test'


def test_normalize_and_validate_slugs():
    assert normalize_slug('  Acme-Studio  ') == 'acme-studio'
    assert validate_workspace_slug('Acme-Studio') == 'acme-studio'
    assert validate_space_public_slug('customer-stories-a8f31') == 'customer-stories-a8f31'

    with pytest.raises(ValidationError):
        validate_workspace_slug('-bad-slug')

    with pytest.raises(ValidationError):
        validate_space_public_slug('ab')


def test_reject_html_blocks_markup_but_allows_plain_text():
    assert reject_html('5 < 10 and 10 > 5') == '5 < 10 and 10 > 5'

    with pytest.raises(ValidationError):
        reject_html('<script>alert(1)</script>')

    with pytest.raises(ValidationError):
        reject_html('Hello <b>world</b>')


def test_soft_delete_managers_configure_expected_filters():
    class DummySoftDeleteModel(SoftDeleteMixin, TimestampedModel):
        class Meta:
            app_label = 'core_test'
            managed = False

    assert isinstance(DummySoftDeleteModel.objects, SoftDeleteManager)
    assert isinstance(DummySoftDeleteModel.all_objects, AllObjectsManager)
    assert 'IS NULL' in str(DummySoftDeleteModel.objects.get_queryset().query)
    assert 'IS NULL' not in str(DummySoftDeleteModel.all_objects.get_queryset().query)
