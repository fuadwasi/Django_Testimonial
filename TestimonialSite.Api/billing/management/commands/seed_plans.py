from django.core.management.base import BaseCommand

from billing.services import seed_plans


class Command(BaseCommand):
    help = 'Seed the default FREE and PRO subscription plans.'

    def handle(self, *args, **options):
        plans = seed_plans()
        for plan in plans:
            self.stdout.write(
                f'Ensured plan {plan.code}: '
                f'{plan.max_spaces} spaces / {plan.max_testimonials_per_space} testimonials'
            )
