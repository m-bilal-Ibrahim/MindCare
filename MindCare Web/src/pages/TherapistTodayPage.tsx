// ============================================================
// MindCare — Therapist Console: Today
// ============================================================

import React, { useCallback, useEffect, useState } from 'react';
import Panels from '../components/common/Panels';
import { Link } from 'react-router-dom';
import { Video, FileText, Check, Pencil, ArrowRight, Plus } from 'lucide-react';
import TherapistLayout from '../components/therapist/TherapistLayout';
import Avatar from '../components/common/Avatar';
import NotAvailable from '../components/common/NotAvailable';
import { ErrorPanel, LoadingPanel, formatDate, relativeTime } from '../components/therapist/ApiStates';
import { useTherapistAuth } from '../utils/authGuard';
import { CONSOLE_ROUTES, buildPatientDetailRoute, buildPatientNotesRoute } from '../constants/therapistConsole';
import { getSettings, listSessions, type BookingSession } from '../services/booking.service';
import { getInbox, getPatients, type InboxItem } from '../services/psychologist.service';
import { SOS_STATUS_LABELS } from '../services/sos.service';
import { getMyAlerts, getUnreadCount, initialsOf, type PsychologistAlert } from '../services/patientFile.service';

interface HomeData {
  patients: number;
  upcoming: BookingSession[];
  sessionRequests: number;
  inbox: InboxItem[];
  alerts: PsychologistAlert[];
  unread: number;
  videoLink: string;
  /** Held sessions in the last 7 days; "20+" when the first page is full of them. */
  week: string;
}

const time = (iso: string) => new Date(iso).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' });
const isToday = (iso: string) => new Date(iso).toDateString() === new Date().toDateString();

function greeting() {
  const h = new Date().getHours();
  return h < 12 ? 'Good morning' : h < 18 ? 'Good afternoon' : 'Good evening';
}

