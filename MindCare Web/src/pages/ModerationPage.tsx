// ============================================================
// MindCare — Admin Console: Moderation (community support, module 6.8)
// MindCare Backend/docs/handoff/community.md, "Admin endpoints".
// Tabs: content cases (priority first, thread + reports, dismiss /
// remove / remove and ban), creator applications (approve, reject,
// revoke with an optional reason), bans in force (lift) and
// communities (remove). Anonymous authors show as nickname + user id;
// "Who is this?" opens the existing Users page (the reveal is audited).
// ============================================================

import React, { useCallback, useEffect, useState } from 'react';
import Panels from '../components/common/Panels';
import { Link, useSearchParams } from 'react-router-dom';
import { AlertTriangle, Search } from 'lucide-react';
import AdminLayout from '../components/admin/AdminLayout';
import UserReportsTab from '../components/admin/UserReportsTab';
import Sheet, { sheetInputClass } from '../components/common/Sheet';
import ConfirmSheet from '../components/therapist/ConfirmSheet';
import { ErrorPanel, LoadingPanel, formatDate, relativeTime } from '../components/therapist/ApiStates';
import { SkeletonBox, SkeletonCards, SkeletonDetail, SkeletonList, SkeletonRows, SkeletonText } from '../components/common/Skeleton';
import { ADMIN_ROUTES } from '../constants/adminConsole';
import { latest, flattenFieldErrors } from '../services/api.service';
import type { ApiResponse } from '../types';
import {
  CONTENT_REASONS,
  TOPICS,
  approveApplication,
  dismissCase,
  getApplication,
  getCase,
  liftBan,
  listApplications,
  listBans,
  listCases,
  listCommunities,
  removeAndBan,
  removeCase,
  removeCommunity,
  reviewApplication,
  type AdminCommunity,
  type ApplicationStatus,
  type BanDays,
  type CaseAuthor,
  type CaseEntry,
  type CaseStatus,
  type CommunityBan,
  type CommunityStatus,
  type ContentCase,
  type ContentCaseDetail,
  type ContentReason,
  type CreatorApplication,
  type CreatorApplicationDetail,
} from '../services/community.service';
import { validateFreeText } from '../utils/validation';
import { useDebounced } from '../hooks/useDebounced';

type Tab = 'reports' | 'cases' | 'applications' | 'bans' | 'communities';
const TABS: { value: Tab; label: string }[] = [
  { value: 'cases', label: 'Content cases' },
  { value: 'reports', label: 'User reports' },
  { value: 'applications', label: 'Creator applications' },
  { value: 'bans', label: 'Bans' },
  { value: 'communities', label: 'Communities' },
];

const REASON_OPTIONS = Object.entries(CONTENT_REASONS).map(([value, label]) => ({ value, label }));
const BAN_DAYS: BanDays[] = [7, 15, 30];

const card = 'bg-white rounded-2xl shadow-sm border border-gray-100';
const select = 'rounded-xl border border-gray-200 bg-white px-3 py-2 text-sm text-gray-900 focus:outline-none focus:ring-2 focus:ring-gray-900';
const btn = 'text-sm font-semibold px-4 py-2 rounded-xl disabled:opacity-50';
const darkBtn = `${btn} bg-gray-900 text-white hover:bg-gray-800`;
const lightBtn = `${btn} text-gray-700 border border-gray-200 bg-white hover:border-gray-400`;
const dangerBtn = `${btn} text-red-700 border border-red-200 bg-red-50 hover:bg-red-100`;

