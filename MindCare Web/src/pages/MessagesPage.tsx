// ============================================================
// MindCare — Therapist Console: Messages
// MindCare Backend/docs/handoff/messaging.md. The open thread is polled
// every 10 s. ?conversation=<id> or ?patient=<patient profile id> preselects.
// Laid out like WhatsApp: chat list on the left, the chat on the right (one at a
// time on phones). One tick = sent, two blue ticks = read.
// ============================================================

import React, { useEffect, useLayoutEffect, useRef, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { ArrowLeft, Check, CheckCheck, ChevronDown, Clock, FileText, MessageCircle, Search, SendHorizontal, ShieldAlert, Smile, Trash2, Video } from 'lucide-react';
import TherapistLayout from '../components/therapist/TherapistLayout';
import ConfirmSheet from '../components/therapist/ConfirmSheet';
import { ErrorPanel, LoadingPanel } from '../components/therapist/ApiStates';
import { SkeletonChat, SkeletonRows } from '../components/common/Skeleton';
import Avatar from '../components/common/Avatar';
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

const daysAgo = (iso: string) => {
  const midnight = (d: Date) => new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime();
  return Math.round((midnight(new Date()) - midnight(new Date(iso))) / 86_400_000);
};
const dayLabel = (iso: string) => {
  const n = daysAgo(iso);
  if (n <= 0) return 'Today';
  if (n === 1) return 'Yesterday';
  return new Date(iso).toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric' });
};
const timeLabel = (iso: string) => new Date(iso).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' });

/** In the chat list: the time today, then "Yesterday", then the date. */
const listTime = (iso: string | null) => {
  if (!iso) return '';
  const n = daysAgo(iso);
  return n <= 0 ? timeLabel(iso) : n === 1 ? 'Yesterday' : new Date(iso).toLocaleDateString('en-GB', { day: '2-digit', month: '2-digit', year: '2-digit' });
};

const AVATAR_COLORS = ['bg-teal-600', 'bg-orange-600', 'bg-violet-600', 'bg-rose-600', 'bg-sky-600', 'bg-amber-600', 'bg-emerald-700'];
const colorOf = (id: number) => AVATAR_COLORS[id % AVATAR_COLORS.length];

const EMOJIS = ['🙂', '😊', '😄', '🤗', '😌', '😔', '😢', '😮', '👍', '👏', '🙏', '💪', '🤝', '❤️', '💚', '🌿', '🌸', '☀️', '🌙', '⭐', '🎉', '✅', '📅', '📝'];

/** Oldest first; the newer copy of a message wins. */
const merge = (old: Message[], next: Message[]) =>
  [...new Map([...old, ...next].map((m) => [m.id, m])).values()].sort((a, b) => a.id - b.id);

// ——— Open conversation (remounted per conversation id) ———

const Thread: React.FC<{ id: number; onRead: () => void; onSent: () => void; onBack: () => void; onLatest: (m: Message) => void }> = ({ id, onRead, onSent, onBack, onLatest }) => {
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
  const box = useRef<HTMLTextAreaElement>(null);
  const atBottom = useRef(true);
  /** Distance from the end before older messages were added on top. */
  const keep = useRef<number | null>(null);
  const [away, setAway] = useState(false);
  const [unseen, setUnseen] = useState(0);
  const [emojis, setEmojis] = useState(false);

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

  const newest = messages?.[messages.length - 1];
  const toBottom = (behavior: ScrollBehavior = 'smooth') => {
    scroller.current?.scrollTo({ top: scroller.current.scrollHeight, behavior });
    setUnseen(0);
  };

  // New message: follow it, unless the reader has scrolled up to read older ones.
  const first = useRef(true);
  const lastId = useRef<number | null>(null);
  useEffect(() => {
    if (!newest) return;
    onLatest(newest);
    if (lastId.current === newest.id) return; // the same message, now deleted
    lastId.current = newest.id;
    if (first.current || atBottom.current || newest.is_mine) toBottom(first.current ? 'instant' : 'smooth');
    else setUnseen((n) => n + 1);
    first.current = false;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [newest?.id, newest?.is_deleted]);
  useEffect(() => {
    if (sending !== null) toBottom();
  }, [sending]);
  // Older messages arrive on top: stay on the message being read.
  useLayoutEffect(() => {
    const el = scroller.current;
    if (el && keep.current !== null) el.scrollTop = el.scrollHeight - keep.current;
    keep.current = null;
  }, [messages]);

  const onScroll = () => {
    const el = scroller.current!;
    atBottom.current = el.scrollHeight - el.scrollTop - el.clientHeight < 80;
    setAway(!atBottom.current);
    if (atBottom.current) setUnseen(0);
    if (el.scrollTop < 60 && !loadingOlder) loadOlder();
  };

  // The box grows with the text, up to about six lines.
  useLayoutEffect(() => {
    const el = box.current;
    if (!el) return;
    el.style.height = 'auto';
    el.style.height = `${Math.min(el.scrollHeight, 140)}px`;
  }, [draft]);

  const addEmoji = (emoji: string) => {
    const el = box.current;
    const at = el?.selectionStart ?? draft.length;
    setDraft((d) => (d.slice(0, at) + emoji + d.slice(el?.selectionEnd ?? at)).slice(0, MESSAGE_MAX));
    requestAnimationFrame(() => {
      el?.focus();
      el?.setSelectionRange(at + emoji.length, at + emoji.length);
    });
  };

  const loadOlder = async () => {
    if (!nextBefore) return;
    setLoadingOlder(true);
    const res = await getMessages(id, nextBefore);
    setLoadingOlder(false);
    if (!res.data) return setNotice(res.error ?? 'Couldn’t load older messages.');
    setNotice(null);
    const rows = res.data.results;
    if (scroller.current) keep.current = scroller.current.scrollHeight - scroller.current.scrollTop;
    setMessages((prev) => merge(rows, prev ?? []));
    setNextBefore(res.data.next_before);
  };

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!draft.trim() || sending) return;
    const text = draft;
    setSending(text); // shown in the chat straight away
    setDraft('');
    setEmojis(false);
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
          <LoadingPanel label="Loading conversation…">
            <SkeletonChat />
          </LoadingPanel>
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

  const headerButton =
    'inline-flex items-center gap-2 h-10 px-3 rounded-full text-sm font-semibold text-gray-700 hover:bg-black/5 disabled:opacity-40';

  return (
    <>
      <div className="flex items-center gap-3 px-3 sm:px-5 py-2.5 bg-[#F7F3EC] border-b border-black/5">
        <button type="button" onClick={onBack} aria-label="Back to chats" className="lg:hidden w-9 h-9 rounded-full flex items-center justify-center text-gray-700">
          <ArrowLeft size={20} />
        </button>
        <Avatar initials={initials(name)} color={colorOf(detail.other_party.id)} />
        <div className="flex-1 min-w-0">
          <p className="font-bold text-gray-900 truncate">{name}</p>
          <p className="text-xs text-gray-500">{detail.can_send ? 'Your patient' : 'Care has ended'}</p>
        </div>
        <button
          type="button"
          disabled={!rel}
          title={rel ? 'Therapy notes' : 'Care has ended'}
          aria-label="Therapy notes"
          onClick={() => rel && navigate(buildPatientNotesRoute(rel))}
          className={headerButton}
        >
          <FileText size={18} aria-hidden="true" /> <span className="max-md:hidden">Notes</span>
        </button>
        <button
          type="button"
          disabled={!rel}
          title={rel ? 'Open the video session' : 'Care has ended'}
          aria-label="Start session"
          onClick={startSession}
          className={headerButton}
        >
          <Video size={19} aria-hidden="true" /> <span className="max-md:hidden">Start session</span>
        </button>
      </div>

      <div className="relative flex-1 min-h-0 flex flex-col mc-chat-paper">
        <div ref={scroller} onScroll={onScroll} className="flex-1 min-h-0 overflow-y-auto overscroll-contain px-4 sm:px-10 xl:px-16 py-4">
          {nextBefore && (
            <div className="text-center mb-3">
              <button type="button" onClick={loadOlder} disabled={loadingOlder} className="text-xs font-semibold text-gray-700 bg-white shadow-sm px-3 py-1.5 rounded-full disabled:opacity-60">
                {loadingOlder ? 'Loading older messages…' : 'Older messages'}
              </button>
            </div>
          )}
          {messages.length === 0 && (
            <p className="mx-auto w-fit text-center text-sm text-gray-700 bg-white shadow-sm rounded-xl px-4 py-2.5">No messages yet. Say hello 👋</p>
          )}
          {messages.map((m, i) => {
            const before = messages[i - 1];
            const newDay = !before || dayLabel(before.created_at) !== dayLabel(m.created_at);
            // The first of a run gets the little tail and more space above.
            const starts = newDay || before.is_mine !== m.is_mine;
            return (
              <React.Fragment key={m.id}>
                {newDay && (
                  <p className="mx-auto w-fit text-xs font-semibold text-gray-600 bg-white shadow-sm rounded-lg px-3 py-1.5 my-4">{dayLabel(m.created_at)}</p>
                )}
                <div className={`mc-chat-in group flex ${m.is_mine ? 'justify-end' : 'justify-start'} ${starts ? 'mt-3' : 'mt-1'}`}>
                  {m.can_delete && (
                    <button
                      type="button"
                      onClick={() => {
                        setDeleteError(null);
                        setToDelete(m);
                      }}
                      aria-label="Delete this message"
                      title="Delete"
                      className="self-center mr-2 w-8 h-8 rounded-full bg-white/80 text-gray-500 hover:text-red-600 flex items-center justify-center lg:opacity-0 group-hover:opacity-100 focus-visible:opacity-100"
                    >
                      <Trash2 size={14} />
                    </button>
                  )}
                  <div className={`mc-bubble ${m.is_mine ? 'mc-bubble-mine' : 'mc-bubble-theirs'} ${starts ? 'mc-bubble-tail' : ''}`}>
                    {m.is_deleted ? <span className="italic text-gray-500">🚫 Message deleted</span> : m.body}
                    <span className="mc-bubble-meta">
                      {timeLabel(m.created_at)}
                      {m.is_mine &&
                        !m.is_deleted &&
                        (m.read_at ? (
                          <CheckCheck size={15} className="text-sky-500" role="img" aria-label="Read" />
                        ) : (
                          <Check size={15} role="img" aria-label="Sent" />
                        ))}
                    </span>
                  </div>
                </div>
              </React.Fragment>
            );
          })}
          {sending !== null && (
            <div className="mc-chat-in flex justify-end mt-1" role="status">
              <div className="mc-bubble mc-bubble-mine">
                {sending}
                <span className="mc-bubble-meta">
                  <Clock size={12} role="img" aria-label="Sending" />
                </span>
              </div>
            </div>
          )}
        </div>

        {away && (
          <button
            type="button"
            onClick={() => toBottom()}
            aria-label={unseen ? `${unseen} new messages. Go to the latest` : 'Go to the latest message'}
            className="absolute bottom-4 right-5 w-11 h-11 rounded-full bg-white shadow-lg text-gray-600 flex items-center justify-center"
          >
            <ChevronDown size={22} />
            {unseen > 0 && (
              <span className="absolute -top-1.5 min-w-5 h-5 px-1 rounded-full bg-emerald-600 text-white text-[11px] font-bold flex items-center justify-center">{unseen}</span>
            )}
          </button>
        )}
      </div>

      <form onSubmit={submit} className="bg-[#F7F3EC] px-3 sm:px-4 pt-2 pb-3">
        <p className="flex items-start gap-2 text-xs text-amber-900 mb-2 px-1">
          <ShieldAlert size={14} className="shrink-0 mt-0.5 text-amber-600" aria-hidden="true" />
          <span>
            {detail.safety_notice}{' '}
            <Link to={CONSOLE_ROUTES.ALERTS} className="font-semibold underline">
              SOS alerts
            </Link>
          </span>
        </p>
        {(notice || error) && (
          <p role="alert" className="text-xs text-red-700 mb-2 px-1">
            {notice ?? `Couldn’t refresh: ${error}`}
          </p>
        )}
        {detail.can_send ? (
          <>
            {emojis && (
              <div className="mc-chat-in bg-white rounded-xl shadow-lg p-2 mb-2 grid grid-cols-8 sm:grid-cols-12 gap-1" aria-label="Emoji">
                {EMOJIS.map((e) => (
                  <button key={e} type="button" onClick={() => addEmoji(e)} aria-label={`Add ${e}`} className="h-10 text-2xl rounded-lg hover:bg-gray-100">
                    {e}
                  </button>
                ))}
              </div>
            )}
            <div className="flex items-end gap-2">
              <div className="flex-1 min-w-0 flex items-end bg-white rounded-3xl shadow-sm pl-1.5 pr-4 focus-within:ring-2 focus-within:ring-emerald-600">
                <button
                  type="button"
                  onClick={() => setEmojis((v) => !v)}
                  aria-label="Emoji"
                  aria-expanded={emojis}
                  className={`w-10 h-12 flex items-center justify-center shrink-0 ${emojis ? 'text-emerald-600' : 'text-gray-500'}`}
                >
                  <Smile size={22} />
                </button>
                <textarea
                  ref={box}
                  value={draft}
                  onChange={(e) => setDraft(e.target.value)}
                  maxLength={MESSAGE_MAX}
                  rows={1}
                  aria-label={`Message to ${name}`}
                  placeholder="Type a message"
                  className="flex-1 min-w-0 py-3.5 pl-1 text-[15px] leading-5 bg-transparent resize-none"
                  style={{ outline: 'none' }} // the rounded frame shows the focus
                />
                {draft.length > MESSAGE_MAX - 200 && <span className="self-center pl-2 text-xs text-gray-500">{MESSAGE_MAX - draft.length}</span>}
              </div>
              <button
                type="submit"
                disabled={!draft.trim() || sending !== null}
                aria-label="Send"
                title={draft.trim() ? 'Send' : 'Write a message first'}
                className="w-12 h-12 rounded-full bg-emerald-600 text-white flex items-center justify-center shrink-0 shadow-sm hover:bg-emerald-700 disabled:bg-gray-300"
              >
                <SendHorizontal size={20} />
              </button>
            </div>
          </>
        ) : (
          <p className="text-sm text-gray-600 text-center bg-white rounded-xl py-3">You can read this chat, but not write: care with this patient has ended.</p>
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
  const [unreadOnly, setUnreadOnly] = useState(false);
  // On phones the list and the chat take turns.
  const [chatOpen, setChatOpen] = useState(() => params.has('conversation') || params.has('patient'));
  // The backend never sends message text in the list, so a preview shows only for chats opened on this visit.
  const [latest, setLatest] = useState<Record<number, Message>>({});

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
  const filtered = conversations?.filter((c) => c.other_party.name.toLowerCase().includes(query) && (!unreadOnly || c.unread_count > 0)) ?? [];
  const unreadChats = conversations?.filter((c) => c.unread_count > 0).length ?? 0;

  const preview = (c: Conversation) => {
    const m = latest[c.id];
    if (c.unread_count > 0) return c.unread_count === 1 ? 'New message' : `${c.unread_count} new messages`;
    if (m) return m.is_deleted ? 'Message deleted' : m.body;
    return c.can_send ? 'Open the chat' : 'Read only: care has ended';
  };

  return (
    <TherapistLayout breadcrumb={['Practice', 'Messages']}>
      <div className="flex overflow-hidden rounded-[1.25rem] border border-black/5 shadow-xl shadow-gray-900/10 bg-white h-[calc(100dvh-12rem)] lg:h-[calc(100dvh-9rem)] min-h-[30rem]">
        {/* Chat list */}
        <div className={`${chatOpen ? 'max-lg:hidden' : ''} w-full lg:w-80 xl:w-[24rem] shrink-0 flex flex-col min-h-0 border-r border-black/5`}>
          <div className="px-4 pt-4 pb-3">
            <h1 className="text-2xl font-black text-gray-900 mb-3">Chats</h1>
            <div className="relative">
              <Search size={16} className="absolute left-4 top-1/2 -translate-y-1/2 text-gray-500" aria-hidden="true" />
              <input
                type="search"
                value={search}
                onChange={(e) => setSearch(e.target.value.slice(0, 100))}
                placeholder="Search a patient"
                aria-label="Search chats by name"
                className="w-full pl-11 pr-4 py-2.5 text-sm rounded-full bg-[#F5F0E8] focus:outline-none focus:ring-2 focus:ring-emerald-600"
              />
            </div>
            <div className="flex gap-2 mt-3" role="group" aria-label="Show">
              {[false, true].map((only) => (
                <button
                  key={String(only)}
                  type="button"
                  aria-pressed={unreadOnly === only}
                  onClick={() => setUnreadOnly(only)}
                  className={`text-xs font-semibold px-3.5 py-1.5 rounded-full ${unreadOnly === only ? 'bg-emerald-100 text-emerald-800' : 'bg-gray-100 text-gray-600'}`}
                >
                  {only ? `Unread${unreadChats ? ` ${unreadChats}` : ''}` : 'All'}
                </button>
              ))}
            </div>
          </div>

          <div className="flex-1 min-h-0 overflow-y-auto overscroll-contain">
            {error && conversations && (
              <p role="alert" className="text-xs text-red-600 px-4 py-2">
                Couldn’t refresh: {error}
              </p>
            )}
            {!conversations && !error && <div className="px-4"><SkeletonRows bare avatar rows={6} /></div>}
            {conversations?.length === 0 && (
              <p className="text-sm text-gray-500 px-4 py-6 text-center">No chats yet. One appears when you accept a patient’s request.</p>
            )}
            {!!conversations?.length && filtered.length === 0 && (
              <p className="text-sm text-gray-500 px-4 py-6 text-center">{unreadOnly && !query ? 'Nothing unread.' : 'No match.'}</p>
            )}
            {filtered.map((c) => {
              const mine = latest[c.id]?.is_mine && !latest[c.id].is_deleted && c.unread_count === 0;
              return (
                <button
                  key={c.id}
                  type="button"
                  onClick={() => {
                    setParams({ conversation: String(c.id) });
                    setChatOpen(true);
                  }}
                  aria-current={c.id === activeId}
                  className={`w-full text-left flex items-center gap-3 px-4 ${c.id === activeId ? 'bg-[#F5F0E8]' : 'hover:bg-[#FBF8F3]'}`}
                >
                  <Avatar initials={initials(c.other_party.name)} color={colorOf(c.other_party.id)} />
                  <span className="flex-1 min-w-0 py-3.5 border-b border-gray-100">
                    <span className="flex items-baseline justify-between gap-2">
                      <span className="font-semibold text-gray-900 truncate">{c.other_party.name}</span>
                      <span className={`text-xs shrink-0 ${c.unread_count ? 'text-emerald-700 font-semibold' : 'text-gray-500'}`}>{listTime(c.last_message_at)}</span>
                    </span>
                    <span className="flex items-center gap-1.5 mt-0.5">
                      {mine &&
                        (latest[c.id].read_at ? (
                          <CheckCheck size={15} className="text-sky-500 shrink-0" aria-hidden="true" />
                        ) : (
                          <Check size={15} className="text-gray-400 shrink-0" aria-hidden="true" />
                        ))}
                      <span className={`flex-1 text-sm truncate ${c.unread_count ? 'text-gray-900 font-medium' : 'text-gray-500'}`}>{preview(c)}</span>
                      {c.unread_count > 0 && (
                        <span className="min-w-5 h-5 px-1.5 rounded-full bg-emerald-600 text-white text-[11px] font-bold flex items-center justify-center shrink-0">
                          {c.unread_count}
                        </span>
                      )}
                    </span>
                  </span>
                </button>
              );
            })}
          </div>
        </div>

        {/* The chat */}
        <div className={`${chatOpen ? '' : 'max-lg:hidden'} flex-1 min-w-0 flex flex-col min-h-0`}>
          {activeId ? (
            <Thread
              key={activeId}
              id={activeId}
              onRead={reload}
              onSent={reload}
              onBack={() => setChatOpen(false)}
              onLatest={(m) => setLatest((prev) => ({ ...prev, [activeId]: m }))}
            />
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
                <LoadingPanel label="Loading conversations…">
                  <SkeletonChat />
                </LoadingPanel>
              )}
            </div>
          ) : (
            <p className="m-auto p-12 text-center text-sm text-gray-500">
              <MessageCircle size={40} className="mx-auto mb-4 text-emerald-600" aria-hidden="true" />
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