const TherapistTodayPage: React.FC = () => {
  const { therapist } = useTherapistAuth();
  const firstName = therapist?.name.replace('Dr. ', '').split(' ')[0] ?? 'there';
  const today = new Date().toLocaleDateString('en-US', { weekday: 'long', month: 'long', day: 'numeric' });

  const [data, setData] = useState<HomeData | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setError(null);
    setData(null);
    const [patients, upcoming, requests, inbox, alerts, unread, settings, past] = await Promise.all([
      getPatients(),
      listSessions('upcoming'),
      listSessions('requests'),
      getInbox(),
      getMyAlerts(),
      getUnreadCount(),
      getSettings(),
      listSessions('past'),
    ]);
    const failed = [patients, upcoming, requests, inbox, alerts, unread, settings, past].find((r) => r.error);
    if (failed) return setError(failed.error);
    const weekAgo = Date.now() - 7 * 86_400_000;
    const held = past.data!.filter(
      (x) => (x.status === 'completed' || x.status === 'confirmed') && new Date(x.starts_at).getTime() >= weekAgo
    ).length;
    setData({
      week: held >= 20 ? '20+' : String(held),
      patients: patients.data!.length,
      upcoming: [...upcoming.data!].sort((a, b) => a.starts_at.localeCompare(b.starts_at)),
      // 'proposed' is waiting on the patient, not on us.
      sessionRequests: requests.data!.filter((s) => s.status === 'requested').length,
      inbox: inbox.data!,
      alerts: alerts.data!,
      unread: unread.data!.count,
      videoLink: settings.data!.video_link,
    });
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const todays = data?.upcoming.filter((s) => isToday(s.starts_at)) ?? [];
  const list = data ? (todays.length ? todays : data.upcoming.slice(0, 5)) : [];
  const pending = data ? data.inbox.length + data.sessionRequests : 0;

  return (
    <TherapistLayout
      breadcrumb={['Practice', 'Today']}
      headerAction={
        <Link
          to={CONSOLE_ROUTES.PATIENTS}
          className="inline-flex items-center gap-2 bg-gray-900 text-white text-sm font-semibold px-4 py-2.5 rounded-xl hover:bg-gray-800 transition-colors shrink-0"
        >
          <Plus size={15} aria-hidden="true" /> New note
        </Link>
      }
    >
      <p className="text-xs font-semibold tracking-widest text-gray-500 uppercase mb-2">{today}</p>
      <h1 className="text-4xl font-black text-gray-900 mb-2">
        {greeting()}, <span className="italic font-serif font-normal">{firstName}.</span>
      </h1>

      {error ? (
        <div className="mt-6">
          <ErrorPanel message={error} onRetry={load} />
        </div>
      ) : !data ? (
        <div className="mt-6">
          <LoadingPanel label="Loading your day" />
        </div>
      ) : (
        <>
          <p className="text-gray-600 mb-8">
            {todays.length} {todays.length === 1 ? 'session' : 'sessions'} today · {pending} pending{' '}
            {pending === 1 ? 'request' : 'requests'} · {data.unread} unread {data.unread === 1 ? 'message' : 'messages'}.
          </p>

          <Panels className="grid grid-cols-1 xl:grid-cols-3 gap-6 mb-8">
            {/* Sessions list */}
            <div className="xl:col-span-2 bg-white rounded-2xl shadow-sm border border-gray-100 p-6">
              <div className="flex items-center justify-between mb-1">
                <p className="text-xs font-semibold tracking-widest text-gray-500 uppercase">
                  {todays.length ? 'Today' : 'Upcoming'} · Sessions
                </p>
                <Link to={CONSOLE_ROUTES.SCHEDULE} className="text-sm text-gray-500 hover:text-gray-900 flex items-center gap-1">
                  Open schedule <ArrowRight size={13} aria-hidden="true" />
                </Link>
              </div>
              <h2 className="text-lg font-bold text-gray-900 mb-4">{todays.length ? 'Your day at a glance' : 'Nothing today'}</h2>

              {list.length === 0 ? (
                <p className="py-8 text-center text-sm text-gray-400">No confirmed sessions coming up.</p>
              ) : (
                <ul className="divide-y divide-gray-100">
                  {list.map((s, i) => (
                    <li key={s.id} className="py-4 flex flex-wrap sm:flex-nowrap items-center gap-4">
                      <div className="w-20 shrink-0">
                        <p className="font-bold text-gray-900 text-sm">{time(s.starts_at)}</p>
                        <p className="text-xs text-gray-400">
                          {isToday(s.starts_at) ? `${s.duration_minutes} min` : formatDate(s.starts_at)}
                        </p>
                      </div>
                      <Avatar initials={initialsOf(s.patient.display_name)} size="sm" />
                      <div className="flex-1 min-w-0">
                        <Link
                          to={buildPatientDetailRoute(String(s.relationship_id))}
                          className="font-semibold text-gray-900 hover:underline truncate block"
                        >
                          {s.patient.display_name}
                        </Link>
                        <Link to={`${CONSOLE_ROUTES.IN_SESSION}?session=${s.id}`} className="text-xs text-gray-500 underline underline-offset-2">
                          Session room
                        </Link>
                      </div>
                      <span
                        className={`text-xs font-semibold px-2.5 py-1 rounded-full shrink-0 ${
                          i === 0 ? 'bg-emerald-100 text-emerald-700' : 'bg-gray-100 text-gray-700'
                        }`}
                      >
                        {i === 0 ? `● Next · ${relativeTime(s.starts_at)}` : 'Confirmed'}
                      </span>
                      {!data.videoLink ? (
                        <button
                          type="button"
                          disabled
                          title="Add a video link in your booking settings"
                          className="inline-flex items-center gap-1.5 border border-gray-200 text-gray-700 text-xs font-semibold px-3 py-2 rounded-lg shrink-0 disabled:opacity-40"
                        >
                          <Video size={13} aria-hidden="true" /> Meet
                        </button>
                      ) : (
                        <a
                          href={data.videoLink}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="inline-flex items-center gap-1.5 border border-gray-200 text-gray-700 text-xs font-semibold px-3 py-2 rounded-lg hover:border-gray-400 shrink-0"
                        >
                          <Video size={13} aria-hidden="true" /> Meet
                        </a>
                      )}
                      <Link
                        to={buildPatientNotesRoute(s.relationship_id)}
                        className="inline-flex items-center gap-1.5 bg-gray-900 text-white text-xs font-semibold px-3 py-2 rounded-lg hover:bg-gray-800 shrink-0"
                      >
                        <FileText size={13} aria-hidden="true" /> Open notes
                      </Link>
                    </li>
                  ))}
                </ul>
              )}
            </div>

            {/* Right column: needs review, SOS alerts, requests, AI suggestions */}
            <div className="space-y-6">
              {/* No sensor backend yet. */}
              <div className="bg-orange-50 border border-orange-200 rounded-2xl p-6">
                <p className="text-xs font-semibold tracking-widest text-orange-600 uppercase mb-1">Needs review</p>
                <NotAvailable note="Sensor flags will appear here." />
                <div className="flex gap-2">
                  <button type="button" disabled title="Not available yet" className="bg-gray-900 text-white text-xs font-semibold px-4 py-2 rounded-lg disabled:opacity-40">
                    Open file
                  </button>
                  <button type="button" disabled title="Not available yet" className="bg-white border border-gray-200 text-gray-700 text-xs font-semibold px-4 py-2 rounded-lg disabled:opacity-40">
                    Dismiss
                  </button>
                </div>
              </div>

              <div
                className={`rounded-2xl p-6 border ${
                  data.alerts.length ? 'bg-orange-50 border-orange-200' : 'bg-white border-gray-100 shadow-sm'
                }`}
              >
                <p className="text-xs font-semibold tracking-widest text-gray-500 uppercase mb-4">SOS alerts · last 30 days</p>
                {data.alerts.length === 0 ? (
                  <p className="text-sm text-gray-400">No alerts from your patients.</p>
                ) : (
                  <ul className="space-y-4">
                    {data.alerts.slice(0, 4).map((a) => (
                      <li key={a.id} className="flex items-start gap-3">
                        <Avatar initials={initialsOf(a.patient_name)} size="sm" />
                        <div className="min-w-0">
                          <Link
                            to={buildPatientDetailRoute(String(a.relationship_id))}
                            className="font-bold text-gray-900 text-sm hover:underline truncate block"
                          >
                            {a.patient_name}
                          </Link>
                          <p className="text-sm text-gray-600">
                            {SOS_STATUS_LABELS[a.status] ?? a.status} · {relativeTime(a.created_at)}
                          </p>
                        </div>
                      </li>
                    ))}
                  </ul>
                )}
                <Link to={CONSOLE_ROUTES.ALERTS} className="text-sm text-gray-500 hover:text-gray-900 mt-4 flex items-center gap-1">
                  All alerts <ArrowRight size={13} aria-hidden="true" />
                </Link>
              </div>

              <div className="bg-white rounded-2xl shadow-sm border border-gray-100 p-6">
                <p className="text-xs font-semibold tracking-widest text-gray-500 uppercase mb-4">Requests</p>
                {pending === 0 ? (
                  <p className="text-sm text-gray-400">Nothing waiting for your answer.</p>
                ) : (
                  <p className="text-sm text-gray-800">
                    {data.inbox.length} new patient · {data.sessionRequests} session time
                  </p>
                )}
                <Link to={CONSOLE_ROUTES.REQUESTS} className="text-sm text-gray-500 hover:text-gray-900 mt-4 flex items-center gap-1">
                  Review requests <ArrowRight size={13} aria-hidden="true" />
                </Link>
              </div>

              {/* AI drafts are per patient; there is no cross-patient list. */}
              <div className="bg-white rounded-2xl shadow-sm border border-gray-100 p-6">
                <p className="text-xs font-semibold tracking-widest text-gray-500 uppercase mb-1">AI suggestions</p>
                <h3 className="text-sm font-bold text-gray-900">To review</h3>
                <NotAvailable note="Open a patient's AI draft from their file." />
                <div className="flex justify-end gap-1.5">
                  <button type="button" disabled title="Not available yet" aria-label="Approve suggestion" className="w-7 h-7 rounded-lg border border-gray-200 flex items-center justify-center text-gray-500 disabled:opacity-40">
                    <Check size={13} />
                  </button>
                  <button type="button" disabled title="Not available yet" aria-label="Edit suggestion" className="w-7 h-7 rounded-lg border border-gray-200 flex items-center justify-center text-gray-500 disabled:opacity-40">
                    <Pencil size={13} />
                  </button>
                </div>
                <button type="button" disabled title="Not available yet" className="text-sm text-gray-500 mt-4 flex items-center gap-1 disabled:opacity-40">
                  Review all <ArrowRight size={13} aria-hidden="true" />
                </button>
              </div>
            </div>
          </Panels>

          {/* Stat cards */}
          <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
            {[
              { label: 'Active patients', value: String(data.patients), note: 'in your care', to: CONSOLE_ROUTES.PATIENTS },
              { label: 'On trial', value: '—', note: 'Not available yet', to: null },
              { label: 'Sessions · 7d', value: data.week, note: `${data.upcoming.length} upcoming`, to: CONSOLE_ROUTES.SCHEDULE },
              { label: 'Avg mood · cohort', value: '—', note: 'Not available yet', to: null },
            ].map((stat) => {
              const body = (
                <>
                  <p className="text-xs font-semibold tracking-widest text-gray-500 uppercase mb-3">{stat.label}</p>
                  <p className="text-3xl font-black text-gray-900">{stat.value}</p>
                  <p className="text-xs text-gray-500 mt-1">{stat.note}</p>
                </>
              );
              const box = 'bg-white rounded-2xl shadow-sm border border-gray-100 p-6';
              return stat.to ? (
                <Link key={stat.label} to={stat.to} className={`${box} hover:border-gray-300`}>
                  {body}
                </Link>
              ) : (
                <div key={stat.label} className={box}>
                  {body}
                </div>
              );
            })}
          </div>
        </>
      )}
    </TherapistLayout>
  );
};

export default TherapistTodayPage;
