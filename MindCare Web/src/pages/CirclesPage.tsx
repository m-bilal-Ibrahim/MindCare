// ============================================================
// MindCare — Therapist Console: Community
// Read the patient communities, answer posts as a verified psychologist, write
// posts and organise activities. The backend is still patients-only (403), so the
// page says so until it is opened: docs/psychologist-community-api-contract.md.
// ============================================================

import React, { useCallback, useEffect, useState } from 'react';
import { BadgeCheck, CalendarPlus, Flag, Heart, HeartHandshake, MapPin, MessageCircle, Search, Trash2, UsersRound } from 'lucide-react';
import Panels from '../components/common/Panels';
import Sheet from '../components/common/Sheet';
import Avatar from '../components/common/Avatar';
import { SkeletonCards, SkeletonLines, SkeletonList } from '../components/common/Skeleton';
import { TextAreaField, TextField } from '../components/forms/Fields';
import TherapistLayout from '../components/therapist/TherapistLayout';
import ConfirmSheet from '../components/therapist/ConfirmSheet';
import { ErrorPanel, LoadingPanel, relativeTime } from '../components/therapist/ApiStates';
import { flattenFieldErrors, latest } from '../services/api.service';
import { initialsOf } from '../services/patientFile.service';
import { getMyProfile } from '../services/psychologist.service';
import {
  ACTIVITY_TYPES,
  CONTENT_REASONS,
  TOPICS,
  browseCommunities,
  createActivity,
  createComment,
  createPost,
  deletePost,
  listActivities,
  listComments,
  listPosts,
  reportPost,
  type Community,
  type CommunityActivity,
  type CommunityComment,
  type CommunityPost,
  type ContentReason,
} from '../services/community.service';
import { useDebounced } from '../hooks/useDebounced';
import type { ApiResponse } from '../types';

const card = 'bg-white rounded-2xl shadow-sm border border-gray-100';
const kicker = 'text-xs font-semibold tracking-widest text-gray-500 uppercase';
const box = 'w-full rounded-xl border border-gray-200 bg-white px-4 py-3 text-sm focus:outline-none focus:ring-2 focus:ring-gray-900';
const darkBtn = 'inline-flex items-center gap-1.5 bg-gray-900 text-white text-sm font-semibold px-4 py-2.5 rounded-xl disabled:opacity-40';
const REPORT_REASONS = Object.entries(CONTENT_REASONS).map(([value, label]) => ({ value, label }));

const messageOf = (res: ApiResponse<unknown>) =>
  (res.status === 400 && res.errorBody ? Object.values(flattenFieldErrors(res.errorBody))[0] : null) ?? res.error ?? 'That didn’t work. Please try again.';

const Who: React.FC<{ author: CommunityPost['author']; at: string }> = ({ author, at }) => (
  <div className="flex items-center gap-3">
    <Avatar initials={author.is_anonymous ? '·' : initialsOf(author.name)} color={author.is_psychologist ? 'bg-emerald-700' : 'bg-gray-400'} size="sm" />
    <div className="min-w-0">
      <p className="text-sm font-bold text-gray-900 truncate flex items-center gap-1.5">
        {author.name}
        {author.is_psychologist && <BadgeCheck size={14} className="text-emerald-600 shrink-0" aria-label="Verified psychologist" />}
        {author.is_creator && <span className="text-[11px] font-semibold bg-orange-100 text-orange-700 px-2 py-0.5 rounded-full">Creator</span>}
      </p>
      <p className="text-xs text-gray-500">{relativeTime(at)}</p>
    </div>
  </div>
);

