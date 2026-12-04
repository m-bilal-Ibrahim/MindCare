// ============================================================
// MindCare — Payments (module 6.11), Web side: psychologist earnings and the
// admin payments list. MindCare Backend/docs/handoff/payments.md.
// Stripe test mode only; money is whole PKR. No card form: patients pay on
// Stripe's page from the App. No payouts or commission.
// ============================================================

import { apiFetch } from './api.service';

export type PaymentStatus = 'paid' | 'refund_pending' | 'refunded' | 'refund_failed';
export type SessionPaymentStatus = 'not_required' | 'unpaid' | 'paid' | 'refund_pending' | 'refunded';

export const PAYMENT_STATUS_LABELS: Record<PaymentStatus, string> = {
  paid: 'Paid',
  refund_pending: 'Refund in progress',
  refunded: 'Refunded',
  refund_failed: 'Refund failed',
};

/** Shown on booking sessions; not_required shows nothing. */
export const SESSION_PAYMENT_LABELS: Record<SessionPaymentStatus, string | null> = {
  not_required: null,
  unpaid: 'Not paid yet',
  paid: 'Paid',
  refund_pending: 'Refund in progress',
  refunded: 'Refunded',
};

/** RefundReason in the backend (automatic ones included, since rows show them). */
export const REFUND_REASON_LABELS: Record<string, string> = {
  psychologist_cancelled: 'Psychologist cancelled',
  patient_cancelled: 'Patient cancelled in time',
  care_ended: 'Care ended',
  session_unavailable: 'Paid after the session closed',
  service_not_provided: 'Session didn’t happen',
  payment_error: 'Paid in error',
  complaint_upheld: 'Complaint upheld',
  other: 'Other',
};

/** The reasons an admin may choose (ADMIN_REFUND_REASONS). */
export const ADMIN_REFUND_REASONS = ['service_not_provided', 'payment_error', 'complaint_upheld', 'other'].map((value) => ({
  value,
  label: REFUND_REASON_LABELS[value],
}));

export interface Payment {
  id: number;
  invoice_number: string;
  status: PaymentStatus;
  amount_pkr: number;
  currency: 'PKR';
  paid_at: string | null;
  refunded_at: string | null;
  refund_reason: string;
  session: { id: number; starts_at: string; duration_minutes: number; status: string };
}

export interface EarningsPayment extends Payment {
  patient: { display_name: string; is_real_name: boolean };
}

export interface AdminPayment extends Payment {
  patient_user_id: number;
  psychologist: { id: number; full_name: string };
}

interface PageWithTotals<T, Totals> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
  totals: Totals;
}

export type Earnings = PageWithTotals<
  EarningsPayment,
  { total_earned_pkr: number; total_refunded_pkr: number; sessions_completed: number; unpaid_sessions: number }
>;
export type AdminPayments = PageWithTotals<AdminPayment, { total_received_pkr: number; total_refunded_pkr: number; refunds_needing_attention: number }>;

export const pkr = (n: number) => `PKR ${n.toLocaleString('en-PK')}`;

export const getEarnings = (page = 1) => apiFetch<Earnings>(`/payments/psychologist/earnings/?page=${page}`);

export function listAdminPayments(status: PaymentStatus | '', page = 1) {
  const q = new URLSearchParams({ page: String(page) });
  if (status) q.set('status', status);
  return apiFetch<AdminPayments>(`/payments/admin/?${q}`);
}

/** Full refund, or a retry of a failed one. */
export const refundPayment = (id: number, reason: string) =>
  apiFetch<AdminPayment>(`/payments/admin/${id}/refund/`, { method: 'POST', body: JSON.stringify({ reason }) });
