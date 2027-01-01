# T Docs 2.0 Operational Runbook

## Deploy (Staging / Production)
1. Ensure CI passed on PostgreSQL 17 and frontend build succeeded.
2. Confirm human approval for production release.
3. Take a verified PostgreSQL backup (`pg_dump` + WAL archive check).
4. Pull release images, run migrations with expand-first strategy:
   `docker compose -f infra/compose.prod.yml run --rm api python manage.py migrate --noinput`
5. Start updated services:
   `docker compose -f infra/compose.prod.yml up -d`
6. Run `python manage.py check --deploy --fail-level ERROR`.
7. Smoke test `/api/v1/health`, `/api/v1/ready`, login, and one read endpoint.

## Rollback
1. Restore previous container image tag and restart `api`, `worker`, `scheduler`, `web`.
2. Because migrations follow expand-first/contract-later rules, previous code continues running safely while investigating.
3. If data corruption occurred, restore from backup/PITR to a new database instance and verify counts before switching.

## Backup & Restore Targets
- RPO: at most 15 minutes (continuous WAL archiving / PITR).
- RTO: within 4 hours (monthly scheduled restore drill).