/** Text box + button. Enter sends (EnterToSend); nothing typed is lost if it fails. */
const Composer: React.FC<{ label: string; placeholder: string; button: string; max: number; onSend: (text: string) => Promise<string | null> }> = ({
  label,
  placeholder,
  button,
  max,
  onSend,
}) => {
  const [text, setText] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    const body = text.trim();
    if (!body || busy) return;
    setBusy(true);
    setError(null);
    const problem = await onSend(body);
    setBusy(false);
    if (problem) setError(problem);
    else setText('');
  };
  return (
    <form onSubmit={submit}>
      <textarea rows={2} aria-label={label} placeholder={placeholder} value={text} onChange={(e) => setText(e.target.value)} maxLength={max} className={`${box} resize-none`} />
      {error && (
        <p role="alert" className="text-sm text-red-700 mt-1">
          {error}
        </p>
      )}
      <div className="flex items-center justify-between gap-3 mt-2">
        <p className="text-xs text-gray-500">Patients see your name and a verified mark.</p>
        <button type="submit" disabled={!text.trim() || busy} title={!text.trim() ? 'Write something first' : undefined} className={darkBtn}>
          {busy ? 'Sending…' : button}
        </button>
      </div>
    </form>
  );
};

const PostCard: React.FC<{ post: CommunityPost; onDelete: () => void; onReport: () => void }> = ({ post, onDelete, onReport }) => {
  const [comments, setComments] = useState<CommunityComment[] | null>(null);
  const [open, setOpen] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    setError(null);
    const res = await listComments(post.id);
    if (res.data) setComments(res.data);
    else setError(messageOf(res));
  };
  const toggle = () => {
    if (!open && !comments) load();
    setOpen(!open);
  };

  return (
    <article className={`${card} p-5`}>
      <Who author={post.author} at={post.created_at} />
      <p className="text-gray-800 mt-3 whitespace-pre-line break-words">{post.body}</p>
      <div className="flex flex-wrap items-center gap-4 mt-4 text-sm text-gray-600">
        <span className="inline-flex items-center gap-1.5" aria-label={`${post.reactions.heart} hearts`}>
          <Heart size={15} aria-hidden="true" /> {post.reactions.heart}
        </span>
        <span className="inline-flex items-center gap-1.5" aria-label={`${post.reactions.hug} hugs`}>
          <HeartHandshake size={15} aria-hidden="true" /> {post.reactions.hug}
        </span>
        <button type="button" onClick={toggle} aria-expanded={open} className="inline-flex items-center gap-1.5 font-semibold text-gray-900">
          <MessageCircle size={15} aria-hidden="true" /> {comments ? comments.length : post.comment_count} · {open ? 'Hide' : 'Answer'}
        </button>
        <button
          type="button"
          onClick={post.author.is_mine ? onDelete : onReport}
          className="ml-auto inline-flex items-center gap-1.5 text-gray-500 hover:text-red-700"
        >
          {post.author.is_mine ? <Trash2 size={14} aria-hidden="true" /> : <Flag size={14} aria-hidden="true" />}
          {post.author.is_mine ? 'Delete' : 'Report'}
        </button>
      </div>
      {open && (
        <div className="mt-4 pt-4 border-t border-gray-100 space-y-4">
          {error ? (
            <p role="alert" className="text-sm text-red-700">
              {error}{' '}
              <button type="button" onClick={load} className="font-semibold underline">
                Try again
              </button>
            </p>
          ) : !comments ? (
            <SkeletonLines label="Loading answers…" />
          ) : (
            comments.map((c) => (
              <div key={c.id}>
                <Who author={c.author} at={c.created_at} />
                <p className="text-sm text-gray-700 mt-1.5 pl-12 whitespace-pre-line break-words">{c.body}</p>
              </div>
            ))
          )}
          <Composer
            label="Your answer"
            placeholder="Write a general answer. Don’t give a diagnosis here…"
            button="Answer"
            max={1000}
            onSend={async (body) => {
              const res = await createComment(post.id, body);
              if (!res.data) return messageOf(res);
              setComments((prev) => [...(prev ?? []), res.data!]);
              return null;
            }}
          />
        </div>
      )}
    </article>
  );
};

const EMPTY_ACTIVITY = { activity_type: 'walk', title: '', description: '', meeting_place: '', starts_at: '', spots: '8' };

