// ============================================================
// MindCare — Admin Console: city verification (live)
// Cities typed in at registration arrive unverified: verify them,
// merge a misspelling into the right one, or reject an unused one.
// ============================================================

import React, { useCallback, useEffect, useState } from 'react';
import { SkeletonLines, SkeletonTable } from '../components/common/Skeleton';
import { X } from 'lucide-react';
import AdminLayout from '../components/admin/AdminLayout';
import Pager from '../components/admin/Pager';
import Sheet, { sheetInputClass } from '../components/common/Sheet';
import ConfirmSheet from '../components/therapist/ConfirmSheet';
import { ErrorPanel, LoadingPanel } from '../components/therapist/ApiStates';
import { latest, flattenFieldErrors, getReferenceList } from '../services/api.service';
import type { Page } from '../services/admin.service';
import {
  findVerifiedCities,
  listAdminCities,
  mergeCity,
  rejectCity,
  verifyCity,
  type AdminCity,
  type CityStatus,
} from '../services/cities.service';

const TABS: { value: CityStatus; label: string }[] = [
  { value: 'unverified', label: 'Unverified' },
  { value: 'verified', label: 'Verified' },
  { value: 'all', label: 'All' },
];

const actionBtn =
  'border border-gray-200 bg-white text-gray-700 text-xs font-semibold px-3 py-2 rounded-lg hover:border-gray-400 disabled:opacity-40 disabled:cursor-not-allowed';

const messageOf = (res: { status?: number; errorBody?: unknown; error: string | null }) =>
  res.status === 400 && res.errorBody
    ? Object.values(flattenFieldErrors(res.errorBody)).join(' ')
    : res.error ?? 'That didn’t work. Please try again.';

