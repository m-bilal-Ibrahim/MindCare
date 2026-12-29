// ============================================================
// MindCare — Therapist Console: Schedule (live)
// Calendar; session requests / upcoming / past with confirm, propose another
// time, cancel and completed / no-show. Fee, hours and days off are in Settings.
// Backend: MindCare Backend/docs/handoff/booking-fees.md, calendar-meetings.md.
// ============================================================

import React, { useCallback, useEffect, useState } from 'react';
import { SkeletonLines, SkeletonList } from '../components/common/Skeleton';
import { Link } from 'react-router-dom';
import { Check, X } from 'lucide-react';
import { CONSOLE_ROUTES } from '../constants/therapistConsole';
import TherapistLayout from '../components/therapist/TherapistLayout';
import ConfirmSheet from '../components/therapist/ConfirmSheet';
import Sheet from '../components/common/Sheet';
import TherapistCalendar from '../components/therapist/TherapistCalendar';
import JoinButton from '../components/therapist/JoinButton';
import { ErrorPanel, LoadingPanel } from '../components/therapist/ApiStates';
import { latest, flattenFieldErrors } from '../services/api.service';
import type { ApiResponse } from '../types';
import { SESSION_PAYMENT_LABELS } from '../services/payments.service';
import {
  PROVIDER_LABELS,
  cancelSession,
  confirmSession,
  getSlots,
  listSessions,
  markOutcome,
  proposeSession,
  type BookingSession,
  type MeetingProvider,
  type SessionView,
} from '../services/booking.service';

const STATUS_STYLES: Record<string, string> = {
  requested: 'bg-amber-100 text-amber-700',
  proposed: 'bg-violet-100 text-violet-700',
  confirmed: 'bg-emerald-100 text-emerald-700',
  completed: 'bg-gray-100 text-gray-700',
  no_show: 'bg-red-100 text-red-700',
  cancelled: 'bg-gray-100 text-gray-500',
  expired: 'bg-gray-100 text-gray-500',
};
const STATUS_LABEL: Record<string, string> = { no_show: 'No-show' };

const input = 'rounded-xl border border-gray-200 bg-white px-3 py-2.5 text-sm text-gray-900 focus:outline-none focus:ring-2 focus:ring-gray-900';
const when = (iso: string) =>
  new Date(iso).toLocaleString('en-GB', { weekday: 'short', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });

/** The backend's message for a failed call (first field error, else the generic one). */
function messageOf<T>(res: ApiResponse<T>) {
  if (res.status === 400 && res.errorBody) return Object.values(flattenFieldErrors(res.errorBody))[0] ?? res.error ?? '';
  return res.error ?? 'That didn’t work. Please try again.';
}

const Banner: React.FC<{ tone: 'ok' | 'err'; text: string; onClose: () => void }> = ({ tone, text, onClose }) => (
  <div
    role={tone === 'ok' ? 'status' : 'alert'}
    className={`flex items-start justify-between gap-3 border text-sm rounded-xl px-4 py-3 mb-6 ${
      tone === 'ok' ? 'bg-emerald-50 border-emerald-200 text-emerald-800' : 'bg-red-50 border-red-200 text-red-700'
    }`}
  >
    <span>{text}</span>
    <button type="button" onClick={onClose} aria-label="Dismiss" className="shrink-0">
      <X size={14} />
    </button>
  </div>
);

const PROVIDERS = Object.keys(PROVIDER_LABELS) as MeetingProvider[];

/** '' = the psychologist's default. */
const ProviderSelect: React.FC<{ value: string; onChange: (v: MeetingProvider | '') => void }> = ({ value, onChange }) => (
  <label className="block mt-4">
    <span className="block text-xs font-bold text-gray-700 uppercase tracking-wide mb-2">Meeting app</span>
    <select value={value} onChange={(e) => onChange(e.target.value as MeetingProvider | '')} className={`${input} w-full`}>
      <option value="">My default</option>
      {PROVIDERS.map((p) => (
        <option key={p} value={p}>{PROVIDER_LABELS[p]}</option>
      ))}
    </select>
  </label>
);

// ——— Sessions ———

type Action = { kind: 'confirm' | 'cancel' | 'completed' | 'no_show'; session: BookingSession } | null;