const ActivitySheet: React.FC<{ community: Community; open: boolean; onClose: () => void; onDone: (a: CommunityActivity) => void }> = ({
  community,
  open,
  onClose,
  onDone,
}) => {
  const [form, setForm] = useState(EMPTY_ACTIVITY);
  const [city, setCity] = useState<{ id?: number; name: string } | null>(null);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const set = (key: keyof typeof form) => (value: string) => setForm((f) => ({ ...f, [key]: value }));

  useEffect(() => {
    if (open) getMyProfile().then((res) => setCity(res.data?.city ?? null));
  }, [open]);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (busy) return;
    const missing: Record<string, string> = {};
    for (const key of ['title', 'description', 'meeting_place', 'starts_at'] as const) if (!form[key].trim()) missing[key] = 'This field is required.';
    if (!city?.id) missing._ = 'Add your city to your profile first: the activity takes place there.';
    setErrors(missing);
    if (Object.keys(missing).length) return;
    setBusy(true);
    const res = await createActivity(community.id, {
      ...form,
      city: city!.id!,
      starts_at: new Date(form.starts_at).toISOString(),
      spots: Number(form.spots),
    });
    setBusy(false);
    if (!res.data) {
      const fields = res.status === 400 && res.errorBody ? flattenFieldErrors(res.errorBody) : {};
      return setErrors(Object.keys(fields).length ? fields : { _: res.error ?? 'Couldn’t save.' });
    }
    setForm(EMPTY_ACTIVITY);
    onDone(res.data);
  };

  return (
    <Sheet open={open} onClose={() => !busy && onClose()} labelledBy="activity-title">
      <form onSubmit={submit} noValidate className="p-6 sm:p-8 space-y-4">
        <h2 id="activity-title" className="text-2xl font-black text-gray-900 pr-8">
          Organise an activity
        </h2>
        <p className="text-sm text-gray-600">
          For {community.name}
          {city && `, in ${city.name}`}. Choose a public place. Only people who sign up see where to meet.
        </p>
        <label className="block">
          <span className="block text-xs font-bold text-gray-700 uppercase tracking-wide mb-2">Type</span>
          <select value={form.activity_type} onChange={(e) => set('activity_type')(e.target.value)} className={box}>
            {Object.entries(ACTIVITY_TYPES).map(([v, l]) => (
              <option key={v} value={v}>
                {l}
              </option>
            ))}
          </select>
        </label>
        <TextField label="Title" value={form.title} onValue={set('title')} error={errors.title} maxLength={100} required />
        <TextAreaField data-multiline label="What will you do" rows={3} value={form.description} onValue={set('description')} error={errors.description} maxLength={1000} required />
        <TextField label="Meeting place" value={form.meeting_place} onValue={set('meeting_place')} error={errors.meeting_place} maxLength={200} required />
        <div className="grid grid-cols-2 gap-4">
          <TextField label="Date and time" type="datetime-local" value={form.starts_at} onValue={set('starts_at')} error={errors.starts_at} required />
          <TextField label="Places" type="number" min={1} value={form.spots} onValue={set('spots')} error={errors.spots} required />
        </div>
        {(errors._ ?? errors.city) && (
          <p role="alert" className="text-sm text-red-700">
            {errors._ ?? errors.city}
          </p>
        )}
        <button type="submit" disabled={busy} className={`${darkBtn} w-full justify-center`}>
          {busy ? 'Saving…' : 'Create activity'}
        </button>
      </form>
    </Sheet>
  );
};

