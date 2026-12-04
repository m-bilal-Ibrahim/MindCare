// ============================================================
// MindCare — Admin Console: Payments (module 6.11)
// Every session payment (Stripe test mode) with totals, a status
// filter, and a full refund (or a retry of a failed one) with a reason.
// No payouts, commission, MRR or wallets: the backend has none.
// ============================================================

import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import AdminLayout from '../components/admin/AdminLayout';
import ConfirmSheet from '../components/therapist/ConfirmSheet';
import { ErrorPanel, LoadingPanel, formatDate } from '../components/therapist/ApiStates';
import { ADMIN_ROUTES } from '../constants/adminConsole';
import { flattenFieldErrors } from '../services/api.service';
import {
  ADMIN_REFUND_REASONS,
  PAYMENT_STATUS_LABELS,
  REFUND_REASON_LABELS,
  listAdminPayments,
  pkr,
  refundPayment,
  type AdminPayment,
  type AdminPayments,
  type PaymentStatus,
} from '../services/payments.service';

const STATUS_STYLES: Record<PaymentStatus, string> = {
  paid: 'bg-emerald-100 text-emerald-700',
  refund_pending: 'bg-amber-100 text-amber-700',
  refunded: 'bg-gray-100 text-gray-600',
  refund_failed: 'bg-red-100 text-red-700',
};

