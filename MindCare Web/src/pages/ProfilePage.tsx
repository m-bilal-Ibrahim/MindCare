// ============================================================
// MindCare — Therapist Console: Profile & Availability
// Profile (view / edit / photo), "accepting new patients", the
// weekly hours (read-only here, edited on Schedule), past
// sessions, earnings and the uploaded credential documents.
// Ratings and reviews have no backend yet.
// ============================================================

import React, { useCallback, useEffect, useState } from 'react';
import Panels from '../components/common/Panels';
import { Link, useNavigate } from 'react-router-dom';
import { ArrowRight, Star } from 'lucide-react';
import TherapistLayout from '../components/therapist/TherapistLayout';
import EarningsPanel from '../components/therapist/EarningsPanel';
import ProfileHeader from '../components/therapist/ProfileHeader';
import ProfileEditForm from '../components/therapist/ProfileEditForm';
import AvailabilityCard from '../components/therapist/AvailabilityCard';
import NotAvailable from '../components/common/NotAvailable';
import { ErrorPanel, LoadingPanel, formatDate } from '../components/therapist/ApiStates';
import { Skeleton, SkeletonBox, SkeletonRows } from '../components/common/Skeleton';
import { getMyProfile, type MyPsychologistProfile } from '../services/psychologist.service';
import { getHours, listSessions, type BookingSession, type HoursWindow } from '../services/booking.service';
import { CONSOLE_ROUTES } from '../constants/therapistConsole';
import { confirmLeave } from '../hooks/useUnsavedWarning';

const TABS = ['Availability', 'Profile', 'Reviews', 'Earnings', 'Session logs', 'Credentials', 'Settings'] as const;
type ProfileTab = (typeof TABS)[number];

const DOC_KINDS = { license: 'License document', degree: 'Degree certificate', other: 'Other document' } as const;

const DAYS = ['MON', 'TUE', 'WED', 'THU', 'FRI', 'SAT', 'SUN']; // API weekday 0 = Monday
const DEFAULT_HOURS = [9, 10, 11, 12, 13, 14, 15, 16, 17, 18];

const minutes = (time: string) => {
  const [h, m] = time.split(':').map(Number);
  return h * 60 + m;
};
const endMinutes = (w: HoursWindow) => minutes(w.end_time) || 24 * 60;

/** Read-only view of the real working hours; they are edited on the Schedule page. */
const WeekCard: React.FC = () => {
  const [data, setData] = useState<{ windows: HoursWindow[]; timezone: string } | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setError(null);
    const res = await getHours();
    if (res.data) setData(res.data);
    else setError(res.error ?? 'Couldn’t load your working hours.');
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  if (error) return <ErrorPanel message={error} onRetry={load} />;
  if (!data) return (
      <LoadingPanel label="Loading your week…">
        <SkeletonBox>
          <div className="grid grid-cols-7 gap-2">
            {Array.from({ length: 42 }, (_, i) => (
              <Skeleton key={i} className="h-7" />
            ))}
          </div>
        </SkeletonBox>
      </LoadingPanel>
    );

  // The usual 9–18 rows, stretched to cover any window outside them.
  const hours = [...DEFAULT_HOURS];
  data.windows.forEach((w) => {
    for (let h = Math.floor(minutes(w.start_time) / 60); h * 60 < endMinutes(w); h += 1) {
      if (!hours.includes(h)) hours.push(h);
    }
  });
  hours.sort((a, b) => a - b);

  return (
    <div className="bg-white rounded-2xl shadow-sm border border-gray-100 p-6">
      <div className="flex flex-wrap items-center justify-between gap-2 mb-1">
        <p className="text-xs font-semibold tracking-widest text-gray-500 uppercase">
          Your week · Standard availability
        </p>
        <div className="flex gap-2">
          <button
            type="button"
            disabled
            title="Not available yet"
            className="border border-gray-200 text-gray-700 text-sm font-semibold px-3 py-2 rounded-xl disabled:opacity-50"
          >
            Apply for 4 weeks
          </button>
          <button
            type="button"
            disabled
            title="Change your hours on the Schedule page"
            className="bg-gray-900 text-white text-sm font-semibold px-3 py-2 rounded-xl disabled:opacity-50"
          >
            Save changes
          </button>
        </div>
      </div>
      <h2 className="text-2xl font-black text-gray-900 mb-6">When patients can request you</h2>

      <div className="overflow-x-auto">
        <div className="grid min-w-[420px]" style={{ gridTemplateColumns: '48px repeat(7, 1fr)' }}>
          <div />
          {DAYS.map((d) => (
            <p key={d} className="text-xs font-semibold tracking-widest text-gray-400 text-center pb-2">
              {d}
            </p>
          ))}

          {hours.map((hour) => (
            <React.Fragment key={hour}>
              <p className="text-xs text-gray-400 flex items-center pr-2">{hour}:00</p>
              {DAYS.map((day, dayIndex) => {
                const open = data.windows.filter(
                  (w) =>
                    w.weekday === dayIndex && minutes(w.start_time) < (hour + 1) * 60 && endMinutes(w) > hour * 60
                );
                const label = open.map((w) => `${w.start_time.slice(0, 5)}–${w.end_time.slice(0, 5)}`).join(', ');
                return (
                  <div key={day} className="p-0.5">
                    <div
                      role="img"
                      aria-label={`${day} ${hour}:00 — ${label ? `open ${label}` : 'closed'}`}
                      title={label || undefined}
                      className={`h-11 rounded-lg text-[11px] font-semibold flex items-center justify-center ${
                        label ? 'bg-emerald-50 text-emerald-700 border border-emerald-100' : 'bg-transparent'
                      }`}
                    >
                      {label && 'OPEN'}
                    </div>
                  </div>
                );
              })}
            </React.Fragment>
          ))}
        </div>
      </div>

      {data.windows.length === 0 && <p className="text-sm text-gray-500 mt-4">You haven’t set any working hours yet.</p>}
      <p className="text-xs text-gray-400 mt-4">Times are in {data.timezone}. Patients can only request open hours.</p>
      <Link
        to={`${CONSOLE_ROUTES.SETTINGS}?tab=booking`}
        className="mt-2 inline-flex items-center gap-1.5 text-sm font-semibold text-gray-700 hover:text-gray-900"
      >
        Set your weekly hours in Settings <ArrowRight size={14} aria-hidden="true" />
      </Link>
    </div>
  );
};

