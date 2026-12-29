// ============================================================
// MindCare — Admin content: SOS helplines and hospitals
// List with server search, create / edit, deactivate / restore.
// The switch flips at once and rolls back if the server refuses.
// ============================================================

import React, { useCallback, useEffect, useState } from 'react';
import { Plus } from 'lucide-react';
import Pager from '../Pager';
import Sheet, { sheetInputClass } from '../../common/Sheet';
import { ErrorPanel, LoadingPanel } from '../../therapist/ApiStates';
import { SkeletonRows } from '../../common/Skeleton';
import { useDebounced } from '../../../hooks/useDebounced';
import { useReferenceOptions } from '../../../hooks/useReferenceOptions';
import { latest, flattenFieldErrors } from '../../../services/api.service';
import { findVerifiedCities } from '../../../services/cities.service';
import {
  deactivateDirectoryEntry,
  listDirectory,
  saveDirectoryEntry,
  type DirectoryEntry,
  type DirectoryKind,
} from '../../../services/directory.service';
import type { Page } from '../../../services/admin.service';

const btn = 'border border-gray-200 bg-white text-gray-700 text-xs font-semibold px-3 py-2 rounded-lg hover:border-gray-400 disabled:opacity-40';
const label = 'block text-xs font-semibold tracking-widest text-gray-500 uppercase mb-1.5';
const SINGULAR: Record<DirectoryKind, string> = { helplines: 'helpline', hospitals: 'hospital' };

