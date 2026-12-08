from django.contrib import admin

from .models import FileAsset


@admin.register(FileAsset)
class FileAssetAdmin(admin.ModelAdmin):
    list_display = ('storage_key', 'workspace', 'purpose', 'status', 'size_bytes', 'deleted_at')
    list_filter = ('purpose', 'status')
    search_fields = ('storage_key',)

    def get_queryset(self, request):
        return self.model.all_objects.get_queryset()
