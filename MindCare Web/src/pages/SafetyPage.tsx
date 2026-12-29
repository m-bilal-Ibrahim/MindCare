// ============================================================
// MindCare — Admin Console: SOS queue (module 6.12)
// MindCare Backend/docs/handoff/sos.md, "Admin".
// Open alerts first (oldest at the top). Opening one shows the patient's real
// name and contact details (audited); then mark it followed up, or close it
// with an outcome.
// ============================================================

import React, { useCallback, useEffect, useState } from 'react';
import Panels from '../components/common/Panels';
import { Mail, MapPin, Phone, RotateCw } from 'lucide-react';
import AdminLayout from '../components/admin/AdminLayout';
import ConfirmSheet from '../components/therapist/ConfirmSheet';
import { ErrorPanel, LoadingPanel, relativeTime } from '../components/therapist/ApiStates';
import { SkeletonDetail, SkeletonList } from '../components/common/Skeleton';
import { latest, flattenFieldErrors } from '../services/api.service';
import type { Page } from '../services/admin.service';
import type { ApiResponse } from '../types';
import {
  LOCATION_SOURCES,
  SOS_OUTCOMES,
  SOS_STATUS_LABELS,
  closeSos,
  followUpSos,
  getSosAlert,
  listSosAlerts,
  type SosAlert,
  type SosAlertDetail,
  type SosStatus,
} from '../services/sos.service';

const STATUS_STYLES: Record<SosStatus, string> = {
  open: 'bg-red-100 text-red-700',
  cancelled: 'bg-gray-100 text-gray-600',
  followed_up: 'bg-amber-100 text-amber-800',
  closed: 'bg-emerald-100 text-emerald-700',
};

const card = 'bg-white rounded-2xl shadow-sm border border-gray-100';
const lightBtn = 'text-sm font-semibold text-gray-700 border border-gray-200 bg-white px-4 py-2 rounded-xl hover:border-gray-400 disabled:opacity-50';