const dateTime = (iso: string | null) =>
  iso ? new Date(iso).toLocaleString('en-GB', { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' }) : '';

/** The backend's message for a failed action (field errors joined). */
const messageOf = <T,>(res: ApiResponse<T>) =>
  res.status === 400 && res.errorBody
    ? Object.values(flattenFieldErrors(res.errorBody)).join(' ')
    : res.error ?? 'That didn’t work. Please try again.';

const StatusFilter = <T extends string>({ value, options, onChange, label }: { value: T | ''; options: Record<string, string>; onChange: (v: T | '') => void; label: string }) => (
  <label className="inline-flex items-center gap-2 text-sm text-gray-600">
    {label}
    <select value={value} onChange={(e) => onChange(e.target.value as T | '')} className={select}>
      <option value="">All</option>
      {Object.entries(options).map(([v, l]) => (
        <option key={v} value={v}>
          {l}
        </option>
      ))}
    </select>
  </label>
);

const Empty: React.FC<{ text: string }> = ({ text }) => <div className={`${card} p-12 text-center text-gray-500`}>{text}</div>;

/** Opens the existing Users page on this account (the reveal is recorded in the access log). */
const WhoIsThis: React.FC<{ userId: number; name: string }> = ({ userId, name }) => (
  <Link to={`${ADMIN_ROUTES.USERS}?user=${userId}&name=${encodeURIComponent(name)}`} className="text-xs font-semibold text-gray-700 underline hover:text-gray-900">
    Who is this?
  </Link>
);

const AuthorLine: React.FC<{ author: CaseAuthor }> = ({ author }) => (
  <span className="inline-flex flex-wrap items-center gap-2 text-xs text-gray-500">
    <span className="font-semibold text-gray-800">{author.name}</span>
    <span>user #{author.user_id}</span>
    {author.is_anonymous && <span className="bg-gray-100 px-2 py-0.5 rounded-full">anonymous</span>}
    {author.is_creator && <span className="bg-sky-100 text-sky-700 px-2 py-0.5 rounded-full">creator</span>}
    <WhoIsThis userId={author.user_id} name={author.name} />
  </span>
);

// ——— Content cases ———

const CASE_STATUSES = { open: 'Open', dismissed: 'Dismissed', removed: 'Removed' };

const Entry: React.FC<{ entry: CaseEntry; label: string }> = ({ entry, label }) => (
  <div className="rounded-xl border border-gray-100 p-4">
    <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
      <AuthorLine author={entry.author} />
      <span className="text-xs text-gray-400">
        {label} · {dateTime(entry.created_at)}
      </span>
    </div>
    {entry.deleted ? (
      <p className="text-sm italic text-gray-400">Deleted{entry.removed_by ? ` by ${entry.removed_by}` : ''}.</p>
    ) : (
      <p className="text-sm text-gray-800 whitespace-pre-line">{entry.body}</p>
    )}
  </div>
);

type CaseAction = 'dismiss' | 'remove' | 'ban' | null;

const CaseDetail: React.FC<{ id: number; onChanged: () => void }> = ({ id, onChanged }) => {
  const [detail, setDetail] = useState<ContentCaseDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [action, setAction] = useState<CaseAction>(null);
  const [days, setDays] = useState<BanDays>(7);
  const [busy, setBusy] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setDetail(null);
    setError(null);
    const res = await getCase(id);
    if (res.data) setDetail(res.data);
    else setError(res.error ?? 'Couldn’t load this case.');
  }, [id]);

  useEffect(() => {
    load();
  }, [load]);

  const run = async (reason: string | null) => {
    setBusy(true);
    setActionError(null);
    const res =
      action === 'dismiss' ? await dismissCase(id) : action === 'remove' ? await removeCase(id) : await removeAndBan(id, days, reason as ContentReason);
    setBusy(false);
    if (res.error) return setActionError(messageOf(res));
    setAction(null);
    onChanged();
    load();
  };

  if (error) return <ErrorPanel message={error} onRetry={load} />;
  if (!detail) return (
      <LoadingPanel label="Loading case…">
        <SkeletonDetail />
      </LoadingPanel>
    );
  const { case: c, content, author, reports } = detail;

  return (
    <section className={`${card} p-6 space-y-5`} aria-label={`Case ${c.id}`}>
      <div className="flex flex-wrap items-center gap-2">
        {c.is_priority && (
          <span className="inline-flex items-center gap-1 text-xs font-semibold bg-red-100 text-red-700 px-2.5 py-1 rounded-full">
            <AlertTriangle size={12} aria-hidden="true" /> Priority
          </span>
        )}
        <span className="text-xs font-semibold bg-gray-100 text-gray-700 px-2.5 py-1 rounded-full capitalize">{c.kind}</span>
        <span className="text-xs text-gray-500">
          {CASE_STATUSES[c.status]} · opened {dateTime(c.created_at)}
          {c.resolved_at && ` · closed ${dateTime(c.resolved_at)}`}
        </span>
      </div>

      <div>
        <p className="text-xs font-bold text-gray-700 uppercase tracking-wide mb-1">Community</p>
        <p className="font-semibold text-gray-900">
          {content.community.name} <span className="text-xs font-normal text-gray-500">· {content.community.status}</span>
        </p>
        {c.kind === 'community' && <p className="text-sm text-gray-600 mt-1 whitespace-pre-line">{content.community.description}</p>}
      </div>

      <div>
        <p className="text-xs font-bold text-gray-700 uppercase tracking-wide mb-1">Author</p>
        <AuthorLine author={author} />
        <p className="text-xs text-gray-500 mt-1">
          Removed before: {author.removed_before} · Banned before: {author.bans_before}
        </p>
      </div>

      {content.activity && (
        <div className="rounded-xl border border-gray-100 p-4">
          <p className="font-semibold text-gray-900">{content.activity.title}</p>
          <p className="text-xs text-gray-500 mt-0.5">
            {content.activity.meeting_place}, {content.activity.city} · {dateTime(content.activity.starts_at)} · {content.activity.status}
          </p>
          <p className="text-sm text-gray-700 mt-2 whitespace-pre-line">{content.activity.description}</p>
        </div>
      )}

      {(content.post || content.comments.length > 0) && (
        <div className="space-y-2">
          <p className="text-xs font-bold text-gray-700 uppercase tracking-wide">Thread</p>
          {content.post && <Entry entry={content.post} label="Post" />}
          <div className="pl-4 border-l-2 border-gray-100 space-y-2">
            {content.comments.map((cm) => (
              <Entry key={cm.id} entry={cm} label="Comment" />
            ))}
          </div>
        </div>
      )}

      <div>
        <p className="text-xs font-bold text-gray-700 uppercase tracking-wide mb-2">Reports ({reports.length})</p>
        <ul className="divide-y divide-gray-100">
          {reports.map((r) => (
            <li key={r.id} className="py-2">
              <div className="flex flex-wrap items-baseline justify-between gap-2">
                <span className="text-sm font-semibold text-gray-900">{CONTENT_REASONS[r.reason] ?? r.reason}</span>
                <span className="text-xs text-gray-500">
                  by user #{r.reporter_user_id} · {dateTime(r.created_at)}
                </span>
              </div>
              {r.description && <p className="text-sm text-gray-600 mt-1 whitespace-pre-line">{r.description}</p>}
            </li>
          ))}
        </ul>
      </div>

      {c.status === 'open' && (
        <div className="flex flex-wrap gap-2 pt-2 border-t border-gray-100">
          <button type="button" onClick={() => setAction('dismiss')} className={lightBtn}>
            Dismiss
          </button>
          <button type="button" onClick={() => setAction('remove')} className={dangerBtn}>
            Remove
          </button>
          <button type="button" onClick={() => setAction('ban')} className={dangerBtn}>
            Remove and ban
          </button>
        </div>
      )}

      <ConfirmSheet
        open={action === 'dismiss' || action === 'remove'}
        title={action === 'dismiss' ? 'Dismiss this case?' : 'Remove this content?'}
        body={action === 'dismiss' ? 'No violation found. The content stays up.' : 'The content is hidden from everyone. The author isn’t banned.'}
        confirmLabel={action === 'dismiss' ? 'Dismiss' : 'Remove'}
        tone={action === 'dismiss' ? 'default' : 'danger'}
        busy={busy}
        error={actionError}
        onConfirm={run}
        onClose={() => {
          setAction(null);
          setActionError(null);
        }}
      />
      <ConfirmSheet
        open={action === 'ban'}
        title="Remove and ban the author?"
        body={
          <>
            <p className="mb-3">The content is hidden and {author.name} can’t post in any community until the ban ends. The reason is shown to them.</p>
            <label className="inline-flex items-center gap-2">
              Ban for
              <select value={days} onChange={(e) => setDays(Number(e.target.value) as BanDays)} className={select}>
                {BAN_DAYS.map((d) => (
                  <option key={d} value={d}>
                    {d} days
                  </option>
                ))}
              </select>
            </label>
          </>
        }
        confirmLabel="Remove and ban"
        tone="danger"
        reasons={REASON_OPTIONS}
        reasonRequired
        busy={busy}
        error={actionError}
        onConfirm={run}
        onClose={() => {
          setAction(null);
          setActionError(null);
        }}
      />
    </section>
  );
};