const SessionsTab: React.FC<{ view: SessionView; onChanged: (msg: string) => void; onError: (msg: string) => void }> = ({ view, onChanged, onError }) => {
  const [sessions, setSessions] = useState<BookingSession[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [action, setAction] = useState<Action>(null);
  const [busy, setBusy] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);
  const [proposing, setProposing] = useState<BookingSession | null>(null);
  const [provider, setProvider] = useState<MeetingProvider | ''>('');

  const load = useCallback(async () => {
    setError(null);
    setSessions(null);
    const res = await latest('sessions-view', () => listSessions(view));
    if (res.data) setSessions(res.data);
    else setError(res.error ?? 'Couldn’t load sessions.');
  }, [view]);

  useEffect(() => {
    load();
  }, [load]);

  const run = async () => {
    if (!action) return;
    setBusy(true);
    setActionError(null);
    const { kind, session } = action;
    const res =
      kind === 'confirm'
        ? await confirmSession(session.id, provider || undefined)
        : kind === 'cancel'
        ? await cancelSession(session.id)
        : await markOutcome(session.id, kind);
    setBusy(false);
    if (!res.data) return setActionError(messageOf(res));
    setAction(null);
    onChanged(
      kind === 'confirm' ? 'Session confirmed.' : kind === 'cancel' ? 'Session cancelled.' : kind === 'completed' ? 'Marked as completed.' : 'Marked as no-show.'
    );
    load();
  };

  if (error) return <ErrorPanel message={error} onRetry={load} />;
  if (!sessions) return (
      <LoadingPanel label="Loading sessions…">
        <SkeletonList pill buttons={2} className="space-y-3" />
      </LoadingPanel>
    );
  if (!sessions.length)
    return (
      <div className="bg-white rounded-2xl shadow-sm border border-gray-100 p-12 text-center text-gray-500">
        {view === 'requests' ? 'No requests waiting for you.' : view === 'upcoming' ? 'No upcoming sessions.' : 'No past sessions yet.'}
      </div>
    );

  const now = Date.now();
  return (
    <>
      <ul className="space-y-3">
        {sessions.map((s) => {
          const ended = new Date(s.ends_at).getTime() <= now;
          const canCancel = ['requested', 'proposed', 'confirmed'].includes(s.status) && new Date(s.starts_at).getTime() > now;
          return (
            <li key={s.id} className="bg-white rounded-2xl shadow-sm border border-gray-100 p-5 flex flex-wrap items-center gap-4">
              <div className="min-w-0 flex-1">
                <p className="font-bold text-gray-900">
                  {s.patient.display_name}
                  {!s.patient.is_real_name && <span className="ml-2 text-xs font-medium text-gray-400">(care ended)</span>}
                </p>
                <p className="text-sm text-gray-600">
                  {when(s.starts_at)} · {s.duration_minutes} min{s.fee_pkr != null && ` · PKR ${s.fee_pkr.toLocaleString()}`}
                </p>
                {s.status === 'proposed' && <p className="text-xs text-violet-700 mt-0.5">You proposed this time; waiting for the patient.</p>}
                {s.is_late_cancellation && <p className="text-xs text-red-600 mt-0.5">Late cancellation</p>}
                {s.cancel_note && <p className="text-xs text-gray-600 mt-0.5 break-words">Cancel reason: {s.cancel_note}</p>}
                {s.payment_status && SESSION_PAYMENT_LABELS[s.payment_status] && <p className="text-xs text-gray-500 mt-0.5">{SESSION_PAYMENT_LABELS[s.payment_status]}</p>}
              </div>
              <span className={`text-xs font-semibold px-2.5 py-1 rounded-full capitalize ${STATUS_STYLES[s.status] ?? 'bg-gray-100 text-gray-600'}`}>
                {STATUS_LABEL[s.status] ?? s.status}
              </span>
              <div className="flex flex-wrap gap-2">
                {s.status === 'requested' && (
                  <>
                    <SmallButton onClick={() => setProposing(s)}>Propose another time</SmallButton>
                    <SmallButton dark onClick={() => { setActionError(null); setProvider(''); setAction({ kind: 'confirm', session: s }); }}>
                      <Check size={12} aria-hidden="true" /> Confirm
                    </SmallButton>
                  </>
                )}
                {s.status === 'confirmed' && !ended && <JoinButton session={s} />}
                {s.status === 'confirmed' && ended && !s.outcome_marked_at && (
                  <>
                    <SmallButton onClick={() => { setActionError(null); setAction({ kind: 'no_show', session: s }); }}>No-show</SmallButton>
                    <SmallButton dark onClick={() => { setActionError(null); setAction({ kind: 'completed', session: s }); }}>Completed</SmallButton>
                  </>
                )}
                {canCancel && (
                  <SmallButton danger onClick={() => { setActionError(null); setAction({ kind: 'cancel', session: s }); }}>
                    Cancel
                  </SmallButton>
                )}
              </div>
            </li>
          );
        })}
      </ul>

      {action && (
        <ConfirmSheet
          open
          title={
            action.kind === 'confirm'
              ? `Confirm the session with ${action.session.patient.display_name}?`
              : action.kind === 'cancel'
              ? 'Cancel this session?'
              : action.kind === 'completed'
              ? 'Mark this session as completed?'
              : 'Mark this session as a no-show?'
          }
          body={
            <>
              {when(action.session.starts_at)} · {action.session.duration_minutes} min.
              {action.kind === 'confirm' && ' The patient sees the meeting link once it’s confirmed.'}
              {action.kind === 'cancel' && ' The patient is told by email.'}
              {action.kind === 'confirm' && <ProviderSelect value={provider} onChange={setProvider} />}
            </>
          }
          confirmLabel={action.kind === 'confirm' ? 'Confirm session' : action.kind === 'cancel' ? 'Cancel session' : 'Save'}
          tone={action.kind === 'cancel' ? 'danger' : 'default'}
          busy={busy}
          error={actionError}
          onConfirm={run}
          onClose={() => !busy && setAction(null)}
        />
      )}

      <ProposeSheet
        session={proposing}
        onClose={() => setProposing(null)}
        onDone={() => {
          setProposing(null);
          onChanged('New time proposed. The patient needs to accept it.');
          load();
        }}
        onError={onError}
      />
    </>
  );
};

