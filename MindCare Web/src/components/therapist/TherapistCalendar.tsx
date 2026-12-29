// ============================================================
// MindCare — The psychologist's calendar: month, week and day.
// The one calendar behind Schedule and Profile & availability.
// Open, booked, closed, break and leave come from GET calendar/ (`intervals`).
// Drag on a computer, or tap, to choose a time and set what it is.
// Backend: MindCare Backend/docs/handoff/calendar-v2.md.
// ============================================================

import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { CalendarOff, CheckCircle2, ChevronLeft, ChevronRight, Pencil, Repeat } from 'lucide-react';
import Sheet from '../common/Sheet';
import { Skeleton } from '../common/Skeleton';
import JoinButton, { useNow } from './JoinButton';
import { ErrorPanel } from './ApiStates';
import { LEAVE_LABELS, LeaveSheet, PatternSheet, SlotSheet, defaultRange, type Range } from './CalendarDialogs';
import { CONSOLE_ROUTES } from '../../constants/therapistConsole';
import { getCalendar, listSessions, type BookingSession, type CalendarDay } from '../../services/booking.service';
import { LAST_END, addDays, addMonths, formatDay, rangeOf, toMinutes, toTime, todayIn, type CalendarView } from '../../utils/calendar';

type CalendarSession = CalendarDay['sessions'][number];

const HOUR = 48; // px
const STEP = 30; // minutes per row
const y = (minutes: number) => (minutes / 60) * HOUR;

const STATUS_LABEL: Record<string, string> = {
  requested: 'Waiting for your answer',
  proposed: 'New time proposed',
  confirmed: 'Confirmed',
  completed: 'Completed',
  no_show: 'No-show',
};
const BOOKED = 'bg-indigo-600 text-white border-indigo-700';
const BOOKED_STYLE: Record<string, string> = {
  requested: 'bg-indigo-100 text-indigo-950 border-indigo-400 border-dashed',
  proposed: 'bg-indigo-100 text-indigo-950 border-indigo-400 border-dashed',
  completed: 'bg-indigo-200 text-indigo-950 border-indigo-300',
  no_show: 'bg-rose-100 text-rose-950 border-rose-300',
};
const AREA: Record<string, string> = {
  open: 'bg-emerald-100 border-emerald-300 text-emerald-900',
  break: 'bg-amber-100 border-amber-300 text-amber-900',
  closed: 'bg-gray-200/80 border-gray-300 text-gray-600',
};
const LEGEND = [
  ['Open', 'bg-emerald-100 border-emerald-300'],
  ['Booked', 'bg-indigo-600 border-indigo-700'],
  ['Not confirmed yet', 'bg-indigo-100 border-indigo-400 border-dashed'],
  ['Break', 'bg-amber-100 border-amber-300'],
  ['Closed', 'bg-gray-200 border-gray-300'],
  ['Leave', 'bg-sky-100 border-sky-300'],
];

const light = 'inline-flex items-center justify-center gap-1.5 border border-gray-200 bg-white text-gray-700 text-sm font-semibold px-3 h-10 rounded-xl hover:border-gray-400 disabled:opacity-40';

/** Sessions that still hold a time. */
const live = (day: CalendarDay) => day.sessions.filter((s) => s.status !== 'cancelled' && s.status !== 'expired');
/** First opening to last closing, breaks left out. */
const openText = (day: CalendarDay) => {
  const open = day.intervals.filter((i) => i.status === 'open');
  return open.length ? `Open ${open[0].start_time}–${open[open.length - 1].end_time}` : '';
};

// ——— One day's column (week and day views) ———

