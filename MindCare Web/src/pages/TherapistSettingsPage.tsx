// ============================================================
// MindCare — Therapist Console: Settings
// Preferences: what the backend stores (accepting patients, reminder emails) and
// what stays on this device (Enter to send, pop-ups, calm mode).
// Booking: fee, length, meeting links, weekly hours, days off. The mobile app
// reads the same settings when a patient books.
// ============================================================

import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { ArrowRight, KeyRound, Smartphone } from 'lucide-react';
import TherapistLayout from '../components/therapist/TherapistLayout';
import AvailabilityCard from '../components/therapist/AvailabilityCard';
import BookingSettings from '../components/therapist/BookingSettings';
import Switch from '../components/common/Switch';
import { SkeletonLines } from '../components/common/Skeleton';
import { ROUTES } from '../constants';
import { getNotificationPreferences, saveNotificationPreferences, type NotificationPreferences } from '../services/notifications.service';
import { setPreference, usePreference } from '../utils/preferences';
import { confirmLeave } from '../hooks/useUnsavedWarning';

const TABS = [
  { id: 'preferences', label: 'Preferences' },
  { id: 'booking', label: 'Booking' },
  { id: 'security', label: 'Password & security' },
] as const;

const card = 'bg-white rounded-2xl shadow-sm border border-gray-100 p-6';

const SERVER_SWITCHES: { key: keyof NotificationPreferences; title: string; note: string }[] = [
  {
    key: 'session_reminder_emails',
    title: 'Session reminder emails',
    note: 'An email about 24 hours before each confirmed session. The reminders inside MindCare always stay on.',
  },
  {
    key: 'community_notifications',
    title: 'Community notifications',
    note: 'When someone comments on your post, or your community application is answered. You are always told if an activity is cancelled.',
  },
  {
    key: 'product_updates',
    title: 'MindCare news and updates (coming soon)',
    note: 'We save your choice now. Nothing is sent yet.',
  },
];

const ServerSwitch: React.FC<{ item: (typeof SERVER_SWITCHES)[number]; initial: boolean }> = ({ item, initial }) => {
  const [on, setOn] = useState(initial);
  const [error, setError] = useState<string | null>(null);
  const saved = useRef(initial);
  const wanted = useRef<boolean | null>(null);
  const saving = useRef(false);

  // Moves at once; quick changes are sent one after another and only the last one matters.
  const change = async (next: boolean) => {
    setOn(next);
    setError(null);
    wanted.current = next;
    if (saving.current) return;
    saving.current = true;
    while (wanted.current !== null) {
      const sending: boolean = wanted.current;
      wanted.current = null;
      const res = await saveNotificationPreferences({ [item.key]: sending });
      if (res.data) saved.current = res.data[item.key];
      else if (wanted.current === null) {
        setOn(saved.current);
        setError(`${res.error ?? 'Couldn’t save.'} The switch is back to what it was.`);
      }
    }
    saving.current = false;
  };

  return (
    <div>
      <Switch title={item.title} note={item.note} on={on} onChange={change} />
      {error && (
        <p role="alert" className="text-sm text-red-700 pb-3">
          {error}
        </p>
      )}
    </div>
  );
};

const ServerSwitches: React.FC = () => {
  const [prefs, setPrefs] = useState<NotificationPreferences | null>(null);
  const [error, setError] = useState<string | null>(null);
  const load = useCallback(async () => {
    setError(null);
    const res = await getNotificationPreferences();
    if (res.data) setPrefs(res.data);
    else setError(res.error ?? 'Couldn’t load these settings.');
  }, []);
  useEffect(() => {
    load();
  }, [load]);

  if (error)
    return (
      <p role="alert" className="text-sm text-red-700 py-4">
        {error}{' '}
        <button type="button" onClick={load} className="font-semibold underline">
          Try again
        </button>
      </p>
    );
  if (!prefs)
    return (
      <>
        {SERVER_SWITCHES.map((x) => (
          <SkeletonLines key={x.key} lines={2} className="py-4" />
        ))}
      </>
    );
  return (
    <>
      {SERVER_SWITCHES.map((x) => (
        <ServerSwitch key={x.key} item={x} initial={prefs[x.key]} />
      ))}
    </>
  );
};

