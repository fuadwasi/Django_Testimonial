from django.contrib import admin

from .models import Workspace, WorkspaceMembership


@admin.register(Workspace)
class WorkspaceAdmin(admin.ModelAdmin):
    list_display = ('name', 'slug', 'is_active', 'deleted_at', 'created_at')
    search_fields = ('name', 'slug')
    readonly_fields = ('id', 'created_at', 'updated_at')

    def get_queryset(self, request):
        return self.model.all_objects.get_queryset()


@admin.register(WorkspaceMembership)
class WorkspaceMembershipAdmin(admin.ModelAdmin):
    list_display = ('workspace', 'user', 'role', 'created_at')
    list_filter = ('role',)
    readonly_fields = ('id', 'created_at', 'updated_at')
