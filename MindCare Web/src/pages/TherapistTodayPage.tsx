// ============================================================
// MindCare — Therapist Console: Today
// ============================================================

import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Video, FileText, ArrowRight, Plus } from 'lucide-react';
import TherapistLayout from '../components/therapist/TherapistLayout';
import Avatar from '../components/common/Avatar';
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
    const [patients, upcoming, requests, inbox, alerts, unread, settings] = await Promise.all([
      getPatients(),
      listSessions('upcoming'),
      listSessions('requests'),
      getInbox(),
      getMyAlerts(),
      getUnreadCount(),
      getSettings(),
    ]);
    const failed = [patients, upcoming, requests, inbox, alerts, unread, settings].find((r) => r.error);
    if (failed) return setError(failed.error);
    setData({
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

          <div className="grid grid-cols-1 xl:grid-cols-3 gap-6 mb-8">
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
                      {data.videoLink && (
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

            {/* Right column: SOS alerts + new requests */}
            <div className="space-y-6">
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
            </div>
          </div>

          {/* Stat cards */}
          <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
            {[
              { label: 'Patients', value: data.patients, to: CONSOLE_ROUTES.PATIENTS },
              { label: 'Upcoming sessions', value: data.upcoming.length, to: CONSOLE_ROUTES.SCHEDULE },
              { label: 'Pending requests', value: pending, to: CONSOLE_ROUTES.REQUESTS },
              { label: 'Unread messages', value: data.unread, to: CONSOLE_ROUTES.MESSAGES },
            ].map((stat) => (
              <Link key={stat.label} to={stat.to} className="bg-white rounded-2xl shadow-sm border border-gray-100 p-6 hover:border-gray-300">
                <p className="text-xs font-semibold tracking-widest text-gray-500 uppercase mb-3">{stat.label}</p>
                <p className="text-3xl font-black text-gray-900">{stat.value}</p>
              </Link>
            ))}
          </div>
        </>
      )}
    </TherapistLayout>
  );
};

export default TherapistTodayPage;
