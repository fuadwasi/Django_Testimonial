from datetime import date, timedelta

from django.core.management.base import BaseCommand

from operations.services import recompute_space_daily_stats


class Command(BaseCommand):
    help = 'Backfill SpaceDailyStat aggregates for an inclusive UTC date range.'

    def add_arguments(self, parser):
        parser.add_argument('--start-date', required=True, help='Inclusive YYYY-MM-DD')
        parser.add_argument('--end-date', required=True, help='Inclusive YYYY-MM-DD')

    def handle(self, *args, **options):
        start = date.fromisoformat(options['start_date'])
        end = date.fromisoformat(options['end_date'])
        dates = []
        cursor = start
        while cursor <= end:
            dates.append(cursor)
            cursor += timedelta(days=1)
        count = recompute_space_daily_stats(target_dates=dates)
        self.stdout.write(f'Recomputed {count} space_daily_stat rows.')
