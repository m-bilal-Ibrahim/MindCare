// ============================================================
// MindCare — Therapist Console: Patient Detail
// /therapist/patients/:patientId (patientId = relationship id).
// ============================================================

import React, { useCallback, useEffect, useState } from 'react';
import Panels from '../components/common/Panels';
import { Skeleton, SkeletonBox, SkeletonLines, SkeletonRows, SkeletonStats, SkeletonText } from '../components/common/Skeleton';
import { useParams, Link, useNavigate } from 'react-router-dom';
import { AreaChart, Area, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { Video, MessageSquare, Plus, X, Zap, Code } from 'lucide-react';
import TherapistLayout from '../components/therapist/TherapistLayout';
import Avatar from '../components/common/Avatar';
import NotAvailable from '../components/common/NotAvailable';
import ConfirmSheet from '../components/therapist/ConfirmSheet';
import SharedJournal from '../components/therapist/SharedJournal';
import { discardDraft, listDrafts, type DraftSummary } from '../services/aiDraft.service';
import { ErrorPanel, LoadingPanel, formatDate } from '../components/therapist/ApiStates';
import {
  CONSOLE_ROUTES,
  buildAiDraftRoute,
  buildCarePlanRoute,
  buildPatientNotesRoute,
  buildWeeklyReportRoute,
} from '../constants/therapistConsole';
import { listSessions, type BookingSession } from '../services/booking.service';
import { getPatient, listNotes, type TherapyNote } from '../services/notes.service';
import type { AssignedPatient } from '../services/psychologist.service';
import {
  getMoods,
  getPatientHistory,
  initialsOf,
  type PatientHistory,
  type PatientMoods,
} from '../services/patientFile.service';

interface FileData {
  patient: AssignedPatient;
  moods: PatientMoods;
  history: PatientHistory;
  notes: TherapyNote[];
  sessions: BookingSession[];
}

const card = 'bg-white rounded-2xl shadow-sm border border-gray-100 p-6';
const kicker = 'text-xs font-semibold tracking-widest text-gray-500 uppercase';
const statCard = 'bg-white rounded-2xl shadow-sm border border-gray-100 px-5 py-4 text-center min-w-[100px]';

const dateTime = (iso: string) =>
  new Date(iso).toLocaleString('en-GB', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });

const TABS = ['Overview', 'Sensors', 'Care plan', 'Notes', 'Journal', 'Sessions', 'Reports', 'Billing', 'AI draft'] as const;
type Tab = (typeof TABS)[number];