const dateTime = (iso: string) =>
  new Date(iso).toLocaleString('en-GB', { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' });
const place = (a: SosAlert) => [a.city, a.country].filter(Boolean).join(', ') || 'Location unknown';
const outcomeLabel = (value: string) => SOS_OUTCOMES.find((o) => o.value === value)?.label ?? value;

const StatusBadge: React.FC<{ status: SosStatus }> = ({ status }) => (
  <span className={`text-xs font-semibold px-2.5 py-1 rounded-full ${STATUS_STYLES[status]}`}>{SOS_STATUS_LABELS[status]}</span>
);

const AlertDetail: React.FC<{ id: number; onChanged: () => void }> = ({ id, onChanged }) => {
  const [alert, setAlert] = useState<SosAlertDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [action, setAction] = useState<'follow-up' | 'close' | null>(null);
  const [busy, setBusy] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setError(null);
    const res = await getSosAlert(id);
    if (res.data) setAlert(res.data);
    else setError(res.error ?? 'Couldn’t load this alert.');
  }, [id]);

  useEffect(() => {
    load();
  }, [load]);

  if (error) return <ErrorPanel message={error} onRetry={load} />;
  if (!alert) return (
      <LoadingPanel label="Loading alert…">
        <SkeletonDetail />
      </LoadingPanel>
    );

  const run = async (outcome: string | null) => {
    setBusy(true);
    setActionError(null);
    const res: ApiResponse<SosAlert> = action === 'close' ? await closeSos(id, outcome!) : await followUpSos(id);
    setBusy(false);
    if (!res.data) {
      setActionError(
        res.status === 400 && res.errorBody ? Object.values(flattenFieldErrors(res.errorBody)).join(' ') : res.error ?? 'That didn’t work. Please try again.'
      );
      return;
    }
    // The reply has the list shape (pseudonym, no contact details): keep the revealed patient.
    setAlert({ ...alert, ...res.data, patient: alert.patient });
    setAction(null);
    onChanged();
  };
  const closeSheet = () => {
    setAction(null);
    setActionError(null);
  };

  const timeline = [
    ['SOS pressed', alert.created_at],
    ['Cancelled by the patient (“I’m safe”)', alert.cancelled_at],
    ['Followed up', alert.followed_up_at],
    [`Closed: ${outcomeLabel(alert.outcome)}`, alert.closed_at],
  ].filter((e): e is [string, string] => !!e[1]);

  return (
    <section className={`${card} p-6 space-y-6`} aria-label={`SOS alert ${alert.id}`}>
      <div>
        <StatusBadge status={alert.status} />
        <h2 className="text-2xl font-black text-gray-900 mt-3">{alert.patient.display_name}</h2>
        <p className="text-sm text-gray-500">
          Alert #{alert.id} · user #{alert.patient.id} · pressed {dateTime(alert.created_at)}
        </p>
      </div>

      <div className="space-y-2 text-sm">
        <p className="flex items-center gap-2">
          <Phone size={15} className="text-gray-400 shrink-0" aria-hidden="true" />
          {alert.patient_phone ? (
            <a href={`tel:${alert.patient_phone}`} className="font-semibold text-gray-900 underline">
              {alert.patient_phone}
            </a>
          ) : (
            <span className="text-gray-500">No phone number on file</span>
          )}
        </p>
        <p className="flex items-center gap-2">
          <Mail size={15} className="text-gray-400 shrink-0" aria-hidden="true" />
          <a href={`mailto:${alert.patient_email}`} className="font-semibold text-gray-900 underline break-all">
            {alert.patient_email}
          </a>
        </p>
        <p className="flex items-start gap-2">
          <MapPin size={15} className="text-gray-400 shrink-0 mt-0.5" aria-hidden="true" />
          <span>
            <span className="font-semibold text-gray-900">{place(alert)}</span>
            <span className="text-gray-500"> ({LOCATION_SOURCES[alert.location_source] ?? alert.location_source})</span>
            {alert.latitude != null && alert.longitude != null && (
              <span className="block text-gray-700">
                {alert.latitude}, {alert.longitude} <span className="text-gray-500">(within about 100 m)</span>
              </span>
            )}
          </span>
        </p>
      </div>

      <p className="text-sm text-gray-600">
        Emergency contacts emailed: <strong>{alert.contacts_notified}</strong> · Psychologist notified:{' '}
        <strong>{alert.psychologist_notified ? 'Yes' : 'No'}</strong>
      </p>

      <div>
        <h3 className="text-xs font-bold text-gray-700 uppercase tracking-wide mb-2">Timeline</h3>
        <ol className="space-y-1 text-sm text-gray-700">
          {timeline.map(([label, at]) => (
            <li key={label}>
              {label} <span className="text-gray-500">· {dateTime(at)}</span>
            </li>
          ))}
        </ol>
      </div>

      {alert.status !== 'closed' && (
        <div className="flex flex-wrap gap-2 pt-4 border-t border-gray-100">
          {alert.status !== 'followed_up' && (
            <button type="button" onClick={() => setAction('follow-up')} className={lightBtn}>
              Mark followed up
            </button>
          )}
          <button type="button" onClick={() => setAction('close')} className="bg-gray-900 text-white text-sm font-semibold px-4 py-2 rounded-xl hover:bg-gray-800">
            Close alert
          </button>
        </div>
      )}

      <ConfirmSheet
        open={action === 'follow-up'}
        title="Mark as followed up?"
        body="Use this once someone has started contacting the patient. The alert stays here until you close it with an outcome."
        confirmLabel="Mark followed up"
        busy={busy}
        error={actionError}
        onConfirm={run}
        onClose={closeSheet}
      />
      <ConfirmSheet
        open={action === 'close'}
        title="Close this alert?"
        body="Choose what happened. A closed alert can’t be reopened."
        confirmLabel="Close alert"
        reasons={SOS_OUTCOMES}
        reasonRequired
        busy={busy}
        error={actionError}
        onConfirm={run}
        onClose={closeSheet}
      />
    </section>
  );
};

