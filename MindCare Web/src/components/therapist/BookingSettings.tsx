// ============================================================
// MindCare — Settings › Booking: fee, session length, meeting links, weekly hours
// and days off. Backend: MindCare Backend/docs/handoff/booking-fees.md.
// ============================================================

import React, { useCallback, useEffect, useState } from 'react';
import { Plus, Trash2 } from 'lucide-react';
import { ErrorPanel, LoadingPanel, formatDate } from './ApiStates';
import { SkeletonBox, SkeletonFields, SkeletonText } from '../common/Skeleton';
import { flattenFieldErrors } from '../../services/api.service';
import type { ApiResponse } from '../../types';
import {
  PROVIDER_LABELS,
  addDayOff,
  getDaysOff,
  getHours,
  getSettings,
  removeDayOff,
  saveHours,
  saveSettings,
  type BookingSettings as Settings,
  type DayOff,
  type HoursWindow,
  type MeetingProvider,
} from '../../services/booking.service';

const WEEKDAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'];
const REASONS: Record<string, string> = {
  no_fee: 'Set your session fee',
  no_video_link: 'Add a link for your default meeting app, or choose Jitsi',
  no_working_hours: 'Add your weekly hours',
};
const PROVIDERS = Object.keys(PROVIDER_LABELS) as MeetingProvider[];
const input = 'rounded-xl border border-gray-200 bg-white px-3 py-2.5 text-sm text-gray-900 focus:outline-none focus:ring-2 focus:ring-gray-900';