const Feed: React.FC<{ community: Community }> = ({ community }) => {
  const [posts, setPosts] = useState<CommunityPost[] | null>(null);
  const [activities, setActivities] = useState<CommunityActivity[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [organising, setOrganising] = useState(false);
  const [action, setAction] = useState<{ kind: 'delete' | 'report'; post: CommunityPost } | null>(null);
  const [busy, setBusy] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const load = useCallback(async () => {
    setError(null);
    const [p, a] = await Promise.all([listPosts(community.id), listActivities(community.id)]);
    if (!p.data) return setError(messageOf(p));
    setPosts(p.data);
    setActivities(a.data ?? []);
  }, [community.id]);
  useEffect(() => {
    load();
  }, [load]);

  const confirm = async (reason: string | null) => {
    if (!action) return;
    setBusy(true);
    setActionError(null);
    const res = action.kind === 'delete' ? await deletePost(action.post.id) : await reportPost(action.post.id, reason as ContentReason);
    setBusy(false);
    if (res.error) return setActionError(messageOf(res));
    if (action.kind === 'delete') setPosts((prev) => prev?.filter((p) => p.id !== action.post.id) ?? null);
    setNotice(action.kind === 'delete' ? 'Your post was deleted.' : 'Reported. The admin team will review it.');
    setAction(null);
  };

  return (
    <div className="space-y-5 min-w-0">
      <section className={`${card} p-6`}>
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="min-w-0">
            <p className={kicker}>{TOPICS[community.topic] ?? community.topic}</p>
            <h2 className="text-2xl font-black text-gray-900">{community.name}</h2>
            <p className="text-sm text-gray-600 mt-1">{community.description}</p>
          </div>
          <button type="button" onClick={() => setOrganising(true)} className={darkBtn}>
            <CalendarPlus size={15} aria-hidden="true" /> Organise an activity
          </button>
        </div>
        {!!activities?.length && (
          <ul className="mt-5 pt-5 border-t border-gray-100 grid gap-3 sm:grid-cols-2">
            {activities.map((a) => (
              <li key={a.id} className="rounded-xl border border-gray-100 bg-[#FBF8F3] p-4">
                <p className="font-semibold text-gray-900">{a.title}</p>
                <p className="text-xs text-gray-600 mt-1">
                  {new Date(a.starts_at).toLocaleString('en-GB', { weekday: 'short', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })} · {a.spots} places
                </p>
                {a.meeting_place && (
                  <p className="text-xs text-gray-600 mt-1 flex items-center gap-1">
                    <MapPin size={12} aria-hidden="true" /> {a.meeting_place}
                  </p>
                )}
              </li>
            ))}
          </ul>
        )}
      </section>

      <section className={`${card} p-5`}>
        <Composer
          key={community.id}
          label={`Post to ${community.name}`}
          placeholder="Share guidance with this community…"
          button="Post"
          max={2000}
          onSend={async (body) => {
            const res = await createPost(community.id, body);
            if (!res.data) return messageOf(res);
            setPosts((prev) => [res.data!, ...(prev ?? [])]);
            return null;
          }}
        />
      </section>

      {notice && (
        <p role="status" className="text-sm text-emerald-800 bg-emerald-50 border border-emerald-200 rounded-xl px-4 py-3">
          {notice}
        </p>
      )}
      {error ? (
        <ErrorPanel message={error} onRetry={load} />
      ) : !posts ? (
        <LoadingPanel label="Loading posts…">
          <SkeletonCards className="space-y-4" buttons={2} />
        </LoadingPanel>
      ) : posts.length === 0 ? (
        <p className={`${card} p-12 text-center text-gray-500`}>No posts yet.</p>
      ) : (
        posts.map((p) => (
          <PostCard
            key={p.id}
            post={p}
            onDelete={() => {
              setActionError(null);
              setAction({ kind: 'delete', post: p });
            }}
            onReport={() => {
              setActionError(null);
              setAction({ kind: 'report', post: p });
            }}
          />
        ))
      )}

      <ActivitySheet
        community={community}
        open={organising}
        onClose={() => setOrganising(false)}
        onDone={(a) => {
          setActivities((prev) => [...(prev ?? []), a]);
          setOrganising(false);
          setNotice('Activity created.');
        }}
      />
      <ConfirmSheet
        open={action !== null}
        title={action?.kind === 'delete' ? 'Delete your post?' : 'Report this post?'}
        body={action?.kind === 'delete' ? 'The answers go with it. This can’t be undone.' : 'The admin team reviews it. If someone is in danger, don’t wait: use SOS or call 1122.'}
        confirmLabel={action?.kind === 'delete' ? 'Delete' : 'Report'}
        tone="danger"
        reasons={action?.kind === 'report' ? REPORT_REASONS : undefined}
        reasonRequired={action?.kind === 'report'}
        busy={busy}
        error={actionError}
        onConfirm={confirm}
        onClose={() => setAction(null)}
      />
    </div>
  );
};

const CirclesPage: React.FC = () => {
  const [search, setSearch] = useState('');
  const [topic, setTopic] = useState('');
  const query = useDebounced(search);
  const [rows, setRows] = useState<Community[] | null>(null);
  const [activeId, setActiveId] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [closed, setClosed] = useState(false);

  const load = useCallback(async () => {
    setError(null);
    const res = await latest('communities', () => browseCommunities(query.trim(), topic));
    if (res.status === 403 || res.status === 404) return setClosed(true); // patients only for now
    if (!res.data) return setError(messageOf(res));
    const found = res.data;
    setRows(found);
    setActiveId((id) => (found.some((c) => c.id === id) ? id : found[0]?.id ?? null));
  }, [query, topic]);
  useEffect(() => {
    load();
  }, [load]);

  const active = rows?.find((c) => c.id === activeId);

  return (
    <TherapistLayout breadcrumb={['Care', 'Community']}>
      <h1 className="text-5xl font-black text-gray-900 mb-2">
        Where your <span className="italic font-serif font-normal">people</span> talk.
      </h1>
      <p className="text-gray-500 mb-4 max-w-5xl">
        See what patients are talking about, answer as a verified psychologist, and organise activities. Most members use a nickname, so you won’t know who they are.
      </p>

      {closed ? (
        <div className={`${card} p-12 text-center`}>
          <UsersRound size={26} className="mx-auto text-orange-600 mb-4" aria-hidden="true" />
          <p className="font-semibold text-gray-900">The community isn’t open to psychologists yet.</p>
          <p className="text-sm text-gray-500 mt-1">Today only patients can enter. This page starts working as soon as access is switched on.</p>
        </div>
      ) : (
        <Panels className="grid grid-cols-1 gap-6 xl:grid-cols-[340px_minmax(0,1fr)]">
          <div className="space-y-3">
            <div className="relative">
              <Search size={15} className="absolute left-4 top-1/2 -translate-y-1/2 text-gray-400" aria-hidden="true" />
              <input type="search" value={search} onChange={(e) => setSearch(e.target.value.slice(0, 100))} aria-label="Search communities" placeholder="Search communities…" className={`${box} pl-10`} />
            </div>
            <select value={topic} onChange={(e) => setTopic(e.target.value)} aria-label="Topic" className={box}>
              <option value="">All topics</option>
              {Object.entries(TOPICS).map(([v, l]) => (
                <option key={v} value={v}>
                  {l}
                </option>
              ))}
            </select>
            {error ? (
              <ErrorPanel message={error} onRetry={load} />
            ) : !rows ? (
              <LoadingPanel label="Loading communities…">
                <SkeletonList />
              </LoadingPanel>
            ) : rows.length === 0 ? (
              <p className={`${card} p-8 text-center text-sm text-gray-500`}>No community found.</p>
            ) : (
              <ul className="space-y-2">
                {rows.map((c) => (
                  <li key={c.id}>
                    <button
                      type="button"
                      onClick={() => setActiveId(c.id)}
                      aria-current={c.id === activeId}
                      className={`w-full text-left ${card} p-4 ${c.id === activeId ? 'ring-2 ring-gray-900' : ''}`}
                    >
                      <span className="block font-semibold text-gray-900">{c.name}</span>
                      <span className="block text-xs text-gray-500 mt-0.5">
                        {TOPICS[c.topic] ?? c.topic} · {c.member_count} member{c.member_count === 1 ? '' : 's'}
                      </span>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>
          <div className="min-w-0">{active && <Feed key={active.id} community={active} />}</div>
        </Panels>
      )}
    </TherapistLayout>
  );
};

export default CirclesPage;
