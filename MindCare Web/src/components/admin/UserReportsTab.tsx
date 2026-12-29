// ============================================================
// MindCare — Moderation: user reports and complaints (6.3).
// GET /moderation/admin/reports/, detail, dismiss and uphold.
// The list shows private patients by pseudonym; opening a report
// reveals both people and the description, and is audited.
// ============================================================

import React, { useCallback, useEffect, useState } from 'react';
import Panels from '../common/Panels';
import ConfirmSheet from '../therapist/ConfirmSheet';
import { ErrorPanel, LoadingPanel, relativeTime } from '../therapist/ApiStates';
import { SkeletonDetail, SkeletonList } from '../common/Skeleton';
import { latest, flattenFieldErrors } from '../../services/api.service';
import {
  dismissReport,
  getReport,
  listReports,
  upholdReport,
  type ReportStatus,
  type UserReport,
  type UserReportDetail,
} from '../../services/community.service';

const REASONS: Record<string, string> = {
  harassment: 'Harassment',
  threats_or_violence: 'Threats or violence',
  inappropriate_content: 'Inappropriate content',
  unprofessional_conduct: 'Unprofessional conduct',
  privacy_breach: 'Privacy breach',
  other: 'Other',
};
const STATUSES: Record<ReportStatus, string> = { open: 'Open', dismissed: 'Dismissed', actioned: 'Upheld' };

const card = 'bg-white rounded-2xl shadow-sm border border-gray-100';
const btn = 'text-sm font-semibold px-4 py-2 rounded-xl disabled:opacity-50';
const empty = `${card} p-12 text-center text-gray-500`;

const ReportDetail: React.FC<{ id: number; onChanged: () => void }> = ({ id, onChanged }) => {
  const [report, setReport] = useState<UserReportDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [action, setAction] = useState<'dismiss' | 'uphold' | null>(null);
  const [busy, setBusy] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setReport(null);
    setError(null);
    const res = await getReport(id);
    if (res.data) setReport(res.data);
    else setError(res.error ?? 'Couldn’t load this report.');
  }, [id]);

  useEffect(() => {
    load();
  }, [load]);

  if (error) return <ErrorPanel message={error} onRetry={load} />;
  if (!report) return (
      <LoadingPanel label="Loading report…">
        <SkeletonDetail rows={3} />
      </LoadingPanel>
    );

  const run = async () => {
    setBusy(true);
    setActionError(null);
    const res = action === 'uphold' ? await upholdReport(id) : await dismissReport(id);
    setBusy(false);
    if (!res.data) {
      setActionError(
        res.status === 400 && res.errorBody ? Object.values(flattenFieldErrors(res.errorBody)).join(' ') : res.error ?? 'That didn’t work. Please try again.'
      );
      return;
    }
    setAction(null);
    onChanged();
    load();
  };
  const close = () => {
    setAction(null);
    setActionError(null);
  };

  return (
    <section className={`${card} p-6 space-y-4`} aria-label={`Report ${report.id}`}>
      <p className="text-xs text-gray-500">
        {STATUSES[report.status]} · sent {relativeTime(report.created_at)}
        {report.resolved_at && ` · resolved ${relativeTime(report.resolved_at)}`}
      </p>
      <h2 className="text-xl font-bold text-gray-900">{REASONS[report.reason] ?? report.reason}</h2>
      <dl className="text-sm space-y-2">
        <div>
          <dt className="text-xs font-bold text-gray-700 uppercase tracking-wide">Reported by</dt>
          <dd className="text-gray-900">
            {report.reporter.display_name} <span className="text-gray-500">· {report.reporter.role} · user #{report.reporter.id}</span>
          </dd>
        </div>
        <div>
          <dt className="text-xs font-bold text-gray-700 uppercase tracking-wide">Reported account</dt>
          <dd className="text-gray-900">
            {report.reported_user.display_name}{' '}
            <span className="text-gray-500">
              · {report.reported_user.role} · user #{report.reported_user.id}
              {!report.reported_user_is_active && ' · deactivated'}
            </span>
          </dd>
        </div>
        <div>
          <dt className="text-xs font-bold text-gray-700 uppercase tracking-wide">Description</dt>
          <dd className="text-gray-800 whitespace-pre-line">{report.description || 'None given.'}</dd>
        </div>
      </dl>

      {report.status === 'open' && (
        <div className="flex flex-wrap gap-2 pt-3 border-t border-gray-100">
          <button type="button" onClick={() => setAction('dismiss')} className={`${btn} text-gray-700 border border-gray-200 bg-white hover:border-gray-400`}>
            Dismiss
          </button>
          <button type="button" onClick={() => setAction('uphold')} className={`${btn} text-red-700 border border-red-200 bg-red-50 hover:bg-red-100`}>
            Uphold
          </button>
        </div>
      )}

      <ConfirmSheet
        open={!!action}
        title={action === 'uphold' ? 'Uphold this report?' : 'Dismiss this report?'}
        body={
          action === 'uphold'
            ? `${report.reported_user.display_name}’s account is deactivated, their care relationships end, and all open reports about them are closed.`
            : 'No violation found. Nothing happens to the reported account.'
        }
        confirmLabel={action === 'uphold' ? 'Uphold and deactivate' : 'Dismiss'}
        tone={action === 'uphold' ? 'danger' : 'default'}
        busy={busy}
        error={actionError}
        onConfirm={run}
        onClose={close}
      />
    </section>
  );
};