const SafetyPage: React.FC = () => {
  const [status, setStatus] = useState<SosStatus | ''>('open');
  const [page, setPage] = useState(1);
  const [tick, setTick] = useState(0);
  const [data, setData] = useState<Page<SosAlert> | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [active, setActive] = useState<number | null>(null);
  const refresh = () => setTick((t) => t + 1);

  useEffect(() => {
    let current = true; // ignore a slow reply for a filter the admin already left
    setLoading(true);
    latest('sos', () => listSosAlerts(status, page)).then((res) => {
      if (!current) return;
      // The last alert on this page was just closed: step back a page.
      if (res.status === 404 && page > 1) return setPage(page - 1);
      setLoading(false);
      setError(res.data ? null : res.error ?? 'Couldn’t load the SOS alerts.');
      if (res.data) setData(res.data);
    });
    return () => {
      current = false;
    };
  }, [status, page, tick]);

  return (
    <AdminLayout breadcrumb={['Trust & safety', 'Safety / SOS']}>
      <h1 className="text-5xl font-black text-gray-900 mb-2">
        SOS <span className="italic font-serif font-normal">alerts.</span>
      </h1>
      <p className="text-gray-500 mb-4 max-w-5xl">
        Patients who pressed SOS in the app. Opening an alert shows the patient’s real name and contact details and is recorded in the access log, so open it only to
        follow up.
      </p>

      <Panels className="grid grid-cols-1 gap-6 xl:grid-cols-[400px_minmax(0,1fr)]">
        <div className="space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <label className="inline-flex items-center gap-2 text-sm text-gray-600">
              Status
              <select
                value={status}
                onChange={(e) => {
                  setStatus(e.target.value as SosStatus | '');
                  setPage(1);
                  setData(null);
                }}
                className="rounded-xl border border-gray-200 bg-white px-3 py-2 text-sm text-gray-900 focus:outline-none focus:ring-2 focus:ring-gray-900"
              >
                <option value="">All</option>
                {Object.entries(SOS_STATUS_LABELS).map(([v, l]) => (
                  <option key={v} value={v}>
                    {l}
                  </option>
                ))}
              </select>
            </label>
            <button type="button" onClick={refresh} disabled={loading} title={loading ? 'Please wait…' : undefined} className={`${lightBtn} inline-flex items-center gap-2`}>
              <RotateCw size={14} aria-hidden="true" /> {loading ? 'Loading…' : 'Refresh'}
            </button>
          </div>

          {error ? (
            <ErrorPanel message={error} onRetry={refresh} />
          ) : !data ? (
            <LoadingPanel label="Loading SOS alerts…">
              <SkeletonList pill />
            </LoadingPanel>
          ) : data.results.length === 0 ? (
            <div className={`${card} p-12 text-center text-gray-500`}>{status === 'open' ? 'No open SOS alerts.' : 'No alerts here.'}</div>
          ) : (
            <>
              <p className="text-xs text-gray-500" aria-live="polite">
                {data.count} alert{data.count === 1 ? '' : 's'}
                {status === 'open' && ', longest waiting first'}
              </p>
              <ul className="space-y-2">
                {data.results.map((a) => (
                  <li key={a.id}>
                    <button
                      type="button"
                      onClick={() => setActive(a.id)}
                      aria-current={active === a.id}
                      className={`w-full text-left ${card} p-4 hover:border-gray-300 ${active === a.id ? 'ring-2 ring-gray-900' : ''}`}
                    >
                      <span className="flex flex-wrap items-center justify-between gap-2 mb-1.5">
                        <StatusBadge status={a.status} />
                        <span className="text-xs text-gray-500" title={dateTime(a.created_at)}>
                          {relativeTime(a.created_at)}
                        </span>
                      </span>
                      <span className="block font-semibold text-gray-900">{a.patient.display_name}</span>
                      <span className="block text-xs text-gray-500 mt-0.5">
                        {place(a)}
                        {a.has_coordinates && ' · device location available'}
                        {a.outcome && ` · ${outcomeLabel(a.outcome)}`}
                      </span>
                    </button>
                  </li>
                ))}
              </ul>
              {(data.previous || data.next) && (
                <div className="flex justify-end gap-2">
                  <button type="button" disabled={!data.previous || loading} title={(!data.previous || loading) ? loading ? 'Please wait…' : 'This is the first page' : undefined} onClick={() => setPage(page - 1)} className={lightBtn}>
                    Previous
                  </button>
                  <button type="button" disabled={!data.next || loading} title={(!data.next || loading) ? loading ? 'Please wait…' : 'This is the last page' : undefined} onClick={() => setPage(page + 1)} className={lightBtn}>
                    Next
                  </button>
                </div>
              )}
            </>
          )}
        </div>

        {active ? (
          <AlertDetail key={active} id={active} onChanged={refresh} />
        ) : (
          <div className={`${card} p-12 text-center text-gray-500`}>Choose an alert to see how to reach the patient.</div>
        )}
      </Panels>
    </AdminLayout>
  );
};

export default SafetyPage;
