// ============================================================
// MindCare — Schedule › Calendar: one week of working hours,
// blocked times and sessions. A date can get its own hours or be
// closed. All dates and times are in the psychologist's time zone.
// Backend: MindCare Backend/docs/handoff/calendar-meetings.md.
// ============================================================

import React, { useCallback, useEffect, useState } from 'react';
import { ChevronLeft, ChevronRight, Plus, Trash2 } from 'lucide-react';
import Sheet from '../common/Sheet';
import JoinButton from './JoinButton';
import { ErrorPanel, LoadingPanel } from './ApiStates';
import { SkeletonWeek } from '../common/Skeleton';
import { flattenFieldErrors } from '../../services/api.service';
import type { ApiResponse } from '../../types';
import {
  addBlock,
  clearDateOverride,
  getCalendar,
  listSessions,
  removeBlock,
  setDateOverride,
  type BookingSession,
  type CalendarDay,
  type Interval,
} from '../../services/booking.service';

const STYLES: Record<string, string> = {
  requested: 'bg-amber-50 border-amber-200 text-amber-900',
  proposed: 'bg-violet-50 border-violet-200 text-violet-900',
  confirmed: 'bg-emerald-50 border-emerald-200 text-emerald-900',
  completed: 'bg-gray-50 border-gray-200 text-gray-700',
  no_show: 'bg-red-50 border-red-200 text-red-800',
};

const input = 'rounded-xl border border-gray-200 bg-white px-3 py-2.5 text-sm text-gray-900 min-w-0 focus:outline-none focus:ring-2 focus:ring-gray-900';
const light = 'border border-gray-200 bg-white text-gray-700 text-sm font-semibold px-3 py-2 rounded-xl hover:border-gray-400 disabled:opacity-40';

/** "YYYY-MM-DD" arithmetic, free of the browser's own time zone. */
const addDays = (date: string, n: number) => new Date(Date.parse(`${date}T00:00:00Z`) + n * 86_400_000).toISOString().slice(0, 10);
const mondayOf = (date: string) => addDays(date, -((new Date(`${date}T00:00:00Z`).getUTCDay() + 6) % 7));
const todayIn = (timeZone?: string) => new Intl.DateTimeFormat('en-CA', { timeZone }).format(new Date());
const dayName = (date: string) =>
  new Date(`${date}T00:00:00Z`).toLocaleDateString('en-GB', { weekday: 'short', day: 'numeric', month: 'short', timeZone: 'UTC' });

/** A wall-clock time in `timeZone` as a UTC ISO string. */
function zonedToIso(date: string, time: string, timeZone: string) {
  const wanted = Date.parse(`${date}T${time}:00Z`);
  const format = new Intl.DateTimeFormat('en-CA', {
    timeZone,
    hourCycle: 'h23',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  });
  const offsetAt = (utc: number) => {
    const p = Object.fromEntries(format.formatToParts(utc).map((x) => [x.type, x.value]));
    return Date.parse(`${p.year}-${p.month}-${p.day}T${p.hour}:${p.minute}:00Z`) - utc;
  };
  // Twice, so a clock change between the guess and the answer is accounted for.
  return new Date(wanted - offsetAt(wanted - offsetAt(wanted))).toISOString();
}

const messageOf = <T,>(res: ApiResponse<T>) =>
  res.status === 400 && res.errorBody ? Object.values(flattenFieldErrors(res.errorBody)).join(' ') : res.error ?? 'That didn’t work. Please try again.';

