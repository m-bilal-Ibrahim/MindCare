# MindCare engineering standards

Status of every standard. Keep this file up to date when one changes.

- **done**: was already in place before 2026-12-28.
- **done today**: added on 2026-12-28.
- **later**: not done; the reason is given.

Paths are relative to `MindCare Backend/` unless they start with `MindCare `.

## Performance

| Standard | Status | Where / why |
|---|---|---|
| Database connection reuse | done (2026-12-29) | `CONN_MAX_AGE` 60 s with health checks (`config/settings/base.py`, `DB_CONN_MAX_AGE`), for Supabase's session pooler. |
| Redis cache | done today | `core/caching.py`: directory, reference data, motivation content, wellness library (60 s, cleared on write). Public stats were already cached (`apps/stats/selectors.py`). Nothing per-patient is cached. |
| Search debounce | later (partly done) | Done: Web city field (`MindCare Web/src/components/forms/CityField.tsx`), App circles, city and activity searches. Other search boxes have not been audited. Frontend work. |
| Lazy images | later (partly done) | Done on a few Web landing sections (`loading="lazy"`). App and admin screens not audited. Frontend work. |
| WebP | done today (uploads) | `core/files.py`: profile photos and wellness covers are stored as WebP. Credential documents and payment screenshots keep their format (they are evidence, not display images). Static Web images (`MindCare Web/public/*.jpg`) are still JPG: later, frontend work. |
| Pagination | done today (opt-in on some lists) | `core/pagination.py`. Large lists were already paginated. Lists that returned a plain array now paginate when `page` or `page_size` is sent, so current Web and App are unaffected. Making it the default is later: it needs both frontends to page. Short fixed lists (reference data, levels, badges, emergency contacts) stay whole. |
| N+1 queries | done today | `core/tests/test_query_counts.py` pins the query count of the main list endpoints. |
| Brotli / gzip | done today | JSON: `core/middleware.py` (gzip, skipped on responses that carry tokens or one-time secrets, because of BREACH). Static: WhiteNoise with Brotli (`config/settings/prod.py`). |
| Skeletons | done | `MindCare Web/src/components/common/Skeleton.tsx`. App uses spinners in places: later, frontend work. |
| Optimistic UI | later | Not audited. Frontend work; only safe for low-risk actions (favourites, reactions, mark read). |
| Layout shift | later | Skeletons reduce it; no CLS measurement yet. Frontend work. |
| Responsive | done | Web uses Tailwind breakpoints; App uses `MediaQuery` / `LayoutBuilder`. No device-by-device audit. |
| Empty states | done | Required by the definition of done (`CLAUDE.md`). Not re-audited today. |
| Transitions | done | `framer-motion` with `MotionConfig` (`MindCare Web/src/App.tsx`); Flutter's default page transitions. |
| Per-page aggregate endpoints | done today | `apps/dashboard/`: `patient-home`, `psychologist-today`, `admin-overview`. Web and App do not call them yet: later. |
| API timeouts | done today | Every outbound call has a timeout: AI (`apps/ai`, `apps/chat`), email, Stripe, email-domain lookup, storage (S3 connect/read timeouts in `config/settings/base.py`), Redis and the database connection. |
| P95 latency | done today (measurement) | `core/middleware.py` logs method, route, status and ms. Compute P95 from Render logs. No target or alert yet: later. |

## Security and privacy

| Standard | Status | Where / why |
|---|---|---|
| Argon2id | done today | `PASSWORD_HASHERS` in `config/settings/base.py`; old PBKDF2 passwords are re-hashed at the next login. |
| k-anonymity | done today | `core/privacy.py`: admin overview counts 1-4 show as `"<5"` (work queues such as open SOS alerts stay exact); AI training export generalised and suppressed (`apps/recommendations/selectors.py`). See `docs/decisions.md`, 2026-12-28. |
| Keys on server only | done | All secrets come from environment variables (`config/settings/base.py`); Web and App call only our API. |
| RBAC | done | `core/permissions.py` plus per-app object-level ownership checks. |
| SQL injection | done | Django ORM; the only raw SQL (`apps/notifications/services.py`) is parameterised advisory locking. |
| Rate limiting | done | DRF throttles (`DEFAULT_THROTTLE_RATES`), shared through Redis. |
| Secure cookies | done today | `config/settings/prod.py`: Secure, HttpOnly, SameSite, HSTS, proxy SSL header. The API itself uses JWT headers; cookies are only for Django admin. |

## Reliability and operations

| Standard | Status | Where / why |
|---|---|---|
| Circuit breakers | done today | `core/circuit.py`, used by the AI client: opens after repeated failures, retries after 60 s, answers 503. Email and Stripe have timeouts only: later. |
| Idempotency keys | done (payments) | Stripe calls (`integrations/stripe_client/client.py`); one checkout page per payment. No general `Idempotency-Key` header on our own API: later, booking already rejects double slots in the database. |
| Stateless servers | done | JWT auth, shared Redis, uploads in object storage (check `mindcare.E002`). The circuit breaker state is in Redis too. |
| Horizontal scaling | later | The code allows it (stateless); Render's free plan runs one instance. |
| Load balancing | later | Provided by Render when there is more than one instance (paid plan). |
| Job queue | later (partly done) | Scheduled jobs run through GitHub Actions (`.github/workflows/backend-scheduler-*.yml`). Celery is configured but no worker runs (free plan). |
| Automated backups | later | Supabase free plan has no automatic backups. Needs a paid plan or a scheduled encrypted `pg_dump` to private storage (production access and a storage decision). |
| Automated rollbacks | later | Render keeps the previous deploy if a build or health check fails; rollback after that is manual in its dashboard. Database migrations are not reversed automatically. |
| Structured logging | done today (requests) | One JSON line per request (`mindcare.request`), no ids or personal data. Audit and email logs were already tagged loggers. |
| OpenTelemetry | later | Needs a collector or vendor and new packages; the request log covers latency for now. |
| Integration tests | done | API tests per app against real Postgres in CI (`.github/workflows/backend-ci.yml`). No end-to-end tests across Web/App and backend: later. |

## Product features

| Standard | Status | Where / why |
|---|---|---|
| Community photo / video | later | Posts are text only. Needs moderation for media, storage limits and a consent decision. |
| Stripe wallet | later | Out of scope by decision (`docs/decisions.md`, 6.11): no wallet, top-ups or saved cards. Stripe is test mode only. |
| IoT (wearables) | later | `apps/wearables` is a placeholder; no device or vendor API chosen. |
