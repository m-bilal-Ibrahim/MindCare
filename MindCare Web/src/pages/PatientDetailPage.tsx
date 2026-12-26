// ============================================================
// MindCare — Therapist Console: Patient Detail
// /therapist/patients/:patientId (patientId = relationship id).
// ============================================================

import React, { useCallback, useEffect, useState } from 'react';
import { useParams, Link, useNavigate } from 'react-router-dom';
import { AreaChart, Area, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { Video, MessageSquare, Plus } from 'lucide-react';
import TherapistLayout from '../components/therapist/TherapistLayout';
import Avatar from '../components/common/Avatar';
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

const PatientDetailPage: React.FC = () => {
  const { patientId } = useParams<{ patientId: string }>();
  const rel = Number(patientId);
  const navigate = useNavigate();
  const [days, setDays] = useState<7 | 30 | 90>(30);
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
          <LoadingPanel label="Loading patient" />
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

  const links = [
    { label: 'Overview', to: null },
    { label: 'Notes', to: buildPatientNotesRoute(rel) },
    { label: 'Care plan', to: buildCarePlanRoute(String(rel)) },
    { label: 'Reports', to: buildWeeklyReportRoute(String(rel)) },
    { label: 'AI draft', to: buildAiDraftRoute(rel) },
  ];

  return (
    <TherapistLayout
      breadcrumb={['Practice', 'Patients', patient.full_name]}
      headerAction={
        <div className="flex gap-2 shrink-0">
          {/* No patient profile id in the relationship API yet (docs/integration-gaps.md). */}
          <Link
            to={CONSOLE_ROUTES.MESSAGES}
            className="inline-flex items-center gap-2 border border-gray-200 bg-white text-gray-700 text-sm font-semibold px-4 py-2.5 rounded-xl hover:border-gray-400 transition-colors"
          >
            <MessageSquare size={15} aria-hidden="true" /> Message
          </Link>
          {next && (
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
            <p className="text-xs text-gray-500">completed</p>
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
        {links.map((tab) => (
          <button
            key={tab.label}
            type="button"
            onClick={() => tab.to && navigate(tab.to)}
            className={`pb-3 text-sm font-semibold whitespace-nowrap border-b-2 transition-colors ${
              !tab.to ? 'text-gray-900 border-gray-900' : 'text-gray-400 border-transparent hover:text-gray-600'
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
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
            {sessions.length === 0 ? (
              <p className="text-sm text-gray-400">No sessions yet.</p>
            ) : (
              <ul className="divide-y divide-gray-100">
                {sessions.slice(0, 6).map((s) => (
                  <li key={s.id} className="py-2.5 flex items-center justify-between gap-3 text-sm">
                    <span className="text-gray-900">{dateTime(s.starts_at)}</span>
                    <span className="text-xs font-semibold text-gray-500 capitalize">{s.status.replace('_', ' ')}</span>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
      </div>
    </TherapistLayout>
  );
};

export default PatientDetailPage;
