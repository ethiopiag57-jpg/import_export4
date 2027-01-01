# T Docs 2.0 — Render (Backend) & Vercel (Frontend) Deployment Guide

## 1. Deploy Backend on Render (Django + PostgreSQL)

1. Push this repository to GitHub.
2. In [Render](https://dashboard.render.com), click **New → Blueprint** and select this repository.
3. Render automatically reads `render.yaml` and creates:
   - `tdocs-db` (PostgreSQL database)
   - `tdocs-backend` (Django 5.2 + Gunicorn web service, `rootDir: backend`)
4. Set the remaining required environment variables in Render (`tdocs-backend → Environment`):
   - `FIELD_ENCRYPTION_KEY` — generate a Fernet key:
     ```bash
     python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
     ```
   - `DJANGO_ALLOWED_HOSTS` — e.g. `tdocs-backend.onrender.com`
   - `CORS_ALLOWED_ORIGINS` — e.g. `https://your-app.vercel.app`
   - `CSRF_TRUSTED_ORIGINS` — e.g. `https://your-app.vercel.app,https://tdocs-backend.onrender.com`
   - *(Optional, recommended for production)* `REDIS_URL` — enables Redis caching & Celery broker.
5. After first deploy, open **Shell** in Render and create your Super Admin user (never use dev passwords in production):
   ```bash
   python manage.py createsuperuser
   ```

> **Note:** On Windows, ensure `backend/build.sh` is executable in Git:
> `git update-index --chmod=+x backend/build.sh`

---

## 2. Deploy Frontend on Vercel (Next.js 15)

1. In [Vercel](https://vercel.com/new), import the same GitHub repository.
2. Set **Root Directory** to `frontend`.
3. Add environment variable:
   - `BACKEND_ORIGIN` = `https://tdocs-backend.onrender.com` (no trailing slash)
4. Click **Deploy**.

Because `frontend/next.config.mjs` proxies `/api/v1/:path*` to `${BACKEND_ORIGIN}/api/v1/:path*`, session cookies and CSRF tokens work cleanly on the same origin.

---

## 3. Post-Deploy Smoke Check

- Open `https://your-app.vercel.app/login`
- Sign in as Super Admin → confirms redirect to `/platform-admin`
- Open `/platform-admin/modules` → click **Seed Default Modules**
- Verify `/platform-admin/system-health` shows database status **OK**
- Run `python manage.py check --deploy` in Render Shell to verify security headers
