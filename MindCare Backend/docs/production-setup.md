# Production setup checklist

One list for the current `main`: database role, Render variables, GitHub secrets,
post-deploy commands and how to check each step. Background and reasons are in
[deployment.md](deployment.md). **No secrets belong in this file.**

Order: Supabase → Render → deploy → database role → GitHub → post-deploy commands.

## 1. Supabase

- [ ] **Data API: off** (Project Settings → Data API).
- [ ] **Storage bucket:** private (Public: off), plus an S3 access key (Storage →
      Settings → S3 Connection).
- [ ] **Extension `btree_gist`: on** (Database → Extensions).

**Check** (SQL editor): `SELECT extname FROM pg_extension WHERE extname = 'btree_gist';`
returns one row, and `SELECT id, public FROM storage.buckets;` shows `public = false`.

## 2. Render: backend service

Settings (dashboard only):

| Setting | Value |
|---|---|
| Build command | `pip install -r requirements/prod.txt && python manage.py collectstatic --noinput && python manage.py migrate` |
| Start command | `gunicorn config.wsgi:application --bind 0.0.0.0:$PORT --threads 4 --timeout 90` |

Environment variables:

| Name | Purpose | Where the value comes from | Needed |
|---|---|---|---|
| `DJANGO_SETTINGS_MODULE` | production settings | `config.settings.prod` | required |
| `SECRET_KEY` | signing, and JWTs unless `JWT_SIGNING_KEY` is set | a new random value | required |
| `DATABASE_URL` | Postgres | Supabase → Connect → pooler URL, with `?sslmode=require` | required |
| `REDIS_URL` | cache and rate limits | Redis Cloud | required |
| `ALLOWED_HOSTS` | accepted host names | `.onrender.com` | required |
| `FIELD_ENCRYPTION_KEY` | encrypts health data | `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`; keep a copy in a password manager. **Never change it** without the next variable | required (`mindcare.E001`) |
| `FIELD_ENCRYPTION_PREVIOUS_KEYS` | old keys during a rotation | your old `FIELD_ENCRYPTION_KEY` | only while rotating |
| `SUPABASE_S3_BUCKET` | upload bucket name | step 1 | required (`mindcare.E002`) |
| `SUPABASE_S3_ENDPOINT` | `https://<project-ref>.supabase.co/storage/v1/s3` | Storage → S3 Connection | required |
| `SUPABASE_S3_REGION` | bucket region | same page | required |
| `SUPABASE_S3_ACCESS_KEY_ID` | storage-only key id | same page (never the `service_role` key) | required |
| `SUPABASE_S3_SECRET_ACCESS_KEY` | its secret | shown once when created | required |
| `NUM_PROXIES` | real client IP for rate limits | `3` (measured 2026-10-11) | required |
| `AI_SERVICE_URL` | AI service base URL, `https://`, no path | the AI service's Render URL | required for AI features (`mindcare.E005` if not https) |
| `AI_SERVICE_TOKEN` | lets the backend call the AI's `/chat` | a long random value. **The same value on both services** | required for chat |
| `EMAIL_PROVIDER` | `brevo` or `resend` | your choice | required for password reset and approval emails (`mindcare.W001` if unset) |
| `EMAIL_PROVIDER_API_KEY` | provider key | the provider's API keys page | required with a provider (`mindcare.E004`) |
| `DEFAULT_FROM_EMAIL` | sender | the address verified with the provider | required with a provider |
| `DEFAULT_FROM_NAME` | sender name | default `MindCare` | optional |
| `SUPPORT_EMAIL` | contact shown in emails | your support address | optional |
| `MANUAL_PAYMENTS_ENABLED` | screenshot payments confirmed by an admin | `true` or `false` (default). Also needs an active payment method (Django admin), **demo details only** | optional |
| `PAYMENTS_ENABLED` | Stripe card payments | `true` or `false` (default). Set it last, after the two below | optional |
| `STRIPE_SECRET_KEY` | Stripe API | Stripe **test** key, starts `sk_test_` (others are refused) | only for Stripe |
| `STRIPE_WEBHOOK_SECRET` | verifies Stripe events | `whsec_…` of the webhook at `https://mindcare-ajri.onrender.com/api/v1/payments/stripe/webhook/` (events `checkout.session.completed`, `checkout.session.async_payment_succeeded`, `checkout.session.expired`) | only for Stripe |
| `REQUIRE_CREDENTIAL_DOCS` | require psychologist files at signup | `true` only once the Web sends them | optional |
| `REQUIRE_AHPC_VERIFICATION` | require AHPC number + CNIC at signup and the portal tick at approval | `true` only once the Web sends them | optional |
| `REQUIRE_SIGNUP_EMAIL_CODE` | email code at sign-up | default `true` (needs a working email provider). `false` switches it off | optional |
| `EMAIL_DOMAIN_CHECK` | refuse disposable and mail-less email domains | default `true` | optional |
| `CORS_EXTRA_ALLOWED_ORIGINS` | extra browser origins | e.g. `http://localhost:5000` for a demo; remove afterwards | optional |