const PatientDetailPage: React.FC = () => {
  const { patientId } = useParams<{ patientId: string }>();
  const rel = Number(patientId);
  const navigate = useNavigate();
  const [days, setDays] = useState<7 | 30 | 90>(30);
  const [activeTab, setActiveTab] = useState<Tab>('Overview');
  // Drafts load on their own, so an AI failure never blanks the patient file.
  const [drafts, setDrafts] = useState<DraftSummary[] | null>(null);
  const [draftsError, setDraftsError] = useState<string | null>(null);
  const [toDiscard, setToDiscard] = useState<number | null>(null);
  const [discarding, setDiscarding] = useState(false);
  const [discardError, setDiscardError] = useState<string | null>(null);
  const [data, setData] = useState<FileData | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setError(null);
    setData(null);
    if (!Number.isInteger(rel) || rel < 1) return setError('This person isn’t one of your current patients.');
    const patient = await getPatient(rel);
    if (!patient.data) {
      return setError(patient.status === 404 ? 'This person isn’t one of your current patients.' : patient.error);
    }
    const [moods, history, notes, upcoming, past] = await Promise.all([
      getMoods(rel, 90),
      getPatientHistory(rel),
      listNotes(rel),
      listSessions('upcoming'),
      listSessions('past'),
    ]);
    const failed = [moods, history, notes, upcoming, past].find((r) => r.error);
    if (failed) return setError(failed.error);
    setData({
      patient: patient.data,
      moods: moods.data!,
      history: history.data!,
      notes: notes.data!,
      sessions: [...upcoming.data!, ...past.data!]
        .filter((s) => s.relationship_id === rel)
        .sort((a, b) => b.starts_at.localeCompare(a.starts_at)),
    });
  }, [rel]);

  useEffect(() => {
    load();
  }, [load]);

  useEffect(() => {
    setDrafts(null);
    setDraftsError(null);
    if (!Number.isInteger(rel) || rel < 1) return;
    listDrafts(rel).then((res) => (res.data ? setDrafts(res.data) : setDraftsError(res.error ?? 'Couldn’t load drafts.')));
  }, [rel]);

  const discard = async () => {
    if (toDiscard === null) return;
    setDiscarding(true);
    const res = await discardDraft(rel, toDiscard);
    setDiscarding(false);
    if (res.status !== 204) return setDiscardError(res.error ?? 'Couldn’t discard the draft.');
    setDrafts((prev) => prev?.filter((d) => d.id !== toDiscard) ?? null);
    setToDiscard(null);
  };

  if (!data) {
    return (
      <TherapistLayout breadcrumb={['Practice', 'Patients']}>
        {error ? (
          <>
            <ErrorPanel message={error} onRetry={load} />
            <Link to={CONSOLE_ROUTES.PATIENTS} className="inline-block mt-4 text-sm font-semibold underline">
              Back to patients
            </Link>
          </>
        ) : (
          <LoadingPanel label="Loading patient">
            <div className="flex flex-wrap items-start justify-between gap-6 mb-8">
              <div className="flex items-start gap-5">
                <Skeleton className="w-14 h-14 rounded-full shrink-0" />
                <div className="space-y-3">
                  <Skeleton className="h-9 w-64 max-w-full" />
                  <Skeleton className="h-3.5 w-48" />
                </div>
              </div>
              <SkeletonStats n={2} className="flex gap-4" />
            </div>
            <div className="flex gap-6 border-b border-gray-200 pb-3 mb-8">
              {['w-16', 'w-20', 'w-14', 'w-20'].map((w, i) => (
                <Skeleton key={i} className={`h-4 ${w}`} />
              ))}
            </div>
            <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
              <div className="xl:col-span-2 space-y-6">
                <SkeletonBox>
                  <Skeleton className="h-52 w-full rounded-xl" />
                </SkeletonBox>
                <SkeletonBox>
                  <SkeletonRows bare rows={3} pill />
                </SkeletonBox>
              </div>
              <SkeletonBox>
                <SkeletonText lines={6} />
              </SkeletonBox>
            </div>
          </LoadingPanel>
        )}
      </TherapistLayout>
    );
  }

  const { patient, moods, history, notes, sessions } = data;
  const window = moods.insights.windows[String(days) as '7' | '30' | '90'];
  const from = new Date(moods.insights.today);
  from.setDate(from.getDate() - (days - 1));
  const chartData = moods.check_ins
    .filter((c) => c.local_date >= from.toISOString().slice(0, 10))
    .sort((a, b) => a.local_date.localeCompare(b.local_date))
    .map((c) => ({ date: formatDate(c.local_date), mood: c.mood }));
  // Sessions are newest first, so the soonest upcoming one is the last confirmed one still ahead.
  const next = sessions.filter((s) => s.status === 'confirmed' && new Date(s.ends_at).getTime() > Date.now()).pop();
  const completed = sessions.filter((s) => s.status === 'completed').length;
  const place = [patient.city?.name, patient.country?.name].filter(Boolean).join(', ');

  const monthStart = new Date(new Date().getFullYear(), new Date().getMonth(), 1).getTime();
  const thisMonth = sessions.filter((s) => s.status === 'completed' && new Date(s.starts_at).getTime() >= monthStart).length;
  const pending = drafts?.filter((d) => d.status === 'draft') ?? [];

  const openTab = (tab: Tab) => {
    if (tab === 'Care plan') return navigate(buildCarePlanRoute(String(rel)));
    if (tab === 'Notes') return navigate(buildPatientNotesRoute(rel));
    if (tab === 'Reports') return navigate(buildWeeklyReportRoute(String(rel)));
    if (tab === 'AI draft') return navigate(buildAiDraftRoute(rel));
    setActiveTab(tab);
  };

  const sessionRows = (rows: BookingSession[], billing = false) =>
    rows.length === 0 ? (
      <p className="text-sm text-gray-400">No sessions yet.</p>
    ) : (
      <ul className="divide-y divide-gray-100">
        {rows.map((s) => (
          <li key={s.id} className="py-2.5 flex items-center justify-between gap-3 text-sm">
            <span className="text-gray-900">
              {dateTime(s.starts_at)}
              {s.cancel_note && <span className="block text-xs text-gray-500 break-words">Cancel reason: {s.cancel_note}</span>}
            </span>
            <span className="text-xs font-semibold text-gray-500 capitalize">
              {billing
                ? `${s.fee_pkr != null ? `Rs ${s.fee_pkr.toLocaleString()}` : '—'} · ${s.payment_status?.replace(/_/g, ' ') ?? '—'}`
                : s.status.replace('_', ' ')}
            </span>
          </li>
        ))}
      </ul>
    );

  return (
    <TherapistLayout
      breadcrumb={['Practice', 'Patients', patient.full_name]}
      headerAction={
        <div className="flex gap-2 shrink-0">
          <Link
            to={`${CONSOLE_ROUTES.MESSAGES}?patient=${patient.patient_id}`}
            className="inline-flex items-center gap-2 border border-gray-200 bg-white text-gray-700 text-sm font-semibold px-4 py-2.5 rounded-xl hover:border-gray-400 transition-colors"
          >
            <MessageSquare size={15} aria-hidden="true" /> Message
          </Link>
          {!next ? (
            <button
              type="button"
              disabled
              title="No confirmed session coming up"
              className="inline-flex items-center gap-2 bg-gray-900 text-white text-sm font-semibold px-4 py-2.5 rounded-xl disabled:opacity-40"
            >
              <Video size={15} aria-hidden="true" /> Start session
            </button>
          ) : (
            <Link
              to={`${CONSOLE_ROUTES.IN_SESSION}?session=${next.id}`}
              className="inline-flex items-center gap-2 bg-gray-900 text-white text-sm font-semibold px-4 py-2.5 rounded-xl hover:bg-gray-800 transition-colors"
            >
              <Video size={15} aria-hidden="true" /> Start session
            </Link>
          )}
        </div>
      }
    >
      {/* Header */}
      <div className="flex flex-col lg:flex-row lg:items-start justify-between gap-6 mb-8">
        <div className="flex items-start gap-5">
          <Avatar initials={initialsOf(patient.full_name)} size="lg" />
          <div>
            <p className={`${kicker} mb-1`}>Patient · {patient.pseudonym}</p>
            <h1 className="text-4xl font-black text-gray-900 mb-2">{patient.full_name}</h1>
            <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-gray-500 mb-3">
              {patient.age != null && <span>{patient.age} years</span>}
              {patient.gender && <span className="capitalize">{patient.gender.replace(/_/g, ' ')}</span>}
              {place && <span>{place}</span>}
              {patient.preferred_language && <span>{patient.preferred_language.name}</span>}
              {patient.phone_number && <span>{patient.phone_number}</span>}
              {patient.accepted_at && <span>In your care since {formatDate(patient.accepted_at)}</span>}
              <span>Billing plan: Not available yet</span>
              <span>Medication: {history.current_medication || 'not recorded'}</span>
            </div>
            <div className="flex flex-wrap gap-2">
              {history.concerns.map((c) => (
                <span key={c.slug} className="text-xs font-semibold px-3 py-1 rounded-full bg-violet-100 text-violet-700">
                  {c.name}
                </span>
              ))}
            </div>
          </div>
        </div>

        <div className="flex gap-4 shrink-0">
          <div className={statCard}>
            <p className="text-[11px] font-semibold tracking-widest text-gray-500 uppercase mb-1">Streak</p>
            <p className="text-2xl font-black text-gray-900">{moods.insights.streak}d</p>
            <p className="text-xs text-gray-500">check-ins</p>
          </div>
          <div className={statCard}>
            <p className="text-[11px] font-semibold tracking-widest text-gray-500 uppercase mb-1">Sessions</p>
            <p className="text-2xl font-black text-gray-900">{completed}</p>
            <p className="text-xs text-gray-500">completed · {thisMonth} this month</p>
          </div>
          <div className={statCard}>
            <p className="text-[11px] font-semibold tracking-widest text-gray-500 uppercase mb-1">Avg mood</p>
            <p className="text-2xl font-black text-emerald-700">{window.average_mood?.toFixed(1) ?? '—'}</p>
            <p className="text-xs text-gray-500">of 5 · {days}d</p>
          </div>
        </div>
      </div>

      {/* Tabs */}
      <div className="flex gap-6 border-b border-gray-200 mb-8 overflow-x-auto">
        {TABS.map((tab) => (
          <button
            key={tab}
            type="button"
            onClick={() => openTab(tab)}
            className={`pb-3 text-sm font-semibold whitespace-nowrap border-b-2 transition-colors ${
              activeTab === tab ? 'text-gray-900 border-gray-900' : 'text-gray-400 border-transparent hover:text-gray-600'
            }`}
          >
            {tab}
          </button>
        ))}
      </div>

      {activeTab === 'Sensors' ? (
        <div className={card}>
          <p className={kicker}>Sensors</p>
          <NotAvailable className="!py-12" />
        </div>
      ) : activeTab === 'Journal' ? (
        <div className={card}>
          <p className={`${kicker} mb-4`}>Shared journal entries</p>
          <SharedJournal rel={rel} />
        </div>
      ) : activeTab === 'Sessions' ? (
        <div className={card}>
          <p className={`${kicker} mb-4`}>Sessions</p>
          {sessionRows(sessions)}
        </div>
      ) : activeTab === 'Billing' ? (
        <div className={card}>
          <p className={`${kicker} mb-4`}>Billing · session fees</p>
          {sessionRows(sessions, true)}
        </div>
      ) : (
      <Panels className="grid grid-cols-1 xl:grid-cols-3 gap-6">
        <div className="xl:col-span-2 space-y-6">
          <div className={card}>
            <div className="flex items-center justify-between mb-1">
              <p className={kicker}>Mood · last {days} days</p>
              <div className="flex gap-1">
                {([7, 30, 90] as const).map((range) => (
                  <button
                    key={range}
                    type="button"
                    onClick={() => setDays(range)}
                    className={`text-xs font-semibold px-3 py-1.5 rounded-full ${
                      days === range ? 'bg-gray-900 text-white' : 'bg-gray-100 text-gray-600 hover:bg-gray-200'
                    }`}
                  >
                    {range}d
                  </button>
                ))}
                <button
                  type="button"
                  disabled
                  title="Not available yet"
                  className="text-xs font-semibold px-3 py-1.5 rounded-full bg-gray-100 text-gray-600 disabled:opacity-40"
                >
                  1y
                </button>
              </div>
            </div>
            <h2 className="text-xl font-bold text-gray-900 mb-4">
              {window.check_ins} {window.check_ins === 1 ? 'check-in' : 'check-ins'}
            </h2>

            {chartData.length === 0 ? (
              <p className="py-10 text-center text-sm text-gray-400">No mood check-ins in this period.</p>
            ) : (
              <div style={{ height: 180 }}>
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={chartData} margin={{ top: 4, right: 4, bottom: 4, left: 4 }}>
                    <XAxis dataKey="date" tick={{ fontSize: 11 }} tickLine={false} axisLine={false} minTickGap={40} />
                    <YAxis hide domain={[1, 5]} />
                    <Tooltip />
                    <Area type="monotone" dataKey="mood" stroke="#166534" strokeWidth={2} fill="#166534" fillOpacity={0.12} isAnimationActive={false} />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            )}
            {window.top_tags.length > 0 && (
              <p className="text-xs text-gray-500 mt-3">
                Most common feelings: {window.top_tags.map((t) => `${t.tag.replace(/_/g, ' ')} (${t.count})`).join(', ')}
              </p>
            )}
          </div>

          <div className={card}>
            <div className="flex items-center justify-between mb-4">
              <p className={kicker}>Session notes</p>
              <Link
                to={buildPatientNotesRoute(rel)}
                className="inline-flex items-center gap-1.5 bg-gray-900 text-white text-xs font-semibold px-3 py-2 rounded-lg hover:bg-gray-800"
              >
                <Plus size={13} aria-hidden="true" /> New note
              </Link>
            </div>
            <h3 className="text-lg font-bold text-gray-900 mb-4">Latest entries</h3>
            {notes.length === 0 ? (
              <p className="text-sm text-gray-400">No notes yet.</p>
            ) : (
              <ul className="divide-y divide-gray-100">
                {notes.slice(0, 3).map((note) => (
                  <li key={note.id} className="py-4">
                    <p className="text-sm font-bold text-gray-900">{formatDate(note.session_starts_at ?? note.created_at)}</p>
                    <p className="text-xs text-gray-500 mb-2">
                      {[note.progress_rating != null && `Progress ${note.progress_rating}/10`, note.risk_level && `Risk ${note.risk_level}`]
                        .filter(Boolean)
                        .join(' · ')}
                    </p>
                    <p className="text-sm text-gray-700 leading-relaxed whitespace-pre-line">
                      {note.observations || note.interventions || note.plan}
                    </p>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>

        <div className="space-y-6">
          <div className={card}>
            <p className={`${kicker} mb-4`}>Mental health history</p>
            {history.is_empty ? (
              <p className="text-sm text-gray-400">The patient hasn&apos;t filled this in.</p>
            ) : (
              <dl className="space-y-3 text-sm">
                {(
                  [
                    ['Previous diagnosis', history.previous_diagnosis],
                    ['Current medication', history.current_medication],
                    ['Previous therapy', history.previous_therapy],
                    ['In their words', history.notes],
                  ] as const
                ).map(([label, value]) =>
                  value ? (
                    <div key={label}>
                      <dt className="text-xs text-gray-500">{label}</dt>
                      <dd className="text-gray-900 whitespace-pre-line">{value}</dd>
                    </div>
                  ) : null
                )}
              </dl>
            )}
          </div>

          <div className={card}>
            <p className={`${kicker} mb-4`}>Sessions</p>
            {sessionRows(sessions.slice(0, 6))}
          </div>

          {/* No wearables API yet. */}
          <div className="bg-gray-950 rounded-2xl p-6 text-white">
            <p className="text-xs font-semibold tracking-widest text-orange-400 uppercase mb-1">MindBand · Live</p>
            <h3 className="text-lg font-bold mb-5">Body, this week</h3>
            <div className="grid grid-cols-2 gap-5">
              {['Heart rate', 'Breathing', 'Sweat · EDA', 'Sleep'].map((label) => (
                <div key={label}>
                  <p className="text-[11px] font-semibold tracking-widest text-gray-400 uppercase mb-1">{label}</p>
                  <p className="text-2xl font-black mb-1">—</p>
                  <p className="text-xs text-gray-400">Not available yet</p>
                </div>
              ))}
            </div>
          </div>

          <div className={card}>
            <div className="flex items-center justify-between mb-1">
              <p className={`${kicker} flex items-center gap-1.5`}>
                <Code size={13} aria-hidden="true" /> Aida · Recommendations
              </p>
              <span className="text-xs font-semibold bg-emerald-100 text-emerald-700 px-2.5 py-1 rounded-full">
                {drafts ? pending.length : '—'} pending
              </span>
            </div>
            <h3 className="text-lg font-bold text-gray-900 mb-4">Generate · review · amend</h3>

            <div className="border border-gray-200 rounded-xl p-4 mb-3">
              <p className="text-sm font-semibold text-gray-900 mb-3 flex items-center gap-1.5">
                <Code size={13} aria-hidden="true" /> Ask Aida for {patient.full_name.split(' ')[0]}
              </p>
              <div className="flex flex-wrap gap-2 mb-3">
                {['Sleep', 'Anxiety', 'Diet', 'Reflect', 'Movement'].map((tag) => (
                  <button
                    key={tag}
                    type="button"
                    disabled
                    title="Not available yet"
                    className="text-xs font-semibold px-3 py-1.5 rounded-full bg-gray-100 text-gray-600 disabled:opacity-60"
                  >
                    {tag}
                  </button>
                ))}
              </div>
              <div className="flex items-center justify-between gap-3 bg-gray-50 rounded-lg px-3 py-2.5">
                <p className="text-xs text-gray-600 leading-snug">Drafts are made from the assessment form.</p>
                <Link
                  to={buildAiDraftRoute(rel)}
                  className="inline-flex items-center gap-1 bg-gray-900 text-white text-xs font-semibold px-3 py-2 rounded-lg hover:bg-gray-800 shrink-0"
                >
                  <Zap size={12} aria-hidden="true" /> Generate
                </Link>
              </div>
            </div>

            {draftsError ? (
              <p role="alert" className="text-xs text-red-600">{draftsError}</p>
            ) : !drafts ? (
              <SkeletonLines label="Loading drafts…" />
            ) : pending.length === 0 ? (
              <p className="text-sm text-gray-400">No draft waiting for review.</p>
            ) : (
              pending.map((d) => (
                <div key={d.id} className="border border-orange-200 bg-orange-50/60 rounded-xl p-4 relative mb-3">
                  <button
                    type="button"
                    aria-label="Discard draft"
                    onClick={() => {
                      setDiscardError(null);
                      setToDiscard(d.id);
                    }}
                    className="absolute top-3 right-3 text-gray-400 hover:text-gray-700"
                  >
                    <X size={14} />
                  </button>
                  <div className="flex items-center gap-2 mb-2">
                    <span className="text-[11px] font-semibold text-orange-700 bg-orange-100 px-2 py-0.5 rounded-full">Pending</span>
                    <span className="text-xs text-gray-500">{formatDate(d.created_at)}</span>
                  </div>
                  <Link to={buildAiDraftRoute(rel)} className="block text-sm font-semibold text-gray-900 pr-6 hover:underline">
                    {[d.predicted_class, d.estimated_severity_tier].filter(Boolean).join(' · ') || 'Draft recommendations'}
                  </Link>
                </div>
              ))
            )}
          </div>
        </div>
      </Panels>
      )}

      <ConfirmSheet
        open={toDiscard !== null}
        title="Discard this draft?"
        body="The draft is removed. The patient never saw it."
        confirmLabel="Discard"
        tone="danger"
        busy={discarding}
        error={discardError}
        onConfirm={discard}
        onClose={() => !discarding && setToDiscard(null)}
      />
    </TherapistLayout>
  );
};

export default PatientDetailPage;
