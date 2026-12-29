// ============================================================
// MindCare — Calendar dialogs: set a time range, time off, repeat a week.
// ============================================================

import React, { useCallback, useEffect, useState } from 'react';
import { Coffee, DoorClosed, DoorOpen, Trash2 } from 'lucide-react';
import Sheet from '../common/Sheet';
import { SkeletonLines } from '../common/Skeleton';
import { flattenFieldErrors } from '../../services/api.service';
import type { ApiResponse } from '../../types';
import {
  addLeave,
  applyPattern,
  clearDateOverride,
  getHours,
  getLeave,
  removeLeave,
  setSlot,
  type CalendarDay,
  type Leave,
  type LeaveLabel,
  type SettableStatus,
} from '../../services/booking.service';
import { LAST_END, addDays, formatDay, patternFromHours, patternFromWeek, toMinutes, toTime } from '../../utils/calendar';

export const LEAVE_LABELS: Record<LeaveLabel, string> = { leave: 'Leave', vacation: 'Vacation', sick: 'Sick leave' };

const input = 'w-full rounded-xl border border-gray-200 bg-white px-3 py-2.5 text-base sm:text-sm text-gray-900 focus:outline-none focus:ring-2 focus:ring-gray-900';
const label = 'block text-xs font-bold text-gray-700 uppercase tracking-wide mb-1.5';
const dark = 'bg-gray-900 text-white text-sm font-semibold px-5 py-3 rounded-xl hover:bg-gray-800 disabled:opacity-40';
const longDay = (date: string) => formatDay(date, { weekday: 'long', day: 'numeric', month: 'long' });

const messageOf = <T,>(res: ApiResponse<T>) =>
  res.status === 400 && res.errorBody ? Object.values(flattenFieldErrors(res.errorBody)).join(' ') : res.error ?? 'That didn’t work. Please try again.';

const ErrorBox: React.FC<{ text: string | null }> = ({ text }) =>
  text ? (
    <p role="alert" className="text-sm text-red-700 bg-red-50 border border-red-200 rounded-xl px-4 py-3 mt-4">
      {text}
    </p>
  ) : null;

/** Runs one save: busy, error, then `done`. */
function useSave(done: (message: string) => void) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const save = async <T,>(call: Promise<ApiResponse<T>>, message: string) => {
    setBusy(true);
    setError(null);
    const res = await call;
    setBusy(false);
    if (res.error) return setError(messageOf(res));
    done(message);
  };
  return { busy, error, setError, save };
}

export interface Range {
  date: string;
  start: number; // minutes
  end: number;
}

const QUARTERS = Array.from({ length: 96 }, (_, i) => i * 15);
const STATUSES: { value: SettableStatus; label: string; note: string; icon: typeof Coffee; className: string }[] = [
  { value: 'open', label: 'Open', note: 'Patients can book it', icon: DoorOpen, className: 'border-emerald-300 bg-emerald-50 text-emerald-900 hover:border-emerald-600' },
  { value: 'break', label: 'Break', note: 'Not bookable', icon: Coffee, className: 'border-amber-300 bg-amber-50 text-amber-900 hover:border-amber-600' },
  { value: 'closed', label: 'Closed', note: 'Not bookable', icon: DoorClosed, className: 'border-gray-300 bg-gray-100 text-gray-800 hover:border-gray-600' },
];

export const SlotSheet: React.FC<{
  range: Range;
  day?: CalendarDay;
  today: string;
  max: string;
  onClose: () => void;
  onSaved: (message: string) => void;
}> = ({ range, day, today, max, onClose, onSaved }) => {
  const [date, setDate] = useState(range.date);
  const [start, setStart] = useState(range.start);
  const [end, setEnd] = useState(range.end);
  const { busy, error, save } = useSave(onSaved);

  return (
    <Sheet open onClose={() => !busy && onClose()} labelledBy="slot-title">
      <div className="p-6 sm:p-8">
        <h2 id="slot-title" className="text-2xl font-black text-gray-900 mb-1 pr-8">
          {date ? longDay(date) : 'Choose a date'}
        </h2>
        <p className="text-sm text-gray-600 mb-5">Choose the time, then what it should be. Only this date changes.</p>
        <div className="grid grid-cols-2 gap-3 mb-5">
          <label className="block col-span-2">
            <span className={label}>Date</span>
            <input type="date" value={date} min={today} max={max} onChange={(e) => setDate(e.target.value)} className={input} />
          </label>
          <label className="block">
            <span className={label}>From</span>
            <select
              value={start}
              onChange={(e) => {
                const next = Number(e.target.value);
                setStart(next);
                if (end <= next) setEnd(Math.min(next + 60, LAST_END));
              }}
              className={input}
            >
              {QUARTERS.filter((m) => m < LAST_END).map((m) => (
                <option key={m} value={m}>
                  {toTime(m)}
                </option>
              ))}
            </select>
          </label>
          <label className="block">
            <span className={label}>Until</span>
            <select value={end} onChange={(e) => setEnd(Number(e.target.value))} className={input}>
              {QUARTERS.filter((m) => m > start).map((m) => (
                <option key={m} value={m}>
                  {toTime(m)}
                </option>
              ))}
            </select>
          </label>
        </div>
        <div className="grid grid-cols-3 gap-2" role="group" aria-label="Set this time to">
          {STATUSES.map(({ value, label: name, note, icon: Icon, className }) => (
            <button
              key={value}
              type="button"
              disabled={busy || !date}
              title={busy ? 'Please wait…' : !date ? 'Choose a date first' : undefined}
              onClick={() => save(setSlot({ date, start_time: toTime(start), end_time: toTime(end), status: value }), `${longDay(date)}, ${toTime(start)}–${toTime(end)}: ${name.toLowerCase()}.`)}
              className={`rounded-xl border-2 px-2 py-3 text-center disabled:opacity-50 ${className}`}
            >
              <Icon size={18} className="mx-auto mb-1" aria-hidden="true" />
              <span className="block text-sm font-bold">{name}</span>
              <span className="block text-[11px]">{note}</span>
            </button>
          ))}
        </div>
        {busy && (
          <p role="status" className="text-sm text-gray-500 mt-3">
            Saving…
          </p>
        )}
        {day && day.date === date && day.source !== 'weekly' && (
          <button
            type="button"
            disabled={busy}
            title={busy ? 'Please wait…' : undefined}
            onClick={() => save(clearDateOverride(date), `${longDay(date)} follows your weekly hours again.`)}
            className="mt-5 text-sm font-semibold text-gray-700 underline disabled:opacity-50"
          >
            Use my weekly hours on this date again
          </button>
        )}
        <ErrorBox text={error} />
      </div>
    </Sheet>
  );
};

