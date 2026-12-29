// Calendar maths on "YYYY-MM-DD" dates and "HH:MM" times, free of the browser's time zone.

import type { CalendarInterval, HoursWindow, PatternSlot } from '../services/booking.service';

export type CalendarView = 'month' | 'week' | 'day';

const utc = (date: string) => new Date(`${date}T00:00:00Z`);
const iso = (d: Date) => d.toISOString().slice(0, 10);

export const addDays = (date: string, n: number) => iso(new Date(utc(date).getTime() + n * 86_400_000));
/** Keeps the day of the month, or the last day when the month is shorter. */
export function addMonths(date: string, n: number) {
  const d = utc(date);
  const last = new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth() + n + 1, 0));
  last.setUTCDate(Math.min(d.getUTCDate(), last.getUTCDate()));
  return iso(last);
}
/** Monday = 0, as in the API. */
export const weekdayOf = (date: string) => (utc(date).getUTCDay() + 6) % 7;
export const mondayOf = (date: string) => addDays(date, -weekdayOf(date));
export const todayIn = (timeZone?: string) => new Intl.DateTimeFormat('en-CA', { timeZone }).format(new Date());
export const formatDay = (date: string, options: Intl.DateTimeFormatOptions) =>
  utc(date).toLocaleDateString('en-GB', { ...options, timeZone: 'UTC' });

export const toMinutes = (time: string) => {
  const [h, m] = time.split(':').map(Number);
  return h * 60 + m;
};
export const toTime = (minutes: number) => `${String(Math.floor(minutes / 60)).padStart(2, '0')}:${String(minutes % 60).padStart(2, '0')}`;

/** The API writes times up to 23:45: there is no way to send midnight as an end. */
export const LAST_END = 23 * 60 + 45;
const endOf = (time: string) => Math.min(toMinutes(time) || LAST_END, LAST_END);

/** The dates on screen; a month is shown in whole weeks. */
export function rangeOf(view: CalendarView, cursor: string): string[] {
  let from = cursor;
  let to = cursor;
  if (view === 'week') {
    from = mondayOf(cursor);
    to = addDays(from, 6);
  } else if (view === 'month') {
    const first = `${cursor.slice(0, 8)}01`;
    from = mondayOf(first);
    to = addDays(mondayOf(addDays(addMonths(first, 1), -1)), 6);
  }
  const dates: string[] = [];
  for (let d = from; d <= to; d = addDays(d, 1)) dates.push(d);
  return dates;
}

/** A pattern replaces each weekday it lists, so a weekday without hours is sent as closed. */
const closedDay = (weekday: number): PatternSlot => ({ weekday, start_time: '00:00', end_time: toTime(LAST_END), status: 'closed' });

export const patternFromHours = (windows: HoursWindow[]): PatternSlot[] =>
  [0, 1, 2, 3, 4, 5, 6].flatMap((weekday) => {
    const hours = windows.filter((w) => w.weekday === weekday);
    return hours.length
      ? hours.map((w) => ({ weekday, start_time: w.start_time.slice(0, 5), end_time: toTime(endOf(w.end_time)), status: 'open' as const }))
      : [closedDay(weekday)];
  });

/** A week as it stands on the calendar. Booked time counts as open; days on leave are left out. */
export const patternFromWeek = (days: { date: string; leave: unknown; intervals: CalendarInterval[] }[]): PatternSlot[] =>
  days
    .filter((d) => !d.leave)
    .flatMap((d) => {
      const weekday = weekdayOf(d.date);
      const slots: PatternSlot[] = [];
      for (const i of d.intervals) {
        if (i.status === 'closed') continue;
        const status = i.status === 'break' ? 'break' : 'open';
        const end_time = toTime(endOf(i.end_time));
        const prev = slots[slots.length - 1];
        if (prev && prev.status === status && prev.end_time === i.start_time) prev.end_time = end_time;
        else if (i.start_time < end_time) slots.push({ weekday, start_time: i.start_time, end_time, status });
      }
      return slots.length ? slots : [closedDay(weekday)];
    });