const SmallButton: React.FC<React.ButtonHTMLAttributes<HTMLButtonElement> & { dark?: boolean; danger?: boolean }> = ({ dark, danger, className, ...rest }) => (
  <button
    type="button"
    {...rest}
    title={rest.disabled ? (rest.title ?? 'Please wait…') : rest.title}
    className={`inline-flex items-center gap-1.5 text-xs font-semibold px-3 py-2 rounded-lg border transition-colors disabled:opacity-50 ${
      dark ? 'bg-gray-900 border-gray-900 text-white hover:bg-gray-800' : danger ? 'border-red-200 text-red-700 bg-red-50 hover:bg-red-100' : 'border-gray-200 text-gray-700 bg-white hover:border-gray-400'
    } ${className ?? ''}`}
  />
);

/** Pick one of your free slots (sent back exactly as received). */
const ProposeSheet: React.FC<{ session: BookingSession | null; onClose: () => void; onDone: () => void; onError: (m: string) => void }> = ({ session, onClose, onDone }) => {
  const [slots, setSlots] = useState<string[] | null>(null);
  const [chosen, setChosen] = useState('');
  const [provider, setProvider] = useState<MeetingProvider | ''>('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadSlots = useCallback(async () => {
    setSlots(null);
    setChosen('');
    const res = await getSlots();
    if (res.data) setSlots(res.data.slots);
    else setError(messageOf(res));
  }, []);

  useEffect(() => {
    if (session) {
      setError(null);
      setProvider('');
      loadSlots();
    }
  }, [session, loadSlots]);

  const submit = async () => {
    if (!session || !chosen) return;
    setBusy(true);
    setError(null);
    const res = await proposeSession(session.id, chosen, provider || undefined);
    setBusy(false);
    if (res.data) return onDone();
    setError(messageOf(res));
    if (res.status === 400 && !flattenFieldErrors(res.errorBody).provider) loadSlots(); // "That time isn't available any more": someone took it
  };

  return (
    <Sheet open={!!session} onClose={() => !busy && onClose()} labelledBy="propose-title">
      <div className="p-6 sm:p-8">
        <h2 id="propose-title" className="text-2xl font-black text-gray-900 mb-2 pr-8">
          Propose another time
        </h2>
        <p className="text-sm text-gray-600 mb-5">Your free times from 12 hours to 30 days ahead. The patient must accept the new time.</p>
        {!slots ? (
          error ? null : <SkeletonLines label="Loading your free times…" />
        ) : slots.length === 0 ? (
          <p className="text-sm text-gray-500">No free times. Add weekly hours in Settings › Booking.</p>
        ) : (
          <label className="block">
            <span className="block text-xs font-bold text-gray-700 uppercase tracking-wide mb-2">New time</span>
            <select value={chosen} onChange={(e) => setChosen(e.target.value)} className={`${input} w-full`}>
              <option value="">Choose a time…</option>
              {slots.map((s) => (
                <option key={s} value={s}>
                  {when(s)}
                </option>
              ))}
            </select>
          </label>
        )}
        {!!slots?.length && <ProviderSelect value={provider} onChange={setProvider} />}
        {error && (
          <p role="alert" className="text-sm text-red-700 bg-red-50 border border-red-200 rounded-xl px-4 py-3 mt-4">
            {error}
          </p>
        )}
        <div className="flex gap-3 justify-end mt-6">
          <button type="button" onClick={onClose} disabled={busy} title={busy ? 'Please wait…' : undefined} className="border border-gray-200 bg-white text-gray-700 text-sm font-semibold px-5 py-3 rounded-xl hover:border-gray-400 disabled:opacity-50">
            Cancel
          </button>
          <button type="button" onClick={submit} disabled={busy || !chosen} title={(busy || !chosen) ? busy ? 'Please wait…' : 'Choose a time first' : undefined} className="bg-gray-900 text-white text-sm font-semibold px-5 py-3 rounded-xl hover:bg-gray-800 disabled:opacity-40">
            {busy ? 'Sending…' : 'Propose this time'}
          </button>
        </div>
      </div>
    </Sheet>
  );
};

