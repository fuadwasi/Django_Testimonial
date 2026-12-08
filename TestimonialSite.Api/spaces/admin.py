from django.contrib import admin

from .models import Space, SpaceFormField


@admin.register(Space)
class SpaceAdmin(admin.ModelAdmin):
    list_display = ('name', 'workspace', 'public_slug', 'status', 'slug_frozen_at', 'deleted_at')
    list_filter = ('status',)
    search_fields = ('name', 'public_slug')

    def get_queryset(self, request):
        return self.model.all_objects.get_queryset()


@admin.register(SpaceFormField)
class SpaceFormFieldAdmin(admin.ModelAdmin):
    list_display = (
        'space',
        'field_key',
        'system_key',
        'field_type',
        'is_required',
        'is_enabled',
        'sort_order',
    )
    list_filter = ('field_type', 'is_enabled', 'is_required')
