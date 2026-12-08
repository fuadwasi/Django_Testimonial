import pytest
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError

from files.models import FileAsset, FileAssetStatus, FilePurpose
from workspaces.services import create_workspace

User = get_user_model()


@pytest.mark.django_db
def test_file_asset_constraints_and_readiness_gate():
    owner = User.objects.create_user(email='amina@acme.test', password='Password123!')
    ws, _ = create_workspace(owner=owner, name='Acme Studio', slug='acme-studio')

    with pytest.raises(IntegrityError), transaction.atomic():
        FileAsset.objects.create(
            workspace=ws,
            purpose=FilePurpose.TESTIMONIAL_AVATAR,
            storage_key='w_acme/avatars/zero.webp',
            content_type='image/webp',
            size_bytes=0,
            checksum_sha256='0' * 64,
        )

    with pytest.raises(IntegrityError), transaction.atomic():
        FileAsset.objects.create(
            workspace=ws,
            purpose='INVALID',
            storage_key='w_acme/avatars/bad_purpose.webp',
            content_type='image/webp',
            size_bytes=123,
            checksum_sha256='0' * 64,
        )

    asset = FileAsset.objects.create(
        workspace=ws,
        purpose=FilePurpose.TESTIMONIAL_AVATAR,
        storage_key='w_acme/avatars/9f2c.webp',
        content_type='image/webp',
        size_bytes=4096,
        checksum_sha256='a' * 64,
        status=FileAssetStatus.QUARANTINED,
        created_by_user_id=owner.pk,
    )
    assert asset.is_publicly_servable is False

    asset.status = FileAssetStatus.READY
    asset.save(update_fields=['status'])
    assert asset.is_publicly_servable is True

    asset.soft_delete()
    assert asset.is_publicly_servable is False
    assert FileAsset.objects.filter(pk=asset.pk).count() == 0
    assert FileAsset.all_objects.filter(pk=asset.pk).count() == 1

    with pytest.raises(ProtectedError), transaction.atomic():
        ws.delete()