// ——— Page ———

type Tab = SessionView | 'calendar';
const TABS: { id: Tab; label: string }[] = [
  { id: 'calendar', label: 'Calendar' },
  { id: 'requests', label: 'Requests' },
  { id: 'upcoming', label: 'Upcoming' },
  { id: 'past', label: 'Past' },
];

const TherapistSchedulePage: React.FC = () => {
  const [tab, setTab] = useState<Tab>('requests');
  const [banner, setBanner] = useState<{ tone: 'ok' | 'err'; text: string } | null>(null);

  return (
    <TherapistLayout breadcrumb={['Practice', 'Schedule']}>
      <h1 className="text-5xl font-black text-gray-900 mb-2">
        Your <span className="italic font-serif font-normal">schedule.</span>
      </h1>
      <p className="text-gray-500 mb-4 max-w-5xl">
        Session requests from your patients, and your upcoming and past sessions. Your fee and hours are in{' '}
        <Link to={`${CONSOLE_ROUTES.SETTINGS}?tab=booking`} className="font-semibold text-gray-900 underline">
          Settings
        </Link>
        .
      </p>

      {banner && <Banner tone={banner.tone} text={banner.text} onClose={() => setBanner(null)} />}

      <div className="flex flex-wrap gap-2 mb-6" role="tablist" aria-label="Schedule">
        {TABS.map((t) => (
          <button
            key={t.id}
            type="button"
            role="tab"
            aria-selected={tab === t.id}
            onClick={() => { setTab(t.id); setBanner(null); }}
            className={`text-sm font-semibold px-4 py-2 rounded-full transition-colors ${
              tab === t.id ? 'bg-gray-900 text-white' : 'bg-white border border-gray-200 text-gray-700 hover:border-gray-400'
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {tab === 'calendar' ? (
        <TherapistCalendar />
      ) : (
        <SessionsTab key={tab} view={tab} onChanged={(text) => setBanner({ tone: 'ok', text })} onError={(text) => setBanner({ tone: 'err', text })} />
      )}
    </TherapistLayout>
  );
};

export default TherapistSchedulePage;
