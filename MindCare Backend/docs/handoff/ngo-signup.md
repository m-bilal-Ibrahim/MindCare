# NGO sign-up: contact phone and coverage (2026-12-29)

## Sign-up (`POST /api/v1/accounts/register/`, `role: ngo`, inside `profile`)

| Field | Rule |
|---|---|
| `contact_phone` | Pakistani mobile or landline (`03001234567`, `042-35761999`, `+92…`). Stored as E.164. This is the number patients call |
| `coverage` | `{"nationwide": true}` **or** `{"provinces": ["sindh"], "cities": [12, 14]}` |

- Province codes: `GET /api/v1/reference/provinces/` (public; `?country=PK` default).
  City ids: `GET /api/v1/reference/cities/?country=PK`.
- **`REQUIRE_NGO_CONTACT` (default `false`)** — off: both new fields are optional and
  sign-up asks for what it always did (`official_phone`, `service_areas`, any country), so
  the current Web form keeps working. Such NGOs show as `missing` for an admin to fill.
  Either new field may replace its old one. On: a Pakistani contact number (`contact_phone`,
  or a Pakistani `official_phone`) and Pakistani coverage are required. Turn it on once the
  forms send them. Sending both `coverage` and `service_areas` is a 400.
- Errors come back under `profile.contact_phone` / `profile.coverage`.

## The NGO's own profile (`GET/PATCH /api/v1/ngo/me/`)

Adds `contact_phone`, `coverage` (`nationwide`, `provinces[{code,name}]`,
`cities[{id,name,country}]`) and `missing` (`["contact_phone", "coverage"]` for NGOs
that registered before this). PATCH accepts `contact_phone` and `coverage`.

## Admin (any admin)

| Method | Path | What |
|---|---|---|
| GET | `/api/v1/ngo/admin/ngos/?missing=true` | NGOs without a contact phone or coverage (paginated) |
| GET | `/api/v1/ngo/admin/ngos/{user_id}/` | one NGO |
| PATCH | `/api/v1/ngo/admin/ngos/{user_id}/` | fill `contact_phone` and / or `coverage` |

Django admin has the same "missing phone or coverage" filter. Web screens: not built.

## Reference data

New cities typed by users have no province or coordinates. An admin sets them in Django
admin (City), otherwise they only match city coverage.
