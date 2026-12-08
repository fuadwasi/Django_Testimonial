from django.contrib import admin

from .models import Widget


@admin.register(Widget)
class WidgetAdmin(admin.ModelAdmin):
    list_display = ('name', 'workspace', 'public_key', 'source_mode', 'is_active', 'deleted_at')
    list_filter = ('source_mode', 'is_active')
    search_fields = ('name', 'public_key')

    def get_queryset(self, request):
        return self.model.all_objects.get_queryset()
