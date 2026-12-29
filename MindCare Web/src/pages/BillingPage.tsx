// ============================================================
// MindCare — Admin Console: Payments (module 6.11)
// Demo only, no real money. Manual payments: the patient transfers outside
// the app and uploads a screenshot; an admin opens it, checks the statement,
// then confirms (amount must equal the session fee) or rejects with a reason.
// Waiting ones come first. Refunds: for a manual payment, send the money
// back outside the app first, then mark it refunded here.
// ============================================================

import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import AdminLayout from '../components/admin/AdminLayout';
import Sheet, { sheetInputClass } from '../components/common/Sheet';
import ConfirmSheet from '../components/therapist/ConfirmSheet';
import { ErrorPanel, LoadingPanel, formatDate } from '../components/therapist/ApiStates';
import { SkeletonStats, SkeletonTable } from '../components/common/Skeleton';
import { ADMIN_ROUTES } from '../constants/adminConsole';
import { latest, flattenFieldErrors } from '../services/api.service';
import type { ApiResponse } from '../types';
import {
  ADMIN_REFUND_REASONS,
  PAYMENT_STATUS_LABELS,
  REFUND_REASON_LABELS,
  REJECTION_REASONS,
  confirmPayment,
  getProofUrl,
  listAdminPayments,
  pkr,
  refundPayment,
  rejectPayment,
  validateReceivedAmount,
  type AdminPayment,
  type AdminPayments,
  type PaymentStatus,
} from '../services/payments.service';

const STATUS_STYLES: Record<PaymentStatus, string> = {
  awaiting_confirmation: 'bg-sky-100 text-sky-700',
  paid: 'bg-emerald-100 text-emerald-700',
  refund_pending: 'bg-amber-100 text-amber-700',
  refunded: 'bg-gray-100 text-gray-600',
  refund_failed: 'bg-red-100 text-red-700',
};

const smallBtn = 'text-xs font-semibold px-3 py-1.5 rounded-lg whitespace-nowrap disabled:opacity-50';
const lightBtn = `${smallBtn} text-gray-700 border border-gray-200 bg-white hover:border-gray-400`;
const dangerBtn = `${smallBtn} text-red-700 border border-red-200 bg-red-50 hover:bg-red-100`;

