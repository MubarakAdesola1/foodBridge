# FoodBridge Ilorin — Render Deployment Guide

This guide describes the complete procedure for deploying **FoodBridge Ilorin** to [Render](https://render.com) using the production configuration in `foodbridge.settings.production`.

---

## 1. Architecture Overview on Render

FoodBridge Ilorin on Render consists of three synchronized components:

1. **Web Service (`foodbridge-ilorin`):**
   - **Runtime:** Python 3.12.3
   - **WSGI Application Server:** Gunicorn (`foodbridge.wsgi:application`)
   - **Static Asset Serving:** WhiteNoise (`CompressedManifestStaticFilesStorage`) with cache headers
   - **SSL Termination:** Handled at Render proxy; Django enforces HTTPS redirect and secure cookies.

2. **Managed PostgreSQL Database (`foodbridge-db`):**
   - High-performance relational database with row-level locking (`select_for_update()`) for race-free food claims and verification PIN tracking.
   - Connected via secure `DATABASE_URL` with SSL enforcement (`sslmode=require`).

3. **Background Cron Job (`foodbridge-expiration-sweeper`):**
   - Runs `python manage.py expire_stale_listings` every 10 minutes (`*/10 * * * *`).
   - Reclaims inventory from expired 2-hour holds and retires past-deadline listings.

4. **Media Storage (Cloudflare R2 or AWS S3):**
   - Render web instances use ephemeral containers. User-uploaded food photographs are offloaded to an S3-compatible bucket via `django-storages` and `boto3`.

---

## 2. Environment Variables Reference

Configure these variables in the Render Dashboard (**Dashboard > Web Service > Environment**):

| Variable | Required | Default / Value | Description |
| :--- | :---: | :--- | :--- |
| `PYTHON_VERSION` | **Yes** | `3.12.3` | Matches project development runtime. |
| `DJANGO_SETTINGS_MODULE` | **Yes** | `foodbridge.settings.production` | Directs Django to production settings. |
| `SECRET_KEY` | **Yes** | Generated ($\ge 50$ chars) | Cryptographically secure secret key. Render can generate this via Blueprint or dashboard. |
| `DATABASE_URL` | **Yes** | `postgres://...` | Injected automatically from linked `foodbridge-db`. |
| `DATABASE_SSL_REQUIRE` | **Yes** | `true` | Enforces SSL encryption for PostgreSQL connections. |
| `RENDER_EXTERNAL_HOSTNAME` | Auto | `<service>.onrender.com` | Injected by Render; automatically added to `ALLOWED_HOSTS` and `CSRF_TRUSTED_ORIGINS`. |
| `ALLOWED_HOSTS` | Optional | `foodbridge.ng,www.foodbridge.ng` | Comma-separated custom domains (if using custom domains). |
| `CSRF_TRUSTED_ORIGINS` | Optional | `https://foodbridge.ng` | Comma-separated trusted origins for HTTPS form POSTs. |
| `SECURE_SSL_REDIRECT` | Optional | `true` | Enforces HTTPS redirection for all web traffic. |
| `USE_S3` | Optional | `false` | Set to `true` when Cloudflare R2 or AWS S3 is configured. |
| `AWS_STORAGE_BUCKET_NAME` | Optional | `foodbridge-media` | Bucket name for food photos. |
| `AWS_ACCESS_KEY_ID` | Optional | `...` | S3 / R2 Access Key ID. |
| `AWS_SECRET_ACCESS_KEY` | Optional | `...` | S3 / R2 Secret Access Key. |
| `AWS_S3_ENDPOINT_URL` | Optional | `https://<id>.r2.cloudflarestorage.com` | Required for Cloudflare R2; omit for standard AWS S3. |
| `AWS_S3_CUSTOM_DOMAIN` | Optional | `media.foodbridge.ng` | CDN domain for media files (optional). |

---

## 3. Build & Start Commands

- **Build Command:**
  ```bash
  ./build.sh
  ```
  *(Internally runs `pip install -r requirements.txt`, `python manage.py collectstatic --noinput`, and `python manage.py migrate --noinput` with fail-closed `set -o errexit` error handling).*

- **Start Command:**
  ```bash
  gunicorn foodbridge.wsgi:application --bind 0.0.0.0:$PORT --workers 3 --timeout 120
  ```

---

## 4. Deployment Methods

### Option A: 1-Click Infrastructure as Code (Render Blueprint — Recommended)

FoodBridge includes a pre-configured `render.yaml` at the project root:

1. Push the branch `fix/security-and-production-readiness` to GitHub.
2. Log in to [Render Dashboard](https://dashboard.render.com).
3. Click **New +** > **Blueprint**.
4. Connect the `foodBridge` repository and select your branch.
5. Render detects `render.yaml` and provisions:
   - Web Service (`foodbridge-ilorin`)
   - PostgreSQL Database (`foodbridge-db`)
   - Cron Job (`foodbridge-expiration-sweeper`)
6. Click **Apply**.

---

### Option B: Manual Setup via Render Dashboard

If configuring manually without Blueprints:

#### Step 1: Create PostgreSQL Database
1. Go to **New +** > **PostgreSQL**.
2. Name: `foodbridge-db`.
3. Database: `foodbridge`.
4. User: `foodbridge_user`.
5. Region: `Frankfurt` (low latency to Nigeria).
6. Plan: `Starter` (or Free for testing).
7. Click **Create Database**. Copy the **Internal Database URL**.

#### Step 2: Create Web Service
1. Go to **New +** > **Web Service**.
2. Connect your Git repository.
3. Name: `foodbridge-ilorin`.
4. Region: Same as database (`Frankfurt`).
5. Branch: Your deployment branch.
6. Runtime: `Python 3`.
7. Build Command: `./build.sh`.
8. Start Command: `gunicorn foodbridge.wsgi:application --bind 0.0.0.0:$PORT --workers 3 --timeout 120`.
9. Add the Environment Variables from Section 2.
10. Click **Create Web Service**.

#### Step 3: Create Expiration Sweeper Cron Job
1. Go to **New +** > **Cron Job**.
2. Name: `foodbridge-expiration-sweeper`.
3. Schedule: `*/10 * * * *` (runs every 10 minutes).
4. Command: `python manage.py expire_stale_listings`.
5. Add matching environment variables (`DATABASE_URL`, `SECRET_KEY`, `DJANGO_SETTINGS_MODULE=foodbridge.settings.production`).
6. Click **Create Cron Job**.

---

## 5. Media Storage Setup (Cloudflare R2 or AWS S3)

Because container storage on Render is ephemeral, user-uploaded food images must be saved to object storage. **Cloudflare R2** is highly recommended due to **zero egress bandwidth fees**.

### Setting up Cloudflare R2:
1. Log in to [Cloudflare Dashboard](https://dash.cloudflare.com) > **R2 Object Storage**.
2. Create bucket named `foodbridge-media`.
3. Under **Manage R2 API Tokens**, create a token with **Object Read & Write** permissions.
4. Note your:
   - Account ID
   - Access Key ID
   - Secret Access Key
   - S3 Endpoint URL: `https://<account_id>.r2.cloudflarestorage.com`
5. In Render Web Service Environment, set:
   ```env
   USE_S3=true
   AWS_STORAGE_BUCKET_NAME=foodbridge-media
   AWS_ACCESS_KEY_ID=<your-access-key-id>
   AWS_SECRET_ACCESS_KEY=<your-secret-access-key>
   AWS_S3_ENDPOINT_URL=https://<account_id>.r2.cloudflarestorage.com
   ```
6. Deploy. New photo uploads will stream directly to R2.

---

## 6. Initial Administrator Account Creation

Never put administrator credentials in source code or version control. After the first deployment completes:

1. Open Render Dashboard and navigate to the `foodbridge-ilorin` Web Service.
2. Click **Shell** in the left menu.
3. Run the interactive Django superuser creation command:
   ```bash
   python manage.py createsuperuser
   ```
4. Enter:
   - Email: `admin@foodbridge.ng`
   - Role will default to `ADMIN`
   - A secure, unique password ($\ge 12$ characters with symbols and numbers).
5. Verify access by visiting `https://<your-service>.onrender.com/admin` and signing in.

---

## 7. Post-Deployment Verification & Smoke Tests

Perform the following smoke tests on the live staging or production URL:

1. **Security Headers Check:**
   ```bash
   curl -I https://<your-service>.onrender.com
   ```
   Confirm presence of:
   - `Strict-Transport-Security: max-age=31536000; includeSubDomains; preload`
   - `X-Content-Type-Options: nosniff`
   - `X-Frame-Options: DENY`
   - `Referrer-Policy: strict-origin-when-cross-origin`

2. **Static Asset Verification:**
   - Open browser developer tools (Network tab).
   - Confirm CSS stylesheets and JS bundles load with status `200` and `Cache-Control: public, max-age=31536000, immutable`.

3. **Authentication Smoke Test:**
   - Register a test donor account (`donor@test.ng`) in Tanke.
   - Register a test recipient account (`buyer@test.ng`) in Fate.
   - Confirm CSRF tokens validate properly on login.

4. **Listing & Reservation Workflow:**
   - Create a food listing with a 2-hour deadline.
   - Reserve 1 portion from the buyer account.
   - Verify SMS/PIN collection code generates (6 characters).
   - Confirm collection using the donor account.
   - Verify transaction status moves to `COMPLETED` and inventory decrements.

5. **Cron Sweeper Verification:**
   - Navigate to **Render Dashboard > Cron Jobs > foodbridge-expiration-sweeper > Logs**.
   - Verify log line:
     `Running FoodBridge expiration sweeper... Swept 0 uncollected reservations... Expiration sweeper cycle complete.`

---

## 8. Rollback & Disaster Recovery

- **Instant Rollback:** Render keeps previous deploy artifacts. In **Dashboard > Deploys**, you can click any previous successful build and select **Rollback to this deploy**.
- **Database Backups:** Render PostgreSQL performs automated daily backups with point-in-time recovery on paid tiers. Manual backup can be created at any time in **foodbridge-db > Backups > Backup Now**.
- **Database Migration Rollback:** If a rollback requires reverting a migration:
  ```bash
  # Inside Render Web Service Shell:
  python manage.py migrate <app_name> <previous_migration_name>
  ```