const ReviewsCard: React.FC = () => (
  <div className="bg-white rounded-2xl shadow-sm border border-gray-100 p-6">
    <p className="text-xs font-semibold tracking-widest text-gray-500 uppercase mb-4">Ratings · 12 months</p>
    <div className="flex items-center gap-8 mb-6">
      <div>
        <p className="text-5xl font-black text-gray-900">—</p>
        <p className="text-sm text-gray-500">Not available yet</p>
      </div>
      <div className="flex-1 space-y-1.5">
        {[5, 4, 3, 2, 1].map((stars) => (
          <div key={stars} className="flex items-center gap-2 text-xs text-gray-500">
            <span className="w-3">{stars}</span>
            <Star size={11} className="text-gray-300" />
            <div className="flex-1 h-1.5 bg-gray-100 rounded-full" />
            <span className="w-8 text-right">—</span>
          </div>
        ))}
      </div>
    </div>

    <p className="text-xs font-semibold tracking-widest text-gray-500 uppercase mb-4">What your people say</p>
    <NotAvailable />
  </div>
);

const SessionLogsCard: React.FC = () => {
  const [sessions, setSessions] = useState<BookingSession[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setError(null);
    const res = await listSessions('past');
    if (res.data) setSessions(res.data);
    else setError(res.error ?? 'Couldn’t load your sessions.');
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  if (error) return <ErrorPanel message={error} onRetry={load} />;
  if (!sessions) return (
      <LoadingPanel label="Loading your sessions…">
        <SkeletonBox>
          <SkeletonRows bare rows={5} pill />
        </SkeletonBox>
      </LoadingPanel>
    );

  return (
    <div className="bg-white rounded-2xl shadow-sm border border-gray-100 p-6">
      <p className="text-xs font-semibold tracking-widest text-gray-500 uppercase mb-4">Session logs · Past sessions</p>
      {sessions.length === 0 ? (
        <p className="text-sm text-gray-500">No past sessions yet.</p>
      ) : (
        <ul className="divide-y divide-gray-100">
          {sessions.map((s) => (
            <li key={s.id} className="py-3 flex flex-wrap justify-between gap-2 text-sm">
              <span className="font-semibold text-gray-900">{s.patient.display_name}</span>
              <span className="text-gray-500">
                {formatDate(s.starts_at)} · {s.duration_minutes} min ·{' '}
                <span className="capitalize">{s.status.replace('_', ' ')}</span>
              </span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
};

const ProfilePage: React.FC = () => {
  const navigate = useNavigate();
  const [activeTab, setActiveTab] = useState<ProfileTab>('Availability');
  const [profile, setProfile] = useState<MyPsychologistProfile | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setError(null);
    const res = await getMyProfile();
    if (res.data) setProfile(res.data);
    else setError(res.error ?? 'Couldn’t load your profile.');
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  return (
    <TherapistLayout breadcrumb={['Account', 'Profile & availability']}>
      <div className="grid gap-6 xl:grid-cols-2 items-start mb-6">
        <div>
          {error ? (
            <ErrorPanel message={error} onRetry={load} />
          ) : profile ? (
            <ProfileHeader profile={profile} onChange={setProfile} />
          ) : (
            <LoadingPanel label="Loading your profile…">
              <div className="flex items-start gap-5">
                <Skeleton className="w-14 h-14 rounded-full shrink-0" />
                <div className="flex-1 min-w-0 space-y-3">
                  <Skeleton className="h-3 w-40" />
                  <Skeleton className="h-9 w-72 max-w-full" />
                  <Skeleton className="h-3.5 w-full max-w-md" />
                  <div className="flex gap-2">
                    <Skeleton className="h-6 w-20 rounded-full" />
                    <Skeleton className="h-6 w-24 rounded-full" />
                    <Skeleton className="h-6 w-20 rounded-full" />
                  </div>
                </div>
              </div>
            </LoadingPanel>
          )}
        </div>
        <AvailabilityCard />
      </div>

      {/* Tabs */}
      <div className="flex gap-6 border-b border-gray-200 mb-6 overflow-x-auto">
        {TABS.map((tab) => (
          <button
            key={tab}
            type="button"
            onClick={() => confirmLeave() && (tab === 'Settings' ? navigate(CONSOLE_ROUTES.SETTINGS) : setActiveTab(tab))}
            className={`pb-3 text-sm font-semibold whitespace-nowrap border-b-2 transition-colors ${
              activeTab === tab ? 'text-gray-900 border-gray-900' : 'text-gray-400 border-transparent hover:text-gray-600'
            }`}
          >
            {tab}
          </button>
        ))}
      </div>

      {activeTab === 'Availability' || activeTab === 'Reviews' || activeTab === 'Earnings' ? (
        <Panels className="grid grid-cols-1 xl:grid-cols-3 gap-6">
          {/* Main column */}
          <div className="xl:col-span-2 space-y-6 min-w-0">
            {activeTab === 'Availability' && <WeekCard />}
            {activeTab === 'Reviews' && <ReviewsCard />}
            {activeTab === 'Earnings' && <EarningsPanel />}
          </div>

          {/* Sidebar */}
          <aside className="space-y-6">
            <button
              type="button"
              onClick={() => confirmLeave() && setActiveTab('Reviews')}
              className="w-full bg-white rounded-2xl shadow-sm border border-gray-100 p-6 text-left hover:border-gray-300 transition-colors"
            >
              <div className="flex items-center justify-between">
                <div>
                  <p className="text-3xl font-black text-gray-900">—</p>
                  <p className="text-sm text-gray-500">
                    Reviews not available yet <ArrowRight size={11} className="inline" aria-hidden="true" />
                  </p>
                </div>
                <span className="flex items-center gap-0.5">
                  {Array.from({ length: 5 }).map((_, i) => (
                    <Star key={i} size={16} className="text-gray-300" />
                  ))}
                </span>
              </div>
            </button>
          </aside>
        </Panels>
      ) : (
      <div className="max-w-4xl">
        {activeTab === 'Profile' && profile && <ProfileEditForm profile={profile} onSaved={setProfile} />}

        {activeTab === 'Session logs' && <SessionLogsCard />}

        {activeTab === 'Credentials' && profile && (
          <section className="bg-white rounded-2xl shadow-sm border border-gray-100 p-6">
            <h2 className="font-bold text-gray-900 mb-1">Your licence</h2>
            <p className="text-xs text-gray-500 mb-4">
              These can’t be changed after registration. Contact support to correct them.
            </p>
            <dl className="grid grid-cols-1 sm:grid-cols-[160px_1fr] gap-x-4 gap-y-2 text-sm mb-6">
              {[
                ['AHPC number', profile.ahpc_number_missing ? 'Missing. Contact support to add it.' : profile.ahpc_registration_number],
                ['AHPC check', profile.verified_at ? `Verified ${formatDate(profile.verified_at)}` : 'Not verified yet'],
                ...(profile.registration_expiry_date ? [['Registration expires', formatDate(profile.registration_expiry_date)]] : []),
                ['License number', profile.license_number],
                ['Issuing country', profile.license_issuing_country?.name],
                ['Issuing authority', profile.license_issuing_authority],
                ['Qualifications', profile.qualifications],
              ].map(([label, value]) => (
                <React.Fragment key={label}>
                  <dt className="text-gray-500">{label}</dt>
                  <dd className="text-gray-900 break-words">{value || '—'}</dd>
                </React.Fragment>
              ))}
            </dl>
            <h2 className="font-bold text-gray-900 mb-2">Uploaded documents</h2>
            {profile.documents.length === 0 ? (
              <p className="text-sm text-gray-500">No documents uploaded.</p>
            ) : (
              <ul className="divide-y divide-gray-100">
                {profile.documents.map((d) => (
                  <li key={d.id} className="py-3 flex flex-wrap justify-between gap-2 text-sm">
                    <span className="font-semibold text-gray-900">{DOC_KINDS[d.kind] ?? d.kind}</span>
                    <span className="text-gray-500">
                      {d.file_type.toUpperCase()} · uploaded {formatDate(d.uploaded_at)}
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </section>
        )}
      </div>
      )}
    </TherapistLayout>
  );
};

export default ProfilePage;