Not used by the current code, so leave unset: `ZOOM_API_KEY`, `ZOOM_API_SECRET`,
`FCM_SERVER_KEY`, `FCM_CREDENTIALS_FILE`, `DEBUG`.

**Check:** the deploy log has no `mindcare.E00x` error and no `mindcare.W001`
warning, gunicorn says it uses `gthread`, and this prints `200`:

```powershell
(Invoke-WebRequest "https://mindcare-ajri.onrender.com/api/docs/" -UseBasicParsing -TimeoutSec 90).StatusCode
```

## 3. Render: AI service

Built from the repository's `render.yaml` (root directory `MindCare AI`).

| Name | Purpose | Where the value comes from | Needed |
|---|---|---|---|
| `PYTHON_VERSION` | interpreter | already in `render.yaml` | required |
| `AI_SERVICE_TOKEN` | refuses `/chat` calls without it | **the same value** as on the backend | required for chat |
| `GROQ_API_KEY` | the chat's language model | console.groq.com → API Keys (turn zero data retention on) | required for chat |

`POST /chat` is **not on `main` yet**: it arrives with PR #119. Until it is merged
and deployed, the backend's chat answers 503 "Aida is waking up". The two secrets
can be set before the merge. Render does not ask for `sync: false` values on an
existing service, so add them in the dashboard yourself.