const Editor: React.FC<{ kind: DirectoryKind; entry: DirectoryEntry | null; onSaved: () => void }> = ({ kind, entry, onSaved }) => {
  const hospital = kind === 'hospitals';
  const { options: countries } = useReferenceOptions('countries', []);
  const [v, setV] = useState<Record<string, string>>(() => ({
    country: entry?.country ?? (hospital ? 'PK' : ''),
    city: entry?.city ? String(entry.city) : '',
    name: entry?.name ?? '',
    number: entry?.number ?? '',
    phone: entry?.phone ?? '',
    address: entry?.address ?? '',
    opening_hours: entry?.opening_hours ?? '',
    latitude: entry?.latitude != null ? String(entry.latitude) : '',
    longitude: entry?.longitude != null ? String(entry.longitude) : '',
    description: entry?.description ?? '',
    sort_order: String(entry?.sort_order ?? 0),
  }));
  const [cities, setCities] = useState<{ id: number; name: string }[] | null>(null);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!hospital || !v.country) return;
    let alive = true;
    setCities(null);
    findVerifiedCities(v.country, '').then((res) => alive && setCities(res.data ?? []));
    return () => {
      alive = false;
    };
  }, [hospital, v.country]);

  const set = (name: string) => (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>) =>
    setV((prev) => ({ ...prev, [name]: e.target.value, ...(name === 'country' ? { city: '' } : {}) }));

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setErrors({});
    setFormError(null);
    const coordinate = (s: string) => (s.trim() === '' ? null : Number(s));
    const body = hospital
      ? {
          city: Number(v.city),
          name: v.name,
          phone: v.phone,
          address: v.address,
          opening_hours: v.opening_hours,
          latitude: coordinate(v.latitude),
          longitude: coordinate(v.longitude),
        }
      : { country: v.country || null, name: v.name, number: v.number, description: v.description, sort_order: Number(v.sort_order) };
    const res = await saveDirectoryEntry(kind, entry?.id ?? null, body);
    setBusy(false);
    if (res.data) return onSaved();
    const fields: Record<string, string> = res.status === 400 && res.errorBody ? flattenFieldErrors(res.errorBody) : {};
    setErrors(fields);
    const rest = Object.entries(fields).filter(([k]) => !(k in body));
    setFormError(Object.keys(fields).length ? rest.map(([, m]) => m).join(' ') || 'Check the highlighted fields.' : res.error);
  };

  const field = (name: string, text: string, control: React.ReactNode, hint?: string) => (
    <div>
      <label htmlFor={`dir-${name}`} className={label}>
        {text}
      </label>
      {control}
      {hint && <p className="text-xs text-gray-500 mt-1">{hint}</p>}
      {errors[name] && <p className="text-xs text-red-700 mt-1">{errors[name]}</p>}
    </div>
  );
  const input = (name: string, extra: React.InputHTMLAttributes<HTMLInputElement> = {}) => (
    <input id={`dir-${name}`} value={v[name]} onChange={set(name)} className={sheetInputClass} {...extra} />
  );

  // The entry's own city stays selectable even if it isn't in the verified list.
  const cityOptions = [...(cities ?? [])];
  if (entry?.city && entry.city_name && entry.country === v.country && !cityOptions.some((c) => c.id === entry.city))
    cityOptions.unshift({ id: entry.city, name: entry.city_name });

  return (
    <form onSubmit={submit} className="p-6 sm:p-8 space-y-4">
      <h2 id="directory-editor-title" className="text-2xl font-black text-gray-900 pr-8">
        {entry ? 'Edit' : 'New'} {SINGULAR[kind]}
      </h2>
      {field(
        'country',
        hospital ? 'Country *' : 'Country',
        <select id="dir-country" value={v.country} onChange={set('country')} required={hospital} className={sheetInputClass}>
          <option value="">{hospital ? 'Choose a country' : 'Works anywhere'}</option>
          {countries.map((c) => (
            <option key={c.value} value={c.value}>
              {c.label}
            </option>
          ))}
        </select>
      )}
      {hospital &&
        field(
          'city',
          'City *',
          <select id="dir-city" value={v.city} onChange={set('city')} required disabled={!cities} title={!cities ? 'Loading cities…' : undefined} className={sheetInputClass}>
            <option value="">{cities ? 'Choose a city' : 'Loading cities…'}</option>
            {cityOptions.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
              </option>
            ))}
          </select>,
          'Only verified cities are listed.'
        )}
      {field('name', 'Name *', input('name', { required: true, maxLength: 150 }))}
      {hospital
        ? field('phone', 'Phone *', input('phone', { required: true, maxLength: 20, inputMode: 'tel' }))
        : field('number', 'Number *', input('number', { required: true, maxLength: 20, inputMode: 'tel' }), 'Short codes such as 1122 are fine.')}
      {hospital ? (
        <>
          {field('address', 'Address *', <textarea data-multiline id="dir-address" rows={3} value={v.address} onChange={set('address')} required maxLength={300} className={sheetInputClass} />)}
          {field('opening_hours', 'Opening hours', input('opening_hours', { maxLength: 100 }))}
          <div className="grid grid-cols-2 gap-3">
            {field('latitude', 'Latitude', input('latitude', { type: 'number', step: 'any', min: -90, max: 90 }))}
            {field('longitude', 'Longitude', input('longitude', { type: 'number', step: 'any', min: -180, max: 180 }))}
          </div>
        </>
      ) : (
        <>
          {field('description', 'Description', <textarea data-multiline id="dir-description" rows={3} value={v.description} onChange={set('description')} maxLength={300} className={sheetInputClass} />)}
          {field('sort_order', 'Sort order', input('sort_order', { type: 'number', min: 0, max: 32767 }), 'Lower numbers come first.')}
        </>
      )}
      {formError && (
        <p role="alert" className="text-sm text-red-700 bg-red-50 border border-red-200 rounded-xl px-4 py-3">
          {formError}
        </p>
      )}
      <button type="submit" disabled={busy} title={busy ? 'Please wait…' : undefined} className="w-full bg-gray-900 text-white text-sm font-semibold px-5 py-3 rounded-xl disabled:opacity-40">
        {busy ? 'Saving…' : 'Save'}
      </button>
    </form>
  );
};