const CasesTab: React.FC = () => {
  const [status, setStatus] = useState<CaseStatus | ''>('open');
  const [rows, setRows] = useState<ContentCase[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [active, setActive] = useState<number | null>(null);

  const load = useCallback(async () => {
    setError(null);
    const res = await latest('cases', () => listCases(status));
    if (res.data) setRows(res.data);
    else setError(res.error ?? 'Couldn’t load the cases.');
  }, [status]);

  useEffect(() => {
    setRows(null);
    load();
  }, [load]);

  return (
    <Panels className="grid grid-cols-1 gap-6 xl:grid-cols-[380px_minmax(0,1fr)]">
      <div className="space-y-3">
        <StatusFilter label="Status" value={status} options={CASE_STATUSES} onChange={setStatus} />
        {error ? (
          <ErrorPanel message={error} onRetry={load} />
        ) : !rows ? (
          <LoadingPanel label="Loading cases…">
            <SkeletonList />
          </LoadingPanel>
        ) : rows.length === 0 ? (
          <Empty text={status === 'open' ? 'No open cases.' : 'No cases.'} />
        ) : (
          <ul className="space-y-2">
            {rows.map((c) => (
              <li key={c.id}>
                <button
                  type="button"
                  onClick={() => setActive(c.id)}
                  aria-current={active === c.id}
                  className={`w-full text-left ${card} p-4 hover:border-gray-300 ${active === c.id ? 'ring-2 ring-gray-900' : ''}`}
                >
                  <div className="flex flex-wrap items-center gap-2 mb-1">
                    {c.is_priority && <span className="text-xs font-semibold bg-red-100 text-red-700 px-2 py-0.5 rounded-full">Priority</span>}
                    <span className="text-xs font-semibold bg-gray-100 text-gray-700 px-2 py-0.5 rounded-full capitalize">{c.kind}</span>
                    <span className="text-xs text-gray-500">
                      {c.report_count} report{c.report_count === 1 ? '' : 's'} · {relativeTime(c.created_at)}
                    </span>
                  </div>
                  <p className="font-semibold text-gray-900">{c.community.name}</p>
                  <p className="text-xs text-gray-500 mt-0.5">{c.reasons.map((r) => CONTENT_REASONS[r] ?? r).join(', ')}</p>
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
      {active ? <CaseDetail key={active} id={active} onChanged={load} /> : <Empty text="Choose a case to see the thread and reports." />}
    </Panels>
  );
};

// ——— Creator applications ———

const APPLICATION_STATUSES = { pending: 'Waiting for review', approved: 'Approved', rejected: 'Not approved', revoked: 'Approval removed' };

const ReasonSheet: React.FC<{
  action: 'reject' | 'revoke' | null;
  name: string;
  busy: boolean;
  error: string | null;
  onConfirm: (reason: string) => void;
  onClose: () => void;
}> = ({ action, name, busy, error, onConfirm, onClose }) => {
  const [reason, setReason] = useState('');
  const [touched, setTouched] = useState(false);
  useEffect(() => {
    setReason('');
    setTouched(false);
  }, [action]);
  const invalid = validateFreeText(reason, 'Reason', 10, 500);

  return (
    <Sheet open={!!action} onClose={busy ? () => {} : onClose} labelledBy="reason-sheet-title">
      <div className="p-6 sm:p-8">
        <h2 id="reason-sheet-title" className="text-2xl font-black text-gray-900 mb-2 pr-8">
          {action === 'reject' ? `Reject ${name}’s application?` : `Remove ${name}’s creator approval?`}
        </h2>
        <p className="text-sm text-gray-600 mb-5">
          {action === 'reject' ? 'They can’t create communities.' : 'They can’t create new communities any more.'} The reason, if you add one, is shown to them.
        </p>
        <label className="block mb-5">
          <span className="block text-xs font-semibold tracking-widest text-gray-500 uppercase mb-2">Reason (optional)</span>
          <textarea rows={4} maxLength={500} value={reason} onChange={(e) => setReason(e.target.value)} onBlur={() => setTouched(true)} className={sheetInputClass} />
          {touched && invalid && (
            <p role="alert" className="text-xs text-red-600 mt-1.5">
              {invalid}
            </p>
          )}
        </label>
        {error && (
          <p role="alert" className="text-sm text-red-600 mb-4">
            {error}
          </p>
        )}
        <div className="flex gap-3">
          <button type="button" disabled={busy || !!invalid} title={(busy || !!invalid) ? busy ? 'Please wait…' : invalid || undefined : undefined} onClick={() => onConfirm(reason.trim())} className={`${btn} bg-red-600 text-white hover:bg-red-700`}>
            {busy ? 'Saving…' : action === 'reject' ? 'Reject' : 'Remove approval'}
          </button>
          <button type="button" onClick={onClose} disabled={busy} title={busy ? 'Please wait…' : undefined} className={lightBtn}>
            Cancel
          </button>
        </div>
      </div>
    </Sheet>
  );
};

const ApplicationDetail: React.FC<{ id: number; onChanged: () => void }> = ({ id, onChanged }) => {
  const [detail, setDetail] = useState<CreatorApplicationDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [action, setAction] = useState<'approve' | 'reject' | 'revoke' | null>(null);
  const [busy, setBusy] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setDetail(null);
    setError(null);
    const res = await getApplication(id);
    if (res.data) setDetail(res.data);
    else setError(res.error ?? 'Couldn’t load this application.');
  }, [id]);

  useEffect(() => {
    load();
  }, [load]);

  const run = async (reason: string) => {
    setBusy(true);
    setActionError(null);
    const res = action === 'approve' ? await approveApplication(id) : await reviewApplication(id, action as 'reject' | 'revoke', reason);
    setBusy(false);
    if (res.error) return setActionError(messageOf(res));
    setAction(null);
    onChanged();
    load();
  };
  const close = () => {
    setAction(null);
    setActionError(null);
  };

  if (error) return <ErrorPanel message={error} onRetry={load} />;
  if (!detail) return (
      <LoadingPanel label="Loading application…">
        <SkeletonBox>
          <SkeletonText lines={5} />
          <SkeletonText lines={4} className="mt-6" />
        </SkeletonBox>
      </LoadingPanel>
    );

  return (
    <section className={`${card} p-6 space-y-5`} aria-label={`Application from ${detail.applicant.name}`}>
      <div>
        <h2 className="text-xl font-bold text-gray-900">{detail.applicant.name}</h2>
        <p className="text-xs text-gray-500 mt-1 inline-flex flex-wrap items-center gap-2">
          <span>user #{detail.applicant.user_id}</span>
          <span>· {APPLICATION_STATUSES[detail.status]}</span>
          <span>· sent {dateTime(detail.created_at)}</span>
          {detail.reviewed_at && <span>· reviewed {dateTime(detail.reviewed_at)}</span>}
          <WhoIsThis userId={detail.applicant.user_id} name={detail.applicant.name} />
        </p>
      </div>
      <div>
        <p className="text-xs font-bold text-gray-700 uppercase tracking-wide mb-1">Their story</p>
        <p className="text-sm text-gray-800 whitespace-pre-line">{detail.story}</p>
      </div>
      <div>
        <p className="text-xs font-bold text-gray-700 uppercase tracking-wide mb-1">Why they want to run a community</p>
        <p className="text-sm text-gray-800 whitespace-pre-line">{detail.motivation}</p>
      </div>
      {detail.review_reason && (
        <div>
          <p className="text-xs font-bold text-gray-700 uppercase tracking-wide mb-1">Reason given</p>
          <p className="text-sm text-gray-800 whitespace-pre-line">{detail.review_reason}</p>
        </div>
      )}
      <div className="flex flex-wrap gap-2 pt-2 border-t border-gray-100">
        {detail.status === 'pending' && (
          <>
            <button type="button" onClick={() => setAction('approve')} className={darkBtn}>
              Approve
            </button>
            <button type="button" onClick={() => setAction('reject')} className={dangerBtn}>
              Reject
            </button>
          </>
        )}
        {detail.status === 'approved' && (
          <button type="button" onClick={() => setAction('revoke')} className={dangerBtn}>
            Remove approval
          </button>
        )}
      </div>

      <ConfirmSheet
        open={action === 'approve'}
        title={`Approve ${detail.applicant.name}?`}
        body="They can create up to 3 open communities."
        confirmLabel="Approve"
        busy={busy}
        error={actionError}
        onConfirm={() => run('')}
        onClose={close}
      />
      <ReasonSheet
        action={action === 'reject' || action === 'revoke' ? action : null}
        name={detail.applicant.name}
        busy={busy}
        error={actionError}
        onConfirm={run}
        onClose={close}
      />
    </section>
  );
};

const ApplicationsTab: React.FC = () => {
  const [status, setStatus] = useState<ApplicationStatus | ''>('pending');
  const [rows, setRows] = useState<CreatorApplication[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [active, setActive] = useState<number | null>(null);

  const load = useCallback(async () => {
    setError(null);
    const res = await latest('applications', () => listApplications(status));
    if (res.data) setRows(res.data);
    else setError(res.error ?? 'Couldn’t load the applications.');
  }, [status]);

  useEffect(() => {
    setRows(null);
    load();
  }, [load]);

  return (
    <Panels className="grid grid-cols-1 gap-6 xl:grid-cols-[380px_minmax(0,1fr)]">
      <div className="space-y-3">
        <StatusFilter label="Status" value={status} options={APPLICATION_STATUSES} onChange={setStatus} />
        {error ? (
          <ErrorPanel message={error} onRetry={load} />
        ) : !rows ? (
          <LoadingPanel label="Loading applications…">
            <SkeletonList />
          </LoadingPanel>
        ) : rows.length === 0 ? (
          <Empty text={status === 'pending' ? 'No applications waiting.' : 'No applications.'} />
        ) : (
          <ul className="space-y-2">
            {rows.map((a) => (
              <li key={a.id}>
                <button
                  type="button"
                  onClick={() => setActive(a.id)}
                  aria-current={active === a.id}
                  className={`w-full text-left ${card} p-4 hover:border-gray-300 ${active === a.id ? 'ring-2 ring-gray-900' : ''}`}
                >
                  <p className="font-semibold text-gray-900">{a.applicant.name}</p>
                  <p className="text-xs text-gray-500 mt-0.5">
                    {APPLICATION_STATUSES[a.status]} · sent {relativeTime(a.created_at)}
                  </p>
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
      {active ? <ApplicationDetail key={active} id={active} onChanged={load} /> : <Empty text="Choose an application to read it." />}
    </Panels>
  );
};

// ——— Bans ———

const BansTab: React.FC = () => {
  const [rows, setRows] = useState<CommunityBan[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [lifting, setLifting] = useState<CommunityBan | null>(null);
  const [busy, setBusy] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setError(null);
    const res = await listBans();
    if (res.data) setRows(res.data);
    else setError(res.error ?? 'Couldn’t load the bans.');
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const lift = async () => {
    if (!lifting) return;
    setBusy(true);
    setActionError(null);
    const res = await liftBan(lifting.id);
    setBusy(false);
    if (res.error) return setActionError(messageOf(res));
    setLifting(null);
    load();
  };

  if (error) return <ErrorPanel message={error} onRetry={load} />;
  if (!rows) return (
      <LoadingPanel label="Loading bans…">
        <SkeletonRows buttons={2} />
      </LoadingPanel>
    );
  if (rows.length === 0) return <Empty text="No bans in force." />;

  return (
    <>
      <ul className={`${card} divide-y divide-gray-100`}>
        {rows.map((b) => (
          <li key={b.id} className="flex flex-wrap items-center justify-between gap-3 p-4">
            <div>
              <p className="font-semibold text-gray-900">
                {b.name} <span className="text-xs font-normal text-gray-500">user #{b.user_id}</span>
              </p>
              <p className="text-xs text-gray-500 mt-0.5">
                {CONTENT_REASONS[b.reason] ?? b.reason} · {b.days} days · until {formatDate(b.ends_at)}
              </p>
            </div>
            <div className="flex items-center gap-3">
              <WhoIsThis userId={b.user_id} name={b.name} />
              <button type="button" onClick={() => setLifting(b)} className={lightBtn}>
                Lift ban
              </button>
            </div>
          </li>
        ))}
      </ul>
      <ConfirmSheet
        open={!!lifting}
        title={`Lift ${lifting?.name ?? ''}’s ban?`}
        body="They can post in communities again straight away."
        confirmLabel="Lift ban"
        busy={busy}
        error={actionError}
        onConfirm={lift}
        onClose={() => {
          setLifting(null);
          setActionError(null);
        }}
      />
    </>
  );
};

// ——— Communities ———

const COMMUNITY_STATUSES = { open: 'Open', closed: 'Closed', removed: 'Removed' };

const CommunitiesTab: React.FC = () => {
  const [search, setSearch] = useState('');
  const query = useDebounced(search.trim());
  const [status, setStatus] = useState<CommunityStatus | ''>('');
  const [rows, setRows] = useState<AdminCommunity[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [removing, setRemoving] = useState<AdminCommunity | null>(null);
  const [busy, setBusy] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setError(null);
    const res = await latest('communities', () => listCommunities(query, status));
    if (res.data) setRows(res.data);
    else setError(res.error ?? 'Couldn’t load the communities.');
  }, [query, status]);

  useEffect(() => {
    load();
  }, [load]);

  const remove = async () => {
    if (!removing) return;
    setBusy(true);
    setActionError(null);
    const res = await removeCommunity(removing.id);
    setBusy(false);
    if (res.error) return setActionError(messageOf(res));
    setRemoving(null);
    load();
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-3">
        <form
          role="search"
          onSubmit={(e) => {
            e.preventDefault();
          }}
          className="relative"
        >
          <Search size={15} aria-hidden="true" className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" />
          <input
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search communities"
            aria-label="Search communities"
            maxLength={100}
            className={`${select} pl-9 w-full sm:w-64`}
          />
        </form>
        <StatusFilter label="Status" value={status} options={COMMUNITY_STATUSES} onChange={setStatus} />
      </div>
      {error ? (
        <ErrorPanel message={error} onRetry={load} />
      ) : !rows ? (
        <LoadingPanel label="Loading communities…">
          <SkeletonCards n={4} avatar={false} buttons={1} className="grid gap-4 md:grid-cols-2" />
        </LoadingPanel>
      ) : rows.length === 0 ? (
        <Empty text="No communities found." />
      ) : (
        <ul className="grid gap-4 md:grid-cols-2">
          {rows.map((c) => (
            <li key={c.id} className={`${card} p-5 flex flex-col`}>
              <div className="flex flex-wrap items-center gap-2 mb-1">
                <span className="text-xs font-semibold bg-gray-100 text-gray-700 px-2.5 py-1 rounded-full">{TOPICS[c.topic] ?? c.topic}</span>
                <span className="text-xs text-gray-500">{COMMUNITY_STATUSES[c.status]}</span>
              </div>
              <p className="font-bold text-gray-900">{c.name}</p>
              <p className="text-sm text-gray-600 mt-1 line-clamp-3">{c.description}</p>
              <div className="mt-auto pt-4 flex flex-wrap items-center justify-between gap-3">
                <span className="text-xs text-gray-500 inline-flex items-center gap-2">
                  By {c.creator.name} · {formatDate(c.created_at)}
                  <WhoIsThis userId={c.creator.user_id} name={c.creator.name} />
                </span>
                {c.status !== 'removed' && (
                  <button type="button" onClick={() => setRemoving(c)} className={dangerBtn}>
                    Remove
                  </button>
                )}
              </div>
            </li>
          ))}
        </ul>
      )}
      <ConfirmSheet
        open={!!removing}
        title={`Remove “${removing?.name ?? ''}”?`}
        body="It’s hidden from everyone, including its members."
        confirmLabel="Remove"
        tone="danger"
        busy={busy}
        error={actionError}
        onConfirm={remove}
        onClose={() => {
          setRemoving(null);
          setActionError(null);
        }}
      />
    </div>
  );
};

// ——— Page ———

const ModerationPage: React.FC = () => {
  // ?tab=reports opens the user reports (linked from Overview and the bell).
  const [params] = useSearchParams();
  const [tab, setTab] = useState<Tab>(params.get('tab') === 'reports' ? 'reports' : 'cases');

  return (
    <AdminLayout breadcrumb={['Operations', 'Moderation']}>
      <h1 className="text-5xl font-black text-gray-900 mb-2">
        Community <span className="italic font-serif font-normal">moderation.</span>
      </h1>
      <p className="text-gray-500 mb-4 max-w-5xl">
        Reported posts, comments, activities and communities, complaints about users, creator applications, bans and communities. Posts appear immediately, so reports are how problems reach you.
      </p>

      <div role="tablist" aria-label="Moderation" className="flex flex-wrap gap-2 mb-6">
        {TABS.map((t) => (
          <button
            key={t.value}
            type="button"
            role="tab"
            aria-selected={tab === t.value}
            onClick={() => setTab(t.value)}
            className={`text-sm font-semibold px-4 py-2 rounded-full border ${tab === t.value ? 'bg-gray-900 text-white border-gray-900' : 'bg-white text-gray-600 border-gray-200 hover:border-gray-400'}`}
          >
            {t.label}
          </button>
        ))}
      </div>

      <div role="tabpanel">
        {tab === 'cases' && <CasesTab />}
        {tab === 'reports' && <UserReportsTab />}
        {tab === 'applications' && <ApplicationsTab />}
        {tab === 'bans' && <BansTab />}
        {tab === 'communities' && <CommunitiesTab />}
      </div>
    </AdminLayout>
  );
};

export default ModerationPage;