**Check** (after PR #119 is deployed):

```powershell
try { Invoke-WebRequest "https://mindcare-api-fysd.onrender.com/chat" -Method Post -ContentType "application/json" -Body "{}" -UseBasicParsing -TimeoutSec 90 } catch { [int]$_.Exception.Response.StatusCode }
```

`401` = the token is set (the call had none). `503` = `AI_SERVICE_TOKEN` is
missing. `404` = `/chat` isn't deployed. Then send one message as a demo patient:
a reply means both tokens match and the Groq key works.

## 4. Database role for the scheduler

Supabase → SQL editor. Run it **after** the deploy has applied the migrations.
Safe to run again at any time: it creates the role only if it is missing, and
grants are additive. It never changes an existing role's password.

Replace `<ROLE_PASSWORD>` with a long random password from a password manager.
Use letters and digits only, so it needs no escaping in the connection URL.

```sql
BEGIN;

DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'mindcare_scheduler') THEN
    IF '<ROLE_PASSWORD>' LIKE '<%' THEN
      RAISE EXCEPTION 'Replace <ROLE_PASSWORD> with a real password first';
    END IF;
    CREATE ROLE mindcare_scheduler LOGIN PASSWORD '<ROLE_PASSWORD>'
      NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOREPLICATION;
  END IF;
END $$;

GRANT USAGE ON SCHEMA public TO mindcare_scheduler;

-- Accounts and profiles: only the columns the jobs use. Never password hashes,
-- dates of birth or phone numbers.
GRANT SELECT (id, email, full_name, is_active, approval_status, role)
  ON accounts_user TO mindcare_scheduler;
GRANT SELECT (id, user_id, timezone)
  ON patients_patientprofile TO mindcare_scheduler;
GRANT SELECT (id, user_id, timezone)
  ON psychologists_psychologistprofile TO mindcare_scheduler;

-- Reminders: read only
GRANT SELECT ON
  appointments_session,
  relationships_carerelationship,
  recommendations_careplan,
  recommendations_careplangoal,
  recommendations_careplantask,
  recommendations_taskcompletion,
  journals_moodcheckin,
  notifications_reminderpreference
TO mindcare_scheduler;

-- Reminders write notifications and sent records; maintenance deletes old ones
GRANT SELECT, INSERT, DELETE ON
  notifications_notification,
  notifications_sentreminder
TO mindcare_scheduler;

-- Maintenance: old reset codes and old SOS coordinates
GRANT SELECT, DELETE ON accounts_passwordresetcode TO mindcare_scheduler;
GRANT SELECT (id, created_at, coordinates), UPDATE (coordinates)
  ON emergency_sosevent TO mindcare_scheduler;

-- Community support (6.8): erase deleted posts and comments
GRANT SELECT, DELETE ON
  communities_post,
  communities_comment,
  communities_reaction,
  communities_hiddenpost
TO mindcare_scheduler;
GRANT SELECT, UPDATE (post_id, comment_id)
  ON moderation_contentcase TO mindcare_scheduler;

-- AI chat (6.7): delete conversations idle for 30 days
GRANT SELECT, DELETE ON
  chat_conversation,
  chat_chatmessage
TO mindcare_scheduler;
GRANT SELECT, UPDATE (conversation_id)
  ON chat_chatsafetyflag TO mindcare_scheduler;

DO $$
DECLARE seq text;
BEGIN
  FOREACH seq IN ARRAY ARRAY[
    pg_get_serial_sequence('notifications_notification', 'id'),
    pg_get_serial_sequence('notifications_sentreminder', 'id')
  ] LOOP
    EXECUTE format('GRANT USAGE ON SEQUENCE %s TO mindcare_scheduler', seq);
  END LOOP;
END $$;

ALTER ROLE mindcare_scheduler SET statement_timeout = '60s';

COMMIT;
```

To change the password later:
`ALTER ROLE mindcare_scheduler PASSWORD '<ROLE_PASSWORD>';` and update the
`SCHEDULER_DATABASE_URL` secret.

**Check:** the first query returns `t`. The second should return no rows: a
table with row-level security and no policy silently shows the role nothing.

```sql
SELECT rolcanlogin FROM pg_roles WHERE rolname = 'mindcare_scheduler';

SELECT relname FROM pg_class
 WHERE relrowsecurity AND relnamespace = 'public'::regnamespace
   AND has_table_privilege('mindcare_scheduler', oid, 'DELETE');
```

**When a later module adds a reminder or a purge on another table, add its grant
to this script.**

## 5. GitHub secrets and variables

Repository → Settings → Secrets and variables → Actions.

| Name | Kind | Purpose and source | Needed |
|---|---|---|---|
| `SCHEDULER_DATABASE_URL` | secret | Supabase → Connect → **Session pooler** (port 5432), user `mindcare_scheduler.<project-ref>`, the password from step 4 | required |
| `SCHEDULER_SECRET_KEY` | secret | a new random value, not Render's: `python -c "import secrets; print(secrets.token_urlsafe(50))"` | required |
| `EMAIL_PROVIDER` | variable | same as on Render. **Unset = no reminder emails** | required for emails |
| `EMAIL_PROVIDER_API_KEY` | secret | same as on Render | required for emails |
| `DEFAULT_FROM_EMAIL` | variable | same as on Render | required for emails |
| `DEFAULT_FROM_NAME` | variable | same as on Render | optional |
| `SUPPORT_EMAIL` | variable | same as on Render | optional |
| `RENDER_SERVICE_URL` | variable | AI service URL, for the keep-alive workflow | required for keep-alive |

The scheduler must **not** get `FIELD_ENCRYPTION_KEY`, storage keys or Redis.

**Check** (names only; no values are shown):

```powershell
gh secret list
```

```powershell
gh variable list
```

Then run both scheduler workflows as dry runs:

```powershell
gh workflow run backend-scheduler-maintenance.yml -f dry_run=true
```

```powershell
gh workflow run backend-scheduler-reminders.yml -f dry_run=true
```

```powershell
gh run list --limit 5
```

Both should succeed, and each log ends with one JSON line of counts. A dry run
with nothing to delete doesn't exercise every `DELETE` grant, so run step 4's
script again whenever a release adds a module.

## 6. Post-deploy commands

Render's free tier has no shell, so these run on your computer, from
`MindCare Backend` with the virtualenv active and your local `.env` in place.
Put the production values into the `PROD_*` variables in that PowerShell window
first (from Render and your password manager). Each command clears the real
variables when it finishes. Close the window afterwards.

### Refresh the "MindCare admins" permissions

Run after any release that changes what ordinary admins can edit. Otherwise the
group is only updated when an admin is next created or demoted.

```powershell
if (-not $env:PROD_DATABASE_URL) { throw "PROD_DATABASE_URL is not set" }; $env:DATABASE_URL = $env:PROD_DATABASE_URL; try { python manage.py shell -c "from apps.accounts.services import ensure_admin_group as g; print(g().permissions.count())" } finally { Remove-Item Env:DATABASE_URL }
```

**Check:** it prints a number above 0, and an ordinary admin sees the content
sections in `/admin/`.

### Demo data (optional)

It needs the production encryption key: with any other key the demo's health data
can't be read by the server. It needs the bucket variables too, or the demo files
stay on your computer. `PROD_DEMO_PASSWORD` is one you choose.

```powershell
$n = "DATABASE_URL","FIELD_ENCRYPTION_KEY","DEMO_PASSWORD","SUPABASE_S3_BUCKET","SUPABASE_S3_ENDPOINT","SUPABASE_S3_REGION","SUPABASE_S3_ACCESS_KEY_ID","SUPABASE_S3_SECRET_ACCESS_KEY"; $n | ForEach-Object { $v = [Environment]::GetEnvironmentVariable("PROD_$_"); if (-not $v) { throw "PROD_$_ is not set" }; Set-Item "Env:$_" $v }; try { python manage.py seed_demo } finally { $n | ForEach-Object { Remove-Item "Env:$_" -ErrorAction SilentlyContinue } }
```

**Check** (read-only; `ADMIN_EMAIL` and `ADMIN_PASSWORD` add the admin checks):

```powershell
if (-not $env:PROD_DEMO_PASSWORD) { throw "PROD_DEMO_PASSWORD is not set" }; $env:DEMO_PASSWORD = $env:PROD_DEMO_PASSWORD; try { python scripts/smoke_check.py https://mindcare-ajri.onrender.com } finally { Remove-Item Env:DEMO_PASSWORD }
```

Every line should say `PASS`.