const DayEditor: React.FC<{ day: CalendarDay; timeZone: string; onChanged: () => void; onDone: () => void }> = ({ day, timeZone, onChanged, onDone }) => {
  const [hours, setHours] = useState<Interval[]>(day.open.length ? day.open : [{ start_time: '09:00', end_time: '13:00' }]);
  const [block, setBlock] = useState({ start: '', end: '' });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const run = async <T,>(call: Promise<ApiResponse<T>>, after: () => void) => {
    setBusy(true);
    setError(null);
    const res = await call;
    setBusy(false);
    if (res.error) return setError(messageOf(res));
    after();
  };
  const closeAfter = () => {
    onChanged();
    onDone();
  };
  const setHour = (i: number, patch: Partial<Interval>) => setHours((h) => h.map((x, j) => (j === i ? { ...x, ...patch } : x)));

  return (
    <div className="p-6 sm:p-8">
      <h2 id="day-editor-title" className="text-2xl font-black text-gray-900 mb-1 pr-8">
        {dayName(day.date)}
      </h2>
      <p className="text-sm text-gray-600 mb-5">
        {day.source === 'day_off' ? 'Closed for this date.' : day.source === 'override' ? 'This date has its own hours.' : 'Follows your weekly hours.'} Times are in{' '}
        {timeZone}.
      </p>

      <h3 className="text-xs font-bold text-gray-700 uppercase tracking-wide mb-2">Hours for this date only</h3>
      <ul className="space-y-2 mb-3">
        {hours.map((h, i) => (
          <li key={i} className="flex items-center gap-2">
            <input aria-label="From" type="time" step={900} value={h.start_time.slice(0, 5)} onChange={(e) => setHour(i, { start_time: e.target.value })} className={`${input} flex-1`} />
            <span className="text-sm text-gray-500">to</span>
            <input aria-label="Until" type="time" step={900} value={h.end_time.slice(0, 5)} onChange={(e) => setHour(i, { end_time: e.target.value })} className={`${input} flex-1`} />
            <button type="button" aria-label="Remove these hours" disabled={hours.length === 1} onClick={() => setHours((x) => x.filter((_, j) => j !== i))} className="p-2 rounded-lg text-gray-400 hover:text-red-600 disabled:opacity-30">
              <Trash2 size={15} />
            </button>
          </li>
        ))}
      </ul>
      <div className="flex flex-wrap gap-2 mb-6">
        {hours.length < 3 && (
          <button type="button" className={light} onClick={() => setHours((h) => [...h, { start_time: '14:00', end_time: '17:00' }])}>
            Add hours
          </button>
        )}
        <button
          type="button"
          disabled={busy}
          onClick={() => run(setDateOverride(day.date, { intervals: hours.map((h) => ({ start_time: h.start_time.slice(0, 5), end_time: h.end_time.slice(0, 5) })) }), closeAfter)}
          className="bg-gray-900 text-white text-sm font-semibold px-4 py-2 rounded-xl hover:bg-gray-800 disabled:opacity-40"
        >
          Save hours
        </button>
        {day.source !== 'day_off' && (
          <button type="button" className={light} disabled={busy} onClick={() => run(setDateOverride(day.date, { closed: true }), closeAfter)}>
            Close this date
          </button>
        )}
        {day.source !== 'weekly' && (
          <button type="button" className={light} disabled={busy} onClick={() => run(clearDateOverride(day.date), closeAfter)}>
            Use weekly hours
          </button>
        )}
      </div>

      <h3 className="text-xs font-bold text-gray-700 uppercase tracking-wide mb-2">Block a time</h3>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          run(
            addBlock(zonedToIso(day.date, block.start, timeZone), block.end ? zonedToIso(day.date, block.end, timeZone) : undefined),
            closeAfter
          );
        }}
        className="flex flex-wrap items-center gap-2"
      >
        <input aria-label="Block from" type="time" required value={block.start} onChange={(e) => setBlock((b) => ({ ...b, start: e.target.value }))} className={input} />
        <span className="text-sm text-gray-500">to</span>
        <input aria-label="Block until" type="time" value={block.end} onChange={(e) => setBlock((b) => ({ ...b, end: e.target.value }))} className={input} />
        <button type="submit" disabled={busy} className={light}>
          Block
        </button>
      </form>
      <p className="text-xs text-gray-500 mt-1.5">Leave the end empty to block one session length.</p>

      {error && (
        <p role="alert" className="text-sm text-red-700 bg-red-50 border border-red-200 rounded-xl px-4 py-3 mt-4">
          {error}
        </p>
      )}
    </div>
  );
};

