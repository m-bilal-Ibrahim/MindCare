# 6.8 Community Support: agreed requirements and plan (backend)

Status: requirements agreed 2026-12-01 ("all A" to 13 questions, defaults accepted);
plan approved and built the same day (backend). Branch `community-support`, from
`main` at `5be7726`.

## 1. Agreed requirements

**People**
- Members are **patients only** (Q1). Admins moderate. Psychologists and NGOs get 403.
- A patient with a **public profile** applies to create communities (story and
  motivation). An admin approves or rejects. One pending application at a time; a
  rejected person can reapply after 30 days.
- An approved creator can run **up to 3 open communities** (Q2).
- Joining is **instant**; only members read posts (Q3). Others see the name,
  description, topic and member count.

**Content**
- **Text only** (Q5): posts, comments (one level), heart and hug reactions on posts (Q6).
- Posts and comments are **anonymous by default**; a public-profile author may show
  their real name. An anonymous item stays anonymous forever (Q4).
- Content appears **immediately** (Q7). No editing: delete and post again.
- A member can **hide a post** and **block a member**.

**Activities** (Q8, Q9)
- Walk, coffee, meal, hike or other, with date, city, meeting place and spots.
- Only the **community creator** organises; members sign up or withdraw.
- The meeting place shows **only to the organiser and signed-up members**.

**Safety**
- The creator removes posts, comments and members in their own community; admins can
  remove anything (Q10).
- Every report reaches admins **immediately**, one case per item, self-harm and threats
  first, then most reported (Q11).
- A ban is **community-only**, 7, 15 or 30 days, lifts by itself, and never touches
  therapy or SOS (Q12).
- A self-harm report shows the reporter the **safety notice and helplines**. Nobody else
  is alerted automatically (Q13).

**Not included:** photos and video, private chat, "Peer Talk" calls, paid outings,
ratings, points, word filtering, Web and App screens (partner; handoff document).

## 2. Choices made while planning (please check)

1. **Anonymous nickname is per community** (for example `Member-4f2a9c`), not the
   app-wide pseudonym. Otherwise a person who changes between public and private could
   have anonymous posts linked to their real name. Named posts still go through
   `get_patient_display_identity()`.
2. **Blocking never links identities:** blocking an anonymous author hides only their
   anonymous items in that community; blocking a named author hides only named items.
3. **No member list.** The creator removes a person through one of their posts or
   comments. An organiser sees the number signed up and the names of public profiles only.
4. A removed member can't rejoin that community.
5. A ban also stops applying, creating communities, organising and signing up for
   activities. Reading and reporting still work. The member sees the end date and reason.
6. A creator who turns their profile private keeps their communities (shown under the
   pseudonym) but can't create communities or activities until public again.
7. An admin can revoke creator approval.
8. Closing a community makes it read-only and hidden from discovery.
9. Upcoming activities are cancelled when the community closes or the organiser is
   banned, removed or deactivated. A deactivated account's content is hidden.
10. Admins are notified of a new creator application.

## 3. Design

**Apps.** `apps/communities` owns applications, communities and content.
`apps/moderation` owns content cases, reports and bans (decisions.md 2026-10-06).

| Model | Holds |
|---|---|
| `CreatorApplication` | story, motivation (encrypted), status, review |
| `Community` | creator, name (unique), description, topic, open / closed / removed |
| `Membership` | community, patient, nickname, active / left / removed |
| `Post`, `Comment` | author, text (encrypted), anonymous flag, soft delete |
| `Reaction`, `HiddenPost`, `Block` | one row per choice |
| `Activity`, `ActivitySignup` | type, title, time, city, spots; description and meeting place encrypted |
| `ContentCase`, `ContentReport` | one open case per item; reason, optional encrypted description |
| `CommunityBan` | person, end date, reason, acting admin |

**Endpoints**
- `/api/v1/communities/`: apply and my status; discover, create, detail, join, leave,
  close; my feed; posts, comments, reactions, hide, block, remove; activities, sign
  up, withdraw, cancel; report.
- `/api/v1/communities/admin/applications/`: list, read, approve, reject, revoke.
- `/api/v1/moderation/admin/content-cases/`: queue, case with its thread, dismiss,
  remove, remove and ban; list and lift bans.

**Limits** (backend rule; added to `validation-rules.md`)

| Field | Rule |
|---|---|
| Community name / description | 3-60 (organisation-name characters) / 10-1000 |
| Application story / motivation | 100-3000 / 20-1000 |
| Post / comment | message rule, 1-2000 / 1-1000 |
| Activity title / description / meeting place | 3-80 / 10-1000 / 5-200 |
| Activity time / spots | 1 hour to 90 days ahead / 2-50 |
| Topic, activity type, report reason, ban days | fixed lists |

**Privacy and security**
- Encrypted user text, nothing of it in logs, errors or notifications.
- Audited (fail closed): post, comment and application writes; every admin read of an
  application or a reported item. Member reads aren't audited.
- Throttles on every write; paginated lists; no N+1 queries (tested).
- Last spot in an activity and the 3-community limit are protected by row locks.

**Notifications** (fixed templates): application result, comment on your post (one
unread per post), activity cancelled, new application (admins).

**Clean-up:** `run_maintenance` erases deleted posts and comments after 30 days unless a
case is open, without reading encrypted columns (the scheduler has no key).

## 4. Build order (tests first in each step)

1. Applications, communities, joining.
2. Posts, comments, reactions, hide, block, feed.
3. Reports, admin queue, bans.
4. Activities.
5. Notifications, clean-up job, `seed_demo` data, documents (`handoff/community.md`,
   module-reference, decisions, tracker, validation-rules, deployment grants).

Checks before asking to commit: full test suite with warnings as errors,
`makemigrations --check`, strict API schema check, pre-commit.

No new packages and no `.env` changes. One PR; commit and push only on your approval.

**Manual production step later (not run by me):** new database grants for the
`mindcare_scheduler` role; the exact SQL will be added to `docs/deployment.md`.
