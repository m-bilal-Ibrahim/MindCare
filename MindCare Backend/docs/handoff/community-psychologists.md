# Psychologists in communities

Contract: `MindCare Web/docs/psychologist-community-api-contract.md`. No Web change is
needed for `/therapist/circles`.

## Switching it on
Off by default: psychologists get **403**. First ship the notice in the App, then set
`COMMUNITY_PSYCHOLOGISTS_ENABLED=true` on the Render web service and redeploy.

## App work (patients) before switching on
- Show `psychologists_notice` (string) on the community list, detail and composer. It is
  on every community object, along with `psychologists_visible_since` (null until on).
- Mark items with `author.is_psychologist: true`; their `author.name` is a real name.
- Activities: `organiser_is_psychologist`, `organiser_name`.
- Communities: `creator_is_psychologist`.
- A psychologist can be blocked like any member.

Psychologists never see posts, comments or activities created before
`psychologists_visible_since`.

## What an approved, active psychologist can call (under `/api/v1/communities/`)
| Call | Notes |
|---|---|
| `GET /` (`?search=`, `?topic=`), `GET {id}/` | no join needed |
| `GET/POST {id}/posts/`, `GET/POST posts/{id}/comments/` | named; `is_anonymous: true` → 400 |
| `DELETE posts/{id}/`, `comments/{id}/` | own only |
| `GET/POST {id}/activities/`, cancel own | |
| `POST reports/` | `target: "post"` only |
| `GET me/`, `GET/POST applications/`, `POST /` | creating a community needs admin approval |
| `POST {id}/join/`, `leave/`, `close/` | close: own community |

Feed, reactions, hide, block and sign-up stay patient-only (403).

Every patient author appears to a psychologist as
`{"name": "<community nickname>", "is_anonymous": true, "is_creator": false, "is_psychologist": false}`.

## Admins
`GET admin/communities/` now has `member_count`, `post_count`, `comment_count`,
`activity_count`, `open_case_count` and `creator_is_psychologist`. No post content.