const Preferences: React.FC = () => {
  const enterSends = usePreference('enterSends');
  const alerts = usePreference('desktopAlerts');
  const calm = usePreference('calm');
  const [blocked, setBlocked] = useState(false);

  const toggleAlerts = async (on: boolean) => {
    setBlocked(false);
    if (on) {
      const answer = 'Notification' in window ? await Notification.requestPermission() : 'denied';
      if (answer !== 'granted') return setBlocked(true);
    }
    setPreference('desktopAlerts', on);
  };

  return (
    <div className="space-y-6">
      <AvailabilityCard />
      <section className={card} aria-labelledby="notify-title">
        <h2 id="notify-title" className="font-bold text-gray-900">
          Notifications
        </h2>
        <div className="divide-y divide-gray-100">
          <ServerSwitches />
          <div>
            <Switch
              title="Pop-up alerts on this computer"
              note="Shows a small pop-up when something new arrives while MindCare is open in a tab. It never shows names or health details."
              on={alerts}
              onChange={toggleAlerts}
            />
            {blocked && (
              <p role="alert" className="text-sm text-red-700 pb-3">
                Your browser is blocking pop-ups for this site. Allow notifications next to the address bar, then try again.
              </p>
            )}
          </div>
        </div>
      </section>
      <section className={card} aria-labelledby="device-title">
        <h2 id="device-title" className="font-bold text-gray-900">
          This device
        </h2>
        <div className="divide-y divide-gray-100">
          <Switch
            title="Press Enter to send"
            note="Enter sends your message and Shift + Enter starts a new line. When off, use Ctrl + Enter to send. In clinical notes Enter is always a new line."
            on={enterSends}
            onChange={(on) => setPreference('enterSends', on)}
          />
          <Switch
            title="Calm mode"
            note="Turns off animations and moving cards."
            on={calm}
            onChange={(on) => setPreference('calm', on)}
          />
        </div>
      </section>
    </div>
  );
};

const TherapistSettingsPage: React.FC = () => {
  const [params, setParams] = useSearchParams();
  const tab = TABS.find((t) => t.id === params.get('tab'))?.id ?? 'preferences';

  return (
    <TherapistLayout breadcrumb={['Account', 'Settings']}>
      <h1 className="text-5xl font-black text-gray-900 mb-2">
        Your <span className="italic font-serif font-normal">settings.</span>
      </h1>
      <p className="text-gray-500 mb-4 max-w-5xl">How MindCare works for you, and how patients book you.</p>

      <div className="flex flex-wrap gap-2 mb-6" role="tablist" aria-label="Settings">
        {TABS.map((t) => (
          <button
            key={t.id}
            type="button"
            role="tab"
            aria-selected={tab === t.id}
            onClick={() => confirmLeave() && setParams({ tab: t.id }, { replace: true })}
            className={`text-sm font-semibold px-4 py-2 rounded-full ${
              tab === t.id ? 'bg-gray-900 text-white' : 'bg-white border border-gray-200 text-gray-700 hover:border-gray-400'
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      <div className="max-w-4xl">
        {tab === 'preferences' && <Preferences />}
        {tab === 'booking' && (
          <>
            <p className="flex items-start gap-3 bg-emerald-50 border border-emerald-200 text-emerald-900 text-sm rounded-xl px-4 py-3 mb-6">
              <Smartphone size={16} className="shrink-0 mt-0.5" aria-hidden="true" />
              Patients see these in the MindCare mobile app: your fee, session length and free times come from here.
            </p>
            <BookingSettings />
          </>
        )}
        {tab === 'security' && (
          <Link to={ROUTES.CHANGE_PASSWORD} className={`${card} flex items-center gap-4`}>
            <span className="w-11 h-11 rounded-xl bg-orange-100 text-orange-700 flex items-center justify-center shrink-0">
              <KeyRound size={18} aria-hidden="true" />
            </span>
            <span className="flex-1">
              <span className="block font-semibold text-gray-900">Change your password</span>
              <span className="block text-sm text-gray-500">You need your current password.</span>
            </span>
            <ArrowRight size={16} className="text-gray-400" aria-hidden="true" />
          </Link>
        )}
      </div>
    </TherapistLayout>
  );
};

export default TherapistSettingsPage;
