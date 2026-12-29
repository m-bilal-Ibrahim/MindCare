// ============================================================
// MindCare — Admin Console: account deletion requests
// Patients ask in the app; an admin completes (anonymises, cannot
// be undone) or declines.
// ============================================================

import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import AdminLayout from '../components/admin/AdminLayout';
import Pager from '../components/admin/Pager';
import ConfirmSheet from '../components/therapist/ConfirmSheet';
import { ErrorPanel, LoadingPanel, formatDate } from '../components/therapist/ApiStates';
import { SkeletonRows } from '../components/common/Skeleton';
import { ADMIN_ROUTES } from '../constants/adminConsole';
import type { Page } from '../services/admin.service';
import { latest, flattenFieldErrors } from '../services/api.service';
import { completeDeletion, declineDeletion, listDeletionRequests, type DeletionRequest, type DeletionStatus } from '../services/deletions.service';

const TABS: { value: DeletionStatus; label: string }[] = [
  { value: 'open', label: 'Open' },
  { value: 'completed', label: 'Completed' },
  { value: 'declined', label: 'Declined' },
  { value: 'withdrawn', label: 'Withdrawn' },
];

const AdminDeletionsPage: React.FC = () => {
  const [status, setStatus] = useState<DeletionStatus>('open');
  const [page, setPage] = useState(1);
  const [data, setData] = useState<Page<DeletionRequest> | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [action, setAction] = useState<{ kind: 'complete' | 'decline'; row: DeletionRequest } | null>(null);
  const [sure, setSure] = useState(false);
  const [busy, setBusy] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setError(null);
    setData(null);
    const res = await latest('deletions', () => listDeletionRequests(status, page));
    if (res.data) setData(res.data);
    else if (res.status === 404 && page > 1) setPage(page - 1);
    else setError(res.error ?? 'Couldn’t load deletion requests.');
  }, [status, page]);

  useEffect(() => {
    load();
  }, [load]);

  const open = (kind: 'complete' | 'decline', row: DeletionRequest) => {
    setSure(false);
    setActionError(null);
    setNotice(null);
    setAction({ kind, row });
  };

  const run = async () => {
    if (!action) return;
    setBusy(true);
    setActionError(null);
    const res = await (action.kind === 'complete' ? completeDeletion : declineDeletion)(action.row.id);
    setBusy(false);
    if (!res.data) {
      const fields = res.status === 400 && res.errorBody ? Object.values(flattenFieldErrors(res.errorBody)).join(' ') : '';
      return setActionError(fields || res.error);
    }
    setNotice(action.kind === 'complete' ? 'The account was anonymised.' : 'The request was declined.');
    setAction(null);
    load();
  };

  return (
    <AdminLayout breadcrumb={['Trust & safety', 'Deletion requests']}>
      <h1 className="text-5xl font-black text-gray-900 mb-2">
        Deletion <span className="italic font-serif font-normal">requests.</span>
      </h1>
      <p className="text-gray-500 mb-6 max-w-5xl">Patients who asked for their account to be deleted. Completing a request anonymises the account for good.</p>

      <div className="flex flex-wrap gap-2 mb-6" role="tablist" aria-label="Request status">
        {TABS.map((t) => (
          <button
            key={t.value}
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
          </button>
        ))}
      </div>

      {notice && (
        <p role="status" className="text-sm text-emerald-800 bg-emerald-50 border border-emerald-200 rounded-xl px-4 py-3 mb-4">
          {notice}
        </p>
      )}

      {error ? (
        <ErrorPanel message={error} onRetry={load} />
      ) : !data ? (
        <LoadingPanel label="Loading requests…">
          <SkeletonRows buttons={2} />
        </LoadingPanel>
      ) : data.results.length === 0 ? (
        <div className="bg-white rounded-2xl shadow-sm border border-gray-100 p-12 text-center text-gray-500">No {status} requests.</div>
      ) : (
        <div className="bg-white rounded-2xl shadow-sm border border-gray-100">
          <ul>
            {data.results.map((r) => (
              <li key={r.id} className="flex flex-wrap items-center gap-3 px-6 py-4 border-b border-gray-50">
                <div className="flex-1 min-w-[12rem]">
                  <Link to={`${ADMIN_ROUTES.USERS}?user=${r.user_id}`} className="font-semibold text-gray-900 text-sm underline break-words">
                    {r.patient.display_name}
                  </Link>
                  <p className="text-xs text-gray-500">
                    Asked {formatDate(r.created_at)}
                    {r.handled_at && ` · handled ${formatDate(r.handled_at)}`}
                  </p>
                </div>
                {r.status === 'open' && (
                  <>
                    <button type="button" onClick={() => open('decline', r)} className="border border-gray-200 bg-white text-gray-700 text-xs font-semibold px-3 py-2 rounded-lg hover:border-gray-400">
                      Decline
                    </button>
                    <button type="button" onClick={() => open('complete', r)} className="border border-red-200 bg-red-50 text-red-700 text-xs font-semibold px-3 py-2 rounded-lg hover:bg-red-100">
                      Complete deletion
                    </button>
                  </>
                )}
              </li>
            ))}
          </ul>
          <Pager count={data.count} page={page} hasPrevious={!!data.previous} hasNext={!!data.next} onPage={setPage} />
        </div>
      )}

      <ConfirmSheet
        open={!!action}
        title={action?.kind === 'complete' ? `Delete ${action.row.patient.display_name}’s account?` : 'Decline this request?'}
        body={
          action?.kind === 'complete' ? (
            <>
              <p className="mb-3">The account is anonymised. This can’t be undone.</p>
              <label className="flex items-center gap-3 text-gray-900">
                <input type="checkbox" checked={sure} onChange={(e) => setSure(e.target.checked)} className="accent-red-600" />
                I understand this can’t be undone
              </label>
            </>
          ) : (
            'The account stays as it is.'
          )
        }
        confirmLabel={action?.kind === 'complete' ? 'Delete account' : 'Decline request'}
        tone={action?.kind === 'complete' ? 'danger' : 'default'}
        busy={busy}
        error={actionError}
        onConfirm={() => {
          if (action?.kind === 'complete' && !sure) return setActionError('Tick the box to confirm.');
          run();
        }}
        onClose={() => !busy && setAction(null)}
      />
    </AdminLayout>
  );
};

export default AdminDeletionsPage;