const dateTime = (iso: string | null) =>
  iso ? new Date(iso).toLocaleString('en-GB', { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' }) : '—';

/** The backend's message (field errors joined). */
const messageOf = <T,>(res: ApiResponse<T>) =>
  res.status === 400 && res.errorBody ? Object.values(flattenFieldErrors(res.errorBody)).join(' ') : res.error ?? 'That didn’t work. Please try again.';

type Action = { kind: 'confirm' | 'reject' | 'refund'; payment: AdminPayment } | null;

/** Confirm sheet: the admin types the amount the real statement shows. */
const ConfirmPaymentSheet: React.FC<{ payment: AdminPayment | null; busy: boolean; error: string | null; onConfirm: (amount: number) => void; onClose: () => void }> = ({
  payment,
  busy,
  error,
  onConfirm,
  onClose,
}) => {
  const [amount, setAmount] = useState('');
  const [touched, setTouched] = useState(false);
  useEffect(() => {
    setAmount('');
    setTouched(false);
  }, [payment]);
  const invalid = validateReceivedAmount(amount);

  return (
    <Sheet open={!!payment} onClose={busy ? () => {} : onClose} labelledBy="confirm-payment-title">
      <div data-enter className="p-6 sm:p-8">
        <h2 id="confirm-payment-title" className="text-2xl font-black text-gray-900 mb-2 pr-8">
          Confirm {payment?.invoice_number}?
        </h2>
        <p className="text-sm text-gray-600 mb-5">
          Check the account statement first. Enter the amount that actually arrived; it must match the session fee ({payment ? pkr(payment.amount_pkr) : ''}). The patient
          then sees the video link, and the screenshot is deleted.
        </p>
        <label className="block mb-5">
          <span className="block text-xs font-semibold tracking-widest text-gray-500 uppercase mb-2">Amount received (PKR)</span>
          <input
            type="text"
            inputMode="numeric"
            value={amount}
            onChange={(e) => setAmount(e.target.value)}
            onBlur={() => setTouched(true)}
            className={sheetInputClass}
          />
          {touched && amount && invalid && (
            <p role="alert" className="text-xs text-red-600 mt-1.5">
              {invalid}
            </p>
          )}
        </label>
        {error && (
          <p role="alert" className="text-sm text-red-600 mb-4">
            {error}
          </p>
        )}
        <div className="flex gap-3">
          <button
            type="button"
            disabled={busy || !!invalid} title={(busy || !!invalid) ? busy ? 'Please wait…' : invalid || undefined : undefined}
            data-enter-go
            onClick={() => onConfirm(Number(amount.trim()))}
            className="bg-gray-900 text-white text-sm font-semibold px-4 py-2.5 rounded-xl hover:bg-gray-800 disabled:opacity-50"
          >
            {busy ? 'Saving…' : 'Confirm payment'}
          </button>
          <button type="button" onClick={onClose} disabled={busy} title={busy ? 'Please wait…' : undefined} className="text-sm font-semibold text-gray-700 border border-gray-200 bg-white px-4 py-2.5 rounded-xl hover:border-gray-400">
            Cancel
          </button>
        </div>
      </div>
    </Sheet>
  );
};

const BillingPage: React.FC = () => {
  const [status, setStatus] = useState<PaymentStatus | ''>('');
  const [page, setPage] = useState(1);
  const [data, setData] = useState<AdminPayments | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [action, setAction] = useState<Action>(null);
  const [busy, setBusy] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [proofError, setProofError] = useState<{ id: number; msg: string } | null>(null);

  const load = useCallback(async () => {
    setError(null);
    const res = await latest('payments', () => listAdminPayments(status, page));
    if (res.data) setData(res.data);
    else setError(res.error ?? 'Couldn’t load payments.');
  }, [status, page]);

  useEffect(() => {
    setData(null);
    load();
  }, [load]);

  const open = (kind: NonNullable<Action>['kind'], payment: AdminPayment) => {
    setNotice(null);
    setActionError(null);
    setAction({ kind, payment });
  };
  const close = () => {
    setAction(null);
    setActionError(null);
  };

  /** Run an action, then reload (statuses and totals change). */
  const run = async <T,>(call: Promise<ApiResponse<T>>, done: string) => {
    setBusy(true);
    setActionError(null);
    const res = await call;
    setBusy(false);
    if (res.error) return setActionError(messageOf(res));
    setNotice(done);
    setAction(null);
    load();
  };

  const viewProof = async (p: AdminPayment) => {
    setProofError(null);
    // Open the tab now (before the await) so the browser doesn't block it as a pop-up.
    const tab = window.open('', '_blank');
    const res = await getProofUrl(p.id);
    if (res.data?.url && tab) {
      tab.opener = null;
      tab.location.href = res.data.url;
    } else {
      tab?.close();
      setProofError({ id: p.id, msg: res.data?.url ? 'Allow pop-ups for this site to open the screenshot.' : messageOf(res) });
    }
  };

  const t = data?.totals;
  const p = action?.payment;

  return (
    <AdminLayout breadcrumb={['Operations', 'Payments']}>
      <h1 className="text-5xl font-black text-gray-900 mb-2">
        Session <span className="italic font-serif font-normal">payments.</span>
      </h1>
      <p className="text-gray-500 mb-4 max-w-5xl">
        Patients pay outside the app and upload a screenshot with the reference code, or pay on Stripe’s page (test mode). Waiting payments come first. Late
        cancellations of paid sessions aren’t refunded.
      </p>
      <p className="inline-block text-xs font-semibold bg-amber-100 text-amber-800 px-3 py-1.5 rounded-full mb-6">Demo, no real money</p>

      {notice && (
        <div role="status" className="bg-emerald-50 border border-emerald-200 text-emerald-800 text-sm rounded-xl px-4 py-3 mb-6">
          {notice}
        </div>
      )}

      {!t && !error && <SkeletonStats className="grid gap-4 grid-cols-2 lg:grid-cols-4 mb-6" />}
      {t && (
        <dl className="grid gap-4 grid-cols-2 lg:grid-cols-4 mb-6">
          {[
            ['Waiting for confirmation', String(t.awaiting_confirmation ?? 0)],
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
        <LoadingPanel label="Loading payments…">
          <SkeletonTable cols={7} />
        </LoadingPanel>
      ) : data.results.length === 0 ? (
        <div className="bg-white rounded-2xl shadow-sm border border-gray-100 p-12 text-center text-gray-500">No payments here.</div>
      ) : (
        <>
          <div className="bg-white rounded-2xl shadow-sm border border-gray-100 overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="text-left text-xs text-gray-500 uppercase tracking-wide border-b border-gray-100">
                <tr>
                  <th className="px-5 py-3">Invoice / reference</th>
                  <th className="px-5 py-3">Session</th>
                  <th className="px-5 py-3">Psychologist</th>
                  <th className="px-5 py-3">Patient</th>
                  <th className="px-5 py-3">Amount</th>
                  <th className="px-5 py-3">Status</th>
                  <th className="px-5 py-3">
                    <span className="sr-only">Actions</span>
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-100">
                {data.results.map((row) => {
                  const manual = row.method === 'manual';
                  const canRefund = row.status === 'paid' || row.status === 'refund_failed' || (manual && row.status === 'refund_pending');
                  return (
                    <tr key={row.id} className={row.status === 'awaiting_confirmation' ? 'bg-sky-50/40' : undefined}>
                      <td className="px-5 py-3">
                        <p className="font-semibold text-gray-900">{row.invoice_number}</p>
                        <p className="text-xs text-gray-500">
                          {manual ? 'Manual transfer' : 'Stripe (test)'}
                          {row.paid_at && ` · paid ${dateTime(row.paid_at)}`}
                        </p>
                      </td>
                      <td className="px-5 py-3 text-gray-700 whitespace-nowrap">
                        {formatDate(row.session.starts_at)} · {row.session.duration_minutes} min
                      </td>
                      <td className="px-5 py-3 text-gray-700">{row.psychologist.full_name}</td>
                      <td className="px-5 py-3">
                        <Link to={`${ADMIN_ROUTES.USERS}?user=${row.patient_user_id}`} className="text-gray-700 underline hover:text-gray-900">
                          {row.patient.display_name}
                        </Link>
                      </td>
                      <td className="px-5 py-3 whitespace-nowrap">
                        <p className="font-semibold text-gray-900">{pkr(row.amount_pkr)}</p>
                        {row.discount_pkr > 0 && <p className="text-xs text-gray-500">{pkr(row.discount_pkr)} reward discount</p>}
                        {row.received_amount_pkr != null && <p className="text-xs text-gray-500">received {pkr(row.received_amount_pkr)}</p>}
                      </td>
                      <td className="px-5 py-3">
                        <span className={`text-xs font-semibold px-2.5 py-1 rounded-full whitespace-nowrap ${STATUS_STYLES[row.status] ?? 'bg-gray-100 text-gray-600'}`}>
                          {PAYMENT_STATUS_LABELS[row.status] ?? row.status}
                        </span>
                        {row.has_proof && row.proof_uploaded_at && <p className="text-xs text-gray-500 mt-1">Screenshot {dateTime(row.proof_uploaded_at)}</p>}
                        {row.refund_reason && <p className="text-xs text-gray-500 mt-1">{REFUND_REASON_LABELS[row.refund_reason] ?? row.refund_reason}</p>}
                        {row.refunded_at && <p className="text-xs text-gray-500">{dateTime(row.refunded_at)}</p>}
                      </td>
                      <td className="px-5 py-3">
                        <div className="flex flex-wrap justify-end gap-2">
                          {row.has_proof && (
                            <button type="button" onClick={() => viewProof(row)} className={lightBtn}>
                              View screenshot
                            </button>
                          )}
                          {row.status === 'awaiting_confirmation' && (
                            <>
                              <button type="button" onClick={() => open('confirm', row)} className={`${smallBtn} bg-gray-900 text-white hover:bg-gray-800`}>
                                Confirm
                              </button>
                              <button type="button" onClick={() => open('reject', row)} className={dangerBtn}>
                                Reject
                              </button>
                            </>
                          )}
                          {canRefund && (
                            <button type="button" onClick={() => open('refund', row)} className={dangerBtn}>
                              {row.status === 'refund_failed' ? 'Retry refund' : manual ? 'Mark refunded' : 'Refund'}
                            </button>
                          )}
                        </div>
                        {proofError?.id === row.id && (
                          <p role="alert" className="text-xs text-red-600 mt-1 text-right">
                            {proofError.msg}
                          </p>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          {(data.previous || data.next) && (
            <div className="flex items-center justify-between mt-4 text-sm text-gray-600">
              <span>{data.count} payments</span>
              <div className="flex gap-2">
                <button type="button" disabled={!data.previous} title={!data.previous ? 'This is the first page' : undefined} onClick={() => setPage((n) => n - 1)} className="border border-gray-200 bg-white px-3 py-1.5 rounded-lg disabled:opacity-50">
                  Previous
                </button>
                <button type="button" disabled={!data.next} title={!data.next ? 'This is the last page' : undefined} onClick={() => setPage((n) => n + 1)} className="border border-gray-200 bg-white px-3 py-1.5 rounded-lg disabled:opacity-50">
                  Next
                </button>
              </div>
            </div>
          )}
        </>
      )}

      <ConfirmPaymentSheet
        payment={action?.kind === 'confirm' ? action.payment : null}
        busy={busy}
        error={actionError}
        onConfirm={(amount) => p && run(confirmPayment(p.id, amount), `${p.invoice_number} confirmed as paid.`)}
        onClose={close}
      />
      <ConfirmSheet
        open={action?.kind === 'reject'}
        title={`Reject ${p?.invoice_number ?? ''}?`}
        body="The payment goes back to the patient with this reason, and they can upload a new screenshot. The current screenshot is deleted."
        confirmLabel="Reject"
        tone="danger"
        reasons={REJECTION_REASONS}
        reasonRequired
        busy={busy}
        error={actionError}
        onConfirm={(reason) => p && reason && run(rejectPayment(p.id, reason), `${p.invoice_number} sent back to the patient.`)}
        onClose={close}
      />
      <ConfirmSheet
        open={action?.kind === 'refund'}
        title={p?.method === 'manual' ? 'Mark this payment refunded?' : p?.status === 'refund_failed' ? 'Retry this refund?' : 'Refund this payment in full?'}
        body={
          p?.method === 'manual'
            ? `Send ${p ? pkr(p.amount_pkr) : ''} back to the patient outside the app first, then mark it refunded here. This can’t be undone.`
            : `${p?.invoice_number ?? ''}: ${p ? pkr(p.amount_pkr) : ''} goes back to the patient’s card through Stripe. This can’t be undone.`
        }
        confirmLabel={p?.method === 'manual' ? 'Mark refunded' : 'Refund'}
        tone="danger"
        reasons={ADMIN_REFUND_REASONS}
        reasonRequired
        busy={busy}
        error={actionError}
        onConfirm={(reason) => p && reason && run(refundPayment(p.id, reason), `${p.invoice_number} marked refunded.`)}
        onClose={close}
      />
    </AdminLayout>
  );
};

export default BillingPage;
