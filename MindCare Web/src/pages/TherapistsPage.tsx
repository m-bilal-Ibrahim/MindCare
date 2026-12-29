// ============================================================
// MindCare — Admin Console: Therapists
// Psychologist directory from GET /accounts/admin/psychologists/
// (counts only, never which patients). Filters and pages are done
// by the backend; chip counts come from the overview.
// ============================================================

import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Ban,
  BadgeCheck,
  Briefcase,
  ChevronLeft,
  ChevronRight,
  Clock,
  Download,
  Hourglass,
  MapPin,
  Plus,
  Search,
  ShieldAlert,
  UserCheck,
  Users,
  UserX,
  type LucideIcon,
} from 'lucide-react';
import AdminLayout from '../components/admin/AdminLayout';
import Avatar from '../components/common/Avatar';
import { ErrorPanel, LoadingPanel } from '../components/therapist/ApiStates';
import { Skeleton, SkeletonCards } from '../components/common/Skeleton';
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

/** The boxes above the list: a real count each, and the filter for it. */
const STATUS_TABS: { value: AccountStatus | ''; label: string; icon: LucideIcon; tint: string }[] = [
  { value: '', label: 'All', icon: Users, tint: 'bg-gray-900 text-white' },
  { value: 'active', label: 'Active', icon: UserCheck, tint: 'bg-emerald-100 text-emerald-700' },
  { value: 'pending', label: 'Waiting', icon: Hourglass, tint: 'bg-amber-100 text-amber-700' },
  { value: 'rejected', label: 'Rejected', icon: UserX, tint: 'bg-red-100 text-red-700' },
  { value: 'deactivated', label: 'Deactivated', icon: Ban, tint: 'bg-gray-200 text-gray-600' },
];

const STATUS_STYLES: Record<AccountStatus, { label: string; pill: string; edge: string; avatar: string }> = {
  active: { label: 'Active', pill: 'bg-emerald-100 text-emerald-700', edge: 'border-l-emerald-500', avatar: 'bg-emerald-700' },
  pending: { label: 'Waiting for approval', pill: 'bg-amber-100 text-amber-700', edge: 'border-l-amber-400', avatar: 'bg-amber-600' },
  rejected: { label: 'Rejected', pill: 'bg-red-100 text-red-700', edge: 'border-l-red-500', avatar: 'bg-red-700' },
  deactivated: { label: 'Deactivated', pill: 'bg-gray-200 text-gray-600', edge: 'border-l-gray-300', avatar: 'bg-gray-500' },
};

const LIST = 'grid gap-4 grid-cols-1 md:grid-cols-2 2xl:grid-cols-3';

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

const Fact: React.FC<{ icon: LucideIcon; children: React.ReactNode }> = ({ icon: Icon, children }) => (
  <span className="inline-flex items-center gap-1.5 min-w-0">
    <Icon size={13} className="text-gray-400 shrink-0" aria-hidden="true" />
    <span className="truncate">{children}</span>
  </span>
);

