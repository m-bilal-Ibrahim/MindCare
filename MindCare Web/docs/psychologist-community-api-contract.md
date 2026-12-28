# Contract: psychologists in the community

Web page: `/therapist/circles` ("Community", `src/pages/CirclesPage.tsx`). Built and
waiting: today every community endpoint answers 403 to a psychologist, and the page then
says the community isn't open to psychologists yet. No web change is needed afterwards.

## What to open

Let **approved, active psychologists** use these endpoints, with the same shapes as
`MindCare Backend/docs/handoff/community.md`:

| Method | Path | For a psychologist |
|---|---|---|
| GET | `communities/` | Open communities (`?search=`, `?topic=`). No join needed |
| GET, POST | `communities/{id}/posts/` | Read; write with `{"body", "is_anonymous": false}` |
| DELETE | `communities/posts/{id}/` | Own posts only |
| GET, POST | `communities/posts/{id}/comments/` | Read; answer with `{"body", "is_anonymous": false}` |
| GET, POST | `communities/{id}/activities/` | Read; organise (same body as a creator) |
| POST | `communities/reports/` | Report a post |

## Rules

- `author` needs one new field, `is_psychologist` (true / false). The web and the app show a
  verified mark from it.
- A psychologist always writes under their real name: refuse `is_anonymous: true`.
- Patients stay as private as they are now. Never tell a psychologist that a nickname
  belongs to one of their own patients: no user id, no relationship id.
- No removing people and no deleting other people's posts: that stays with creators and
  admins. Psychologists report instead.
- Reads and writes by psychologists go in the audit log.

## Decision for the team

Patients joined under "patients only". Before switching this on, tell members in the app
that verified psychologists can read and answer posts.
