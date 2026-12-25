# Handoff: community support (6.8)

Base: `/api/v1/communities/` (patients; admin routes under `admin/`) and
`/api/v1/moderation/admin/` (admins). Bearer JWT. Decisions: `docs/decisions.md`,
"6.8 Community Support". Field rules and messages: `docs/validation-rules.md`.

## Rules the screens must reflect

- **Patients only.** Psychologists and NGOs get 403.
- **Creating communities** needs a **public profile** and an admin-approved
  application. At most 3 open communities per creator.
- **Joining is instant.** Only members read posts and activities.
- **Anonymous by default.** `is_anonymous: false` shows the real name and needs a
  public profile. An anonymous item stays anonymous. Anonymous names are a nickname
  such as `Member-4f2a9c`, **different in every community**.
- **Text only.** No photos, no editing (delete and post again).
- Posts appear **immediately**; there is no review before publishing.
- **JSON only** on these endpoints (a form post gets 415).
- Lists are paginated: `{"count", "next", "previous", "results"}`, `?page=`,
  `?page_size=` (default 20, max 50).

## Patient endpoints

| Method | Path | Notes |
|---|---|---|
| GET | `me/` | Application, `can_apply`, `can_apply_from`, `can_create`, `open_communities`, `is_profile_public`, `ban` |
| GET, POST | `applications/` | POST `{"story", "motivation"}` → 201. GET your applications (text is never returned) |
| GET | `` (the base) | Discover open communities. `?search=`, `?topic=`, `?joined=true` for yours |
| POST | `` (the base) | `{"name", "description", "topic"}` → 201 (creators) |
| GET | `{id}/` | One community card |
| POST | `{id}/join/`, `{id}/leave/` | No body. Join is safe to repeat; the creator can't leave |
| POST | `{id}/close/` | Creator, permanent: read only, hidden from discovery, activities cancelled |
| GET | `feed/` | Newest posts from all your communities |
| GET, POST | `{id}/posts/` | POST `{"body", "is_anonymous"?}` → 201 |
| GET, DELETE | `posts/{id}/` | Delete your own, or any in your community (creator) |
| GET, POST | `posts/{id}/comments/` | Oldest first. POST `{"body", "is_anonymous"?}` |
| DELETE | `comments/{id}/` | Same rule as posts |
| PUT, DELETE | `posts/{id}/reactions/{heart\|hug}/` | 204, safe to repeat |
| POST, DELETE | `posts/{id}/hide/` | Hide / unhide for yourself |
| POST | `posts/{id}/block-author/`, `comments/{id}/block-author/` | 204 |
| GET | `blocks/` | `{"id", "name", "is_anonymous", "community", "created_at"}` |
| DELETE | `blocks/{id}/` | Unblock |
| POST | `posts/{id}/remove-author/`, `comments/{id}/remove-author/` | Creator: remove that person (204 even if already gone). They can't rejoin |
| GET, POST | `{id}/activities/` | `?when=upcoming` (default) or `past`; response has `safety_notice`. POST (creator): see below |
| GET | `activities/{id}/` | The organiser also gets `attendees` |
| POST, DELETE | `activities/{id}/signup/` | POST returns the activity with `meeting_place` |
| POST | `activities/{id}/cancel/` | Creator |
| POST | `reports/` | `{"target": "post\|comment\|activity\|community", "id", "reason", "description"?}` |

Topics: `anxiety`, `depression`, `stress`, `loneliness`, `grief`, `recovery`,
`new_parents`, `family`, `relationships`, `work_study`, `faith`, `wins`, `other`.
Activity types: `walk`, `coffee`, `meal`, `hike`, `other`.
Report reasons: `self_harm`, `threats_or_violence`, `harassment`, `hate_speech`,
`dangerous_advice`, `privacy_breach`, `spam`, `inappropriate_content`, `other`.

Community card:
```json
{"id": 3, "name": "Calm Mornings", "description": "Small steps and quiet wins.",
 "topic": "anxiety", "status": "open", "creator_name": "Daniyal Shah",
 "member_count": 14, "is_member": true, "is_creator": false, "created_at": "..."}
```

Post:
```json
{"id": 41, "community": {"id": 3, "name": "Calm Mornings"},
 "body": "I sat in the park for ten minutes today.",
 "author": {"name": "Member-4f2a9c", "is_anonymous": true, "is_mine": false,
            "is_creator": false},
 "comment_count": 2, "reactions": {"heart": 3, "hug": 1},
 "my_reactions": ["hug"], "created_at": "..."}
```
Show "Creator" only when `author.is_creator` is true. Show delete when
`author.is_mine`, or when the viewer is the community's creator (`is_creator` on the
card).

