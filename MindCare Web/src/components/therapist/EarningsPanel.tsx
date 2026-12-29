// ============================================================
// MindCare — Therapist Console: earnings (module 6.11).
// Totals and the payments for your sessions (Stripe test mode, whole PKR).
// No payouts, wallet or commission: the backend has none.
// ============================================================

import React, { useCallback, useEffect, useState } from 'react';
import { ErrorPanel, LoadingPanel, formatDate } from './ApiStates';
import { SkeletonBox, SkeletonRows, SkeletonStats } from '../common/Skeleton';
import { PAYMENT_STATUS_LABELS, REFUND_REASON_LABELS, getEarnings, pkr, type Earnings } from '../../services/payments.service';

const EarningsPanel: React.FC = () => {
  const [page, setPage] = useState(1);
  const [data, setData] = useState<Earnings | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setError(null);
    setData(null);
    const res = await getEarnings(page);
    if (res.data) setData(res.data);
    else setError(res.error ?? 'Couldn’t load your earnings.');
  }, [page]);

  useEffect(() => {
    load();
  }, [load]);

  if (error) return <ErrorPanel message={error} onRetry={load} />;
  if (!data) return (
      <LoadingPanel label="Loading earnings…">
        <div className="space-y-6">
          <SkeletonStats />
          <SkeletonBox>
            <SkeletonRows bare rows={4} pill />
          </SkeletonBox>
        </div>
      </LoadingPanel>
    );
  const t = data.totals;

  return (
    <div className="space-y-6">
      <dl className="grid gap-4 grid-cols-2 lg:grid-cols-4">
        {[
          ['Earned', pkr(t.total_earned_pkr)],
          ['Refunded', pkr(t.total_refunded_pkr)],
          ['Sessions completed', String(t.sessions_completed)],
          ['Sessions not paid yet', String(t.unpaid_sessions)],
        ].map(([label, value]) => (
          <div key={label} className="bg-white rounded-2xl shadow-sm border border-gray-100 p-5">
            <dt className="text-xs text-gray-500">{label}</dt>
            <dd className="text-2xl font-black text-gray-900 mt-1">{value}</dd>
          </div>
        ))}
      </dl>

      <section className="bg-white rounded-2xl shadow-sm border border-gray-100 p-6" aria-labelledby="earnings-title">
        <h2 id="earnings-title" className="font-bold text-gray-900">
          Payments for your sessions
        </h2>
        <p className="text-xs text-gray-500 mt-0.5 mb-4">Patients pay in the MindCare app (manual transfer or Stripe test mode). There are no payouts or commission in MindCare yet.</p>
        {data.results.length === 0 ? (
          <p className="text-sm text-gray-500">No payments yet.</p>
        ) : (
          <ul className="divide-y divide-gray-100">
            {data.results.map((p) => (
              <li key={p.id} className="py-3 flex flex-wrap items-start justify-between gap-3">
                <div>
                  <p className="text-sm font-semibold text-gray-900">
                    {p.patient.display_name} · {formatDate(p.session.starts_at)}
                  </p>
                  <p className="text-xs text-gray-500">
                    {p.invoice_number} · {p.session.duration_minutes} min · paid {formatDate(p.paid_at)}
                    {p.refund_reason && ` · ${REFUND_REASON_LABELS[p.refund_reason] ?? p.refund_reason}`}
                  </p>
                </div>
                <div className="text-right">
                  <p className={`text-sm font-bold ${p.status === 'paid' ? 'text-gray-900' : 'text-gray-400 line-through'}`}>{pkr(p.amount_pkr)}</p>
                  <p className="text-xs text-gray-500">{PAYMENT_STATUS_LABELS[p.status]}</p>
                </div>
              </li>
            ))}
          </ul>
        )}
        {(data.previous || data.next) && (
          <div className="flex justify-end gap-2 mt-4 text-sm">
            <button type="button" disabled={!data.previous} title={!data.previous ? 'This is the first page' : undefined} onClick={() => setPage((n) => n - 1)} className="border border-gray-200 bg-white px-3 py-1.5 rounded-lg disabled:opacity-50">
              Previous
            </button>
            <button type="button" disabled={!data.next} title={!data.next ? 'This is the last page' : undefined} onClick={() => setPage((n) => n + 1)} className="border border-gray-200 bg-white px-3 py-1.5 rounded-lg disabled:opacity-50">
              Next
            </button>
          </div>
        )}
      </section>
    </div>
  );
};

export default EarningsPanel;
