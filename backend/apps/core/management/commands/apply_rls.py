from django.core.management.base import BaseCommand
from django.db import connection


class Command(BaseCommand):
    help = "Aplica políticas de PostgreSQL Row-Level Security (RLS) nas tabelas multi-tenant."

    def handle(self, *args, **options):
        if connection.vendor != "postgresql":
            self.stdout.write(
                self.style.WARNING(
                    f"Banco atual é '{connection.vendor}'. Políticas RLS só são aplicadas em PostgreSQL."
                )
            )
            return

        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT table_name
                FROM information_schema.columns
                WHERE table_schema = 'public'
                  AND column_name = 'organization_id'
                  AND table_name NOT IN ('identity_role', 'core_auditlog');
                """
            )
            tables = [row[0] for row in cursor.fetchall()]

            for table in tables:
                cursor.execute(f'ALTER TABLE "{table}" ENABLE ROW LEVEL SECURITY;')
                cursor.execute(f'ALTER TABLE "{table}" FORCE ROW LEVEL SECURITY;')
                cursor.execute(f'DROP POLICY IF EXISTS nexus_tenant_isolation ON "{table}";')
                cursor.execute(
                    f"""
                    CREATE POLICY nexus_tenant_isolation ON "{table}"
                    USING (
                        organization_id = NULLIF(current_setting('app.current_org_id', true), '')::uuid
                    )
                    WITH CHECK (
                        organization_id = NULLIF(current_setting('app.current_org_id', true), '')::uuid
                    );
                    """
                )
                self.stdout.write(self.style.SUCCESS(f"RLS aplicado na tabela: {table}"))
