# Lightweight Self-Hosted Test Management Platform

A modern, single-organization, self-hosted Test Management Platform built as a modular Django 5.x monolith with HTMX, Alpine.js, Tailwind CSS, and Chart.js.

---

## Key Features

- **Single-Organization Architecture**: One deployment serves one organization (`OrganizationSettings` singleton). No multi-tenancy overhead.
- **Role-Based Access Control (RBAC)**:
  - **Admin**: Full access, user invitations (48h expiring tokens), role management, organization settings, execution history deletion.
  - **QA Manager**: Manage projects, test cases, test suites, tags, and executions.
  - **Tester**: Execute assigned test suites, record Pass/Fail/Blocked/Skipped results, upload evidence, report defects.
  - **Viewer**: Read-only access to projects, cases, suites, executions, and reports.
- **Project Management**: Multiple projects with unique keys, status (Active/Archived), project dashboards, and member management.
- **Test Case & Tag Management**: Auto-generated case IDs (`KEY-TC-1`), dynamic ordered test steps (add/remove/reorder), project-scoped colored tags, duplicate, bulk archive, search/multi-filter, and CSV export.
- **Test Suite Management**: Reusable M2M test case assignment across suites (no case duplication), ordering, suite duplication, and execution history.
- **Focused Test Execution Runner**: Split-panel runner with **immutable test case snapshots** at execution creation, Pass/Fail/Blocked/Skipped/Not Run controls, actual result & comments, evidence attachments, progress calculation, and explicit completion.
- **Lightweight Defect Tracking**: Report defects directly from failed test execution results with severity, priority, status workflow, and attachments.
- **Dashboards & Audit Logs**: Organization and project dashboards with Chart.js analytics and chronological activity logs.

---

## Application Modules

- `core/` — Abstract base models, centralized RBAC permissions, file upload validators, global search, health check (`/health/`).
- `organization/` — Singleton organization configuration and template context processor.
- `accounts/` — Auth, user profiles, 48-hour invitations, `bootstrap_admin` management command.
- `projects/` — Projects, memberships, project overview dashboard.
- `testcases/` — Test cases, ordered steps, project-scoped tags, CSV export, bulk actions.
- `testsuites/` — Test suites, ordered case membership, duplication.
- `executions/` — Transactional snapshot-based test executions and runner UI.
- `defects/` — Lightweight defect tracking and attachments.
- `activity/` — Audit log model, service helper, and activity feed.
- `dashboard/` — Organization-wide analytics and Chart.js visualizations.

---

## Local Development Setup

```bash
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# Linux/macOS:
# source .venv/bin/activate

pip install -r requirements.txt
python manage.py migrate
python manage.py bootstrap_admin --username admin --email admin@example.com --password AdminPass123!
python manage.py runserver
```

By default, when `DATABASE_URL` is not set, Django uses SQLite (`db.sqlite3`) for fast local development and testing.

### Media Storage Options (Local vs Vercel Blob)

- **Local Storage (Default):** Leave `BLOB_READ_WRITE_TOKEN` empty (or set `USE_LOCAL_MEDIA=True`) to store uploaded logos, execution evidence, and defect attachments in `./media/`.
- **Vercel Blob Storage:** Set `BLOB_STORE_ID` and `BLOB_READ_WRITE_TOKEN` (with `USE_LOCAL_MEDIA=False`) to automatically store all uploaded media files in Vercel Blob via `core.storage.VercelBlobStorage`.

### Running Automated Tests

```bash
python manage.py test
```

---

## Production Deployment (Docker Compose + PostgreSQL)

1. Copy `.env.example` to `.env` and update secrets (`DJANGO_SECRET_KEY`, `DATABASE_URL`, `ADMIN_PASSWORD`, `DJANGO_ALLOWED_HOSTS`):

   ```bash
   cp .env.example .env
   ```

2. Build and start the stack:

   ```bash
   docker compose up -d --build
   ```

3. Access the platform at `http://localhost:8000` (or front with `nginx/nginx.conf` for TLS/reverse proxy).
4. Health check endpoint: `GET /health/` returns `{"status": "ok", "database": "ok"}`.

---

## Backup & Restore

### Backup PostgreSQL Database

```bash
docker compose exec -T db pg_dump -U testmgmt testmgmt > backup_$(date +%Y%m%d_%H%M%S).sql
```

### Restore PostgreSQL Database

```bash
cat backup_YYYYMMDD_HHMMSS.sql | docker compose exec -T db psql -U testmgmt testmgmt
```

### Backup & Restore Media Attachments

Media uploads (organization logo, execution evidence, defect attachments) are stored in the persistent `media_data` Docker volume (`/app/media`):

```bash
# Backup media volume
docker compose run --rm -v $(pwd):/backup web tar czf /backup/media_backup.tar.gz -C /app media

# Restore media volume
docker compose run --rm -v $(pwd):/backup web tar xzf /backup/media_backup.tar.gz -C /app
```
