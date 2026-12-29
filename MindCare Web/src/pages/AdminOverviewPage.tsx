// ============================================================
// MindCare — Admin Console: Overview
// One call (GET /dashboard/admin-overview/) for the counts, queue
// preview and moderation; another chart range asks for its counts
// only. Panels with no endpoint say "Not available yet".
// ============================================================

import React, { useCallback, useEffect, useRef, useState } from 'react';
import Panels from '../components/common/Panels';
import { Link } from 'react-router-dom';
import { Area, AreaChart, Bar, BarChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { AlertTriangle, ArrowRight, Bell as BellIcon, Download } from 'lucide-react';
import AdminLayout from '../components/admin/AdminLayout';
import Avatar from '../components/common/Avatar';
import { ErrorPanel, LoadingPanel, relativeTime } from '../components/therapist/ApiStates';
import { Skeleton, SkeletonBox, SkeletonRows, SkeletonStats } from '../components/common/Skeleton';
import { ADMIN_ROUTES } from '../constants/adminConsole';
import { getAdminDashboard, getAdminOverview, type AdminOverview, type Count, totalCount } from '../services/admin.service';
import { listSosAlerts, type SosAlert } from '../services/sos.service';

const card = 'bg-white rounded-2xl shadow-sm border border-gray-100';
const eyebrow = 'text-[11px] font-semibold tracking-widest text-gray-500 uppercase';

const weekLabel = (iso: string) => new Date(`${iso}T00:00:00`).toLocaleDateString('en-GB', { day: 'numeric', month: 'short' });
const capitalize = (s: string) => s.charAt(0).toUpperCase() + s.slice(1);

const Stat: React.FC<{ label: string; value: Count; meta: string; to: string }> = ({ label, value, meta, to }) => (
  <Link to={to} className={`${card} p-5 block hover:border-gray-300`}>
    <p className={`${eyebrow} mb-2`}>{label}</p>
    <p className="text-3xl font-black text-gray-900">{value.toLocaleString()}</p>
    <p className="text-xs text-gray-500 mt-1">{meta}</p>
  </Link>
);

/** Headline stat card with a sparkline; `value` undefined means there is no number to show. */
const TrendStat: React.FC<{ label: string; value?: number | string; meta: string; trend?: number[]; color?: string }> = ({
  label,
  value,
  meta,
  trend,
  color = '#1a1a1a',
}) => (
  <div className={`${card} p-5`}>
    <p className={`${eyebrow} mb-2`}>{label}</p>
    <p className="text-2xl font-black text-gray-900 mb-0.5">{value?.toLocaleString() ?? '—'}</p>
    <p className="text-xs text-gray-500 mb-2">{meta}</p>
    <div style={{ height: 32 }}>
      {trend && trend.length > 1 && (
        <ResponsiveContainer width="100%" height="100%">
          <AreaChart data={trend.map((v, i) => ({ i, v }))} margin={{ top: 2, right: 0, bottom: 0, left: 0 }}>
            <Area type="monotone" dataKey="v" stroke={color} strokeWidth={1.5} fill={color} fillOpacity={0.12} isAnimationActive={false} />
          </AreaChart>
        </ResponsiveContainer>
      )}
    </div>
  </div>
);

/** Chart height for a count: a hidden one draws nothing (hovering still says "<5"). */
const bar = (c: Count) => (typeof c === 'number' ? c : 0);
const barLabel = (value: unknown, _: unknown, item: { dataKey?: unknown; payload?: { raw?: Record<string, Count> } }) =>
  item.payload?.raw?.[String(item.dataKey)] ?? (value as number);

const DAY = 86_400_000;

/** Alerts raised in the last 30 days (the list is newest first). null = couldn't load. */
async function recentSos(): Promise<SosAlert[] | null> {
  const since = Date.now() - 30 * DAY;
  const rows: SosAlert[] = [];
  for (let page = 1; page <= 20; page++) {
    const res = await listSosAlerts('', page);
    if (!res.data) return null;
    const recent = res.data.results.filter((a) => Date.parse(a.created_at) >= since);
    rows.push(...recent);
    if (!res.data.next || recent.length < res.data.results.length) break;
  }
  return rows;
}

interface QueueRow {
  id: number;
  name: string;
  meta: string;
  createdAt: string;
  color: string;
}

const initialsOf = (name: string) =>
  name
    .replace(/^dr\.?\s+/i, '')
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((w) => w[0].toUpperCase())
    .join('') || '?';

type GrowthRange = '90d' | '1y' | 'All';
const RANGE_WEEKS = { '90d': 12, '1y': 52 } as const;

const AdminOverviewPage: React.FC = () => {
  const [data, setData] = useState<AdminOverview | null>(null);
  const [error, setError] = useState<string | null>(null);
  // undefined = loading, null = couldn't load
  const [queue, setQueue] = useState<QueueRow[] | null | undefined>(undefined);
  const [alerts, setAlerts] = useState<SosAlert[] | null | undefined>(undefined);
  const [openCases, setOpenCases] = useState<number | null | undefined>(undefined);

  const [range, setRange] = useState<'90d' | '1y'>('90d');
  const [days, setDays] = useState<7 | 30 | 90>(30);

  // A range change keeps the old figures on screen until the new ones arrive.
  const wanted = useRef('');
  const load = useCallback(async () => {
    const key = `${days}/${range}`;
    wanted.current = key;
    setError(null);
    let next: AdminOverview | null;
    let problem: string | null;
    if (days === 30 && range === '90d') {
      const res = await getAdminDashboard(); // always answers for this range
      next = res.data?.overview ?? null;
      problem = res.error;
      setQueue(
        res.data?.pending_applications.map((x) => ({
          id: x.id,
          name: x.organization_name || x.full_name,
          meta: x.role === 'ngo' ? 'NGO application' : 'Psychologist application',
          createdAt: x.submitted_at,
          color: x.role === 'ngo' ? 'bg-emerald-700' : 'bg-blue-950',
        })) ?? null
      );
      setOpenCases(res.data?.open_content_cases ?? null);
    } else {
      const res = await getAdminOverview({ days, weeks: RANGE_WEEKS[range] });
      next = res.data;
      problem = res.error;
    }
    if (wanted.current !== key) return; // the range changed meanwhile
    if (next) setData(next);
    else setError(problem ?? 'Couldn’t load the overview.');
  }, [days, range]);

  useEffect(() => {
    load();
  }, [load]);

  useEffect(() => {
    recentSos().then(setAlerts);
  }, []);

  const today = new Date().toLocaleDateString('en-US', { weekday: 'long', month: 'long', day: 'numeric' });
  const sos = data?.open_sos_count ?? 0;
  const waiting = data ? data.pending_approvals.psychologist + data.pending_approvals.ngo : 0;
  const statuses = Object.entries(data?.relationships ?? {});
  const sessions = data?.sessions_per_day ?? [];
  const sessions7 = totalCount(sessions.slice(-7).map((d) => d.sessions));
  const weeks = data?.weekly_signups ?? [];
  const casesLabel = openCases ?? '—';
  const last24h = (alerts ?? []).filter((a) => Date.parse(a.created_at) >= Date.now() - DAY);
  const followUps = last24h.filter((a) => a.followed_up_at);
  const avgFollowUp = followUps.length
    ? Math.round(followUps.reduce((t, a) => t + Date.parse(a.followed_up_at as string) - Date.parse(a.created_at), 0) / followUps.length / 60_000)
    : null;
  const cardNote = (v: unknown) => (v === undefined ? 'Loading…' : 'Couldn’t load.');

  return (
    <AdminLayout
      breadcrumb={['Operations', 'Overview']}
      headerAction={
        <div className="flex gap-2 shrink-0">
          <button
            type="button"
            disabled
            title="Not available yet"
            className="inline-flex items-center gap-2 border border-gray-200 bg-white text-gray-700 text-sm font-semibold px-4 py-2.5 rounded-xl disabled:opacity-40 disabled:cursor-not-allowed"
          >
            <Download size={15} aria-hidden="true" /> Weekly report
          </button>
          <Link
            to={ADMIN_ROUTES.SAFETY}
            className="inline-flex items-center gap-2 bg-gray-900 text-white text-sm font-semibold px-4 py-2.5 rounded-xl hover:bg-gray-800 transition-colors"
          >
            <BellIcon size={15} aria-hidden="true" /> View all alerts
          </Link>
        </div>
      }
    >
      <p className="text-xs font-semibold tracking-widest text-gray-500 uppercase mb-2">{today}</p>
      <h1 className="text-4xl font-black text-gray-900 mb-2">
        Platform <span className="italic font-serif font-normal">today.</span>
      </h1>
      <p className="text-gray-600 mb-8">
        {data
          ? `${data.pending_approvals.psychologist} therapist credentials waiting · ${casesLabel} moderation items · ${sos} active SOS.`
          : ' '}
      </p>

      {error ? (
        <ErrorPanel message={error} onRetry={load} />
      ) : !data ? (
        <LoadingPanel label="Loading the overview…">
          <Skeleton className="h-16 w-full rounded-2xl mb-6" />
          <SkeletonStats className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4 mb-4" />
          <SkeletonStats n={5} className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-5 gap-4 mb-6" />
          <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
            <SkeletonBox className="xl:col-span-2">
              <Skeleton className="h-56 w-full rounded-xl" />
            </SkeletonBox>
            <SkeletonBox>
              <SkeletonRows bare rows={4} avatar />
            </SkeletonBox>
          </div>
        </LoadingPanel>
      ) : (
        <>
          <Link
            to={ADMIN_ROUTES.SAFETY}
            className={`flex items-center justify-between gap-3 rounded-2xl border p-5 mb-6 ${
              sos ? 'bg-red-50 border-red-200 text-red-800' : 'bg-white border-gray-100 text-gray-700'
            }`}
          >
            <span className="flex items-center gap-3 font-semibold">
              <AlertTriangle size={18} aria-hidden="true" />
              {sos ? `${sos} SOS alert${sos === 1 ? '' : 's'} open` : 'No open SOS alerts'}
            </span>
            <span className="flex items-center gap-1 text-sm">
              Safety <ArrowRight size={14} aria-hidden="true" />
            </span>
          </Link>

          <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4 mb-4">
            <TrendStat
              label="Active users"
              value={totalCount([data.users.patient.active, data.users.psychologist.active, data.users.ngo.active])}
              meta="active accounts · line: weekly sign-ups"
              trend={weeks.map((w) => bar(w.patient) + bar(w.psychologist) + bar(w.ngo))}
              color="#15803d"
            />
            <TrendStat
              label="Therapists"
              value={data.users.psychologist.total}
              meta={`${data.pending_approvals.psychologist} verifying`}
              trend={weeks.map((w) => bar(w.psychologist))}
            />
            <TrendStat label="Sessions · 7d" value={sessions7} meta="booked (confirmed, done or missed)" trend={sessions.map((d) => bar(d.sessions))} />
            <TrendStat
              label="SOS · 30d"
              value={alerts?.length}
              meta={alerts ? `${sos} open now` : cardNote(alerts)}
              color="#dc2626"
            />
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-5 gap-4 mb-6">
            <Stat label="Patients" value={data.users.patient.total} meta={`${data.users.patient.active} active`} to={`${ADMIN_ROUTES.USERS}?role=patient`} />
            <Stat label="Psychologists" value={data.users.psychologist.total} meta={`${data.users.psychologist.active} active`} to={ADMIN_ROUTES.THERAPISTS} />
            <Stat label="NGOs" value={data.users.ngo.total} meta={`${data.users.ngo.active} active`} to={ADMIN_ROUTES.NGO_PARTNERS} />
            <Stat
              label="Waiting for approval"
              value={waiting}
              meta={`${data.pending_approvals.psychologist} psychologists · ${data.pending_approvals.ngo} NGOs`}
              to={ADMIN_ROUTES.VERIFICATIONS}
            />
            <Stat label="Open reports" value={data.open_reports} meta="user complaints" to={`${ADMIN_ROUTES.MODERATION}?tab=reports`} />
          </div>

          <Panels className="grid grid-cols-1 xl:grid-cols-3 gap-6 mb-6">
            <div className={`xl:col-span-2 ${card} p-6`}>
              <div className="flex items-center justify-between mb-1">
                <p className={eyebrow}>Growth · {range === '1y' ? '1 year' : '90 days'}</p>
                <div className="flex gap-1">
                  {(['90d', '1y', 'All'] as GrowthRange[]).map((r) => (
                    <button
                      key={r}
                      type="button"
                      disabled={r === 'All'}
                      title={r === 'All' ? 'Not available yet' : undefined}
                      onClick={() => r !== 'All' && setRange(r)}
                      className={`text-xs font-semibold px-3 py-1.5 rounded-full ${
                        range === r ? 'bg-gray-900 text-white' : 'bg-gray-100 text-gray-600 disabled:opacity-40 disabled:cursor-not-allowed'
                      }`}
                    >
                      {r}
                    </button>
                  ))}
                </div>
              </div>
              <h2 className="text-xl font-bold text-gray-900 mb-1">Users, sessions, retention</h2>
              <p className="text-xs text-gray-500 mb-4">New accounts per week, last {RANGE_WEEKS[range]} weeks</p>
              {data.weekly_signups.length === 0 ? (
                <p className="text-sm text-gray-500">No sign-ups yet.</p>
              ) : (
                <>
                  <div style={{ height: 220 }}>
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={data.weekly_signups.map((w) => ({
                        label: weekLabel(w.week_start),
                        patient: bar(w.patient),
                        psychologist: bar(w.psychologist),
                        ngo: bar(w.ngo),
                        raw: w,
                      }))} margin={{ top: 4, right: 4, bottom: 0, left: 0 }}>
                        <XAxis dataKey="label" tickLine={false} axisLine={false} tick={{ fontSize: 11, fill: '#9ca3af' }} />
                        <YAxis allowDecimals={false} width={28} tickLine={false} axisLine={false} tick={{ fontSize: 11, fill: '#9ca3af' }} />
                        <Tooltip formatter={barLabel} contentStyle={{ borderRadius: 8, border: '1px solid #e5e7eb', fontSize: 12 }} />
                        <Bar dataKey="patient" stackId="s" fill="#166534" name="Patients" maxBarSize={32} isAnimationActive={false} />
                        <Bar dataKey="psychologist" stackId="s" fill="#f97316" name="Psychologists" maxBarSize={32} isAnimationActive={false} />
                        <Bar dataKey="ngo" stackId="s" fill="#7c3aed" name="NGOs" maxBarSize={32} isAnimationActive={false} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                  <div className="flex flex-wrap gap-4 mt-3 text-xs text-gray-500">
                    <span className="flex items-center gap-1.5"><span className="w-3 h-3 rounded-sm bg-[#166534]" /> Patients</span>
                    <span className="flex items-center gap-1.5"><span className="w-3 h-3 rounded-sm bg-[#f97316]" /> Psychologists</span>
                    <span className="flex items-center gap-1.5"><span className="w-3 h-3 rounded-sm bg-[#7c3aed]" /> NGOs</span>
                  </div>
                </>
              )}
              <div className="flex items-center justify-between gap-3 mt-6 mb-2">
                <p className={eyebrow}>Sessions per day · last {days} days</p>
                <div className="flex gap-1">
                  {([7, 30, 90] as const).map((d) => (
                    <button
                      key={d}
                      type="button"
                      onClick={() => setDays(d)}
                      aria-pressed={days === d}
                      className={`text-xs font-semibold px-3 py-1.5 rounded-full ${days === d ? 'bg-gray-900 text-white' : 'bg-gray-100 text-gray-600 hover:bg-gray-200'}`}
                    >
                      {d}d
                    </button>
                  ))}
                </div>
              </div>
              <div style={{ height: 120 }}>
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={sessions.map((d) => ({ label: weekLabel(d.date), sessions: bar(d.sessions), raw: d }))} margin={{ top: 4, right: 4, bottom: 0, left: 0 }}>
                    <XAxis dataKey="label" tickLine={false} axisLine={false} minTickGap={24} tick={{ fontSize: 11, fill: '#9ca3af' }} />
                    <YAxis allowDecimals={false} width={28} tickLine={false} axisLine={false} tick={{ fontSize: 11, fill: '#9ca3af' }} />
                    <Tooltip formatter={barLabel} contentStyle={{ borderRadius: 8, border: '1px solid #e5e7eb', fontSize: 12 }} />
                    <Bar dataKey="sessions" fill="#f97316" name="Sessions" maxBarSize={24} isAnimationActive={false} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
              <p className="text-xs text-gray-400 mt-2">Counts of 1 to 4 are hidden as “&lt;5”: no bar is drawn. Totals leave them out: “+” marks such a total, “—” means every count in it was hidden.</p>
              <p className="text-sm text-gray-700 text-right mt-3">
                Retention W4: <span className="font-bold text-gray-900">—</span> <span className="text-xs text-gray-400">Not available yet</span>
              </p>
            </div>

            <div className={`${card} p-6`}>
              <div className="flex items-center justify-between mb-1">
                <p className="text-xs font-semibold tracking-widest text-orange-600 uppercase">Needs you</p>
                <span className="text-xs font-semibold text-orange-700 bg-orange-100 px-2.5 py-1 rounded-full">{waiting} waiting</span>
              </div>
              <h3 className="text-lg font-bold text-gray-900 mb-4">Verification queue</h3>
              {!queue ? (
                <p className="text-sm text-gray-500">{cardNote(queue)}</p>
              ) : queue.length === 0 ? (
                <p className="text-sm text-gray-500">Nothing waiting.</p>
              ) : (
                <ul className="divide-y divide-gray-100">
                  {queue.map((item) => (
                    <li key={item.id} className="py-3 flex items-center gap-3">
                      <Avatar initials={initialsOf(item.name)} color={item.color} size="sm" />
                      <div className="flex-1 min-w-0">
                        <p className="font-bold text-gray-900 text-sm truncate">{item.name}</p>
                        <p className="text-xs text-gray-500 truncate">{item.meta}</p>
                      </div>
                      <div className="text-right shrink-0">
                        <span className="text-xs font-semibold px-2.5 py-1 rounded-full bg-gray-100 text-gray-700">Review</span>
                        <p className="text-[11px] text-gray-400 mt-1">{relativeTime(item.createdAt)}</p>
                      </div>
                    </li>
                  ))}
                </ul>
              )}
              <Link to={ADMIN_ROUTES.VERIFICATIONS} className="text-sm text-gray-500 hover:text-gray-900 mt-4 flex items-center gap-1">
                Open queue <ArrowRight size={13} aria-hidden="true" />
              </Link>
            </div>
          </Panels>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 mb-6">
            <Link to={ADMIN_ROUTES.SAFETY} className={`${card} p-6 block hover:border-gray-300`}>
              <p className={`${eyebrow} mb-1`}>Safety · Live</p>
              <h3 className="text-lg font-bold text-gray-900 mb-3">Last 24h</h3>
              <p className="text-sm text-gray-600">
                {!alerts
                  ? cardNote(alerts)
                  : `${last24h.length} SOS raised · ${last24h.filter((a) => a.status === 'closed').length} closed${
                      avgFollowUp === null ? '' : ` · avg ${avgFollowUp} min to follow-up`
                    }`}
              </p>
            </Link>
            <Link to={ADMIN_ROUTES.MODERATION} className={`${card} p-6 block hover:border-gray-300`}>
              <p className={`${eyebrow} mb-1`}>Moderation queue</p>
              <h3 className="text-lg font-bold text-gray-900 mb-3">{casesLabel} items open</h3>
              <p className="text-sm text-gray-600">
                {openCases == null ? cardNote(openCases) : 'Reported posts, comments, activities and communities.'}
              </p>
            </Link>
            <div className={`${card} p-6`}>
              <p className={`${eyebrow} mb-1`}>Community · Top circles</p>
              <h3 className="text-lg font-bold text-gray-900 mb-3">Biggest open circles</h3>
              {data.top_communities.length === 0 ? (
                <p className="text-sm text-gray-500">No open circles yet.</p>
              ) : (
                <ul className="space-y-1.5">
                  {data.top_communities.map((c) => (
                    <li key={c.id} className="flex items-center justify-between gap-3 text-sm">
                      <span className="text-gray-700 truncate">{c.name}</span>
                      <span className="text-gray-500 shrink-0">
                        {c.members} {c.members === 1 ? 'member' : 'members'}
                      </span>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>

          <Panels className="grid grid-cols-1 xl:grid-cols-3 gap-6">
            <div className={`${card} p-6`}>
              <p className={`${eyebrow} mb-1`}>Care relationships</p>
              <h2 className="text-lg font-bold text-gray-900 mb-4">By status</h2>
              {statuses.length === 0 ? (
                <p className="text-sm text-gray-500">None yet.</p>
              ) : (
                <ul className="divide-y divide-gray-100">
                  {statuses.map(([status, count]) => (
                    <li key={status} className="py-2.5 flex items-center justify-between text-sm">
                      <span className="text-gray-700">{capitalize(status)}</span>
                      <span className="font-bold text-gray-900">{count}</span>
                    </li>
                  ))}
                </ul>
              )}
            </div>

          <div className={`xl:col-span-2 ${card} p-6`}>
            <p className={`${eyebrow} mb-1`}>Last 30 days</p>
            <h2 className="text-lg font-bold text-gray-900 mb-3">Accounts deactivated or rejected</h2>
            {data.recent_account_actions.length === 0 ? (
              <p className="text-sm text-gray-500">None.</p>
            ) : (
              <ul className="divide-y divide-gray-100">
                {data.recent_account_actions.map((a) => (
                  <li key={`${a.id}-${a.action}-${a.at}`} className="py-2.5 flex flex-wrap items-center justify-between gap-2 text-sm">
                    <span className="text-gray-900 font-semibold">
                      {a.display_name} <span className="font-normal text-gray-500">· {a.role}</span>
                    </span>
                    <span className="text-gray-500">
                      {capitalize(a.action)} {relativeTime(a.at)}
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </div>
          </Panels>
        </>
      )}
    </AdminLayout>
  );
};

export default AdminOverviewPage;
