// ============================================================
// MindCare — Admin Console: AI chat safety flags (live)
// Content-free by design. Opening a flag is audited and reveals
// the patient, so it is confirmed first.
// ============================================================

import React, { useEffect, useState } from 'react';
import AdminLayout from '../components/admin/AdminLayout';
import Pager from '../components/admin/Pager';
import Sheet from '../components/common/Sheet';
import ConfirmSheet from '../components/therapist/ConfirmSheet';
import { SkeletonLines, SkeletonTable } from '../components/common/Skeleton';
import { ErrorPanel, LoadingPanel, formatDate, relativeTime } from '../components/therapist/ApiStates';
import type { Page } from '../services/admin.service';
import {
  getChatFlag,
  listChatFlags,
  reviewChatFlag,
  type ChatFlag,
  type ChatFlagDetail,
  type FlagLevel,
  type FlagStatus,
} from '../services/chatFlags.service';
import { latest } from '../services/api.service';

const LEVELS: { value: FlagLevel; label: string }[] = [
  { value: 'crisis', label: 'Crisis' },
  { value: 'concern', label: 'Concern' },
];
const STATUSES: { value: FlagStatus | ''; label: string }[] = [
  { value: 'open', label: 'Open' },
  { value: 'reviewed', label: 'Followed up' },
  { value: '', label: 'All' },
];

const chip = (on: boolean) =>
  `text-sm font-semibold px-4 py-2 rounded-full ${on ? 'bg-gray-900 text-white' : 'bg-white border border-gray-200 text-gray-700 hover:border-gray-400'}`;

interface Opened {
  flag: ChatFlag;
  data: ChatFlagDetail | null;
  error: string | null;
}