const DayColumn: React.FC<{
  date: string;
  day?: CalendarDay;
  editable: boolean;
  nowAt: number | null;
  onRange: (r: Range) => void;
  onSession: (s: CalendarSession) => void;
}> = ({ date, day, editable, nowAt, onRange, onSession }) => {
  const column = useRef<HTMLDivElement>(null);
  const pointer = useRef('');
  const anchor = useRef(0);
  const [drag, setDrag] = useState<{ start: number; end: number } | null>(null);

  const rowAt = (clientY: number) => {
    const top = column.current!.getBoundingClientRect().top;
    return Math.max(0, Math.min(1440 - STEP, Math.floor(((clientY - top) / HOUR) * (60 / STEP)) * STEP));
  };
  const choose = (start: number, end: number) => onRange({ date, start, end: Math.min(end, LAST_END) });

  return (
    <div
      ref={column}
      className={`relative border-l border-gray-100 select-none ${editable ? 'cursor-pointer' : ''}`}
      style={{
        height: 24 * HOUR,
        backgroundImage: `repeating-linear-gradient(to bottom, #eceae6 0 1px, transparent 1px ${HOUR}px)`,
      }}
      onPointerDown={(e) => {
        pointer.current = e.pointerType;
        if (!editable || e.pointerType !== 'mouse' || e.button !== 0) return; // a finger scrolls; its tap arrives as a click
        const at = rowAt(e.clientY);
        anchor.current = at;
        setDrag({ start: at, end: at + STEP });
        e.currentTarget.setPointerCapture(e.pointerId);
      }}
      onPointerMove={(e) => {
        if (!drag) return;
        const at = rowAt(e.clientY);
        setDrag({ start: Math.min(anchor.current, at), end: Math.max(anchor.current, at) + STEP });
      }}
      onPointerUp={() => {
        if (!drag) return;
        setDrag(null);
        // A plain click means "about an hour from here"; the exact times can be changed next.
        choose(drag.start, drag.end - drag.start > STEP ? drag.end : drag.start + 60);
      }}
      onPointerCancel={() => setDrag(null)}
      onClick={(e) => {
        if (!editable || pointer.current === 'mouse') return;
        const at = rowAt(e.clientY);
        choose(at, at + 60);
      }}
    >
      {!day && <Skeleton className="absolute inset-x-1 top-[25%] h-1/4 rounded-lg" />}
      {day?.leave && (
        <div className="absolute inset-0 bg-sky-100/80 pointer-events-none">
          <p className="sticky top-16 text-center text-xs font-bold text-sky-900 pt-3">{LEAVE_LABELS[day.leave.label] ?? day.leave.label}</p>
        </div>
      )}
      {!day?.leave &&
        day?.intervals
          .filter((i) => i.status !== 'booked')
          .map((i) => {
            const top = y(toMinutes(i.start_time));
            const height = y(toMinutes(i.end_time)) - top;
            return (
              <div key={`${i.start_time}-${i.status}`} className={`absolute inset-x-1 rounded-lg border px-1.5 overflow-hidden pointer-events-none ${AREA[i.status]}`} style={{ top, height: height - 1 }}>
                {height >= 20 && (
                  <p className="text-[11px] leading-5 font-semibold truncate">
                    <span className="capitalize">{i.status}</span> {i.start_time}–{i.end_time}
                  </p>
                )}
              </div>
            );
          })}
      {day?.intervals
        .filter((i) => i.status === 'booked')
        .map((i) => {
          const session = day.sessions.find((s) => s.id === i.session_id);
          const top = y(toMinutes(i.start_time));
          const height = Math.max(20, y(toMinutes(i.end_time)) - top - 1);
          return (
            <button
              key={`b${i.session_id}-${i.start_time}`}
              type="button"
              onPointerDown={(e) => e.stopPropagation()}
              onClick={(e) => {
                e.stopPropagation();
                if (session) onSession(session);
              }}
              title={session ? `${session.patient.display_name} · ${STATUS_LABEL[session.status] ?? session.status}` : 'Booked'}
              className={`absolute inset-x-1 rounded-lg border px-1.5 text-left overflow-hidden leading-tight focus-visible:ring-2 focus-visible:ring-gray-900 ${(session && BOOKED_STYLE[session.status]) || BOOKED}`}
              style={{ top, height }}
            >
              <span className="block text-xs font-bold truncate">{session?.patient.display_name ?? 'Booked'}</span>
              {height >= 32 && (
                <span className="block text-[11px] truncate">
                  {i.start_time} · {session ? STATUS_LABEL[session.status] ?? session.status : 'Booked'}
                </span>
              )}
            </button>
          );
        })}
      {drag && (
        <div className="absolute inset-x-1 rounded-lg border-2 border-gray-900 bg-gray-900/15 pointer-events-none" style={{ top: y(drag.start), height: y(drag.end - drag.start) }}>
          <p className="text-[11px] font-bold text-gray-900 px-1.5">
            {toTime(drag.start)}–{toTime(Math.min(drag.end, LAST_END))}
          </p>
        </div>
      )}
      {nowAt !== null && (
        <div className="absolute inset-x-0 h-0.5 bg-red-500 pointer-events-none" style={{ top: y(nowAt) }} aria-hidden="true">
          <span className="absolute -left-1 -top-[3px] w-2 h-2 rounded-full bg-red-500" />
        </div>
      )}
    </div>
  );
};

// ——— Calendar ———