const BookingSettings: React.FC = () => {
  const [notice, setNotice] = useState<string | null>(null);
  const onSaved = setNotice;
  const [settings, setSettings] = useState<Settings | null>(null);
  const [form, setForm] = useState({ session_minutes: '50', fee_pkr: '', default_provider: 'jitsi', zoom_link: '', google_meet_link: '', teams_link: '' });
  const [windows, setWindows] = useState<HoursWindow[] | null>(null);
  const [timezone, setTimezone] = useState('');
  const [daysOff, setDaysOff] = useState<DayOff[] | null>(null);
  const [newDay, setNewDay] = useState('');
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState<string | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoadError(null);
    const [s, h, d] = await Promise.all([getSettings(), getHours(), getDaysOff()]);
    if (!s.data || !h.data || !d.data) return setLoadError(s.error ?? h.error ?? d.error ?? 'Couldn’t load your booking settings.');
    setSettings(s.data);
    const d0 = s.data;
    setForm({
      session_minutes: String(d0.session_minutes),
      fee_pkr: d0.fee_pkr?.toString() ?? '',
      default_provider: d0.default_provider,
      zoom_link: d0.zoom_link,
      google_meet_link: d0.google_meet_link,
      teams_link: d0.teams_link,
    });
    setWindows(h.data.windows);
    setTimezone(h.data.timezone);
    setDaysOff(d.data);
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const fail = <T,>(res: ApiResponse<T>) => setErrors(res.status === 400 && res.errorBody ? flattenFieldErrors(res.errorBody) : { _: res.error ?? 'That didn’t work.' });

  const saveBasics = async () => {
    setBusy('basics');
    setErrors({});
    setNotice(null);
    const res = await saveSettings({
      session_minutes: Number(form.session_minutes) as 30 | 50 | 60,
      fee_pkr: form.fee_pkr.trim() === '' ? null : Number(form.fee_pkr),
      default_provider: form.default_provider as MeetingProvider,
      zoom_link: form.zoom_link.trim(),
      google_meet_link: form.google_meet_link.trim(),
      teams_link: form.teams_link.trim(),
    });
    setBusy(null);
    if (!res.data) return fail(res);
    setSettings(res.data);
    onSaved('Booking settings saved.');
  };

  const saveWindows = async () => {
    if (!windows) return;
    setBusy('hours');
    setErrors({});
    setNotice(null);
    const res = await saveHours(windows);
    setBusy(null);
    if (!res.data) return fail(res);
    setWindows(res.data.windows);
    const s = await getSettings();
    if (s.data) setSettings(s.data);
    onSaved('Weekly hours saved.');
  };

  const addDay = async () => {
    if (!newDay) return;
    setBusy('day');
    setErrors({});
    setNotice(null);
    const res = await addDayOff(newDay);
    setBusy(null);
    if (!res.data) return fail(res);
    setDaysOff((prev) => [...(prev ?? []), res.data!].sort((a, b) => a.date.localeCompare(b.date)));
    setNewDay('');
  };

  const deleteDay = async (d: DayOff) => {
    setBusy(`day-${d.id}`);
    const res = await removeDayOff(d.id);
    setBusy(null);
    if (res.status && res.status < 300) setDaysOff((prev) => prev?.filter((x) => x.id !== d.id) ?? prev);
    else fail(res);
  };

  if (loadError) return <ErrorPanel message={loadError} onRetry={load} />;
  if (!settings || !windows || !daysOff) return (
      <LoadingPanel label="Loading booking settings…">
        <div className="space-y-6">
          <SkeletonBox>
            <SkeletonFields n={2} />
            <SkeletonFields n={4} className="grid gap-4 mt-4" />
          </SkeletonBox>
          <SkeletonBox>
            <SkeletonFields n={5} className="space-y-3" />
          </SkeletonBox>
          <SkeletonBox>
            <SkeletonText lines={2} />
          </SkeletonBox>
        </div>
      </LoadingPanel>
    );

  const setWindow = (i: number, patch: Partial<HoursWindow>) => setWindows((w) => w!.map((x, j) => (j === i ? { ...x, ...patch } : x)));

  return (
    <div className="space-y-6">
      {!settings.is_bookable && settings.not_bookable_reason && (
        <div className="bg-amber-50 border border-amber-200 rounded-2xl p-5">
          <p className="font-semibold text-amber-900 mb-1">Patients can’t book you yet</p>
          <p className="text-sm text-amber-800">To open bookings: {REASONS[settings.not_bookable_reason] ?? settings.not_bookable_reason}.</p>
        </div>
      )}
      {notice && <p role="status" className="text-sm text-emerald-800 bg-emerald-50 border border-emerald-200 rounded-xl px-4 py-3">{notice}</p>}
      {errors._ && <p role="alert" className="text-sm text-red-700 bg-red-50 border border-red-200 rounded-xl px-4 py-3">{errors._}</p>}

      <section data-enter className="bg-white rounded-2xl shadow-sm border border-gray-100 p-6" aria-labelledby="basics-title">
        <h2 id="basics-title" className="font-bold text-gray-900 mb-4">Fee, length and meeting links</h2>
        <div className="grid gap-4 sm:grid-cols-2">
          <label className="block">
            <span className="block text-xs font-bold text-gray-700 uppercase tracking-wide mb-2">Session length</span>
            <select value={form.session_minutes} onChange={(e) => setForm((f) => ({ ...f, session_minutes: e.target.value }))} className={`${input} w-full`}>
              {[30, 50, 60].map((m) => (
                <option key={m} value={m}>{m} minutes</option>
              ))}
            </select>
            {errors.session_minutes && <p role="alert" className="text-xs text-red-600 mt-1.5">{errors.session_minutes}</p>}
          </label>
          <label className="block">
            <span className="block text-xs font-bold text-gray-700 uppercase tracking-wide mb-2">Fee per session (PKR)</span>
            <input type="number" inputMode="numeric" min={0} value={form.fee_pkr} onChange={(e) => setForm((f) => ({ ...f, fee_pkr: e.target.value }))} className={`${input} w-full`} />
            {errors.fee_pkr && <p role="alert" className="text-xs text-red-600 mt-1.5">{errors.fee_pkr}</p>}
          </label>
          <label className="block sm:col-span-2">
            <span className="block text-xs font-bold text-gray-700 uppercase tracking-wide mb-2">Default meeting app</span>
            <select value={form.default_provider} onChange={(e) => setForm((f) => ({ ...f, default_provider: e.target.value }))} className={`${input} w-full`}>
              {PROVIDERS.map((p) => (
                <option key={p} value={p}>{PROVIDER_LABELS[p]}</option>
              ))}
            </select>
            <span className="block text-xs text-gray-500 mt-1.5">Jitsi needs no link: each session gets its own room. Patients see a link only on confirmed sessions.</span>
            {errors.default_provider && <span role="alert" className="block text-xs text-red-600 mt-1.5">{errors.default_provider}</span>}
          </label>
          {([
            ['zoom_link', 'Zoom link', 'https://zoom.us/j/…'],
            ['google_meet_link', 'Google Meet link', 'https://meet.google.com/…'],
            ['teams_link', 'Microsoft Teams link', 'https://teams.microsoft.com/…'],
          ] as const).map(([name, label, placeholder]) => (
            <label key={name} className="block sm:col-span-2">
              <span className="block text-xs font-bold text-gray-700 uppercase tracking-wide mb-2">{label}</span>
              <input type="url" value={form[name]} onChange={(e) => setForm((f) => ({ ...f, [name]: e.target.value }))} placeholder={placeholder} className={`${input} w-full`} />
              {name === 'zoom_link' && settings.zoom_automatic && <span className="block text-xs text-gray-500 mt-1.5">Zoom meetings are created automatically; this link is only the backup.</span>}
              {errors[name] && <span role="alert" className="block text-xs text-red-600 mt-1.5">{errors[name]}</span>}
            </label>
          ))}
        </div>
        <div className="flex justify-end mt-4">
          <button type="button" data-enter-go onClick={saveBasics} disabled={busy === 'basics'} title={(busy === 'basics') ? 'Please wait…' : undefined} className="bg-gray-900 text-white text-sm font-semibold px-4 py-2.5 rounded-xl hover:bg-gray-800 disabled:opacity-50">
            {busy === 'basics' ? 'Saving…' : 'Save'}
          </button>
        </div>
      </section>

      <section data-enter className="bg-white rounded-2xl shadow-sm border border-gray-100 p-6" aria-labelledby="hours-title">
        <h2 id="hours-title" className="font-bold text-gray-900">Weekly hours</h2>
        <p className="text-xs text-gray-500 mb-4">In your time zone ({timezone}). Sessions start inside these hours, with a 10-minute gap between them.</p>
        {windows.length === 0 && <p className="text-sm text-gray-500 mb-3">No hours yet.</p>}
        <ul className="space-y-2">
          {windows.map((w, i) => (
            <li key={i} className="flex flex-wrap items-center gap-2">
              <select aria-label="Day" value={w.weekday} onChange={(e) => setWindow(i, { weekday: Number(e.target.value) })} className={input}>
                {WEEKDAYS.map((d, n) => (
                  <option key={d} value={n}>{d}</option>
                ))}
              </select>
              <input aria-label="From" type="time" value={w.start_time.slice(0, 5)} onChange={(e) => setWindow(i, { start_time: e.target.value })} className={input} />
              <span className="text-sm text-gray-500">to</span>
              <input aria-label="Until" type="time" value={w.end_time.slice(0, 5)} onChange={(e) => setWindow(i, { end_time: e.target.value })} className={input} />
              <button type="button" onClick={() => setWindows((x) => x!.filter((_, j) => j !== i))} aria-label="Remove these hours" className="p-2 rounded-lg text-gray-400 hover:text-red-600">
                <Trash2 size={15} />
              </button>
            </li>
          ))}
        </ul>
        {errors.windows && <p role="alert" className="text-xs text-red-600 mt-2">{errors.windows}</p>}
        <div className="flex justify-between mt-4">
          <button type="button" onClick={() => setWindows((x) => [...x!, { weekday: 0, start_time: '09:00', end_time: '13:00' }])} className="inline-flex items-center gap-1.5 border border-gray-200 bg-white text-gray-700 text-sm font-semibold px-4 py-2.5 rounded-xl hover:border-gray-400">
            <Plus size={14} aria-hidden="true" /> Add hours
          </button>
          <button type="button" data-enter-go onClick={saveWindows} disabled={busy === 'hours'} title={(busy === 'hours') ? 'Please wait…' : undefined} className="bg-gray-900 text-white text-sm font-semibold px-4 py-2.5 rounded-xl hover:bg-gray-800 disabled:opacity-50">
            {busy === 'hours' ? 'Saving…' : 'Save hours'}
          </button>
        </div>
      </section>

      <section data-enter className="bg-white rounded-2xl shadow-sm border border-gray-100 p-6" aria-labelledby="daysoff-title">
        <h2 id="daysoff-title" className="font-bold text-gray-900 mb-4">Days off</h2>
        <ul className="space-y-2 mb-4">
          {daysOff.length === 0 && <li className="text-sm text-gray-500">No days off coming up.</li>}
          {daysOff.map((d) => (
            <li key={d.id} className="flex items-center justify-between border border-gray-100 rounded-xl px-4 py-2.5">
              <span className="text-sm text-gray-800">{formatDate(d.date)}</span>
              <button type="button" onClick={() => deleteDay(d)} disabled={busy === `day-${d.id}`} title={(busy === `day-${d.id}`) ? 'Please wait…' : undefined} aria-label={`Remove ${formatDate(d.date)}`} className="p-1.5 rounded-lg text-gray-400 hover:text-red-600 disabled:opacity-50">
                <Trash2 size={14} />
              </button>
            </li>
          ))}
        </ul>
        <div className="flex flex-wrap gap-2">
          <input aria-label="Day off" type="date" value={newDay} onChange={(e) => setNewDay(e.target.value)} className={input} />
          <button type="button" data-enter-go onClick={addDay} disabled={!newDay || busy === 'day'} title={(!newDay || busy === 'day') ? !newDay ? 'Pick a date first' : 'Please wait…' : undefined} className="inline-flex items-center gap-1.5 bg-gray-900 text-white text-sm font-semibold px-4 py-2.5 rounded-xl hover:bg-gray-800 disabled:opacity-40">
            <Plus size={14} aria-hidden="true" /> Add day off
          </button>
        </div>
        {errors.date && <p role="alert" className="text-xs text-red-600 mt-2">{errors.date}</p>}
      </section>
    </div>
  );
};

export default BookingSettings;
