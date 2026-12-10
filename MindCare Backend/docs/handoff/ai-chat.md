# Handoff: AI chat assistance (6.7)

Base: `/api/v1/chat/`. Bearer JWT. Decisions: `docs/decisions.md` (2026-12-11).
Field rules and messages: `docs/validation-rules.md`. Patients only, except the admin
flags. Aida is **not a psychologist**: never present it as one.

## Patient (MindCare App, the "Aida" screens)

### `GET notice/` and `POST notice/` (before the first message)
```json
{"version": "2026-12-11", "text": "Aida is an AI assistant, not a psychologist, …",
 "accepted": false, "accepted_at": null}
```
Show `text` with an "I understand" button that sends `{"version": "<version>"}`. Any chat
write before accepting answers **409** `{"detail": "Please read and accept the chat notice
first.", "code": "notice_required"}`: show the notice again. `accepted` turns false when the
wording changes. Also show a short line above the input: "Aida is an AI, not a
psychologist. In an emergency, use SOS."

### `GET/PUT preferences/` — the "Aida personality" screen
`{"tone": "gentle"}`; `gentle`, `direct`, `playful`, `analytical`. Style only.

### Conversations
- `POST conversations/` → 201 `{"id","status":"open","message_count":0,"created_at","updated_at","closed_at":null}`.
  Closes the open one. 6th in 24 h → 400 `You can start up to 5 conversations a day.`
- `GET conversations/` → paginated list, newest first (no message text).
- `GET conversations/{id}/` → the conversation plus `messages` (oldest first).
- `POST conversations/{id}/close/` → "End chat".
- `DELETE conversations/{id}/` → 204. Conversations are deleted 30 days after the last message.

### `POST conversations/{id}/messages/` `{"text": "I can't sleep."}`
Can take up to a minute (the AI wakes up): keep the "Aida is typing…" state. **201**:
```json
{
  "conversation": {"id": 4, "status": "open", "message_count": 2, …},
  "message": {
    "id": 9, "role": "assistant", "text": "…", "safety": "none", "answered": true,
    "created_at": "…",
    "actions": [
      {"type": "wellness", "label": "Sleep resources", "category": "sleep",
       "note": "General resources from the MindCare library, not a personal plan. …",
       "items": [{"id": 3, "title": "Wind-down routine", "kind": "practice"}]},
      {"type": "message_psychologist", "label": "Message your psychologist", "relationship_id": 12}
    ]
  },
  "emergency": null
}
```
Action types: `wellness` (open the library item, or the category if `items` is empty: the
library may have nothing published yet), `message_psychologist` (the messaging screen for
`relationship_id`), `find_psychologist` (the directory), `check_in`, `journal`, `sos`.
Show `note` under wellness links.

**`safety`:**
- `none`: normal reply.
- `concern`: normal reply; show a soft card ("It might help to talk to your psychologist"
  plus the SOS button).
- `crisis`: `text` is a fixed safety message, and `emergency` holds exactly what
  `GET /emergency/resources/` returns (message, helplines, hospitals, NGOs, psychologist).
  Show it as the SOS screen inside the chat, with a big **Press SOS** button calling
  `POST conversations/{id}/sos/` (same body and answer as `POST /emergency/sos/`, never
  throttled). **Never press SOS automatically.**

**Errors:** 400 (text rule, conversation ended, last message unanswered), 404, 409 (notice),
429 (20 per 10 minutes, 100 a day), **503**
`{"detail": "Aida is waking up. Please try again in a minute. If you need help now, use SOS or message your psychologist.", "message_id": 8}`:
show `detail` and a "Try again" button calling `POST conversations/{id}/retry/` (same 201
answer). The user's message is already saved (`answered: false`); don't resend it as a
new message.

Replace `CheckinProvider.replyHandler` with these calls; delete the mock "not connected"
reply once wired. Keep SOS reachable on the chat screen at all times.

## Admin (MindCare Web)
- `GET admin/flags/?status=open&level=crisis` → paginated `[{"id","level","status","created_at",
  "patient": {"id","role","display_name","is_real_name"},"psychologist_notified","sos_event_id",
  "reviewed_by_id","reviewed_at"}]`. Pseudonyms for private patients. **No message text exists
  here, by design.** `status=open` is oldest first. Put it next to the SOS log.
- `GET admin/flags/{id}/` (audited; reveals the patient) adds `patient_email`, `patient_phone`.
- `POST admin/flags/{id}/review/` → marks it followed up.
- Notification type `chat_crisis_admin` (target `chat_safety_flag`) opens the flag.

## Psychologist (MindCare Web)
No chat access. Notification `chat_crisis` (target `care_relationship`): "One of your patients
may be in crisis… Their messages stay private." Open the patient page.

## AI service contract (MindCare AI)
`POST /chat` with header `X-Service-Token: <AI_SERVICE_TOKEN>`:
```json
{"messages": [{"role": "user", "text": "…"}, {"role": "assistant", "text": "…"}],
 "tone": "gentle", "context": {"has_psychologist": true, "country": "PK"}}
```
→ 200 `{"reply": "…", "safety": "none|concern|crisis", "suggestions": ["wellness:sleep", "psychologist"]}`.
`suggestions` codes: `wellness:<nutrition|exercise|yoga|stress_reduction|mindfulness|relaxation|sleep>`,
`psychologist`, `check_in`, `journal`, `sos`; others are dropped, at most 2 kept. An unknown
`safety` or an empty `reply` is treated as the AI being down (503 to the patient).
Missing/wrong token → 401. Never log message text.
