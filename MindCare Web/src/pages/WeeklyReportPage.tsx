// ============================================================
// MindCare — Therapist Console: patient report (module 6.14)
// /therapist/reports/:patientId (patientId = relationship id).
// Week / month (with previous / next) or a custom range of at most
// 183 days. Sessions, note progress + risk, mood, care-plan adherence,
// SOS, comparison with the previous period and the backend's key
// indicators. Print / Save as PDF uses the browser.
// ============================================================

import React, { useCallback, useEffect, useState } from 'react';
import Panels from '../components/common/Panels';
import { Link, useParams } from 'react-router-dom';
import { ArrowDown, ArrowLeft, ArrowRight, ArrowUp, ChevronLeft, ChevronRight, Printer } from 'lucide-react';
import { Bar, BarChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import TherapistLayout from '../components/therapist/TherapistLayout';
import { ErrorPanel, LoadingPanel } from '../components/therapist/ApiStates';
import { Skeleton, SkeletonBox, SkeletonStats } from '../components/common/Skeleton';
import { CONSOLE_ROUTES } from '../constants/therapistConsole';
import { flattenFieldErrors } from '../services/api.service';
import { getReport, type Change, type PatientReport, type Point, type ReportPeriod } from '../services/report.service';

const MAX_CUSTOM_DAYS = 183;
const card = 'bg-white rounded-2xl shadow-sm border border-gray-100 p-6 break-inside-avoid';
const input = 'rounded-xl border border-gray-200 bg-white px-3 py-2 text-sm text-gray-900 focus:outline-none focus:ring-2 focus:ring-gray-900';

/** "YYYY-MM-DD" helpers, in UTC so a day never shifts with the viewer's time zone. */
const toDate = (d: string) => new Date(`${d}T00:00:00Z`);
const iso = (d: Date) => d.toISOString().slice(0, 10);
const addDays = (d: string, n: number) => iso(new Date(toDate(d).getTime() + n * 86_400_000));
const addMonths = (d: string, n: number) => {
  const x = toDate(d);
  return iso(new Date(Date.UTC(x.getUTCFullYear(), x.getUTCMonth() + n, 1)));
};
const daysBetween = (a: string, b: string) => Math.round((toDate(b).getTime() - toDate(a).getTime()) / 86_400_000) + 1;
const day = (d: string) => toDate(d).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' });
const short = (d: string) => toDate(d).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', timeZone: 'UTC' });
const pct = (v: number | null) => (v == null ? '—' : `${v}%`);
const num = (v: number | null | undefined, digits = 1) => (v == null ? '—' : String(Math.round(v * 10 ** digits) / 10 ** digits));

/** Client check, same messages as the backend (it still checks). */
function customError(start: string, end: string): string | null {
  if (!start || !end) return 'Choose a start and an end date for a custom period.';
  if (end < start) return 'The end date can’t be before the start date.';
  if (daysBetween(start, end) > MAX_CUSTOM_DAYS) return `A custom period can be at most ${MAX_CUSTOM_DAYS} days.`;
  return null;
}

const Stat: React.FC<{ label: string; value: React.ReactNode }> = ({ label, value }) => (
  <div className="rounded-xl bg-gray-50 p-4">
    <dt className="text-xs text-gray-500">{label}</dt>
    <dd className="text-xl font-black text-gray-900 mt-1">{value}</dd>
  </div>
);

const Section: React.FC<{ title: string; children: React.ReactNode }> = ({ title, children }) => (
  <section className={card} aria-label={title}>
    <h2 className="font-bold text-gray-900 mb-4">{title}</h2>
    {children}
  </section>
);

/** Line chart; null values are gaps, not zeros. */
const SeriesChart: React.FC<{ data: Point[]; label: string; domain?: [number, number]; unit?: string }> = ({ data, label, domain, unit = '' }) => {
  const rows = data.map((p) => ({ date: short(p.date), value: p.value }));
  if (!rows.some((r) => r.value != null)) return <p className="text-sm text-gray-500">No data in this period.</p>;
  return (
    <div className="h-48 mt-4" role="img" aria-label={`${label}: ${rows.filter((r) => r.value != null).map((r) => `${r.date} ${r.value}${unit}`).join(', ')}`}>
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={rows} margin={{ top: 8, right: 8, bottom: 0, left: -24 }}>
          <CartesianGrid stroke="#f0f0f0" vertical={false} />
          <XAxis dataKey="date" tick={{ fontSize: 11 }} />
          <YAxis domain={domain ?? ['auto', 'auto']} tick={{ fontSize: 11 }} />
          <Tooltip formatter={(v) => [`${v}${unit}`, label]} />
          <Line type="monotone" dataKey="value" stroke="#111827" strokeWidth={2} dot={{ r: 3 }} connectNulls={false} isAnimationActive={false} />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
};

const COMPARISONS: { key: keyof PatientReport['comparison']; label: string; unit: string }[] = [
  { key: 'attendance_rate', label: 'Attendance', unit: '%' },
  { key: 'average_mood', label: 'Average mood (1–5)', unit: '' },
  { key: 'adherence', label: 'Care-plan adherence', unit: '%' },
  { key: 'average_progress_rating', label: 'Average progress (1–10)', unit: '' },
];

/** Change shown with an arrow, deliberately not coloured good / bad. */
const ChangeText: React.FC<{ c: Change; unit: string }> = ({ c, unit }) => {
  if (c.change == null) return <span className="text-xs text-gray-500">No earlier data to compare</span>;
  const Icon = c.change > 0 ? ArrowUp : ArrowDown;
  return (
    <span className="inline-flex items-center gap-1 text-xs text-gray-600">
      {c.change !== 0 && <Icon size={12} aria-hidden="true" />}
      {c.change > 0 ? '+' : ''}
      {num(c.change)}
      {unit} vs {num(c.previous)}
      {unit} before
    </span>
  );
};

const ReportBody: React.FC<{ r: PatientReport }> = ({ r }) => {
  const s = r.sessions;
  const n = r.therapy_notes;
  const m = r.mood;
  const cp = r.care_plan;
  const sessionRows = s.series.completed.map((p, i) => ({ date: short(p.date), completed: p.value, no_show: s.series.no_show[i]?.value ?? null }));

  return (
    <div className="space-y-6">
      {r.indicators.length > 0 && (
        <Section title="Key indicators">
          <ul className="list-disc pl-5 space-y-1 text-sm text-gray-800">
            {r.indicators.map((i) => (
              <li key={i.code}>{i.message}</li>
            ))}
          </ul>
        </Section>
      )}

      <Section title={r.previous_period ? `Compared with ${day(r.previous_period.start)} – ${day(r.previous_period.end)}` : 'Compared with the previous period'}>
        <dl className="grid gap-4 grid-cols-2 lg:grid-cols-4">
          {COMPARISONS.map(({ key, label, unit }) => (
            <div key={key} className="rounded-xl bg-gray-50 p-4">
              <dt className="text-xs text-gray-500">{label}</dt>
              <dd className="text-xl font-black text-gray-900 mt-1">
                {r.comparison[key].current == null ? '—' : `${num(r.comparison[key].current)}${unit}`}
              </dd>
              <dd className="mt-1">
                <ChangeText c={r.comparison[key]} unit={unit} />
              </dd>
            </div>
          ))}
        </dl>
      </Section>

      <Section title="Sessions">
        <dl className="grid gap-4 grid-cols-2 lg:grid-cols-4">
          <Stat label="Completed" value={s.completed} />
          <Stat label="No-shows" value={s.no_show} />
          <Stat label="Attendance" value={pct(s.attendance_rate)} />
          <Stat label="Minutes attended" value={s.minutes_attended} />
        </dl>
        <p className="text-xs text-gray-500 mt-3">
          Cancelled by the patient: {s.cancelled_by_patient.on_time} on time, {s.cancelled_by_patient.late} late · by you: {s.cancelled_by_psychologist} · when care
          ended: {s.cancelled_by_system} · expired: {s.expired}
          {s.next_confirmed_at && ` · next confirmed: ${new Date(s.next_confirmed_at).toLocaleString('en-GB', { dateStyle: 'medium', timeStyle: 'short' })}`}
        </p>
        {sessionRows.some((x) => x.completed || x.no_show) && (
          <div className="h-48 mt-4" role="img" aria-label={`Sessions: ${sessionRows.map((x) => `${x.date} ${x.completed ?? 0} completed, ${x.no_show ?? 0} no-show`).join('; ')}`}>
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={sessionRows} margin={{ top: 8, right: 8, bottom: 0, left: -24 }}>
                <CartesianGrid stroke="#f0f0f0" vertical={false} />
                <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="completed" name="Completed" fill="#111827" isAnimationActive={false} />
                <Bar dataKey="no_show" name="No-show" fill="#9ca3af" isAnimationActive={false} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        )}
      </Section>

      <Section title="Therapy notes: progress and risk">
        <dl className="grid gap-4 grid-cols-2 lg:grid-cols-4">
          <Stat label="Notes" value={n.count} />
          <Stat label="Average progress" value={num(n.progress.average)} />
          <Stat label="First → last rating" value={n.progress.first == null ? '—' : `${n.progress.first} → ${n.progress.last}`} />
          <Stat label="Risk first → latest" value={n.risk.first ? <span className="capitalize">{`${n.risk.first} → ${n.risk.latest}`}</span> : '—'} />
        </dl>
        <p className="text-xs text-gray-500 mt-3">
          Risk levels recorded: low {n.risk.counts.low ?? 0} · medium {n.risk.counts.medium ?? 0} · high {n.risk.counts.high ?? 0}
        </p>
        <SeriesChart data={n.series.progress_rating} label="Progress rating" domain={[1, 10]} />
      </Section>

      <Section title="Mood">
        <dl className="grid gap-4 grid-cols-2 lg:grid-cols-4">
          <Stat label="Check-ins" value={m.check_ins} />
          <Stat label="Days with a check-in" value={pct(m.days_with_check_in_percent)} />
          <Stat label="Average mood (1–5)" value={num(m.average_mood, 2)} />
          <Stat label="Longest streak" value={`${m.longest_streak} d`} />
        </dl>
        <p className="text-xs text-gray-500 mt-3">
          Mood 1–5: {(['1', '2', '3', '4', '5'] as const).map((k) => `${k}: ${m.distribution[k] ?? 0}`).join(' · ')}
          {m.top_tags.length > 0 && ` · Most used feelings: ${m.top_tags.map((t) => `${t.tag} (${t.count})`).join(', ')}`}
        </p>
        <SeriesChart data={m.series.average_mood} label="Average mood" domain={[1, 5]} />
      </Section>

      <Section title="Care plan">
        {!cp.has_plan ? (
          <p className="text-sm text-gray-500">No care plan yet.</p>
        ) : (
          <>
            <dl className="grid gap-4 grid-cols-2 lg:grid-cols-4">
              <Stat label="Adherence" value={pct(cp.adherence)} />
              <Stat label="Tasks done" value={cp.completions} />
              <Stat label="Average difficulty (1–5)" value={num(cp.average_difficulty)} />
              <Stat label="Goals achieved / dropped" value={`${cp.goals_achieved} / ${cp.goals_dropped}`} />
            </dl>
            <p className="text-xs text-gray-500 mt-3">{cp.completion_notes} completions with a note from the patient.</p>
            {cp.legacy_items_excluded > 0 && (
              <p className="text-xs text-gray-500 mt-1">{cp.legacy_items_excluded} items archived before 23 Nov 2026 aren’t included.</p>
            )}
            <SeriesChart data={cp.series.adherence} label="Adherence" domain={[0, 100]} unit="%" />
            <ul className="mt-4 space-y-3">
              {cp.goals.map((g) => (
                <li key={g.id} className="rounded-xl border border-gray-100 p-4">
                  <div className="flex justify-between gap-3">
                    <p className="font-semibold text-gray-900">
                      {g.title} <span className="text-xs font-normal text-gray-500 capitalize">· {g.status}</span>
                    </p>
                    <span className="text-sm font-bold text-gray-900">{pct(g.adherence)}</span>
                  </div>
                  <ul className="mt-2 space-y-1">
                    {g.tasks.map((t) => (
                      <li key={t.id} className="flex justify-between gap-3 text-sm text-gray-600">
                        <span>
                          {t.title}
                          {t.status === 'archived' && <span className="text-xs text-gray-400"> · archived</span>}
                        </span>
                        <span className="whitespace-nowrap">
                          {t.frequency === 'once' ? (t.done_in_period ? 'Done' : 'Not done') : t.adherence == null ? 'Not scheduled' : `${t.adherence}%`} · {t.completions}×
                        </span>
                      </li>
                    ))}
                  </ul>
                </li>
              ))}
            </ul>
          </>
        )}
      </Section>

      <Panels className="grid gap-6 md:grid-cols-2">
        <Section title="SOS alerts">
          <p className="text-2xl font-black text-gray-900">{r.sos.count}</p>
          {r.sos.alerts.length > 0 && (
            <ul className="mt-2 text-sm text-gray-600 space-y-0.5">
              {r.sos.alerts.map((a, i) => (
                <li key={i}>
                  {day(a.date)} · {a.status}
                </li>
              ))}
            </ul>
          )}
        </Section>
        <Section title="Sensors">
          <p className="text-sm text-gray-500">{r.sensors.available ? 'Wearable data is available.' : 'Wearable data isn’t available yet.'}</p>
        </Section>
      </Panels>

      <p className="text-xs text-gray-400">Generated {new Date(r.generated_at).toLocaleString('en-GB', { dateStyle: 'medium', timeStyle: 'short' })}. Every report is recorded in the access log.</p>
    </div>
  );
};

const WeeklyReportPage: React.FC = () => {
  const rel = Number(useParams().patientId);
  const [period, setPeriod] = useState<ReportPeriod>('week');
  const [start, setStart] = useState<string | undefined>(undefined);
  const [end, setEnd] = useState<string | undefined>(undefined);
  const [customStart, setCustomStart] = useState('');
  const [customEnd, setCustomEnd] = useState('');
  const [customErr, setCustomErr] = useState<string | null>(null);
  const [report, setReport] = useState<PatientReport | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setError(null);
    setReport(null);
    if (!Number.isInteger(rel) || rel <= 0) return setError('This person isn’t one of your current patients.');
    if (period === 'custom' && (!start || !end)) return;
    const res = await getReport(rel, period, start, end);
    if (res.data) return setReport(res.data);
    if (res.status === 400 && res.errorBody) return setError(Object.values(flattenFieldErrors(res.errorBody)).join(' '));
    setError(res.status === 404 ? 'This person isn’t one of your current patients.' : res.error ?? 'Couldn’t load the report.');
  }, [rel, period, start, end]);

  useEffect(() => {
    load();
  }, [load]);

  const switchPeriod = (p: ReportPeriod) => {
    setPeriod(p);
    setStart(undefined);
    setEnd(undefined);
    setCustomErr(null);
  };

  const step = (dir: 1 | -1) => {
    if (!report) return;
    setStart(period === 'week' ? addDays(report.period.start, 7 * dir) : addMonths(report.period.start, dir));
  };

  const showCustom = (e: React.FormEvent) => {
    e.preventDefault();
    const err = customError(customStart, customEnd);
    setCustomErr(err);
    if (!err) {
      setStart(customStart);
      setEnd(customEnd);
    }
  };

  const p = report?.period;

  return (
    <TherapistLayout breadcrumb={['Care', 'Reports']}>
      <Link to={CONSOLE_ROUTES.PATIENTS} className="print:hidden inline-flex items-center gap-1.5 text-sm text-gray-500 hover:text-gray-900 mb-4">
        <ArrowLeft size={14} aria-hidden="true" /> Patients
      </Link>
      <div className="flex flex-wrap items-start justify-between gap-4 mb-2">
        <h1 className="text-5xl font-black text-gray-900">
          {report ? report.patient.display_name : 'Patient'} <span className="italic font-serif font-normal">medical report.</span>
        </h1>
        <button
          type="button"
          onClick={() => window.print()}
          disabled={!report} title={!report ? 'Loading the report…' : undefined}
          className="print:hidden inline-flex items-center gap-2 bg-gray-900 text-white text-sm font-semibold px-4 py-2.5 rounded-xl hover:bg-gray-800 disabled:opacity-50"
        >
          <Printer size={15} aria-hidden="true" /> Print / Save as PDF
        </button>
      </div>
      {p && (
        <p className="text-gray-500 mb-6">
          {day(p.data_start)} – {day(p.data_end)} · {p.days} day{p.days === 1 ? '' : 's'} · patient’s time zone {p.timezone}
          {p.is_partial && ' · in progress'}
          {p.clipped_to_care_start && ` · starts when care began (${day(p.care_started_on)})`}
        </p>
      )}

      <div className="print:hidden flex flex-wrap items-center gap-3 mb-6">
        <div role="group" aria-label="Period" className="inline-flex rounded-xl border border-gray-200 bg-white p-1">
          {(['week', 'month', 'custom'] as const).map((v) => (
            <button
              key={v}
              type="button"
              onClick={() => switchPeriod(v)}
              aria-pressed={period === v}
              className={`text-sm font-semibold px-4 py-1.5 rounded-lg capitalize ${period === v ? 'bg-gray-900 text-white' : 'text-gray-600 hover:text-gray-900'}`}
            >
              {v}
            </button>
          ))}
        </div>
        {period !== 'custom' ? (
          <div className="inline-flex items-center gap-1">
            <button type="button" onClick={() => step(-1)} disabled={!report} title={!report ? 'Loading the report…' : undefined} aria-label={`Previous ${period}`} className="p-2 rounded-lg border border-gray-200 bg-white hover:border-gray-400 disabled:opacity-50">
              <ChevronLeft size={16} aria-hidden="true" />
            </button>
            <button
              type="button"
              onClick={() => step(1)}
              disabled={!report || report.period.is_partial} title={(!report || report.period.is_partial) ? !report ? 'Loading the report…' : 'This period isn’t over yet' : undefined}
              aria-label={`Next ${period}`}
              className="p-2 rounded-lg border border-gray-200 bg-white hover:border-gray-400 disabled:opacity-50"
            >
              <ChevronRight size={16} aria-hidden="true" />
            </button>
          </div>
        ) : (
          <form onSubmit={showCustom} noValidate className="flex flex-wrap items-center gap-2">
            <label className="text-sm text-gray-600 inline-flex items-center gap-2">
              From
              <input type="date" value={customStart} onChange={(e) => setCustomStart(e.target.value)} max={customEnd || undefined} className={input} />
            </label>
            <label className="text-sm text-gray-600 inline-flex items-center gap-2">
              to
              <input
                type="date"
                value={customEnd}
                onChange={(e) => setCustomEnd(e.target.value)}
                min={customStart || undefined}
                max={customStart ? addDays(customStart, MAX_CUSTOM_DAYS - 1) : undefined}
                className={input}
              />
            </label>
            <button type="submit" className="inline-flex items-center gap-1 text-sm font-semibold text-gray-700 border border-gray-200 bg-white px-4 py-2 rounded-xl hover:border-gray-400">
              Show <ArrowRight size={14} aria-hidden="true" />
            </button>
            {customErr && (
              <p role="alert" className="w-full text-xs text-red-600">
                {customErr}
              </p>
            )}
          </form>
        )}
      </div>

      {error ? (
        <ErrorPanel message={error} onRetry={load} />
      ) : period === 'custom' && !start ? (
        <div className={`${card} text-center text-gray-500`}>Choose a start and end date (at most {MAX_CUSTOM_DAYS} days).</div>
      ) : !report ? (
        <LoadingPanel label="Building the report…">
          <div className="space-y-6">
            {[0, 1, 2].map((i) => (
              <SkeletonBox key={i}>
                <SkeletonStats inner />
                {i > 0 && <Skeleton className="h-44 w-full rounded-xl mt-4" />}
              </SkeletonBox>
            ))}
          </div>
        </LoadingPanel>
      ) : (
        <ReportBody r={report} />
      )}
    </TherapistLayout>
  );
};

export default WeeklyReportPage;
