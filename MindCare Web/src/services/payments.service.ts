// ============================================================
// MindCare — Payments (module 6.11), Web side: psychologist earnings and the
// admin payments list. MindCare Backend/docs/handoff/payments.md.
// Demo only: manual payments (patient uploads a screenshot, an admin confirms)
// or Stripe test mode; money is whole PKR. No card form, payouts or commission.
// ============================================================

import { apiFetch } from './api.service';

export type PaymentStatus = 'awaiting_confirmation' | 'paid' | 'refund_pending' | 'refunded' | 'refund_failed';
export type SessionPaymentStatus = 'not_required' | 'unpaid' | 'awaiting_confirmation' | 'paid' | 'refund_pending' | 'refunded';

export const PAYMENT_STATUS_LABELS: Record<PaymentStatus, string> = {
  awaiting_confirmation: 'Waiting for confirmation',
  paid: 'Paid',
  refund_pending: 'Refund in progress',
  refunded: 'Refunded',
  refund_failed: 'Refund failed',
};

/** Shown on booking sessions; not_required shows nothing. */
export const SESSION_PAYMENT_LABELS: Record<SessionPaymentStatus, string | null> = {
  not_required: null,
  unpaid: 'Not paid yet',
  awaiting_confirmation: 'Payment waiting for confirmation',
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
  method: 'stripe' | 'manual';
  rejection_reason: string;
  discount_pkr: number;
  patient_user_id: number;
  patient: { display_name: string; is_real_name: boolean };
  psychologist: { id: number; full_name: string };
  has_proof: boolean;
  proof_uploaded_at: string | null;
  received_amount_pkr: number | null;
}

/** RejectionReason in the backend: why a screenshot was sent back to the patient. */
export const REJECTION_REASONS = [
  { value: 'amount_not_received', label: 'Amount not received' },
  { value: 'wrong_amount', label: 'Wrong amount' },
  { value: 'unreadable_proof', label: 'Screenshot unreadable' },
  { value: 'wrong_reference', label: 'Wrong reference code' },
  { value: 'other', label: 'Other' },
];

/** "Amount received" rule from validation-rules.md (Number 1–1000000), same message as the backend. */
export function validateReceivedAmount(value: string): string | null {
  const n = Number(value.trim());
  if (!/^\d+$/.test(value.trim()) || n < 1 || n > 1_000_000) return 'Amount received must be a whole number between 1 and 1000000.';
  return null;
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
export type AdminPayments = PageWithTotals<
  AdminPayment,
  { total_received_pkr: number; total_refunded_pkr: number; refunds_needing_attention: number; awaiting_confirmation: number }
>;

export const pkr = (n: number) => `PKR ${n.toLocaleString('en-PK')}`;

export const getEarnings = (page = 1) => apiFetch<Earnings>(`/payments/psychologist/earnings/?page=${page}`);

export function listAdminPayments(status: PaymentStatus | '', page = 1) {
  const q = new URLSearchParams({ page: String(page) });
  if (status) q.set('status', status);
  return apiFetch<AdminPayments>(`/payments/admin/?${q}`);
}

const post = <T,>(path: string, body: unknown) => apiFetch<T>(path, { method: 'POST', body: JSON.stringify(body) });

/** Full refund, or a retry of a failed one. Manual payments: send the money back outside the app first. */
export const refundPayment = (id: number, reason: string) => post<AdminPayment>(`/payments/admin/${id}/refund/`, { reason });

/** The patient's screenshot: a link that works for 5 minutes (every call is audited). */
export const getProofUrl = (id: number) => apiFetch<{ url: string }>(`/payments/admin/${id}/proof/`);
export const confirmPayment = (id: number, receivedAmountPkr: number) =>
  post<AdminPayment>(`/payments/admin/${id}/confirm/`, { received_amount_pkr: receivedAmountPkr });
export const rejectPayment = (id: number, reason: string) => post<AdminPayment>(`/payments/admin/${id}/reject/`, { reason });