const UserReportsTab: React.FC = () => {
  const [status, setStatus] = useState<ReportStatus | ''>('open');
  const [rows, setRows] = useState<UserReport[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [active, setActive] = useState<number | null>(null);

  const load = useCallback(async () => {
    setError(null);
    const res = await latest('reports', () => listReports(status));
    if (res.data) setRows(res.data);
    else setError(res.error ?? 'Couldn’t load the reports.');
  }, [status]);

  useEffect(() => {
    setRows(null);
    load();
  }, [load]);

  return (
    <Panels className="grid grid-cols-1 gap-6 xl:grid-cols-[380px_minmax(0,1fr)]">
      <div className="space-y-3">
        <label className="inline-flex items-center gap-2 text-sm text-gray-600">
          Status
          <select
            value={status}
            onChange={(e) => setStatus(e.target.value as ReportStatus | '')}
            className="rounded-xl border border-gray-200 bg-white px-3 py-2 text-sm text-gray-900 focus:outline-none focus:ring-2 focus:ring-gray-900"
          >
            <option value="">All</option>
            {Object.entries(STATUSES).map(([v, l]) => (
              <option key={v} value={v}>
                {l}
              </option>
            ))}
          </select>
        </label>
        {error ? (
          <ErrorPanel message={error} onRetry={load} />
        ) : !rows ? (
          <LoadingPanel label="Loading reports…">
            <SkeletonList />
          </LoadingPanel>
        ) : rows.length === 0 ? (
          <div className={empty}>{status === 'open' ? 'No open reports.' : 'No reports.'}</div>
        ) : (
          <ul className="space-y-2">
            {rows.map((r) => (
              <li key={r.id}>
                <button
                  type="button"
                  onClick={() => setActive(r.id)}
                  aria-current={active === r.id}
                  className={`w-full text-left ${card} p-4 hover:border-gray-300 ${active === r.id ? 'ring-2 ring-gray-900' : ''}`}
                >
                  <p className="font-semibold text-gray-900">{REASONS[r.reason] ?? r.reason}</p>
                  <p className="text-xs text-gray-500 mt-0.5">
                    {r.reporter.display_name} reported {r.reported_user.display_name}
                  </p>
                  <p className="text-xs text-gray-400 mt-0.5">
                    {STATUSES[r.status]} · {relativeTime(r.created_at)}
                  </p>
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
      {active ? <ReportDetail key={active} id={active} onChanged={load} /> : <div className={empty}>Choose a report to read it.</div>}
    </Panels>
  );
};

export default UserReportsTab;
