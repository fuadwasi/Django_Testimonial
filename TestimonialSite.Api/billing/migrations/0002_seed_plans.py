from django.db import migrations

from core.uuids import new_uuid


def seed_initial_plans(apps, schema_editor):
    Plan = apps.get_model('billing', 'Plan')
    defaults = [
        {
            'code': 'FREE',
            'name': 'Free',
            'max_spaces': 3,
            'max_testimonials_per_space': 100,
            'is_active': True,
        },
        {
            'code': 'PRO',
            'name': 'Pro',
            'max_spaces': 25,
            'max_testimonials_per_space': 1000,
            'is_active': True,
        },
    ]
    for item in defaults:
        plan, created = Plan.objects.get_or_create(
            code=item['code'],
            defaults={
                'id': new_uuid(),
                'name': item['name'],
                'max_spaces': item['max_spaces'],
                'max_testimonials_per_space': item['max_testimonials_per_space'],
                'is_active': item['is_active'],
            },
        )
        if not created:
            plan.name = item['name']
            plan.max_spaces = item['max_spaces']
            plan.max_testimonials_per_space = item['max_testimonials_per_space']
            plan.is_active = item['is_active']
            plan.save(update_fields=['name', 'max_spaces', 'max_testimonials_per_space', 'is_active'])


def unseed_initial_plans(apps, schema_editor):
    Plan = apps.get_model('billing', 'Plan')
    Plan.objects.filter(code__in=['FREE', 'PRO']).delete()


class Migration(migrations.Migration):
    dependencies = [
        ('billing', '0001_initial'),
    ]

    operations = [
        migrations.RunPython(seed_initial_plans, reverse_code=unseed_initial_plans),
    ]