const TherapistCard: React.FC<{ t: AdminPsychologist }> = ({ t }) => {
  const st = statusOf(t);
  const style = STATUS_STYLES[st];
  const place = placeOf(t);
  const more = t.specializations.length - 3;
  return (
    <Link
      to={`${ADMIN_ROUTES.USERS}?user=${t.id}&as=psychologist&name=${encodeURIComponent(t.full_name)}`}
      className={`h-full bg-white rounded-2xl shadow-sm border border-gray-100 border-l-4 ${style.edge} p-4 flex flex-col gap-3`}
    >
      <span className="flex items-start gap-3">
        <Avatar initials={initialsOf(t.full_name)} color={style.avatar} />
        <span className="min-w-0 flex-1">
          <span className="block font-bold text-gray-900 truncate">{t.full_name}</span>
          <span className="block text-xs text-gray-500 truncate">{t.email}</span>
        </span>
        <span className={`text-xs font-semibold px-2.5 py-1 rounded-full shrink-0 ${style.pill}`}>{style.label}</span>
      </span>

      {t.specializations.length > 0 && (
        <span className="flex flex-wrap gap-1.5">
          {t.specializations.slice(0, 3).map((s) => (
            <span key={s} className="text-xs bg-[#F5F0E8] text-gray-700 px-2.5 py-1 rounded-full">
              {s}
            </span>
          ))}
          {more > 0 && <span className="text-xs text-gray-500 px-1 py-1">+{more} more</span>}
        </span>
      )}

      <span className="grid grid-cols-2 gap-x-4 gap-y-1.5 text-xs text-gray-600">
        {place && <Fact icon={MapPin}>{place}</Fact>}
        {t.years_of_experience != null && (
          <Fact icon={Briefcase}>
            {t.years_of_experience} {t.years_of_experience === 1 ? 'year' : 'years'}
          </Fact>
        )}
        <Fact icon={Clock}>{t.last_active === 'never' ? 'Never signed in' : `Seen ${(LAST_ACTIVE[t.last_active] ?? t.last_active).toLowerCase()}`}</Fact>
        <Fact icon={t.verified_at ? BadgeCheck : ShieldAlert}>
          {t.verified_at ? 'AHPC verified' : t.ahpc_number_missing ? 'AHPC number missing' : 'AHPC not checked'}
        </Fact>
      </span>

      {st === 'active' && (
        <span className="mt-auto pt-3 border-t border-gray-100 flex flex-wrap items-center justify-between gap-2 text-xs text-gray-600">
          <span>
            <strong className="text-sm text-gray-900">{t.current_patient_count}</strong> {t.current_patient_count === 1 ? 'patient' : 'patients'}
            {t.pending_request_count > 0 && (
              <>
                {' · '}
                <strong className="text-sm text-gray-900">{t.pending_request_count}</strong> {t.pending_request_count === 1 ? 'request' : 'requests'}
              </>
            )}
          </span>
          <span className={`font-semibold ${t.is_accepting_patients ? 'text-emerald-700' : 'text-gray-500'}`}>
            {t.is_accepting_patients
              ? 'Accepting patients'
              : `Not accepting${t.not_accepting_reason ? ` · ${t.not_accepting_reason.replace(/_/g, ' ')}` : ''}`}
          </span>
        </span>
      )}
    </Link>
  );
};

const TherapistsPage: React.FC = () => {
  const [status, setStatus] = useState<AccountStatus | ''>('');
  const [accepting, setAccepting] = useState<'' | 'true' | 'false'>('');
  const [search, setSearch] = useState('');
  const query = useDebounced(normalizeSingleLine(search));
  const [page, setPage] = useState(1);
  const [data, setData] = useState<Page<AdminPsychologist> | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [overview, setOverview] = useState<AdminOverview | null>(null);
  const [overviewFailed, setOverviewFailed] = useState(false);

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
    getAdminOverview().then((res) => (res.data ? setOverview(res.data) : setOverviewFailed(true)));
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
      <p className="text-gray-500 mb-6">Every psychologist account, by name. Choose a box to filter.</p>

      {exportError && (
        <p role="alert" className="text-sm text-red-700 bg-red-50 border border-red-200 rounded-xl px-4 py-3 mb-4">
          {exportError}
        </p>
      )}

      <div className="grid grid-cols-2 sm:grid-cols-3 xl:grid-cols-5 gap-3 mb-5" role="group" aria-label="Account status">
        {STATUS_TABS.map((t) => (
          <button
            key={t.value || 'all'}
            type="button"
            data-card
            aria-pressed={status === t.value}
            onClick={() => {
              setStatus(t.value);
              setPage(1);
            }}
            className={`flex items-center gap-3 bg-white rounded-2xl shadow-sm border p-4 text-left ${
              status === t.value ? 'border-gray-900 ring-1 ring-gray-900' : 'border-gray-100'
            }`}
          >
            <span className={`w-10 h-10 rounded-xl flex items-center justify-center shrink-0 ${t.tint}`}>
              <t.icon size={18} aria-hidden="true" />
            </span>
            <span className="min-w-0">
              <span className="block text-2xl font-black text-gray-900 leading-none mb-1">
                {counts ? counts[t.value || 'total'].toLocaleString() : overviewFailed ? '?' : <Skeleton className="h-6 w-8" />}
              </span>
              <span className="block text-xs text-gray-500">{t.label}</span>
            </span>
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
          <SkeletonCards n={6} buttons={0} className={LIST} />
        </LoadingPanel>
      ) : data.results.length === 0 ? (
        <div className="bg-white rounded-2xl shadow-sm border border-gray-100 p-12 text-center">
          <p className="text-gray-900 font-semibold">No psychologists match.</p>
          <p className="text-sm text-gray-500">Try another filter or search.</p>
        </div>
      ) : (
        <>
          <ul className={LIST}>
            {data.results.map((t) => (
              <li key={t.id}>
                <TherapistCard t={t} />
              </li>
            ))}
          </ul>

          <div className="flex items-center justify-between gap-3 mt-5 text-sm text-gray-500">
            <span>
              {data.count} {data.count === 1 ? 'psychologist' : 'psychologists'}
            </span>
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
        </>
      )}
    </AdminLayout>
  );
};

export default TherapistsPage;