const DirectoryList: React.FC<{ kind: DirectoryKind }> = ({ kind }) => {
  const [search, setSearch] = useState('');
  const query = useDebounced(search.trim());
  const [active, setActive] = useState<'' | 'true' | 'false'>('');
  const [page, setPage] = useState(1);
  const [data, setData] = useState<Page<DirectoryEntry> | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [editing, setEditing] = useState<{ entry: DirectoryEntry | null } | null>(null);

  // The old rows stay on screen while a new search or page loads.
  const load = useCallback(async () => {
    setError(null);
    const res = await latest('directory', () => listDirectory(kind, { page, search: query, active }));
    if (res.data) setData(res.data);
    else if (res.status === 404 && page > 1) setPage(page - 1);
    else setError(res.error ?? 'Couldn’t load this list.');
  }, [kind, page, query, active]);

  useEffect(() => {
    load();
  }, [load]);

  const flip = (id: number, value: boolean) =>
    setData((prev) => prev && { ...prev, results: prev.results.map((r) => (r.id === id ? { ...r, is_active: value } : r)) });

  const toggle = async (entry: DirectoryEntry) => {
    setActionError(null);
    flip(entry.id, !entry.is_active);
    const res = entry.is_active ? await deactivateDirectoryEntry(kind, entry.id) : await saveDirectoryEntry(kind, entry.id, { is_active: true });
    if (res.error) {
      flip(entry.id, entry.is_active);
      setActionError(res.error);
    } else load();
  };

  return (
    <section>
      <h2 className="text-xl font-bold text-gray-900 mb-3 capitalize">{kind}</h2>
      <div className="flex flex-wrap items-center gap-2 mb-4">
        <input
          type="search"
          value={search}
          onChange={(e) => {
            setSearch(e.target.value.slice(0, 120));
            setPage(1);
          }}
          placeholder="Search…"
          aria-label={`Search ${kind}`}
          className="text-sm border border-gray-200 rounded-xl bg-white px-3 py-2 min-w-0 w-full sm:w-64 focus:outline-none focus:ring-2 focus:ring-gray-900"
        />
        <select
          aria-label={`Filter ${kind}`}
          value={active}
          onChange={(e) => {
            setActive(e.target.value as '' | 'true' | 'false');
            setPage(1);
          }}
          className="text-sm border border-gray-200 rounded-xl bg-white px-3 py-2"
        >
          <option value="">All</option>
          <option value="true">Active</option>
          <option value="false">Deactivated</option>
        </select>
        <button type="button" onClick={() => setEditing({ entry: null })} className="ml-auto inline-flex items-center gap-2 bg-gray-900 text-white text-sm font-semibold px-4 py-2.5 rounded-xl">
          <Plus size={15} aria-hidden="true" /> New {SINGULAR[kind]}
        </button>
      </div>

      {actionError && (
        <p role="alert" className="text-sm text-red-700 bg-red-50 border border-red-200 rounded-xl px-4 py-3 mb-4">
          {actionError}
        </p>
      )}

      {error ? (
        <ErrorPanel message={error} onRetry={load} />
      ) : !data ? (
        <LoadingPanel label={`Loading ${kind}…`}>
          <SkeletonRows pill buttons={1} />
        </LoadingPanel>
      ) : data.results.length === 0 ? (
        <div className="bg-white rounded-2xl shadow-sm border border-gray-100 p-8 text-center text-sm text-gray-500">
          {query || active ? 'Nothing matches.' : `No ${kind} yet. The app’s SOS screen shows only what is added here.`}
        </div>
      ) : (
        <div className="bg-white rounded-2xl shadow-sm border border-gray-100">
          <ul>
            {data.results.map((r) => (
              <li key={r.id} className="flex flex-wrap items-center gap-3 px-6 py-4 border-b border-gray-50">
                <div className="flex-1 min-w-[12rem]">
                  <p className="font-semibold text-gray-900 text-sm break-words">{r.name}</p>
                  <p className="text-xs text-gray-500 break-words">
                    {kind === 'hospitals'
                      ? [r.phone, r.city_name, r.country, r.opening_hours].filter(Boolean).join(' · ')
                      : [r.number, r.country ?? 'Anywhere', r.description].filter(Boolean).join(' · ')}
                  </p>
                </div>
                <button
                  type="button"
                  role="switch"
                  aria-checked={r.is_active}
                  aria-label={`Active: ${r.name}`}
                  onClick={() => toggle(r)}
                  className={`text-xs font-semibold px-2.5 py-1 rounded-full transition-colors ${r.is_active ? 'bg-emerald-100 text-emerald-700' : 'bg-gray-200 text-gray-600'}`}
                >
                  {r.is_active ? 'Active' : 'Deactivated'}
                </button>
                <button type="button" className={btn} onClick={() => setEditing({ entry: r })}>
                  Edit
                </button>
              </li>
            ))}
          </ul>
          <Pager count={data.count} page={page} hasPrevious={!!data.previous} hasNext={!!data.next} onPage={setPage} />
        </div>
      )}

      <Sheet open={!!editing} onClose={() => setEditing(null)} labelledBy="directory-editor-title">
        {editing && (
          <Editor
            kind={kind}
            entry={editing.entry}
            onSaved={() => {
              setEditing(null);
              load();
            }}
          />
        )}
      </Sheet>
    </section>
  );
};

export default DirectoryList;
