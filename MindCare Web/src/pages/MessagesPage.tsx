// ============================================================
// MindCare — Therapist Console: Messages
// MindCare Backend/docs/handoff/messaging.md. The open thread is polled
// every 10 s. ?conversation=<id> or ?patient=<patient profile id> preselects.
// ============================================================

import React, { useEffect, useRef, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { Code, FileText, Link2, MoreHorizontal, Send, Video } from 'lucide-react';
import TherapistLayout from '../components/therapist/TherapistLayout';
import ConfirmSheet from '../components/therapist/ConfirmSheet';
import { ErrorPanel, LoadingPanel, relativeTime } from '../components/therapist/ApiStates';
import Avatar from '../components/common/Avatar';
import NotAvailable from '../components/common/NotAvailable';
import { CONSOLE_ROUTES, buildPatientNotesRoute } from '../constants/therapistConsole';
import { listSessions } from '../services/booking.service';
import { usePolling } from '../hooks/usePolling';
import { flattenFieldErrors } from '../services/api.service';
import {
  deleteMessage,
  getConversation,
  getMessages,
  listConversations,
  markConversationRead,
  sendMessage,
  MESSAGE_MAX,
  type Conversation,
  type ConversationDetail,
  type Message,
} from '../services/messaging.service';

const initials = (name: string) =>
  name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((w) => w[0].toUpperCase())
    .join('');

const dayLabel = (iso: string) => new Date(iso).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' });
const timeLabel = (iso: string) => new Date(iso).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' });

/** Oldest first; the newer copy of a message wins. */
const merge = (old: Message[], next: Message[]) =>
  [...new Map([...old, ...next].map((m) => [m.id, m])).values()].sort((a, b) => a.id - b.id);

// ——— Open conversation (remounted per conversation id) ———

const Thread: React.FC<{ id: number; onRead: () => void; onSent: () => void }> = ({ id, onRead, onSent }) => {
  const navigate = useNavigate();
  const [detail, setDetail] = useState<ConversationDetail | null>(null);
  const [messages, setMessages] = useState<Message[] | null>(null);
  const [nextBefore, setNextBefore] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [draft, setDraft] = useState('');
  const [sending, setSending] = useState<string | null>(null);
  const [loadingOlder, setLoadingOlder] = useState(false);
  const [toDelete, setToDelete] = useState<Message | null>(null);
  const [deleting, setDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState<string | null>(null);
  const loaded = useRef(false);
  const scroller = useRef<HTMLDivElement>(null);

  const refresh = usePolling(async () => {
    const [c, page] = await Promise.all([getConversation(id), getMessages(id)]);
    if (!c.data || !page.data) {
      const failed = c.data ? page : c;
      setError(failed.error ?? 'Couldn’t load this conversation.');
      return failed.status;
    }
    setError(null);
    setDetail(c.data);
    const rows = page.data.results;
    setMessages((prev) => merge(prev ?? [], rows));
    // Only the first load sets the "older" cursor, so polling doesn't undo "Load older".
    if (!loaded.current) setNextBefore(page.data.next_before);
    loaded.current = true;
    if (rows.some((m) => !m.is_mine && !m.read_at)) {
      const read = await markConversationRead(id);
      if (read.data) onRead();
    }
    return page.status;
  }, 10_000);

  const newestId = messages?.[messages.length - 1]?.id;
  useEffect(() => {
    const el = scroller.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, [newestId, sending]);

  const loadOlder = async () => {
    if (!nextBefore) return;
    setLoadingOlder(true);
    const res = await getMessages(id, nextBefore);
    setLoadingOlder(false);
    if (!res.data) return setNotice(res.error ?? 'Couldn’t load older messages.');
    setNotice(null);
    const rows = res.data.results;
    setMessages((prev) => merge(rows, prev ?? []));
    setNextBefore(res.data.next_before);
  };

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!draft.trim() || sending) return;
    const text = draft;
    setSending(text); // shown in the chat straight away
    setDraft('');
    setNotice(null);
    const res = await sendMessage(id, text);
    setSending(null);
    if (!res.data) {
      setDraft((typed) => typed || text); // nothing typed is lost
      const fields = res.status === 400 && res.errorBody ? flattenFieldErrors(res.errorBody) : null;
      setNotice(fields?.body ?? fields?._ ?? res.error ?? 'Couldn’t send your message.');
      if (res.status === 403) refresh(); // care ended: becomes read-only
      return;
    }
    const sent = res.data;
    setMessages((prev) => merge(prev ?? [], [sent]));
    onSent();
  };

  const remove = async () => {
    if (!toDelete) return;
    setDeleting(true);
    const res = await deleteMessage(id, toDelete.id);
    setDeleting(false);
    if (res.status !== 204) return setDeleteError(res.error ?? 'Couldn’t delete the message.');
    const gone = toDelete.id;
    setMessages((prev) => prev?.map((m) => (m.id === gone ? { ...m, body: null, is_deleted: true, can_delete: false } : m)) ?? null);
    setToDelete(null);
  };

  if (!detail || !messages)
    return (
      <div className="p-6">
        {error ? (
          <ErrorPanel
            message={error}
            onRetry={() => {
              setError(null);
              refresh();
            }}
          />
        ) : (
          <LoadingPanel label="Loading conversation…" />
        )}
      </div>
    );

  const name = detail.other_party.name;
  const rel = detail.relationship_id;

  // This patient's next confirmed session; without one the session page says so.
  const startSession = async () => {
    const res = await listSessions('upcoming');
    const next = res.data
      ?.filter((s) => s.relationship_id === rel && s.status === 'confirmed' && new Date(s.ends_at).getTime() > Date.now())
      .sort((a, b) => a.starts_at.localeCompare(b.starts_at))[0];
    if (next) navigate(`${CONSOLE_ROUTES.IN_SESSION}?session=${next.id}`);
    else setNotice(res.error ?? 'No confirmed session with this patient.');
  };

  return (
    <>
      <div className="flex items-center gap-3 px-6 py-4 border-b border-gray-100">
        <Avatar initials={initials(name)} />
        <div className="flex-1 min-w-0">
          <p className="font-bold text-gray-900 truncate">{name}</p>
          <p className="text-xs text-gray-500">Online status · Not available yet</p>
        </div>
        <div className="flex gap-2 shrink-0">
          <button
            type="button"
            disabled={!rel}
            title={rel ? undefined : 'Care has ended'}
            onClick={() => rel && navigate(buildPatientNotesRoute(rel))}
            className="inline-flex items-center gap-1.5 border border-gray-200 text-gray-700 text-xs font-semibold px-3 py-2 rounded-lg disabled:opacity-40"
          >
            <FileText size={13} aria-hidden="true" /> Notes
          </button>
          <button
            type="button"
            disabled={!rel} title={!rel ? 'Choose a conversation first' : undefined}
            onClick={startSession}
            className="inline-flex items-center gap-1.5 bg-gray-900 text-white text-xs font-semibold px-3 py-2 rounded-lg hover:bg-gray-800 disabled:opacity-40"
          >
            <Video size={13} aria-hidden="true" /> Start session
          </button>
          <button
            type="button"
            disabled
            title="Not available yet"
            aria-label="More options"
            className="w-8 h-8 rounded-lg border border-gray-200 flex items-center justify-center text-gray-500 disabled:opacity-40"
          >
            <MoreHorizontal size={14} />
          </button>
        </div>
      </div>

      <div ref={scroller} className="flex-1 min-h-[16rem] overflow-y-auto px-6 py-6 space-y-4">
        {nextBefore && (
          <div className="text-center">
            <button type="button" onClick={loadOlder} disabled={loadingOlder} title={loadingOlder ? 'Please wait…' : undefined} className="text-xs font-semibold text-gray-600 border border-gray-200 px-3 py-2 rounded-lg hover:border-gray-400 disabled:opacity-50">
              {loadingOlder ? 'Loading…' : 'Load older'}
            </button>
          </div>
        )}
        {messages.length === 0 && <p className="text-center text-sm text-gray-500">No messages yet.</p>}
        {messages.map((m, i) => {
          const date = dayLabel(m.created_at);
          return (
            <React.Fragment key={m.id}>
              {(i === 0 || dayLabel(messages[i - 1].created_at) !== date) && (
                <p className="text-center text-xs font-semibold tracking-widest text-gray-400 uppercase py-2">{date}</p>
              )}
              <div className={`flex ${m.is_mine ? 'justify-end' : 'justify-start'}`}>
                <div className={`max-w-md ${m.is_mine ? 'items-end' : 'items-start'} flex flex-col`}>
                  <div
                    className={`px-4 py-3 rounded-2xl text-sm leading-relaxed whitespace-pre-wrap break-words ${
                      m.is_mine ? 'bg-gray-900 text-white' : 'bg-[#F5F0E8] text-gray-800'
                    }`}
                  >
                    {m.is_deleted ? <span className="italic opacity-70">Message deleted</span> : m.body}
                  </div>
                  <p className="text-xs text-gray-400 mt-1 px-1">
                    {timeLabel(m.created_at)}
                    {m.is_mine && m.read_at && !m.is_deleted && ' · Read'}
                    {m.can_delete && (
                      <button
                        type="button"
                        onClick={() => {
                          setDeleteError(null);
                          setToDelete(m);
                        }}
                        className="ml-2 font-semibold text-gray-500 hover:text-red-600"
                      >
                        Delete
                      </button>
                    )}
                  </p>
                </div>
              </div>
            </React.Fragment>
          );
        })}

        {sending !== null && (
          <div className="flex justify-end" role="status">
            <div className="max-w-md">
              <p className="bg-gray-900 text-white text-sm rounded-2xl px-4 py-3 whitespace-pre-wrap break-words opacity-70">{sending}</p>
              <p className="text-xs text-gray-400 mt-1 text-right">Sending…</p>
            </div>
          </div>
        )}

        <div className="bg-[#EFE9DF] border border-gray-200 rounded-2xl p-4 max-w-md">
          <p className="text-xs font-semibold text-gray-500 flex items-center gap-1.5">
            <Code size={12} aria-hidden="true" /> Aida draft reply
          </p>
          <NotAvailable className="!py-3" />
          <div className="flex gap-2">
            <button type="button" disabled title="Not available yet" className="bg-gray-900 text-white text-xs font-semibold px-3 py-2 rounded-lg disabled:opacity-40">
              Use
            </button>
            <button type="button" disabled title="Not available yet" className="bg-white border border-gray-200 text-gray-700 text-xs font-semibold px-3 py-2 rounded-lg disabled:opacity-40">
              Tweak
            </button>
          </div>
        </div>
      </div>

      <form onSubmit={submit} className="border-t border-gray-100 p-4">
        {error && (
          <p role="alert" className="text-xs text-red-600 mb-2">
            Couldn’t refresh: {error}
          </p>
        )}
        <p className="text-xs text-amber-800 bg-amber-50 rounded-xl px-3 py-2 mb-2">
          {detail.safety_notice}{' '}
          <Link to={CONSOLE_ROUTES.ALERTS} className="font-semibold underline">
            SOS alerts
          </Link>
        </p>
        {detail.can_send ? (
          <>
            <textarea
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
              maxLength={MESSAGE_MAX}
              rows={2}
              aria-label={`Message to ${name}`}
              placeholder={`Write to ${name.split(' ')[0]}…`}
              className="w-full px-4 py-3 text-sm border border-gray-200 rounded-xl focus:outline-none focus:ring-2 focus:ring-gray-900 bg-white resize-none mb-2"
            />
            {notice && (
              <p role="alert" className="text-xs text-red-600 mb-2">
                {notice}
              </p>
            )}
            <div className="flex items-center justify-between">
              <p className="text-xs text-gray-400">
                {draft.length}/{MESSAGE_MAX} · Typing indicator not available yet
              </p>
              <div className="flex items-center gap-2">
              <button type="button" disabled title="Not available yet" aria-label="Attach video" className="w-9 h-9 rounded-lg border border-gray-200 flex items-center justify-center text-gray-500 disabled:opacity-40">
                <Video size={14} />
              </button>
              <button type="button" disabled title="Not available yet" aria-label="Attach link" className="w-9 h-9 rounded-lg border border-gray-200 flex items-center justify-center text-gray-500 disabled:opacity-40">
                <Link2 size={14} />
              </button>
              <button
                type="submit"
                disabled={!draft.trim() || sending !== null} title={(!draft.trim() || sending !== null) ? sending !== null ? 'Sending…' : 'Write a message first' : undefined}
                className="inline-flex items-center gap-2 bg-gray-900 text-white text-sm font-semibold px-4 py-2.5 rounded-xl hover:bg-gray-800 disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
              >
                <Send size={14} aria-hidden="true" /> {sending ? 'Sending…' : 'Send'}
              </button>
              </div>
            </div>
          </>
        ) : (
          <p className="text-sm text-gray-500">This conversation is read-only because care with this patient has ended.</p>
        )}
      </form>

      <ConfirmSheet
        open={!!toDelete}
        title="Delete this message?"
        body="It will show as “Message deleted” to both of you."
        confirmLabel="Delete"
        tone="danger"
        busy={deleting}
        error={deleteError}
        onConfirm={remove}
        onClose={() => setToDelete(null)}
      />
    </>
  );
};

// ——— Page ———

const MessagesPage: React.FC = () => {
  const [params, setParams] = useSearchParams();
  const [conversations, setConversations] = useState<Conversation[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState('');

  const reload = usePolling(async () => {
    const res = await listConversations();
    if (res.data) {
      setConversations(res.data);
      setError(null);
    } else setError(res.error ?? 'Couldn’t load your conversations.');
    return res.status;
  }, 30_000);

  const requested = Number(params.get('conversation')) || null;
  const patient = Number(params.get('patient')) || null;
  const activeId =
    requested ?? (patient ? conversations?.find((c) => c.other_party.id === patient)?.id : conversations?.[0]?.id) ?? null;
  const noneForPatient = !requested && !!patient && !!conversations && activeId === null;

  // Pin the default choice, so a reorder on refresh doesn't switch threads.
  useEffect(() => {
    if (!requested && activeId) setParams({ conversation: String(activeId) }, { replace: true });
  }, [requested, activeId, setParams]);

  const query = search.trim().toLowerCase();
  const filtered = conversations?.filter((c) => c.other_party.name.toLowerCase().includes(query)) ?? [];

  return (
    <TherapistLayout breadcrumb={['Practice', 'Messages']}>
      <div className="grid grid-cols-1 lg:grid-cols-[280px_minmax(0,1fr)] xl:grid-cols-[360px_minmax(0,1fr)] gap-6 lg:h-[calc(100dvh-10rem)]">
        {/* Thread list */}
        <div className="bg-[#F5F0E8] flex flex-col min-h-0">
          <h1 className="text-4xl font-black text-gray-900 mb-1">Inbox</h1>
          <p className="text-sm text-gray-500 mb-4">Between-session chat with your patients</p>
          <input
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value.slice(0, 100))}
            placeholder="Search by name…"
            aria-label="Search conversations by name"
            className="w-full px-4 py-2.5 text-sm border border-gray-300 rounded-xl focus:outline-none focus:ring-2 focus:ring-gray-900 bg-white mb-4"
          />

          <div className="flex-1 overflow-y-auto -mx-1 px-1 space-y-1">
            {error && conversations && (
              <p role="alert" className="text-xs text-red-600">
                Couldn’t refresh: {error}
              </p>
            )}
            {conversations?.length === 0 && (
              <p className="text-sm text-gray-500">No conversations yet. One appears when you accept a patient’s request.</p>
            )}
            {!!conversations?.length && filtered.length === 0 && <p className="text-sm text-gray-500">No match.</p>}
            {filtered.map((c) => (
              <button
                key={c.id}
                type="button"
                onClick={() => setParams({ conversation: String(c.id) })}
                aria-current={c.id === activeId}
                className={`w-full text-left px-3 py-3 rounded-xl border-l-4 transition-colors ${
                  c.id === activeId ? 'bg-white border-gray-900' : 'border-transparent hover:bg-white/60'
                }`}
              >
                <div className="flex items-start gap-3">
                  <Avatar initials={initials(c.other_party.name)} />
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center justify-between gap-2">
                      <p className="font-bold text-gray-900 truncate">{c.other_party.name}</p>
                      <span className="text-xs text-gray-400 shrink-0">{relativeTime(c.last_message_at)}</span>
                    </div>
                    <p className="text-sm text-gray-500 truncate">{c.can_send ? 'Preview not available yet' : 'Read-only'}</p>
                  </div>
                  {c.unread_count > 0 && (
                    <span className="min-w-[1.25rem] h-5 px-1.5 rounded-full bg-orange-500 text-white text-[11px] font-bold flex items-center justify-center shrink-0">
                      {c.unread_count}
                    </span>
                  )}
                </div>
              </button>
            ))}
          </div>
        </div>

        {/* Conversation */}
        <div className="bg-white rounded-2xl shadow-sm border border-gray-100 flex flex-col min-h-0">
          {activeId ? (
            <Thread key={activeId} id={activeId} onRead={reload} onSent={reload} />
          ) : !conversations ? (
            <div className="p-6">
              {error ? (
                <ErrorPanel
                  message={error}
                  onRetry={() => {
                    setError(null);
                    reload();
                  }}
                />
              ) : (
                <LoadingPanel label="Loading conversations…" />
              )}
            </div>
          ) : (
            <p className="m-auto p-12 text-center text-sm text-gray-500">
              {noneForPatient ? 'There is no conversation with this patient.' : 'No conversation to show.'}{' '}
              <Link to={CONSOLE_ROUTES.PATIENTS} className="font-semibold underline">
                Patients
              </Link>
            </p>
          )}
        </div>
      </div>
    </TherapistLayout>
  );
};

export default MessagesPage;