const CalendarTab: React.FC = () => {
  const [monday, setMonday] = useState(() => mondayOf(todayIn()));
  const [data, setData] = useState<{ timezone: string; days: CalendarDay[] } | null>(null);
  // Meeting links aren't in the calendar answer; upcoming sessions carry them.
  const [upcoming, setUpcoming] = useState<BookingSession[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [editing, setEditing] = useState<string | null>(null);

  // The old week stays on screen while the next one loads.
  const load = useCallback(async () => {
    setError(null);
    const [calendar, sessions] = await Promise.all([getCalendar(monday, addDays(monday, 6)), listSessions('upcoming')]);
    if (!calendar.data) return setError(calendar.error ?? 'Couldn’t load your calendar.');
    setData(calendar.data);
    setUpcoming(sessions.data ?? []);
  }, [monday]);

  useEffect(() => {
    load();
  }, [load]);

  if (error) return <ErrorPanel message={error} onRetry={load} />;
  if (!data) return (
      <LoadingPanel label="Loading your calendar…">
        <SkeletonWeek />
      </LoadingPanel>
    );

  const zone = data.timezone;
  const clock = (iso: string) => new Date(iso).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit', timeZone: zone });
  const today = todayIn(zone);
  const stale = data.days[0]?.date !== monday;
  const editDay = data.days.find((d) => d.date === editing);

  const unblock = async (id: number) => {
    setActionError(null);
    const res = await removeBlock(id);
    if (res.error) setActionError(messageOf(res));
    load();
  };

  return (
    <div>
      <div className="flex flex-wrap items-center gap-2 mb-4">
        <button type="button" className={light} onClick={() => setMonday((m) => addDays(m, -7))} aria-label="Previous week">
          <ChevronLeft size={15} />
        </button>
        <button type="button" className={light} onClick={() => setMonday(mondayOf(today))}>
          Today
        </button>
        <button type="button" className={light} onClick={() => setMonday((m) => addDays(m, 7))} aria-label="Next week">
          <ChevronRight size={15} />
        </button>
        <h2 className="font-bold text-gray-900 ml-1">
          {dayName(monday)} – {dayName(addDays(monday, 6))}
        </h2>
        <span className="text-xs text-gray-500 ml-auto">{zone}</span>
      </div>
      {actionError && (
        <p role="alert" className="text-sm text-red-700 bg-red-50 border border-red-200 rounded-xl px-4 py-3 mb-4">
          {actionError}
        </p>
      )}

      <ul aria-busy={stale} className={`grid gap-3 grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 2xl:grid-cols-7 transition-opacity ${stale ? 'opacity-50' : ''}`}>
        {data.days.map((day) => (
          <li key={day.date} className={`bg-white rounded-2xl border p-3 flex flex-col gap-2 min-w-0 ${day.date === today ? 'border-gray-900' : 'border-gray-100'}`}>
            <div>
              <p className="font-bold text-gray-900 text-sm">{dayName(day.date)}</p>
              <p className="text-xs text-gray-500">
                {day.source === 'day_off' ? 'Closed' : day.open.length ? day.open.map((o) => `${o.start_time.slice(0, 5)}–${o.end_time.slice(0, 5)}`).join(', ') : 'No hours'}
                {day.source === 'override' && ' · this date only'}
              </p>
            </div>

            {day.sessions
              .filter((s) => s.status !== 'cancelled' && s.status !== 'expired')
              .map((s) => {
                const live = upcoming.find((u) => u.id === s.id);
                return (
                  <div key={s.id} className={`rounded-xl border px-2.5 py-2 ${STYLES[s.status] ?? 'bg-gray-50 border-gray-200 text-gray-700'}`}>
                    <p className="text-xs font-bold">
                      {clock(s.starts_at)}–{clock(s.ends_at)}
                    </p>
                    <p className="text-xs break-words">{s.patient.display_name}</p>
                    <p className="text-[11px] opacity-75 capitalize">{s.status.replace('_', '-')}</p>
                    {live?.status === 'confirmed' && (
                      <div className="mt-1.5">
                        <JoinButton session={live} />
                      </div>
                    )}
                  </div>
                );
              })}

            {day.blocked.map((b) => (
              <div key={b.id} className="flex items-center justify-between gap-1 rounded-xl bg-gray-100 px-2.5 py-1.5">
                <span className="text-xs text-gray-700">
                  Blocked {clock(b.starts_at)}–{clock(b.ends_at)}
                </span>
                <button type="button" onClick={() => unblock(b.id)} aria-label={`Unblock ${clock(b.starts_at)} on ${dayName(day.date)}`} className="p-1 rounded-lg text-gray-500 hover:text-red-600">
                  <Trash2 size={13} />
                </button>
              </div>
            ))}

            {day.date >= today && (
              <button type="button" onClick={() => setEditing(day.date)} aria-label={`Edit ${dayName(day.date)}`} className="mt-auto inline-flex items-center justify-center gap-1 text-xs font-semibold text-gray-600 border border-dashed border-gray-300 rounded-lg py-1.5 hover:border-gray-900">
                <Plus size={12} aria-hidden="true" /> Edit day
              </button>
            )}
          </li>
        ))}
      </ul>

      <Sheet open={!!editDay} onClose={() => setEditing(null)} labelledBy="day-editor-title">
        {editDay && <DayEditor key={editDay.date} day={editDay} timeZone={zone} onChanged={load} onDone={() => setEditing(null)} />}
      </Sheet>
    </div>
  );
};

export default CalendarTab;
