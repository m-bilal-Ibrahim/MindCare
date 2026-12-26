// ============================================================
// MindCare — Therapist Console: Session room
// /therapist/session[?session=<id>] — the confirmed session (the next one
// without an id), its video link and the therapy note for it. The call
// itself runs in Zoom / Meet; there is no live-telemetry backend.
// ============================================================

import React, { useCallback, useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { Video } from 'lucide-react';
import TherapistLayout from '../components/therapist/TherapistLayout';
import Avatar from '../components/common/Avatar';
import { ErrorPanel, LoadingPanel, formatDate } from '../components/therapist/ApiStates';
import { CONSOLE_ROUTES, buildPatientDetailRoute, buildPatientNotesRoute } from '../constants/therapistConsole';
import { flattenFieldErrors } from '../services/api.service';
import { getSettings, listSessions, type BookingSession } from '../services/booking.service';
import { createNote, listNotes, updateNote, type NoteInput, type RiskLevel, type TherapyNote } from '../services/notes.service';
import { initialsOf } from '../services/patientFile.service';

const SECTIONS = [
  { key: 'observations', label: 'Observations' },
  { key: 'interventions', label: 'Interventions' },
  { key: 'plan', label: 'Plan' },
] as const;

const EMPTY = { observations: '', interventions: '', plan: '', progress_rating: '', risk_level: '' };

const input =
  'w-full rounded-xl border border-gray-200 bg-white px-3 py-2.5 text-sm text-gray-900 focus:outline-none focus:ring-2 focus:ring-gray-900';

const NOTE_STATUSES = ['confirmed', 'completed', 'no_show'];

interface RoomData {
  session: BookingSession | null;
  videoLink: string;
  note: TherapyNote | null;
}

const InSessionPage: React.FC = () => {
  const [params] = useSearchParams();
  const wanted = Number(params.get('session')) || null;
  const [data, setData] = useState<RoomData | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [form, setForm] = useState(EMPTY);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);

  const fill = (note: TherapyNote | null) =>
    setForm(
      note
        ? {
            observations: note.observations,
            interventions: note.interventions,
            plan: note.plan,
            progress_rating: note.progress_rating?.toString() ?? '',
            risk_level: note.risk_level ?? '',
          }
        : EMPTY
    );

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
    if (session) {
      const notes = await listNotes(session.relationship_id);
      // 404 = care has ended, so there are no notes to write; saving reports it.
      if (notes.error && notes.status !== 404) return setError(notes.error);
      note = notes.data?.find((n) => n.session_id === session!.id) ?? null;
    }
    fill(note);
    setData({ session: session ?? null, videoLink: settings.data!.video_link, note });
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
    setData((d) => d && { ...d, note: res.data });
    fill(res.data);
    setSaved(true);
  };

  const fieldError = (key: string) =>
    fieldErrors[key] ? <p className="mt-1 text-xs text-red-700">{fieldErrors[key]}</p> : null;

  const session = data?.session;

  return (
    <TherapistLayout breadcrumb={['Practice', 'Session']}>
      {error ? (
        <ErrorPanel message={error} onRetry={load} />
      ) : !data ? (
        <LoadingPanel label="Loading session" />
      ) : !session ? (
        <div className="bg-white rounded-2xl shadow-sm border border-gray-100 p-12 text-center">
          <p className="text-gray-500 mb-4">No confirmed session coming up.</p>
          <Link to={CONSOLE_ROUTES.SCHEDULE} className="text-sm font-semibold underline">
            Open schedule
          </Link>
        </div>
      ) : (
        <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">
          <div className="bg-gray-950 rounded-2xl p-8 text-white flex flex-col items-center justify-center text-center gap-4 min-h-[22rem]">
            <Avatar initials={initialsOf(session.patient.display_name)} size="lg" />
            <h1 className="text-3xl font-black">{session.patient.display_name}</h1>
            <p className="text-gray-400">
              {formatDate(session.starts_at)} ·{' '}
              {new Date(session.starts_at).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' })} ·{' '}
              {session.duration_minutes} min
            </p>
            {data.videoLink ? (
              <a
                href={data.videoLink}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-2 bg-white text-gray-900 text-sm font-semibold px-5 py-3 rounded-xl hover:bg-gray-100"
              >
                <Video size={16} aria-hidden="true" /> Open video call
              </a>
            ) : (
              <p className="text-sm text-amber-300">
                No video link yet. Add it in your{' '}
                <Link to={CONSOLE_ROUTES.SCHEDULE} className="underline">
                  booking settings
                </Link>
                .
              </p>
            )}
            <div className="flex flex-wrap justify-center gap-4 text-sm">
              <Link to={buildPatientDetailRoute(String(session.relationship_id))} className="underline">
                Open patient file
              </Link>
              <Link to={buildPatientNotesRoute(session.relationship_id)} className="underline">
                All notes
              </Link>
            </div>
          </div>

          <form onSubmit={save} className="bg-white rounded-2xl shadow-sm border border-gray-100 p-6 space-y-4">
            <p className="text-xs font-semibold tracking-widest text-gray-500 uppercase">Session note</p>
            {data.note?.is_locked && (
              <p className="text-sm text-amber-700">This note is locked (24 hours after it was written). Add an addendum from All notes.</p>
            )}
            <fieldset disabled={saving || data.note?.is_locked} className="space-y-4 disabled:opacity-60">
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
        </div>
      )}
    </TherapistLayout>
  );
};

export default InSessionPage;
