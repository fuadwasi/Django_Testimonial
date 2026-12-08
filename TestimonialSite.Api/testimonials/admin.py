from django.contrib import admin

from .models import Testimonial, TestimonialAnswer, TestimonialRevision


@admin.register(Testimonial)
class TestimonialAdmin(admin.ModelAdmin):
    list_display = (
        'contributor_name',
        'space',
        'status',
        'rating',
        'public_display_consent',
        'consent_renewal_required',
        'is_favorite',
        'is_wall_of_love',
        'submitted_at',
        'deleted_at',
    )
    list_filter = ('status', 'public_display_consent', 'consent_renewal_required', 'is_favorite')
    search_fields = ('contributor_name', 'contributor_email_normalized', 'content')

    def get_queryset(self, request):
        return self.model.all_objects.get_queryset()


@admin.register(TestimonialAnswer)
class TestimonialAnswerAdmin(admin.ModelAdmin):
    list_display = ('testimonial', 'field', 'created_at')


@admin.register(TestimonialRevision)
class TestimonialRevisionAdmin(admin.ModelAdmin):
    list_display = ('testimonial', 'revision_number', 'change_type', 'is_material', 'created_at')
    list_filter = ('change_type', 'is_material')