const AdminChatFlagsPage: React.FC = () => {
  const [level, setLevel] = useState<FlagLevel>('crisis');
  const [status, setStatus] = useState<FlagStatus | ''>('open');
  const [page, setPage] = useState(1);
  const [data, setData] = useState<Page<ChatFlag> | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [reloadKey, setReloadKey] = useState(0);
  const [confirming, setConfirming] = useState<ChatFlag | null>(null);
  const [opened, setOpened] = useState<Opened | null>(null);
  const [busy, setBusy] = useState(false);
  const [reviewError, setReviewError] = useState<string | null>(null);

  useEffect(() => {
    let stale = false;
    setError(null);
    setData(null);
    latest('chat-flags', () => listChatFlags({ level, status: status || undefined, page })).then((res) => {
      if (stale) return;
      if (res.data) setData(res.data);
      else if (res.status === 404 && page > 1) setPage(page - 1);
      else setError(res.error ?? 'Couldn’t load chat flags.');
    });
    return () => {
      stale = true;
    };
  }, [level, status, page, reloadKey]);

  const open = async (flag: ChatFlag) => {
    setConfirming(null);
    setReviewError(null);
    setOpened({ flag, data: null, error: null });
    const res = await getChatFlag(flag.id);
    // Ignore the answer if the sheet was closed or another flag opened meanwhile.
    setOpened((prev) =>
      prev?.flag.id === flag.id ? { flag, data: res.data, error: res.data ? null : res.error ?? 'Couldn’t open this flag.' } : prev
    );
  };

  const review = async () => {
    if (!opened?.data) return;
    setBusy(true);
    setReviewError(null);
    const res = await reviewChatFlag(opened.data.id);
    setBusy(false);
    if (!res.data) {
      setReviewError(res.error ?? 'That didn’t work. Please try again.');
      return;
    }
    setOpened({ flag: res.data, data: res.data, error: null });
    setReloadKey((k) => k + 1);
  };

  const d = opened?.data;

  return (
    <AdminLayout breadcrumb={['Operations', 'Chat flags']}>
      <h1 className="text-5xl font-black text-gray-900 mb-2">
        Chat <span className="italic font-serif font-normal">safety flags.</span>
      </h1>
      <p className="text-gray-500 mb-6">Raised by the AI assistant. No message text is stored here, by design.</p>

      <div className="flex flex-wrap items-center gap-2 mb-6">
        {LEVELS.map((l) => (
          <button
            key={l.value}
            type="button"
            aria-pressed={level === l.value}
            className={chip(level === l.value)}
            onClick={() => {
              setLevel(l.value);
              setPage(1);
            }}
          >
            {l.label}
          </button>
        ))}
        <span className="mx-2 h-6 w-px bg-gray-300" aria-hidden="true" />
        {STATUSES.map((s) => (
          <button
            key={s.value || 'all'}
            type="button"
            aria-pressed={status === s.value}
            className={chip(status === s.value)}
            onClick={() => {
              setStatus(s.value);
              setPage(1);
            }}
          >
            {s.label}
          </button>
        ))}
      </div>

      {error ? (
        <ErrorPanel message={error} onRetry={() => setReloadKey((k) => k + 1)} />
      ) : !data ? (
        <LoadingPanel label="Loading chat flags…">
          <SkeletonTable cols={6} />
        </LoadingPanel>
      ) : data.results.length === 0 ? (
        <div className="bg-white rounded-2xl shadow-sm border border-gray-100 p-12 text-center">
          <p className="text-gray-900 font-semibold">No {level} flags here.</p>
        </div>
      ) : (
        <div className="bg-white rounded-2xl shadow-sm border border-gray-100">
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left text-[11px] font-semibold tracking-widest text-gray-500 uppercase border-b border-gray-100">
                  <th className="px-6 py-4">Patient</th>
                  <th className="px-6 py-4">Level</th>
                  <th className="px-6 py-4">Raised</th>
                  <th className="px-6 py-4">Psychologist told</th>
                  <th className="px-6 py-4">Status</th>
                  <th className="px-6 py-4">
                    <span className="sr-only">Actions</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {data.results.map((f) => (
                  <tr key={f.id} className="border-b border-gray-50 last:border-0">
                    <td className="px-6 py-4 font-semibold text-gray-900">{f.patient.display_name}</td>
                    <td className="px-6 py-4">
                      <span
                        className={`text-xs font-semibold px-2.5 py-1 rounded-full capitalize ${
                          f.level === 'crisis' ? 'bg-red-100 text-red-700' : 'bg-amber-100 text-amber-700'
                        }`}
                      >
                        {f.level}
                      </span>
                    </td>
                    <td className="px-6 py-4 text-gray-700">{relativeTime(f.created_at)}</td>
                    <td className="px-6 py-4 text-gray-700">{f.psychologist_notified ? 'Yes' : 'No'}</td>
                    <td className="px-6 py-4 text-gray-700">{f.status === 'open' ? 'Open' : `Followed up ${formatDate(f.reviewed_at)}`}</td>
                    <td className="px-6 py-4 text-right">
                      <button
                        type="button"
                        onClick={() => setConfirming(f)}
                        className="border border-gray-200 bg-white text-gray-700 text-xs font-semibold px-3 py-2 rounded-lg hover:border-gray-400"
                      >
                        Open
                      </button>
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
        open={!!confirming}
        title="Open this flag?"
        body="It shows the patient’s real name and contact details for follow-up, and this is recorded in the access log."
        confirmLabel="Open flag"
        onConfirm={() => confirming && open(confirming)}
        onClose={() => setConfirming(null)}
      />

      <Sheet open={!!opened} onClose={() => setOpened(null)} labelledBy="flag-title">
        <div className="p-6 sm:p-8">
          <h2 id="flag-title" className="text-2xl font-black text-gray-900 mb-4 pr-8">
            {d?.patient.display_name ?? opened?.flag.patient.display_name}
          </h2>
          {opened?.error ? (
            <p role="alert" className="text-sm text-red-700 bg-red-50 border border-red-200 rounded-xl px-4 py-3">
              {opened.error}
            </p>
          ) : !d ? (
            <SkeletonLines lines={5} />
          ) : (
            <>
              <dl className="text-sm mb-5">
                {(
                  [
                    ['Level', d.level],
                    ['Raised', `${formatDate(d.created_at)} (${relativeTime(d.created_at)})`],
                    ['Email', d.patient_email],
                    ['Phone', d.patient_phone],
                    ['Psychologist told', d.psychologist_notified ? 'Yes' : 'No'],
                    ['SOS alert', d.sos_event_id ? `#${d.sos_event_id} (see the SOS queue)` : 'None'],
                    ['Followed up', d.reviewed_at ? formatDate(d.reviewed_at) : 'Not yet'],
                  ] as [string, string | null][]
                ).map(([label, value]) => (
                  <div key={label} className="grid grid-cols-[140px_minmax(0,1fr)] gap-3 py-2.5 border-b border-gray-100 last:border-0">
                    <dt className="text-xs font-semibold tracking-widest text-gray-500 uppercase pt-0.5">{label}</dt>
                    <dd className="text-gray-900 break-words">{value || '—'}</dd>
                  </div>
                ))}
              </dl>
              {reviewError && (
                <p role="alert" className="text-sm text-red-700 bg-red-50 border border-red-200 rounded-xl px-4 py-3 mb-3">
                  {reviewError}
                </p>
              )}
              {d.status === 'open' && (
                <button
                  type="button"
                  onClick={review}
                  disabled={busy} title={busy ? 'Please wait…' : undefined}
                  className="w-full bg-gray-900 text-white text-sm font-semibold px-5 py-3 rounded-xl disabled:opacity-40"
                >
                  {busy ? 'Saving…' : 'Mark as followed up'}
                </button>
              )}
            </>
          )}
        </div>
      </Sheet>
    </AdminLayout>
  );
};

export default AdminChatFlagsPage;
