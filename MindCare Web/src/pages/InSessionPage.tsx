// ============================================================
// MindCare — Therapist Console: Session room
// /therapist/session[?session=<id>] — the confirmed session (the next one
// without an id), its video link and the therapy note for it. The call
// itself runs in Zoom / Meet; call controls, transcript, sensors and AI cues
// have no backend and say "Not available yet".
// ============================================================

import React, { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { Code, MessageSquare, Mic, MoreHorizontal, PhoneOff, Shield, Video } from 'lucide-react';
import TherapistSidebar from '../components/therapist/TherapistSidebar';
import NotAvailable from '../components/common/NotAvailable';
import { ErrorPanel, LoadingPanel, formatDate } from '../components/therapist/ApiStates';
import { CONSOLE_ROUTES, buildPatientDetailRoute, buildPatientNotesRoute } from '../constants/therapistConsole';
import { flattenFieldErrors } from '../services/api.service';
import { getSettings, listSessions, type BookingSession } from '../services/booking.service';
import { createNote, listNotes, updateNote, type NoteInput, type RiskLevel, type TherapyNote } from '../services/notes.service';
import { initialsOf } from '../services/patientFile.service';
import { useUnsavedWarning } from '../hooks/useUnsavedWarning';

const SECTIONS = [
  { key: 'observations', label: 'Observations' },
  { key: 'interventions', label: 'Interventions' },
  { key: 'plan', label: 'Plan' },
] as const;

const EMPTY = { observations: '', interventions: '', plan: '', progress_rating: '', risk_level: '' };

const input =
  'w-full rounded-xl border border-gray-200 bg-white px-3 py-2.5 text-sm text-gray-900 focus:outline-none focus:ring-2 focus:ring-gray-900';

const TABS = ['Live notes', 'Sensors', 'AI cues', 'History'] as const;
type SidePanelTab = (typeof TABS)[number];

const TOP_BUTTON = 'border border-white/20 text-white text-sm font-semibold px-4 py-2.5 rounded-xl hover:bg-white/10 transition-colors disabled:opacity-40';
const CALL_BUTTON = 'w-11 h-11 rounded-full bg-white/10 flex items-center justify-center text-white disabled:opacity-40';

const NOTE_STATUSES = ['confirmed', 'completed', 'no_show'];

interface RoomData {
  session: BookingSession | null;
  videoLink: string;
  note: TherapyNote | null;
  /** Every note for this patient, newest first. */
  notes: TherapyNote[];
}

const InSessionPage: React.FC = () => {
  const navigate = useNavigate();
  const [tab, setTab] = useState<SidePanelTab>('Live notes');
  const [params] = useSearchParams();
  const wanted = Number(params.get('session')) || null;
  const [data, setData] = useState<RoomData | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [form, setForm] = useState(EMPTY);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);

  const toForm = (note: TherapyNote | null) =>
      note
        ? {
            observations: note.observations,
            interventions: note.interventions,
            plan: note.plan,
            progress_rating: note.progress_rating?.toString() ?? '',
            risk_level: note.risk_level ?? '',
          }
        : EMPTY;
  const fill = (note: TherapyNote | null) => setForm(toForm(note));
  useUnsavedWarning(!!data && JSON.stringify(form) !== JSON.stringify(toForm(data.note)));

  const load = useCallback(async () => {
    setError(null);
    setData(null);
    setFieldErrors({});
    setSaved(false);
    const [upcoming, settings] = await Promise.all([listSessions('upcoming'), getSettings()]);
    const failed = upcoming.error ?? settings.error;
    if (failed) return setError(failed);
    const ahead = [...upcoming.data!].sort((a, b) => a.starts_at.localeCompare(b.starts_at));
    let session = wanted ? ahead.find((s) => s.id === wanted) : ahead[0];
    if (!session && wanted) {
      // It may have just ended: the note can still be written.
      const past = await listSessions('past');
      if (past.error) return setError(past.error);
      session = past.data!.find((s) => s.id === wanted && NOTE_STATUSES.includes(s.status));
      if (!session) return setError('That session isn’t a confirmed or past session of yours.');
    }
    let note: TherapyNote | null = null;
    let history: TherapyNote[] = [];
    if (session) {
      const notes = await listNotes(session.relationship_id);
      // 404 = care has ended, so there are no notes to write; saving reports it.
      if (notes.error && notes.status !== 404) return setError(notes.error);
      history = notes.data ?? [];
      note = history.find((n) => n.session_id === session!.id) ?? null;
    }
    fill(note);
    setData({ session: session ?? null, videoLink: settings.data!.video_link, note, notes: history });
  }, [wanted]);

  useEffect(() => {
    load();
  }, [load]);

  const set = (key: keyof typeof EMPTY, value: string) => {
    setSaved(false);
    setForm((f) => ({ ...f, [key]: value }));
  };

  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    const session = data!.session!;
    setSaving(true);
    setFieldErrors({});
    const body: NoteInput = {
      observations: form.observations,
      interventions: form.interventions,
      plan: form.plan,
      progress_rating: form.progress_rating ? Number(form.progress_rating) : null,
      risk_level: (form.risk_level || null) as RiskLevel | null,
    };
    const res = data!.note
      ? await updateNote(session.relationship_id, data!.note.id, body)
      : await createNote(session.relationship_id, { ...body, session: session.id });
    setSaving(false);
    if (!res.data) {
      const errors = flattenFieldErrors(res.errorBody);
      setFieldErrors(Object.keys(errors).length ? errors : { _: res.error ?? 'Couldn’t save the note.' });
      return;
    }
    setData((d) => d && { ...d, note: res.data, notes: [res.data!, ...d.notes.filter((n) => n.id !== res.data!.id)] });
    fill(res.data);
    setSaved(true);
  };

  const fieldError = (key: string) =>
    fieldErrors[key] ? <p className="mt-1 text-xs text-red-700">{fieldErrors[key]}</p> : null;

  const session = data?.session;
  const patientName = session?.patient.display_name;
  const openPatient = () => session && navigate(buildPatientDetailRoute(String(session.relationship_id)));
  const clock = (iso: string) => new Date(iso).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' });

  return (
    <div className="mc-console min-h-screen bg-gray-950 flex flex-col lg:flex-row">
      <TherapistSidebar />

      <div className="flex-1 flex flex-col min-w-0">
        {/* Session topbar */}
        <header className="flex flex-wrap items-center gap-4 px-4 sm:px-6 xl:px-8 py-4 border-b border-white/10 bg-gray-950 text-white">
          <span className="flex items-center gap-2 text-sm font-semibold shrink-0">
            <span className="w-2.5 h-2.5 rounded-full bg-gray-500" aria-hidden="true" />
            SESSION{session && ` · ${formatDate(session.starts_at)}, ${clock(session.starts_at)}`}
          </span>
          {patientName && <span className="text-sm text-gray-400 shrink-0">with {patientName}</span>}
          {session && <span className="text-sm text-gray-500 shrink-0">— / {session.duration_minutes} min</span>}

          <div className="ml-auto flex flex-wrap items-center gap-2">
            <button type="button" onClick={openPatient} disabled={!session} title={!session ? 'No session is open' : undefined} className={TOP_BUTTON}>
              Open patient file
            </button>
            <button type="button" disabled title="Not available yet" className={TOP_BUTTON}>
              Share screen
            </button>
            <button
              type="button"
              disabled
              title="Not available yet"
              className="inline-flex items-center gap-2 bg-red-600 text-white text-sm font-semibold px-4 py-2.5 rounded-xl disabled:opacity-40"
            >
              <PhoneOff size={14} aria-hidden="true" /> End session
            </button>
          </div>
        </header>

        {/* Body */}
        <div className="flex-1 flex flex-col xl:flex-row min-h-0">
          {/* Video area */}
          <div className="flex-1 min-h-[38rem] relative flex flex-col items-center justify-center p-8">
            <div className="absolute top-6 left-6 right-6 flex flex-wrap gap-2">
              <span className="inline-flex items-center gap-1.5 bg-black/40 text-white text-xs font-semibold px-3 py-1.5 rounded-full">
                <Code size={12} aria-hidden="true" /> Aida notes · Not available yet
              </span>
              <span className="inline-flex items-center gap-1.5 bg-black/40 text-white text-xs font-semibold px-3 py-1.5 rounded-full">
                <Shield size={12} aria-hidden="true" /> In-app encrypted call · Not available yet
              </span>
            </div>

            <div
              className="w-48 h-48 rounded-full mb-6 flex items-center justify-center text-4xl font-black text-white"
              style={{ background: 'radial-gradient(circle at 35% 30%, #c98a6b, #8a4a3a 70%)' }}
              aria-hidden="true"
            >
              {patientName && initialsOf(patientName)}
            </div>
            <h1 className="text-3xl font-black text-white mb-2 text-center">
              {patientName ?? (!data ? 'Session room' : 'No confirmed session coming up')}
            </h1>
            <p className="text-gray-400 italic mb-4">Live captions · Not available yet</p>
            {data &&
              (!session ? (
                <Link to={CONSOLE_ROUTES.SCHEDULE} className="text-sm font-semibold text-white underline">
                  Open schedule
                </Link>
              ) : data.videoLink ? (
                <a
                  href={data.videoLink}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-2 bg-white text-gray-900 text-sm font-semibold px-5 py-3 rounded-xl hover:bg-gray-100"
                >
                  <Video size={16} aria-hidden="true" /> Open video call
                </a>
              ) : (
                <p className="text-sm text-amber-300 text-center">
                  No video link yet. Add it in your{' '}
                  <Link to={CONSOLE_ROUTES.SCHEDULE} className="underline">
                    booking settings
                  </Link>
                  .
                </p>
              ))}

            {/* Self view */}
            <div className="absolute bottom-28 right-8 w-48 h-32 bg-gray-800 rounded-xl border border-white/10 hidden sm:flex items-end p-2">
              <span className="text-xs text-white font-semibold">You · camera preview not available yet</span>
              <Mic size={13} className="absolute top-2 right-2 text-white/70" aria-hidden="true" />
            </div>

            {/* AI prompt suggestion */}
            <div className="absolute bottom-20 left-4 right-4 sm:bottom-28 sm:left-8 sm:right-64 bg-black/60 rounded-xl px-5 py-4">
              <p className="text-white italic">AI prompt suggestions · Not available yet</p>
            </div>

            {/* Call controls */}
            <div className="absolute bottom-6 flex items-center gap-3">
              {(
                [
                  ['Mute microphone', Mic],
                  ['Toggle camera', Video],
                  ['Chat', MessageSquare],
                  ['More options', MoreHorizontal],
                ] as const
              ).map(([label, Icon]) => (
                <button key={label} type="button" disabled title="Not available yet" aria-label={label} className={CALL_BUTTON}>
                  <Icon size={16} />
                </button>
              ))}
              <button
                type="button"
                disabled
                title="Not available yet"
                aria-label="End session"
                className="w-11 h-11 rounded-full bg-red-600 flex items-center justify-center text-white disabled:opacity-40"
              >
                <PhoneOff size={16} />
              </button>
            </div>
          </div>

          {/* Side panel */}
          <aside className="w-full xl:w-96 shrink-0 bg-[#F5F0E8] flex flex-col border-l border-black/10">
            <div className="flex border-b border-gray-200 px-4">
              {TABS.map((t) => (
                <button
                  key={t}
                  type="button"
                  onClick={() => setTab(t)}
                  className={`px-3 py-4 text-sm font-semibold border-b-2 transition-colors ${
                    tab === t ? 'text-gray-900 border-gray-900' : 'text-gray-400 border-transparent hover:text-gray-600'
                  }`}
                >
                  {t}
                </button>
              ))}
            </div>

            <div className="flex-1 overflow-y-auto p-5">
              {/* Live sensors — shown on every tab except History, matching design */}
              {tab !== 'History' && (
                <div className="grid grid-cols-3 gap-3 mb-5">
                  {['HR', 'Breath', 'EDA'].map((label) => (
                    <div key={label} className="bg-white rounded-xl border border-gray-100 p-3">
                      <p className="text-[10px] font-semibold tracking-widest text-gray-500 uppercase mb-1">{label}</p>
                      <p className="text-xl font-black text-gray-900 mb-1">—</p>
                      <p className="text-[10px] text-gray-400">Not available yet</p>
                    </div>
                  ))}
                </div>
              )}

              {error ? (
                <ErrorPanel message={error} onRetry={load} />
              ) : !data ? (
                <LoadingPanel label="Loading session" />
              ) : tab === 'Live notes' ? (
                <>
                  <div className="bg-[#EFE9DF] rounded-xl p-4 mb-4">
                    <p className="text-[11px] font-semibold tracking-widest text-gray-500 uppercase">Live transcript</p>
                    <NotAvailable className="!py-3" />
                  </div>
                  {!session ? (
                    <p className="text-sm text-gray-500">A note can be written once you have a confirmed session.</p>
                  ) : (
              <form onSubmit={save} className="bg-white rounded-xl border border-gray-100 p-4 space-y-4">
                <p className="text-xs font-semibold tracking-widest text-gray-500 uppercase">Session note</p>
                {data.note?.is_locked && (
                  <p className="text-sm text-amber-700">This note is locked (24 hours after it was written). Add an addendum from All notes.</p>
                )}
                <fieldset disabled={saving || data.note?.is_locked} title={(saving || data.note?.is_locked) ? data.note?.is_locked ? 'This note is locked' : 'Saving…' : undefined} className="space-y-4 disabled:opacity-60">
                  {SECTIONS.map((s) => (
                    <label key={s.key} className="block text-sm font-semibold text-gray-700">
                      {s.label}
                      <textarea rows={3} value={form[s.key]} onChange={(e) => set(s.key, e.target.value)} className={`${input} mt-1 font-normal`} />
                      {fieldError(s.key)}
                    </label>
                  ))}
                  <div className="grid grid-cols-2 gap-3">
                    <label className="block text-sm font-semibold text-gray-700">
                      Progress (1–10)
                      <select value={form.progress_rating} onChange={(e) => set('progress_rating', e.target.value)} className={`${input} mt-1`}>
                        <option value="">Not rated</option>
                        {Array.from({ length: 10 }, (_, i) => (
                          <option key={i} value={i + 1}>
                            {i + 1}
                          </option>
                        ))}
                      </select>
                      {fieldError('progress_rating')}
                    </label>
                    <label className="block text-sm font-semibold text-gray-700">
                      Risk level
                      <select value={form.risk_level} onChange={(e) => set('risk_level', e.target.value)} className={`${input} mt-1`}>
                        <option value="">Not set</option>
                        <option value="low">Low</option>
                        <option value="medium">Medium</option>
                        <option value="high">High</option>
                      </select>
                      {fieldError('risk_level')}
                    </label>
                  </div>
                  {fieldError('session')}
                  {fieldError('_')}
                  <button
                    type="submit"
                    className="bg-gray-900 text-white text-sm font-semibold px-5 py-2.5 rounded-xl hover:bg-gray-800 disabled:opacity-40"
                  >
                    {saving ? 'Saving…' : data.note ? 'Save changes' : 'Save note'}
                  </button>
                  {saved && <span className="ml-3 text-sm text-emerald-700">Saved.</span>}
                </fieldset>
              </form>
                  )}
                </>
              ) : tab === 'Sensors' ? (
                <NotAvailable note="Session sensor history will chart here." />
              ) : tab === 'AI cues' ? (
                <div className="bg-white border border-gray-200 rounded-xl p-4">
                  <p className="text-[11px] font-semibold tracking-widest text-gray-500 uppercase">Aida · live cues</p>
                  <NotAvailable />
                  <div className="flex gap-2">
                    <button type="button" disabled title="Not available yet" className="bg-gray-900 text-white text-xs font-semibold px-3 py-2 rounded-lg disabled:opacity-40">
                      Try grounding
                    </button>
                    <button type="button" disabled title="Not available yet" className="bg-white border border-gray-200 text-gray-700 text-xs font-semibold px-3 py-2 rounded-lg disabled:opacity-40">
                      Mark moment
                    </button>
                  </div>
                </div>
              ) : !session ? (
                <p className="text-sm text-gray-500">No session selected.</p>
              ) : (
                <>
                  <p className="text-sm text-gray-500 leading-relaxed mb-4">
                    Past session notes for {patientName} are also on their{' '}
                    <button type="button" onClick={openPatient} className="underline underline-offset-2 font-semibold text-gray-800">
                      patient detail page
                    </button>
                    {' '}and under{' '}
                    <Link to={buildPatientNotesRoute(session.relationship_id)} className="underline underline-offset-2 font-semibold text-gray-800">
                      all notes
                    </Link>
                    .
                  </p>
                  {data.notes.length === 0 ? (
                    <p className="text-sm text-gray-400">No notes yet.</p>
                  ) : (
                    data.notes.slice(0, 5).map((n) => (
                      <div key={n.id} className="bg-white border border-gray-200 rounded-xl p-4 mb-3">
                        <p className="text-sm font-bold text-gray-900 mb-1">{formatDate(n.session_starts_at ?? n.created_at)}</p>
                        <p className="text-sm text-gray-700 whitespace-pre-line">{n.observations || n.interventions || n.plan}</p>
                      </div>
                    ))
                  )}
                </>
              )}
            </div>
          </aside>
        </div>
      </div>
    </div>
  );
};

export default InSessionPage;
