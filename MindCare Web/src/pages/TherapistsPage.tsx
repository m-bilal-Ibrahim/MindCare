// ============================================================
// MindCare — Admin Console: Therapists
// Psychologist directory from GET /accounts/admin/psychologists/
// (counts only, never which patients). Filters and pages are done
// by the backend; chip counts come from the overview.
// ============================================================

import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ChevronLeft, ChevronRight, Download, MoreHorizontal, Plus, Search } from 'lucide-react';
import AdminLayout from '../components/admin/AdminLayout';
import Avatar from '../components/common/Avatar';
import { ErrorPanel, LoadingPanel } from '../components/therapist/ApiStates';
import { SkeletonTable } from '../components/common/Skeleton';
import { ADMIN_ROUTES } from '../constants/adminConsole';
import {
  getAdminOverview,
  listAdminPsychologists,
  type AccountStatus,
  type AdminOverview,
  type AdminPsychologist,
  type Page,
} from '../services/admin.service';
import { MAX_LENGTHS, normalizeSingleLine } from '../utils/validation';
import { useDebounced } from '../hooks/useDebounced';
import { latest } from '../services/api.service';

const STATUS_TABS: { value: AccountStatus | ''; label: string }[] = [
  { value: '', label: 'All' },
  { value: 'active', label: 'Active' },
  { value: 'pending', label: 'Pending' },
  { value: 'rejected', label: 'Rejected' },
  { value: 'deactivated', label: 'Deactivated' },
];

const STATUS_STYLES: Record<AccountStatus, string> = {
  active: 'bg-emerald-100 text-emerald-700',
  pending: 'bg-amber-100 text-amber-700',
  rejected: 'bg-red-100 text-red-700',
  deactivated: 'bg-gray-200 text-gray-600',
};

const LAST_ACTIVE: Record<AdminPsychologist['last_active'], string> = {
  today: 'Today',
  this_week: 'This week',
  this_month: 'This month',
  over_a_month: 'Over a month ago',
  never: 'Never',
};

const statusOf = (t: AdminPsychologist): AccountStatus =>
  !t.is_active ? 'deactivated' : t.approval_status === 'approved' ? 'active' : t.approval_status;

const initialsOf = (name: string) =>
  name
    .replace(/^dr\.?\s+/i, '')
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((w) => w[0].toUpperCase())
    .join('') || '?';

const countries = new Intl.DisplayNames(['en'], { type: 'region' });
const placeOf = (t: AdminPsychologist) => [t.city, t.country && countries.of(t.country)].filter(Boolean).join(', ');

function downloadCsv(rows: AdminPsychologist[]) {
  // Quote every cell; a leading = + - @ would run as a formula in Excel.
  const cell = (v: string) => `"${(/^[=+\-@]/.test(v) ? `'${v}` : v).replace(/"/g, '""')}"`;
  const header = ['Name', 'Email', 'Specialties', 'Location', 'Years of experience', 'Patients', 'Open requests', 'Accepting', 'Last active', 'Status'];
  const lines = rows.map((t) =>
    [
      t.full_name,
      t.email,
      t.specializations.join('; '),
      placeOf(t),
      String(t.years_of_experience ?? ''),
      String(t.current_patient_count),
      String(t.pending_request_count),
      t.is_accepting_patients ? 'Yes' : 'No',
      LAST_ACTIVE[t.last_active] ?? t.last_active,
      statusOf(t),
    ]
      .map(cell)
      .join(',')
  );
  const blob = new Blob(['\uFEFF' + [header.map(cell).join(','), ...lines].join('\r\n')], { type: 'text/csv;charset=utf-8' });
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = `mindcare-therapists-${new Date().toISOString().slice(0, 10)}.csv`;
  a.click();
  URL.revokeObjectURL(a.href);
}