Create an activity:
```json
{"activity_type": "walk", "title": "Saturday morning walk",
 "description": "A slow walk, no need to talk.",
 "meeting_place": "Gate 2 of the park, by the benches", "city": 5,
 "starts_at": "2026-12-12T09:00:00+05:00", "spots": 6}
```
`city` is an `id` from `GET /api/v1/reference/cities/?country=PK`. `meeting_place`
comes back `null` unless you organise it or have signed up. `attendees` (organiser,
detail only): `{"public_names": ["Hina Raza"], "private_count": 2}`.

Self-harm report response (show the notice and helplines, with call buttons):
```json
{"id": 9, "reason": "self_harm", "created_at": "...",
 "safety": {"notice": "Thank you for telling us. ...",
            "helplines": [{"id": 1, "name": "...", "number": "...", "description": ""}]}}
```
`safety` is `null` for every other reason. `helplines` is empty until an admin adds
helplines.

## Admin endpoints (MindCare Web)

| Method | Path | Notes |
|---|---|---|
| GET | `communities/admin/applications/?status=pending` | Longest-waiting first, no text |
| GET | `communities/admin/applications/{id}/` | With `story` and `motivation` (audited) |
| POST | `communities/admin/applications/{id}/approve/` | |
| POST | `.../reject/`, `.../revoke/` | Optional `{"reason"}` (10–500), shown to the applicant |
| GET | `communities/admin/communities/` | Cards only. `?search=`, `?status=` |
| POST | `communities/admin/communities/{id}/remove/` | Hides it from everyone |
| GET | `moderation/admin/content-cases/?status=open` | Severe first, then most reported, then oldest. No content |
| GET | `moderation/admin/content-cases/{id}/` | `case`, `content` (`post`, `comments`, `activity`, `community`), `author`, `reports` (audited) |
| POST | `.../{id}/dismiss/`, `.../{id}/remove/` | |
| POST | `.../{id}/remove-and-ban/` | `{"days": 7\|15\|30, "reason"}` |
| GET | `moderation/admin/community-bans/` | Bans in force |
| POST | `moderation/admin/community-bans/{id}/lift/` | |

An anonymous author appears to admins as the nickname plus `user_id`. To see who it
is, open `accounts/admin/users/{user_id}/` (that reveal is audited).

## Errors

| Status | When | Body |
|---|---|---|
| 400 | Bad field | `{"body": ["Post must be between 1 and 2000 characters."]}` |
| 400 | Named post, private profile | `{"is_anonymous": ["Make your profile public to post under your real name."]}` |
| 400 | State | `{"non_field_errors": ["This activity is full."]}` and similar |
| 403 | Not a member | `{"detail": "Join this community to see its posts."}` |
| 403 | Banned | `{"detail": "Your community posting is paused until 2026-12-08. Reason: Harassment or bullying."}` |
| 403 | Closed community, not an approved creator, removed member | `{"detail": "..."}` |
| 404 | Doesn't exist, or you can't see it (hidden, blocked, deleted, removed) | — |
| 415 | Not JSON | — |
| 429 | Rate limit | DRF throttle message |

Limits per user: reads 240/min; posts 30/hour; comments 60/hour; join/leave
60/hour; reactions, hide, block, delete 240/hour; sign-ups 60/hour; create, close,
organise, cancel 30/hour; applications 5/day; reports 20/day.

## Notifications

| Type | To | `target_type` / `target_id` |
|---|---|---|
| `community_application_submitted` | Admins | `community_application` |
| `community_application_approved`, `_rejected`, `community_approval_revoked` | Applicant | `community_application` |
| `community_comment` (one unread per post) | Post author | `community_post` |
| `community_activity_cancelled` | People signed up | `community_activity` |

## Screens

**App (patient)** — replaces the mock in the Circles screens:
- Circles: discover (search, topic filter), "my circles", feed (`feed/`).
- Circle detail: posts, activities, join / leave, report.
- New post: community picker, 2000-character counter, "Post anonymously" switch (on
  by default; turning it off needs a public profile).
- **Change the mock text** "Posts are reviewed for safety before appearing" (posts
  appear immediately) and "Posts here are always anonymous" (public profiles may
  show their name).
- Post menu: report, hide, block (and remove member for the creator).
- Blocked people, with unblock.
- "Become a creator": status from `me/`, application form, reason if rejected.
- Create circle; organise an activity; sign up; show the `safety_notice`.
- Ban banner from `me/.ban`.
- Notification bell: open the post, activity or application.

**Not backed by this module:** member counts as "1.2k" text (use `member_count`),
"Peer Talk" voice calls and listeners, paid outings and ratings.

**Web (admin)** — replaces the mock moderation page: creator applications queue,
content cases (queue and detail with thread), actions dismiss / remove / remove and
ban, active bans with lift, community list with remove. The mock's photos,
listeners, automatic flagging and "message the author" are not part of this module.

## Demo data

`seed_demo` adds "Calm Mornings (demo)", run by demo patient 2 (Daniyal, now with
a public profile), joined by demo patient 1 (Hina): two posts, a comment, a
reaction, a walk in 7 days and one open report.
