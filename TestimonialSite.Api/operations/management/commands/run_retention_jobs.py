from django.core.management.base import BaseCommand

from operations.retention import (
    cleanup_orphan_files,
    purge_expired_audit_logs,
    purge_expired_webhook_payloads,
    purge_soft_deleted_entities,
    redact_expired_email_outbox,
    scrub_expired_abuse_data,
)


class Command(BaseCommand):
    help = 'Run all idempotent data retention and purge jobs.'

    def handle(self, *args, **options):
        results = {
            'soft_delete_purge': purge_soft_deleted_entities(),
            'abuse_scrub': scrub_expired_abuse_data(),
            'webhook_payload_purge': purge_expired_webhook_payloads(),
            'email_outbox_redact': redact_expired_email_outbox(),
            'audit_purge': purge_expired_audit_logs(),
            'orphan_files': cleanup_orphan_files(),
        }
        self.stdout.write(str(results))