const dateTime = (iso: string | null) =>
  iso ? new Date(iso).toLocaleString('en-GB', { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' }) : '—';

const BillingPage: React.FC = () => {
  const [status, setStatus] = useState<PaymentStatus | ''>('');
  const [page, setPage] = useState(1);
  const [data, setData] = useState<AdminPayments | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [refunding, setRefunding] = useState<AdminPayment | null>(null);
  const [busy, setBusy] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const load = useCallback(async () => {
    setError(null);
    const res = await listAdminPayments(status, page);
    if (res.data) setData(res.data);
    else setError(res.error ?? 'Couldn’t load payments.');
  }, [status, page]);

  useEffect(() => {
    setData(null);
    load();
  }, [load]);

  const refund = async (reason: string | null) => {
    if (!refunding || !reason) return;
    setBusy(true);
    setActionError(null);
    const res = await refundPayment(refunding.id, reason);
    setBusy(false);
    if (res.error) {
      setActionError(res.status === 400 && res.errorBody ? Object.values(flattenFieldErrors(res.errorBody)).join(' ') : res.error);
      return;
    }
    setNotice(`Refund started for ${refunding.invoice_number}. The patient gets ${pkr(refunding.amount_pkr)} back in full.`);
    setRefunding(null);
    load();
  };

  const t = data?.totals;

  return (
    <AdminLayout breadcrumb={['Operations', 'Payments']}>
      <h1 className="text-5xl font-black text-gray-900 mb-2">
        Session <span className="italic font-serif font-normal">payments.</span>
      </h1>
      <p className="text-gray-500 mb-6 max-w-2xl">
        Payments patients made for sessions on Stripe’s page (test mode). Late cancellations of paid sessions aren’t refunded; other cancellations are refunded
        automatically.
      </p>

      {notice && (
        <div role="status" className="bg-emerald-50 border border-emerald-200 text-emerald-800 text-sm rounded-xl px-4 py-3 mb-6">
          {notice}
        </div>
      )}

      {t && (
        <dl className="grid gap-4 sm:grid-cols-3 mb-6">
          {[
            ['Received', pkr(t.total_received_pkr)],
            ['Refunded', pkr(t.total_refunded_pkr)],
            ['Refunds needing attention', String(t.refunds_needing_attention)],
          ].map(([label, value]) => (
            <div key={label} className="bg-white rounded-2xl shadow-sm border border-gray-100 p-5">
              <dt className="text-xs text-gray-500">{label}</dt>
              <dd className="text-2xl font-black text-gray-900 mt-1">{value}</dd>
            </div>
          ))}
        </dl>
      )}

      <label className="inline-flex items-center gap-2 text-sm text-gray-600 mb-4">
        Status
        <select
          value={status}
          onChange={(e) => {
            setStatus(e.target.value as PaymentStatus | '');
            setPage(1);
          }}
          className="rounded-xl border border-gray-200 bg-white px-3 py-2 text-sm text-gray-900 focus:outline-none focus:ring-2 focus:ring-gray-900"
        >
          <option value="">All</option>
          {Object.entries(PAYMENT_STATUS_LABELS).map(([v, l]) => (
            <option key={v} value={v}>
              {l}
            </option>
          ))}
        </select>
      </label>

      {error ? (
        <ErrorPanel message={error} onRetry={load} />
      ) : !data ? (
        <LoadingPanel label="Loading payments…" />
      ) : data.results.length === 0 ? (
        <div className="bg-white rounded-2xl shadow-sm border border-gray-100 p-12 text-center text-gray-500">No payments yet.</div>
      ) : (
        <>
          <div className="bg-white rounded-2xl shadow-sm border border-gray-100 overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="text-left text-xs text-gray-500 uppercase tracking-wide border-b border-gray-100">
                <tr>
                  <th className="px-5 py-3">Invoice</th>
                  <th className="px-5 py-3">Session</th>
                  <th className="px-5 py-3">Psychologist</th>
                  <th className="px-5 py-3">Patient</th>
                  <th className="px-5 py-3">Amount</th>
                  <th className="px-5 py-3">Status</th>
                  <th className="px-5 py-3 sr-only">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-100">
                {data.results.map((p) => (
                  <tr key={p.id}>
                    <td className="px-5 py-3">
                      <p className="font-semibold text-gray-900">{p.invoice_number}</p>
                      <p className="text-xs text-gray-500">Paid {dateTime(p.paid_at)}</p>
                    </td>
                    <td className="px-5 py-3 text-gray-700">
                      {formatDate(p.session.starts_at)} · {p.session.duration_minutes} min
                    </td>
                    <td className="px-5 py-3 text-gray-700">{p.psychologist.full_name}</td>
                    <td className="px-5 py-3">
                      <Link to={`${ADMIN_ROUTES.USERS}?user=${p.patient_user_id}`} className="text-gray-700 underline hover:text-gray-900">
                        User #{p.patient_user_id}
                      </Link>
                    </td>
                    <td className="px-5 py-3 font-semibold text-gray-900 whitespace-nowrap">{pkr(p.amount_pkr)}</td>
                    <td className="px-5 py-3">
                      <span className={`text-xs font-semibold px-2.5 py-1 rounded-full whitespace-nowrap ${STATUS_STYLES[p.status]}`}>{PAYMENT_STATUS_LABELS[p.status]}</span>
                      {p.refund_reason && <p className="text-xs text-gray-500 mt-1">{REFUND_REASON_LABELS[p.refund_reason] ?? p.refund_reason}</p>}
                      {p.refunded_at && <p className="text-xs text-gray-500">{dateTime(p.refunded_at)}</p>}
                    </td>
                    <td className="px-5 py-3 text-right">
                      {(p.status === 'paid' || p.status === 'refund_failed') && (
                        <button
                          type="button"
                          onClick={() => {
                            setNotice(null);
                            setRefunding(p);
                          }}
                          className="text-xs font-semibold text-red-700 border border-red-200 bg-red-50 px-3 py-1.5 rounded-lg hover:bg-red-100 whitespace-nowrap"
                        >
                          {p.status === 'refund_failed' ? 'Retry refund' : 'Refund'}
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {(data.previous || data.next) && (
            <div className="flex items-center justify-between mt-4 text-sm text-gray-600">
              <span>{data.count} payments</span>
              <div className="flex gap-2">
                <button type="button" disabled={!data.previous} onClick={() => setPage((n) => n - 1)} className="border border-gray-200 bg-white px-3 py-1.5 rounded-lg disabled:opacity-50">
                  Previous
                </button>
                <button type="button" disabled={!data.next} onClick={() => setPage((n) => n + 1)} className="border border-gray-200 bg-white px-3 py-1.5 rounded-lg disabled:opacity-50">
                  Next
                </button>
              </div>
            </div>
          )}
        </>
      )}

      <ConfirmSheet
        open={!!refunding}
        title={refunding?.status === 'refund_failed' ? 'Retry this refund?' : 'Refund this payment in full?'}
        body={refunding ? `${refunding.invoice_number}: ${pkr(refunding.amount_pkr)} goes back to the patient’s card through Stripe. This can’t be undone.` : ''}
        confirmLabel="Refund"
        tone="danger"
        reasons={ADMIN_REFUND_REASONS}
        reasonRequired
        busy={busy}
        error={actionError}
        onConfirm={refund}
        onClose={() => {
          setRefunding(null);
          setActionError(null);
        }}
      />
    </AdminLayout>
  );
};

export default BillingPage;