const StatCard: React.FC<{ label: string; value?: number | string; meta: string; tone?: string }> = ({ label, value, meta, tone }) => (
  <div className="bg-white rounded-2xl shadow-sm border border-gray-100 p-6">
    <p className="text-[11px] font-semibold tracking-widest text-gray-500 uppercase mb-2">{label}</p>
    <p className={`text-3xl font-black ${tone ?? 'text-gray-900'}`}>{value?.toLocaleString() ?? '—'}</p>
    <p className="text-xs text-gray-500 mt-1">{meta}</p>
  </div>
);

const TherapistsPage: React.FC = () => {
  const [status, setStatus] = useState<AccountStatus | ''>('');
  const [accepting, setAccepting] = useState<'' | 'true' | 'false'>('');
  const [search, setSearch] = useState('');
  const query = useDebounced(normalizeSingleLine(search));
  const [page, setPage] = useState(1);
  const [data, setData] = useState<Page<AdminPsychologist> | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [overview, setOverview] = useState<AdminOverview | null>(null);

  const load = useCallback(async () => {
    setError(null);
    const res = await latest('admin-psychologists', () =>
      listAdminPsychologists({
        status: status || undefined,
        accepting: accepting ? accepting === 'true' : undefined,
        search: query,
        page,
      })
    );
    if (res.data) setData(res.data);
    else setError(res.error ?? 'Couldn’t load psychologists.');
  }, [status, accepting, query, page]);

  useEffect(() => {
    load();
  }, [load]);

  useEffect(() => {
    getAdminOverview().then((res) => res.data && setOverview(res.data));
  }, []);

  const [exporting, setExporting] = useState(false);
  const [exportError, setExportError] = useState<string | null>(null);
  // Every row matching the current filters, one page at a time.
  const handleExport = async () => {
    setExporting(true);
    setExportError(null);
    const rows: AdminPsychologist[] = [];
    for (let n = 1; n <= 200; n++) {
      const res = await listAdminPsychologists({
        status: status || undefined,
        accepting: accepting ? accepting === 'true' : undefined,
        search: query,
        page: n,
      });
      if (!res.data) {
        setExportError(res.error ?? 'Couldn’t export psychologists.');
        setExporting(false);
        return;
      }
      rows.push(...res.data.results);
      if (!res.data.next) break;
    }
    downloadCsv(rows);
    setExporting(false);
  };

  const counts = overview?.users.psychologist;
  const countFor = (s: AccountStatus | '') => counts?.[s || 'total'];

  return (
    <AdminLayout
      breadcrumb={['Operations', 'Therapists']}
      headerAction={
        <div className="flex gap-2 shrink-0">
          <button
            type="button"
            onClick={handleExport}
            disabled={exporting} title={exporting ? 'Please wait…' : undefined}
            className="inline-flex items-center gap-2 border border-gray-200 bg-white text-gray-700 text-sm font-semibold px-4 py-2.5 rounded-xl hover:border-gray-400 transition-colors disabled:opacity-40"
          >
            <Download size={15} aria-hidden="true" /> {exporting ? 'Exporting…' : 'Export'}
          </button>
          <button
            type="button"
            disabled
            title="Not available yet"
            className="inline-flex items-center gap-2 bg-gray-900 text-white text-sm font-semibold px-4 py-2.5 rounded-xl disabled:opacity-40 disabled:cursor-not-allowed"
          >
            <Plus size={15} aria-hidden="true" /> Invite therapist
          </button>
        </div>
      }
    >
      <h1 className="text-5xl font-black text-gray-900 mb-2">
        The <span className="italic font-serif font-normal">people</span> doing the work.
      </h1>
      <p className="text-gray-500 mb-6">
        {counts
          ? `${counts.active} active · ${counts.pending} pending approval · ${counts.deactivated} deactivated`
          : 'Every psychologist account, by name.'}
      </p>

      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4 mb-6">
        <StatCard label="Active therapists" value={counts?.active} meta="active accounts" />
        <StatCard label="Avg patients / Tx" meta="Not available yet" />
        <StatCard label="Avg rating" meta="Not available yet" tone="text-amber-600" />
        <StatCard label="Avg compliance" meta="Not available yet" />
      </div>

      {exportError && (
        <p role="alert" className="text-sm text-red-700 bg-red-50 border border-red-200 rounded-xl px-4 py-3 mb-4">
          {exportError}
        </p>
      )}

      <div className="flex flex-wrap items-center gap-2 mb-4" role="tablist" aria-label="Account status">
        {STATUS_TABS.map((t) => (
          <button
            key={t.value || 'all'}
            type="button"
            role="tab"
            aria-selected={status === t.value}
            onClick={() => {
              setStatus(t.value);
              setPage(1);
            }}
            className={`text-sm font-semibold px-4 py-2 rounded-full transition-colors ${
              status === t.value ? 'bg-gray-900 text-white' : 'bg-white border border-gray-200 text-gray-700 hover:border-gray-400'
            }`}
          >
            {t.label}
            {countFor(t.value) !== undefined && ` · ${countFor(t.value)}`}
          </button>
        ))}
        {['Paused', 'Flagged'].map((label) => (
          <button
            key={label}
            type="button"
            disabled
            title="Not available yet"
            className="text-sm font-semibold px-4 py-2 rounded-full bg-white border border-gray-200 text-gray-700 disabled:opacity-40 disabled:cursor-not-allowed"
          >
            {label}
          </button>
        ))}
      </div>

      <div className="flex flex-wrap items-center gap-3 mb-6">
        <form
          role="search"
          onSubmit={(e) => {
            e.preventDefault();
          }}
          className="relative w-full sm:w-auto"
        >
          <Search size={15} aria-hidden="true" className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" />
          <input
            type="search"
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setPage(1);
            }}
            maxLength={MAX_LENGTHS.shortText}
            placeholder="Name or email…"
            aria-label="Search psychologists by name or email"
            className="w-full sm:w-64 rounded-xl border border-gray-200 bg-white pl-9 pr-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-gray-900"
          />
        </form>
        <label className="inline-flex items-center gap-2 text-sm text-gray-600">
          Accepting patients
          <select
            value={accepting}
            onChange={(e) => {
              setAccepting(e.target.value as '' | 'true' | 'false');
              setPage(1);
            }}
            className="rounded-xl border border-gray-200 bg-white px-3 py-2 text-sm text-gray-900 focus:outline-none focus:ring-2 focus:ring-gray-900"
          >
            <option value="">All</option>
            <option value="true">Yes</option>
            <option value="false">No</option>
          </select>
        </label>
      </div>

      {error ? (
        <ErrorPanel message={error} onRetry={load} />
      ) : !data ? (
        <LoadingPanel label="Loading psychologists…">
          <SkeletonTable cols={6} avatar />
        </LoadingPanel>
      ) : data.results.length === 0 ? (
        <div className="bg-white rounded-2xl shadow-sm border border-gray-100 p-12 text-center">
          <p className="text-gray-900 font-semibold">No psychologists match.</p>
          <p className="text-sm text-gray-500">Try another filter or search.</p>
        </div>
      ) : (
        <div className="bg-white rounded-2xl shadow-sm border border-gray-100">
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left text-xs font-semibold tracking-widest text-gray-500 uppercase border-b border-gray-100">
                  <th className="px-6 py-4">Therapist</th>
                  <th className="px-6 py-4">Specialty</th>
                  <th className="px-6 py-4">City</th>
                  <th className="px-6 py-4">Experience</th>
                  <th className="px-6 py-4">Patients</th>
                  <th className="px-6 py-4">Rating</th>
                  <th className="px-6 py-4">Compliance</th>
                  <th className="px-6 py-4">Accepting</th>
                  <th className="px-6 py-4">Last active</th>
                  <th className="px-6 py-4">Status</th>
                  <th className="px-6 py-4">
                    <span className="sr-only">Actions</span>
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-100">
                {data.results.map((t) => {
                  const st = statusOf(t);
                  return (
                    <tr key={t.id} className="hover:bg-gray-50/60">
                      <td className="px-6 py-4">
                        <div className="flex items-center gap-3">
                          <Avatar initials={initialsOf(t.full_name)} color="bg-blue-950" />
                          <div className="min-w-0">
                            <p className="font-bold text-gray-900">{t.full_name}</p>
                            <p className="text-xs text-gray-500">{t.email}</p>
                          </div>
                        </div>
                      </td>
                      <td className="px-6 py-4 text-gray-700 min-w-[10rem]">{t.specializations.join(', ') || '—'}</td>
                      <td className="px-6 py-4 text-gray-700">{placeOf(t) || '—'}</td>
                      <td className="px-6 py-4 text-gray-700">{t.years_of_experience != null ? `${t.years_of_experience} yrs` : '—'}</td>
                      <td className="px-6 py-4 text-gray-700">
                        {t.current_patient_count}
                        {t.pending_request_count > 0 && <span className="block text-xs text-gray-500">{t.pending_request_count} requests</span>}
                      </td>
                      <td className="px-6 py-4 text-gray-300" title="Not available yet">—</td>
                      <td className="px-6 py-4 text-gray-300" title="Not available yet">—</td>
                      <td className="px-6 py-4 text-gray-700">
                        {t.is_accepting_patients ? 'Yes' : 'No'}
                        {!t.is_accepting_patients && t.not_accepting_reason && (
                          <span className="block text-xs text-gray-500">{t.not_accepting_reason.replace(/_/g, ' ')}</span>
                        )}
                      </td>
                      <td className="px-6 py-4 text-gray-500">{LAST_ACTIVE[t.last_active] ?? t.last_active}</td>
                      <td className="px-6 py-4">
                        <span className={`text-xs font-semibold px-2.5 py-1 rounded-full capitalize ${STATUS_STYLES[st]}`}>{st}</span>
                        <span className="block text-xs text-gray-500 mt-1.5 whitespace-nowrap">
                          {t.verified_at ? 'AHPC verified' : t.ahpc_number_missing ? 'AHPC number missing' : 'AHPC not checked'}
                        </span>
                      </td>
                      <td className="px-6 py-4 text-right">
                        <Link
                          to={`${ADMIN_ROUTES.USERS}?user=${t.id}&as=psychologist&name=${encodeURIComponent(t.full_name)}`}
                          aria-label={`More actions for ${t.full_name}`}
                          title="Open account"
                          className="w-8 h-8 rounded-lg border border-gray-200 inline-flex items-center justify-center text-gray-500 hover:border-gray-400"
                        >
                          <MoreHorizontal size={15} aria-hidden="true" />
                        </Link>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          <div className="flex items-center justify-between gap-3 px-6 py-4 border-t border-gray-100 text-sm text-gray-500">
            <span>{data.count} psychologists</span>
            <div className="flex gap-2">
              <button
                type="button"
                onClick={() => setPage((n) => n - 1)}
                disabled={!data.previous} title={!data.previous ? 'This is the first page' : undefined}
                className="inline-flex items-center gap-1 border border-gray-200 bg-white text-gray-700 font-semibold px-3 py-2 rounded-xl hover:border-gray-400 disabled:opacity-40"
              >
                <ChevronLeft size={14} aria-hidden="true" /> Previous
              </button>
              <button
                type="button"
                onClick={() => setPage((n) => n + 1)}
                disabled={!data.next} title={!data.next ? 'This is the last page' : undefined}
                className="inline-flex items-center gap-1 border border-gray-200 bg-white text-gray-700 font-semibold px-3 py-2 rounded-xl hover:border-gray-400 disabled:opacity-40"
              >
                Next <ChevronRight size={14} aria-hidden="true" />
              </button>
            </div>
          </div>
        </div>
      )}
    </AdminLayout>
  );
};

export default TherapistsPage;