const AdminCitiesPage: React.FC = () => {
  const [status, setStatus] = useState<CityStatus>('unverified');
  const [country, setCountry] = useState('');
  const [searchText, setSearchText] = useState('');
  const [search, setSearch] = useState('');
  const [page, setPage] = useState(1);
  const [countries, setCountries] = useState<{ value: string; label: string }[]>([]);
  const [data, setData] = useState<Page<AdminCity> | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [rejecting, setRejecting] = useState<AdminCity | null>(null);
  const [merging, setMerging] = useState<AdminCity | null>(null);
  const [busy, setBusy] = useState<number | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    getReferenceList('countries').then((rows) => rows && setCountries(rows));
  }, []);

  useEffect(() => {
    const t = window.setTimeout(() => {
      setSearch(searchText.trim());
      setPage(1);
    }, 350);
    return () => window.clearTimeout(t);
  }, [searchText]);

  useEffect(() => {
    let stale = false;
    setError(null);
    setData(null);
    latest('cities', () => listAdminCities({ status, country, search, page })).then((res) => {
      if (stale) return;
      if (res.data) setData(res.data);
      // Acting on the last row of a page leaves it empty (404): step back.
      else if (res.status === 404 && page > 1) setPage(page - 1);
      else setError(res.error ?? 'Couldn’t load cities.');
    });
    return () => {
      stale = true;
    };
  }, [status, country, search, page, reloadKey]);

  const done = useCallback((message: string) => {
    setNotice(message);
    setRejecting(null);
    setMerging(null);
    setReloadKey((k) => k + 1);
  }, []);

  const verify = async (city: AdminCity) => {
    setBusy(city.id);
    setActionError(null);
    const res = await verifyCity(city.id);
    setBusy(null);
    if (res.data) done(`${city.name} is verified and now appears in the city list.`);
    else setActionError(messageOf(res));
  };

  const reject = async () => {
    if (!rejecting) return;
    setBusy(rejecting.id);
    setActionError(null);
    const res = await rejectCity(rejecting.id);
    setBusy(null);
    if (res.error) setActionError(messageOf(res));
    else done(`${rejecting.name} was rejected.`);
  };

  return (
    <AdminLayout breadcrumb={['Operations', 'Cities']}>
      <h1 className="text-5xl font-black text-gray-900 mb-2">
        Cities <span className="italic font-serif font-normal">to check.</span>
      </h1>
      <p className="text-gray-500 mb-6">Verify new city names, or merge misspellings into the right city.</p>

      {notice && (
        <div role="status" className="flex items-start justify-between gap-3 bg-emerald-50 border border-emerald-200 text-emerald-800 text-sm rounded-xl px-4 py-3 mb-6">
          <span>{notice}</span>
          <button type="button" onClick={() => setNotice(null)} aria-label="Dismiss" className="shrink-0">
            <X size={14} />
          </button>
        </div>
      )}
      {actionError && !rejecting && (
        <p role="alert" className="text-sm text-red-700 bg-red-50 border border-red-200 rounded-xl px-4 py-3 mb-4">
          {actionError}
        </p>
      )}

      <div className="flex flex-wrap items-center gap-2 mb-6">
        {TABS.map((t) => (
          <button
            key={t.value}
            type="button"
            aria-pressed={status === t.value}
            onClick={() => {
              setStatus(t.value);
              setPage(1);
            }}
            className={`text-sm font-semibold px-4 py-2 rounded-full ${
              status === t.value ? 'bg-gray-900 text-white' : 'bg-white border border-gray-200 text-gray-700 hover:border-gray-400'
            }`}
          >
            {t.label}
          </button>
        ))}
        <label htmlFor="city-country" className="sr-only">
          Country
        </label>
        <select
          id="city-country"
          value={country}
          onChange={(e) => {
            setCountry(e.target.value);
            setPage(1);
          }}
          className="text-sm border border-gray-200 rounded-xl bg-white px-3 py-2 max-w-[14rem]"
        >
          <option value="">All countries</option>
          {countries.map((c) => (
            <option key={c.value} value={c.value}>
              {c.label}
            </option>
          ))}
        </select>
        <label htmlFor="city-search" className="sr-only">
          Search cities
        </label>
        <input
          id="city-search"
          type="search"
          value={searchText}
          maxLength={100}
          onChange={(e) => setSearchText(e.target.value)}
          placeholder="Search city name…"
          className="text-sm border border-gray-200 rounded-xl bg-white px-3 py-2"
        />
      </div>

      {error ? (
        <ErrorPanel message={error} onRetry={() => setReloadKey((k) => k + 1)} />
      ) : !data ? (
        <LoadingPanel label="Loading cities…">
          <SkeletonTable cols={5} />
        </LoadingPanel>
      ) : data.results.length === 0 ? (
        <div className="bg-white rounded-2xl shadow-sm border border-gray-100 p-12 text-center">
          <p className="text-gray-900 font-semibold">{status === 'unverified' ? 'No cities waiting for review.' : 'No cities match.'}</p>
        </div>
      ) : (
        <div className="bg-white rounded-2xl shadow-sm border border-gray-100">
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left text-[11px] font-semibold tracking-widest text-gray-500 uppercase border-b border-gray-100">
                  <th className="px-6 py-4">City</th>
                  <th className="px-6 py-4">Country</th>
                  <th className="px-6 py-4">Used by</th>
                  <th className="px-6 py-4">Status</th>
                  <th className="px-6 py-4">
                    <span className="sr-only">Actions</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {data.results.map((c) => (
                  <tr key={c.id} className="border-b border-gray-50 last:border-0">
                    <td className="px-6 py-4 font-semibold text-gray-900">{c.name}</td>
                    <td className="px-6 py-4 text-gray-700">{c.country_name}</td>
                    <td className="px-6 py-4 text-gray-700">{c.usage_count}</td>
                    <td className="px-6 py-4">
                      <span
                        className={`text-xs font-semibold px-2.5 py-1 rounded-full ${
                          c.is_verified ? 'bg-emerald-100 text-emerald-700' : 'bg-amber-100 text-amber-700'
                        }`}
                      >
                        {c.is_verified ? 'Verified' : 'Unverified'}
                      </span>
                    </td>
                    <td className="px-6 py-4 text-right whitespace-nowrap">
                      {!c.is_verified && (
                        <div className="inline-flex gap-2">
                          <button type="button" className={actionBtn} disabled={busy !== null} title={(busy !== null) ? 'Please wait…' : undefined} onClick={() => verify(c)}>
                            {busy === c.id ? 'Working…' : 'Verify'}
                          </button>
                          <button type="button" className={actionBtn} disabled={busy !== null} title={(busy !== null) ? 'Please wait…' : undefined} onClick={() => setMerging(c)}>
                            Merge
                          </button>
                          <button
                            type="button"
                            className={actionBtn}
                            disabled={busy !== null || c.usage_count > 0}
                            title={c.usage_count > 0 ? 'In use: merge it into the right city instead' : undefined}
                            onClick={() => {
                              setActionError(null);
                              setRejecting(c);
                            }}
                          >
                            Reject
                          </button>
                        </div>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Pager count={data.count} page={page} hasPrevious={!!data.previous} hasNext={!!data.next} onPage={setPage} />
        </div>
      )}

      <ConfirmSheet
        open={!!rejecting}
        title={`Reject ${rejecting?.name ?? ''}?`}
        body="Nothing uses this city. It will be deleted."
        confirmLabel="Reject city"
        tone="danger"
        busy={busy !== null}
        error={actionError}
        onConfirm={reject}
        onClose={() => {
          setRejecting(null);
          setActionError(null);
        }}
      />

      <Sheet open={!!merging} onClose={() => setMerging(null)} labelledBy="merge-title">
        {merging && <MergeForm city={merging} onDone={done} />}
      </Sheet>
    </AdminLayout>
  );
};

const MergeForm: React.FC<{ city: AdminCity; onDone: (message: string) => void }> = ({ city, onDone }) => {
  const [query, setQuery] = useState('');
  const [options, setOptions] = useState<{ id: number; name: string }[] | null>(null);
  const [target, setTarget] = useState<{ id: number; name: string } | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let stale = false;
    const t = window.setTimeout(async () => {
      const res = await findVerifiedCities(city.country, query.trim());
      if (stale) return;
      setLoadError(res.data ? null : res.error);
      setOptions(res.data ? res.data.filter((o) => o.id !== city.id) : []);
    }, 300);
    return () => {
      stale = true;
      window.clearTimeout(t);
    };
  }, [city, query]);

  const submit = async () => {
    if (!target) return;
    setBusy(true);
    setError(null);
    const res = await mergeCity(city.id, target.id);
    setBusy(false);
    if (res.data) onDone(`${city.name} was merged into ${res.data.name}.`);
    else setError(messageOf(res));
  };

  return (
    <div className="p-6 sm:p-8">
      <h2 id="merge-title" className="text-2xl font-black text-gray-900 mb-2 pr-8">
        Merge {city.name}
      </h2>
      <p className="text-sm text-gray-600 mb-4">
        Everything using {city.name} moves to the city you pick, then {city.name} is deleted.
      </p>
      <label htmlFor="merge-search" className="sr-only">
        Search verified cities in {city.country_name}
      </label>
      <input
        id="merge-search"
        type="search"
        value={query}
        maxLength={100}
        onChange={(e) => setQuery(e.target.value)}
        placeholder={`Search verified cities in ${city.country_name}…`}
        className={sheetInputClass}
      />
      {loadError && (
        <p role="alert" className="text-sm text-red-700 mt-2">
          {loadError}
        </p>
      )}
      <ul className="my-3 max-h-56 overflow-y-auto space-y-1">
        {options === null ? (
          <li><SkeletonLines /></li>
        ) : options.length === 0 ? (
          <li className="text-sm text-gray-500">No verified city found.</li>
        ) : (
          options.map((o) => (
            <li key={o.id}>
              <button
                type="button"
                aria-pressed={target?.id === o.id}
                onClick={() => setTarget(o)}
                className={`w-full text-left text-sm rounded-xl border px-4 py-2.5 ${
                  target?.id === o.id ? 'border-gray-900 bg-white font-semibold' : 'border-gray-200 bg-white/60 hover:border-gray-400'
                }`}
              >
                {o.name}
              </button>
            </li>
          ))
        )}
      </ul>
      {error && (
        <p role="alert" className="text-sm text-red-700 bg-red-50 border border-red-200 rounded-xl px-4 py-3 mb-3">
          {error}
        </p>
      )}
      <button
        type="button"
        onClick={submit}
        disabled={!target || busy} title={(!target || busy) ? busy ? 'Please wait…' : 'Choose a city first' : undefined}
        className="w-full bg-gray-900 text-white text-sm font-semibold px-5 py-3 rounded-xl disabled:opacity-40 disabled:cursor-not-allowed"
      >
        {busy ? 'Merging…' : target ? `Merge into ${target.name}` : 'Pick a city'}
      </button>
    </div>
  );
};

export default AdminCitiesPage;