export const LeaveSheet: React.FC<{ today: string; onClose: () => void; onSaved: (message: string) => void; onRemoved: () => void }> = ({ today, onClose, onSaved, onRemoved }) => {
  const [list, setList] = useState<Leave[] | null>(null);
  const [listError, setListError] = useState<string | null>(null);
  const [form, setForm] = useState({ start_date: '', end_date: '', label: 'leave' as LeaveLabel });
  const [removing, setRemoving] = useState<number | null>(null);
  const { busy, error, setError, save } = useSave(onSaved);

  const load = useCallback(async () => {
    const res = await getLeave();
    if (res.data) setList(res.data);
    setListError(res.data ? null : res.error ?? 'Couldn’t load your time off.');
  }, []);
  useEffect(() => {
    load();
  }, [load]);

  const span = (l: Pick<Leave, 'start_date' | 'end_date'>) => {
    const day = (d: string) => formatDay(d, { day: 'numeric', month: 'short', year: 'numeric' });
    return l.start_date === l.end_date ? day(l.start_date) : `${day(l.start_date)} – ${day(l.end_date)}`;
  };

  const remove = async (id: number) => {
    setRemoving(id);
    setError(null);
    const res = await removeLeave(id);
    setRemoving(null);
    if (res.error) return setError(messageOf(res));
    setList((prev) => prev?.filter((l) => l.id !== id) ?? null);
    onRemoved();
  };

  const ready = form.start_date && form.end_date;
  return (
    <Sheet open onClose={() => !busy && onClose()} labelledBy="leave-title">
      <div className="p-6 sm:p-8">
        <h2 id="leave-title" className="text-2xl font-black text-gray-900 mb-1 pr-8">
          Add leave
        </h2>
        <p className="text-sm text-gray-600 mb-5">Every day from the first to the last is closed. Patients can’t book those days.</p>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            if (ready) save(addLeave(form), `${LEAVE_LABELS[form.label]} added: ${span(form)}.`);
          }}
          className="grid grid-cols-2 gap-3"
        >
          <label className="block">
            <span className={label}>First day</span>
            <input
              type="date"
              min={today}
              value={form.start_date}
              onChange={(e) => setForm((f) => ({ ...f, start_date: e.target.value, end_date: f.end_date && f.end_date >= e.target.value ? f.end_date : e.target.value }))}
              className={input}
            />
          </label>
          <label className="block">
            <span className={label}>Last day</span>
            <input type="date" min={form.start_date || today} value={form.end_date} onChange={(e) => setForm((f) => ({ ...f, end_date: e.target.value }))} className={input} />
          </label>
          <label className="block col-span-2">
            <span className={label}>Type</span>
            <select value={form.label} onChange={(e) => setForm((f) => ({ ...f, label: e.target.value as LeaveLabel }))} className={input}>
              {Object.entries(LEAVE_LABELS).map(([v, l]) => (
                <option key={v} value={v}>
                  {l}
                </option>
              ))}
            </select>
          </label>
          <button type="submit" disabled={!ready || busy} title={!ready ? 'Choose both days first' : busy ? 'Please wait…' : undefined} className={`col-span-2 ${dark}`}>
            {busy ? 'Saving…' : 'Add leave'}
          </button>
        </form>
        <ErrorBox text={error} />

        <h3 className="text-sm font-bold text-gray-900 mt-7 mb-2">Coming up</h3>
        {listError ? (
          <p className="text-sm text-gray-600">
            {listError}{' '}
            <button type="button" onClick={load} className="font-semibold underline">
              Try again
            </button>
          </p>
        ) : !list ? (
          <SkeletonLines lines={2} />
        ) : list.length === 0 ? (
          <p className="text-sm text-gray-500">No leave planned.</p>
        ) : (
          <ul className="space-y-2">
            {list.map((l) => (
              <li key={l.id} className="flex items-center justify-between gap-3 bg-white border border-gray-200 rounded-xl px-4 py-2.5">
                <span className="text-sm text-gray-900">
                  <strong>{LEAVE_LABELS[l.label] ?? l.label}</strong> · {span(l)}
                </span>
                <button
                  type="button"
                  onClick={() => remove(l.id)}
                  disabled={removing !== null}
                  title={removing !== null ? 'Please wait…' : 'Remove'}
                  aria-label={`Remove ${LEAVE_LABELS[l.label] ?? l.label}, ${span(l)}`}
                  className="p-2 rounded-lg text-gray-500 hover:text-red-600 disabled:opacity-40"
                >
                  <Trash2 size={15} />
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
    </Sheet>
  );
};

export const PatternSheet: React.FC<{
  /** The seven days on screen, when a whole week is shown. */
  week: CalendarDay[] | null;
  today: string;
  onClose: () => void;
  onSaved: (message: string) => void;
}> = ({ week, today, onClose, onSaved }) => {
  const [source, setSource] = useState<'hours' | 'week'>(week ? 'week' : 'hours');
  const afterWeek = week ? addDays(week[6].date, 1) : today;
  const [start, setStart] = useState(afterWeek > today ? afterWeek : today);
  const [weeks, setWeeks] = useState(4);
  const { busy, error, setError, save } = useSave(onSaved);

  const apply = async () => {
    let slots;
    if (source === 'week' && week) slots = patternFromWeek(week);
    else {
      const hours = await getHours();
      if (!hours.data) return setError(hours.error ?? 'Couldn’t load your weekly hours.');
      if (!hours.data.windows.length) return setError('You have no weekly hours yet. Add them in Settings, under Booking.');
      slots = patternFromHours(hours.data.windows);
    }
    if (!slots.length) return setError('Every day of this week is leave, so there is nothing to repeat.');
    save(applyPattern({ start_date: start, weeks, slots }), `Applied for ${weeks} ${weeks === 1 ? 'week' : 'weeks'}.`);
  };

  const option = (value: 'hours' | 'week', title: string, note: string) => (
    <label className={`flex items-start gap-3 rounded-xl border-2 px-4 py-3 cursor-pointer bg-white ${source === value ? 'border-gray-900' : 'border-gray-200'}`}>
      <input type="radio" name="pattern-source" checked={source === value} onChange={() => setSource(value)} className="mt-1 accent-gray-900" />
      <span>
        <span className="block text-sm font-bold text-gray-900">{title}</span>
        <span className="block text-xs text-gray-600">{note}</span>
      </span>
    </label>
  );

  return (
    <Sheet open onClose={() => !busy && onClose()} labelledBy="pattern-title">
      <div className="p-6 sm:p-8">
        <h2 id="pattern-title" className="text-2xl font-black text-gray-900 mb-1 pr-8">
          Repeat a week
        </h2>
        <p className="text-sm text-gray-600 mb-5">Sets the same hours for several weeks. It replaces changes you made on those dates.</p>
        <div className="space-y-2 mb-5">
          {week &&
            option(
              'week',
              'The week on screen',
              `${formatDay(week[0].date, { day: 'numeric', month: 'short' })} – ${formatDay(week[6].date, { day: 'numeric', month: 'short' })}, with its breaks. Days on leave are skipped.`
            )}
          {option('hours', 'My weekly hours', 'The standard week from Settings.')}
        </div>
        <div className="grid grid-cols-2 gap-3 mb-5">
          <label className="block">
            <span className={label}>Starting</span>
            <input type="date" min={today} value={start} onChange={(e) => setStart(e.target.value)} className={input} />
          </label>
          <label className="block">
            <span className={label}>For</span>
            <select value={weeks} onChange={(e) => setWeeks(Number(e.target.value))} className={input}>
              {Array.from({ length: 26 }, (_, i) => i + 1).map((n) => (
                <option key={n} value={n}>
                  {n} {n === 1 ? 'week' : 'weeks'}
                </option>
              ))}
            </select>
          </label>
        </div>
        <button type="button" onClick={apply} disabled={busy || !start} title={busy ? 'Please wait…' : !start ? 'Choose a start date' : undefined} className={`w-full ${dark}`}>
          {busy ? 'Saving…' : `Apply for ${weeks} ${weeks === 1 ? 'week' : 'weeks'}`}
        </button>
        <ErrorBox text={error} />
      </div>
    </Sheet>
  );
};

export const defaultRange = (date: string): Range => ({ date, start: toMinutes('09:00'), end: toMinutes('10:00') });
