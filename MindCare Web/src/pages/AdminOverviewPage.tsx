// ============================================================
// MindCare — Admin Console: Overview
// Everything comes from GET /accounts/admin/overview/ (counts
// only, no names or health data).
// ============================================================

import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Bar, BarChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { AlertTriangle, ArrowRight } from 'lucide-react';
import AdminLayout from '../components/admin/AdminLayout';
import { ErrorPanel, LoadingPanel, relativeTime } from '../components/therapist/ApiStates';
import { ADMIN_ROUTES } from '../constants/adminConsole';
import { getAdminOverview, type AdminOverview } from '../services/admin.service';

const card = 'bg-white rounded-2xl shadow-sm border border-gray-100';
const eyebrow = 'text-[11px] font-semibold tracking-widest text-gray-500 uppercase';

const weekLabel = (iso: string) => new Date(`${iso}T00:00:00`).toLocaleDateString('en-GB', { day: 'numeric', month: 'short' });
const capitalize = (s: string) => s.charAt(0).toUpperCase() + s.slice(1);

const Stat: React.FC<{ label: string; value: number; meta: string; to: string }> = ({ label, value, meta, to }) => (
  <Link to={to} className={`${card} p-5 block hover:border-gray-300`}>
    <p className={`${eyebrow} mb-2`}>{label}</p>
    <p className="text-3xl font-black text-gray-900">{value.toLocaleString()}</p>
    <p className="text-xs text-gray-500 mt-1">{meta}</p>
  </Link>
);

const AdminOverviewPage: React.FC = () => {
  const [data, setData] = useState<AdminOverview | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setError(null);
    const res = await getAdminOverview();
    if (res.data) setData(res.data);
    else setError(res.error ?? 'Couldn’t load the overview.');
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const today = new Date().toLocaleDateString('en-US', { weekday: 'long', month: 'long', day: 'numeric' });
  const sos = data?.open_sos_count ?? 0;
  const waiting = data ? data.pending_approvals.psychologist + data.pending_approvals.ngo : 0;
  const statuses = Object.entries(data?.relationships ?? {});

  return (
    <AdminLayout breadcrumb={['Operations', 'Overview']}>
      <p className="text-xs font-semibold tracking-widest text-gray-500 uppercase mb-2">{today}</p>
      <h1 className="text-4xl font-black text-gray-900 mb-6">
        Platform <span className="italic font-serif font-normal">today.</span>
      </h1>

      {error ? (
        <ErrorPanel message={error} onRetry={load} />
      ) : !data ? (
        <LoadingPanel label="Loading the overview…" />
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

          <div className="grid grid-cols-1 xl:grid-cols-3 gap-6 mb-6">
            <div className={`xl:col-span-2 ${card} p-6`}>
              <p className={`${eyebrow} mb-1`}>Sign-ups · last 12 weeks</p>
              <h2 className="text-xl font-bold text-gray-900 mb-4">New accounts per week</h2>
              {data.weekly_signups.length === 0 ? (
                <p className="text-sm text-gray-500">No sign-ups yet.</p>
              ) : (
                <>
                  <div style={{ height: 220 }}>
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={data.weekly_signups.map((w) => ({ ...w, label: weekLabel(w.week_start) }))} margin={{ top: 4, right: 4, bottom: 0, left: 0 }}>
                        <XAxis dataKey="label" tickLine={false} axisLine={false} tick={{ fontSize: 11, fill: '#9ca3af' }} />
                        <YAxis allowDecimals={false} width={28} tickLine={false} axisLine={false} tick={{ fontSize: 11, fill: '#9ca3af' }} />
                        <Tooltip contentStyle={{ borderRadius: 8, border: '1px solid #e5e7eb', fontSize: 12 }} />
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
            </div>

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
          </div>

          <div className={`${card} p-6`}>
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
        </>
      )}
    </AdminLayout>
  );
};

export default AdminOverviewPage;