const TherapistCalendar: React.FC = () => {
  const [zone, setZone] = useState<string | undefined>();
  const today = todayIn(zone);
  const [view, setView] = useState<CalendarView>(() => (window.innerWidth < 768 ? 'day' : 'week'));
  const [cursor, setCursor] = useState(today);
  // Days already read stay, so going back and forth never blanks the calendar.
  const [days, setDays] = useState<Record<string, CalendarDay>>({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [range, setRange] = useState<Range | null>(null);
  const [dialog, setDialog] = useState<'leave' | 'pattern' | null>(null);
  const [session, setSession] = useState<CalendarSession | null>(null);
  // Meeting links aren't in the calendar answer; upcoming sessions carry them.
  const [upcoming, setUpcoming] = useState<BookingSession[]>([]);
  const now = useNow(60_000);

  const min = addMonths(today, -13);
  const max = addMonths(today, 6);
  const dates = useMemo(() => rangeOf(view, cursor), [view, cursor]);
  const from = dates[0] < min ? min : dates[0];
  const to = dates[dates.length - 1] > max ? max : dates[dates.length - 1];

  const request = useRef(0);
  /** `fresh` drops the days that aren't on screen: a save may have changed them too. */
  const load = useCallback(
    async (fresh = false) => {
      const mine = ++request.current;
      setLoading(true);
      setError(null);
      const res = await getCalendar(from, to);
      if (mine !== request.current) return; // a newer request answers for the calendar
      setLoading(false);
      if (!res.data) return setError(res.error ?? 'Couldn’t load your calendar.');
      const { timezone, days: rows } = res.data;
      const read = Object.fromEntries(rows.map((d) => [d.date, d]));
      setZone(timezone);
      setDays((prev) => (fresh ? read : { ...prev, ...read }));
    },
    [from, to]
  );
  useEffect(() => {
    load();
  }, [load]);
  useEffect(() => {
    listSessions('upcoming').then((res) => setUpcoming(res.data ?? []));
  }, []);

  // The grid opens at the start of the working day.
  const scroller = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (view !== 'month') scroller.current?.scrollTo({ top: y(8 * 60) });
  }, [view]);

  const move = (n: number) => {
    setNotice(null);
    setCursor((c) => {
      const next = view === 'month' ? addMonths(`${c.slice(0, 8)}01`, n) : addDays(c, view === 'week' ? 7 * n : n);
      return next < min ? min : next > max ? max : next;
    });
  };
  const saved = (message: string) => {
    setRange(null);
    setDialog(null);
    setNotice(message);
    load(true);
  };
  const openDay = (date: string) => {
    setCursor(date);
    setView('day');
  };

  const title =
    view === 'month'
      ? formatDay(cursor, { month: 'long', year: 'numeric' })
      : view === 'day'
        ? formatDay(cursor, { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' })
        : `${formatDay(dates[0], { day: 'numeric', month: 'short' })} – ${formatDay(dates[6], { day: 'numeric', month: 'short', year: 'numeric' })}`;
  const shown = dates.map((d) => days[d]).filter(Boolean);
  const week = view === 'week' && dates.every((d) => days[d]) ? dates.map((d) => days[d]) : null;
  const empty = !loading && shown.length > 0 && shown.every((d) => !d.leave && !d.intervals.some((i) => i.status !== 'closed'));
  const nowMinutes = toMinutes(new Date(now).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit', timeZone: zone }));
  const linked = session && upcoming.find((u) => u.id === session.id);
  const clock = (isoTime: string) => new Date(isoTime).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit', timeZone: zone });

  return (
    <section className="bg-white rounded-2xl shadow-sm border border-gray-100 p-3 sm:p-5" aria-label="Calendar">
      {/* Toolbar */}
      <div className="flex flex-wrap items-center gap-2 mb-3">
        <button type="button" className={`${light} w-10 px-0`} onClick={() => move(-1)} disabled={dates[0] <= min} title={dates[0] <= min ? 'You can look back 13 months' : undefined} aria-label={`Previous ${view}`}>
          <ChevronLeft size={17} />
        </button>
        <button type="button" className={light} onClick={() => setCursor(today)}>
          Today
        </button>
        <button
          type="button"
          className={`${light} w-10 px-0`}
          onClick={() => move(1)}
          disabled={dates[dates.length - 1] >= max}
          title={dates[dates.length - 1] >= max ? 'You can look 6 months ahead' : undefined}
          aria-label={`Next ${view}`}
        >
          <ChevronRight size={17} />
        </button>
        <h2 className="text-lg sm:text-xl font-black text-gray-900 sm:ml-2 max-sm:order-first max-sm:w-full" aria-live="polite">
          {title}
        </h2>
        <div className="flex rounded-xl bg-gray-100 p-1 sm:ml-auto" role="group" aria-label="View">
          {(['month', 'week', 'day'] as const).map((v) => (
            <button key={v} type="button" aria-pressed={view === v} onClick={() => setView(v)} className={`capitalize text-sm font-semibold px-3 h-8 rounded-lg ${view === v ? 'bg-white text-gray-900 shadow-sm' : 'text-gray-600'}`}>
              {v}
            </button>
          ))}
        </div>
      </div>
      <div className="flex flex-wrap items-center gap-2 mb-3">
        <button
          type="button"
          className="inline-flex items-center gap-1.5 bg-gray-900 text-white text-sm font-semibold px-3.5 h-10 rounded-xl hover:bg-gray-800"
          onClick={() => setRange(defaultRange(cursor > today ? cursor : today))}
        >
          <Pencil size={14} aria-hidden="true" /> Set a time
        </button>
        <button type="button" className={light} onClick={() => setDialog('pattern')}>
          <Repeat size={15} aria-hidden="true" /> Repeat a week
        </button>
        <button type="button" className={light} onClick={() => setDialog('leave')}>
          <CalendarOff size={15} aria-hidden="true" /> Add leave
        </button>
        <Link to={`${CONSOLE_ROUTES.SETTINGS}?tab=booking`} className="text-sm font-semibold text-gray-700 underline underline-offset-2 px-1">
          Weekly hours
        </Link>
      </div>

      {/* One line, always there, so nothing below moves while loading or saving. */}
      <p role="status" className="h-6 flex items-center gap-1.5 text-sm text-gray-600 truncate">
        {notice ? (
          <>
            <CheckCircle2 size={15} className="text-emerald-600 shrink-0" aria-hidden="true" /> <span className="truncate">Saved. {notice}</span>
          </>
        ) : empty ? (
          'No open hours here yet.'
        ) : (
          <span className="truncate">
            {view === 'month' ? (
              'Choose a day to open it.'
            ) : (
              <>
                <span className="hidden md:inline">Drag across a time, or click it, to change it.</span>
                <span className="md:hidden">Tap a time to change it.</span>
              </>
            )}{' '}
            {zone && `Times are in ${zone}.`}
          </span>
        )}
      </p>
      {error && (
        <div className="my-3">
          <ErrorPanel message={error} onRetry={() => load()} />
        </div>
      )}

      {view === 'month' ? (
        <div className="grid grid-cols-7 border-t border-l border-gray-200 rounded-xl overflow-hidden mt-2" aria-busy={loading}>
          {dates.slice(0, 7).map((d) => (
            <p key={d} className="text-center text-xs font-bold text-gray-500 py-2 border-r border-b border-gray-200 bg-[#FBF8F3]">
              {formatDay(d, { weekday: 'short' })}
            </p>
          ))}
          {dates.map((d) => {
            const day = days[d];
            const inMonth = d.slice(0, 7) === cursor.slice(0, 7);
            const reachable = d >= min && d <= max;
            const booked = day ? live(day) : [];
            const open = day && !day.leave ? openText(day) : '';
            const summary = [day?.leave && LEAVE_LABELS[day.leave.label], booked.length && `${booked.length} booked`, open].filter(Boolean).join(', ');
            return (
              <button
                key={d}
                type="button"
                disabled={!reachable}
                title={reachable ? undefined : 'Outside the dates you can see'}
                onClick={() => openDay(d)}
                aria-label={`${formatDay(d, { weekday: 'long', day: 'numeric', month: 'long' })}${summary ? `: ${summary}` : ''}`}
                className={`h-20 sm:h-28 min-w-0 flex flex-col items-stretch justify-start gap-1 p-1 sm:p-1.5 text-left border-r border-b border-gray-200 overflow-hidden disabled:cursor-not-allowed ${
                  day?.leave ? 'bg-sky-50 hover:bg-sky-100' : 'bg-white hover:bg-[#FBF8F3]'
                } ${inMonth ? '' : 'opacity-45'}`}
              >
                <span className={`w-6 h-6 shrink-0 rounded-full text-xs font-bold flex items-center justify-center ${d === today ? 'bg-gray-900 text-white' : 'text-gray-900'}`}>{Number(d.slice(8))}</span>
                {!day && reachable && <Skeleton className="h-3 w-3/4" />}
                {day?.leave && <span className="text-[11px] font-bold text-sky-900 truncate">{LEAVE_LABELS[day.leave.label] ?? day.leave.label}</span>}
                {booked.slice(0, 2).map((s) => (
                  <span key={s.id} className={`text-[11px] font-semibold rounded border px-1 truncate shrink-0 ${BOOKED_STYLE[s.status] ?? BOOKED}`}>
                    <span className="max-sm:hidden">{clock(s.starts_at)} </span>
                    {s.patient.display_name}
                  </span>
                ))}
                {booked.length > 2 && <span className="text-[11px] text-gray-600 shrink-0">+{booked.length - 2} more</span>}
                {open && booked.length < 2 && <span className="text-[11px] rounded border px-1 truncate shrink-0 bg-emerald-100 border-emerald-300 text-emerald-900">{open}</span>}
              </button>
            );
          })}
        </div>
      ) : (
        <div ref={scroller} className="overflow-auto overscroll-contain h-[68dvh] min-h-[24rem] border border-gray-200 rounded-xl mt-2" aria-busy={loading}>
          <div className="grid" style={{ gridTemplateColumns: `3.25rem repeat(${dates.length}, minmax(0, 1fr))`, minWidth: view === 'week' ? '46rem' : undefined }}>
            <div className="sticky top-0 left-0 z-30 h-16 bg-[#FBF8F3] border-b border-gray-200" />
            {dates.map((d) => (
              <button
                key={d}
                type="button"
                onClick={() => openDay(d)}
                aria-label={`Open ${formatDay(d, { weekday: 'long', day: 'numeric', month: 'long' })}`}
                className="sticky top-0 z-20 h-16 bg-[#FBF8F3] border-b border-l border-gray-200 flex flex-col items-center justify-center"
              >
                <span className="text-xs font-semibold text-gray-500">{formatDay(d, { weekday: 'short' })}</span>
                <span className={`mt-0.5 min-w-8 h-8 px-1 rounded-full text-base font-black flex items-center justify-center ${d === today ? 'bg-gray-900 text-white' : 'text-gray-900'}`}>{Number(d.slice(8))}</span>
              </button>
            ))}
            <div className="sticky left-0 z-10 bg-white" style={{ height: 24 * HOUR }} aria-hidden="true">
              {Array.from({ length: 23 }, (_, i) => i + 1).map((h) => (
                <span key={h} className="absolute right-2 -translate-y-1/2 text-[11px] text-gray-500" style={{ top: y(h * 60) }}>
                  {toTime(h * 60)}
                </span>
              ))}
            </div>
            {dates.map((d) => (
              <DayColumn
                key={d}
                date={d}
                day={d >= min && d <= max ? days[d] : { date: d, source: 'weekly', leave: null, intervals: [], sessions: [] }}
                editable={d >= today && d <= max && !days[d]?.leave}
                nowAt={d === today ? nowMinutes : null}
                onRange={(r) => {
                  setNotice(null);
                  setRange(r);
                }}
                onSession={setSession}
              />
            ))}
          </div>
        </div>
      )}

      <ul className="flex flex-wrap gap-x-4 gap-y-1.5 mt-3" aria-label="What the colours mean">
        {LEGEND.map(([name, style]) => (
          <li key={name} className="flex items-center gap-1.5 text-xs text-gray-700">
            <span className={`w-3.5 h-3.5 rounded border ${style}`} aria-hidden="true" /> {name}
          </li>
        ))}
      </ul>

      {range && <SlotSheet key={`${range.date}-${range.start}`} range={range} day={days[range.date]} today={today} max={max} onClose={() => setRange(null)} onSaved={saved} />}
      {dialog === 'leave' && (
        <LeaveSheet
          today={today}
          onClose={() => setDialog(null)}
          onSaved={saved}
          onRemoved={() => load(true)}
        />
      )}
      {dialog === 'pattern' && <PatternSheet week={week} today={today} onClose={() => setDialog(null)} onSaved={saved} />}
      <Sheet open={!!session} onClose={() => setSession(null)} labelledBy="session-title">
        {session && (
          <div className="p-6 sm:p-8">
            <h2 id="session-title" className="text-2xl font-black text-gray-900 mb-1 pr-8">
              {session.patient.display_name}
            </h2>
            <p className="text-gray-700">
              {formatDay(new Intl.DateTimeFormat('en-CA', { timeZone: zone }).format(new Date(session.starts_at)), { weekday: 'long', day: 'numeric', month: 'long' })}, {clock(session.starts_at)}–
              {clock(session.ends_at)}
            </p>
            <p className="text-sm font-semibold text-indigo-800 mt-1">{STATUS_LABEL[session.status] ?? session.status}</p>
            {linked?.status === 'confirmed' && (
              <div className="mt-5">
                <JoinButton session={linked} big />
              </div>
            )}
            <p className="text-sm text-gray-500 mt-5">Confirm, move or cancel sessions in Schedule, under Requests and Upcoming.</p>
          </div>
        )}
      </Sheet>
    </section>
  );
};

export default TherapistCalendar;
