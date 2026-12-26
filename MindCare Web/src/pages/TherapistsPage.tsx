// ============================================================
// MindCare — Admin Console: Therapists
// Psychologist directory from GET /accounts/admin/psychologists/
// (counts only, never which patients). Filters and pages are done
// by the backend; chip counts come from the overview.
// ============================================================

import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ChevronLeft, ChevronRight, Search } from 'lucide-react';
import AdminLayout from '../components/admin/AdminLayout';
import Avatar from '../components/common/Avatar';
import { ErrorPanel, LoadingPanel } from '../components/therapist/ApiStates';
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

const TherapistsPage: React.FC = () => {
  const [status, setStatus] = useState<AccountStatus | ''>('');
  const [accepting, setAccepting] = useState<'' | 'true' | 'false'>('');
  const [search, setSearch] = useState('');
  const [query, setQuery] = useState('');
  const [page, setPage] = useState(1);
  const [data, setData] = useState<Page<AdminPsychologist> | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [overview, setOverview] = useState<AdminOverview | null>(null);

  const load = useCallback(async () => {
    setError(null);
    setData(null);
    const res = await listAdminPsychologists({
      status: status || undefined,
      accepting: accepting ? accepting === 'true' : undefined,
      search: query,
      page,
    });
    if (res.data) setData(res.data);
    else setError(res.error ?? 'Couldn’t load psychologists.');
  }, [status, accepting, query, page]);

  useEffect(() => {
    load();
  }, [load]);

  useEffect(() => {
    getAdminOverview().then((res) => res.data && setOverview(res.data));
  }, []);

  const counts = overview?.users.psychologist;
  const countFor = (s: AccountStatus | '') => counts?.[s || 'total'];

  return (
    <AdminLayout breadcrumb={['Operations', 'Therapists']}>
      <h1 className="text-5xl font-black text-gray-900 mb-2">
        The <span className="italic font-serif font-normal">people</span> doing the work.
      </h1>
      <p className="text-gray-500 mb-6">
        {counts
          ? `${counts.active} active · ${counts.pending} pending approval · ${counts.deactivated} deactivated`
          : 'Every psychologist account, by name.'}
      </p>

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
      </div>

      <div className="flex flex-wrap items-center gap-3 mb-6">
        <form
          role="search"
          onSubmit={(e) => {
            e.preventDefault();
            setQuery(normalizeSingleLine(search));
            setPage(1);
          }}
          className="relative"
        >
          <Search size={15} aria-hidden="true" className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" />
          <input
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            maxLength={MAX_LENGTHS.shortText}
            placeholder="Name or email, then Enter"
            aria-label="Search psychologists by name or email"
            className="w-64 rounded-xl border border-gray-200 bg-white pl-9 pr-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-gray-900"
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
        <LoadingPanel label="Loading psychologists…" />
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
                  <th className="px-6 py-4">Location</th>
                  <th className="px-6 py-4">Experience</th>
                  <th className="px-6 py-4">Patients</th>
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
                      <td className="px-6 py-4 text-gray-700">{placeOf(t) || '—'}</td>
                      <td className="px-6 py-4 text-gray-700">{t.years_of_experience != null ? `${t.years_of_experience} yrs` : '—'}</td>
                      <td className="px-6 py-4 text-gray-700">
                        {t.current_patient_count}
                        {t.pending_request_count > 0 && <span className="block text-xs text-gray-500">{t.pending_request_count} requests</span>}
                      </td>
                      <td className="px-6 py-4 text-gray-700">
                        {t.is_accepting_patients ? 'Yes' : 'No'}
                        {!t.is_accepting_patients && t.not_accepting_reason && (
                          <span className="block text-xs text-gray-500">{t.not_accepting_reason.replace(/_/g, ' ')}</span>
                        )}
                      </td>
                      <td className="px-6 py-4 text-gray-500">{LAST_ACTIVE[t.last_active] ?? t.last_active}</td>
                      <td className="px-6 py-4">
                        <span className={`text-xs font-semibold px-2.5 py-1 rounded-full capitalize ${STATUS_STYLES[st]}`}>{st}</span>
                      </td>
                      <td className="px-6 py-4 text-right">
                        <Link
                          to={`${ADMIN_ROUTES.USERS}?user=${t.id}&as=psychologist&name=${encodeURIComponent(t.full_name)}`}
                          className="text-xs font-semibold text-gray-700 underline hover:text-gray-900"
                        >
                          Open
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
                disabled={!data.previous}
                className="inline-flex items-center gap-1 border border-gray-200 bg-white text-gray-700 font-semibold px-3 py-2 rounded-xl hover:border-gray-400 disabled:opacity-40"
              >
                <ChevronLeft size={14} aria-hidden="true" /> Previous
              </button>
              <button
                type="button"
                onClick={() => setPage((n) => n + 1)}
                disabled={!data.next}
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
