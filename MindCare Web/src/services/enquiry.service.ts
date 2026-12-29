// ============================================================
// MindCare — Enquiries from patients who found a public profile.
// MindCare Backend/docs/handoff/public-profiles.md. Poll to refresh.
// ============================================================

import { apiFetch } from './api.service';
import type { Page } from './admin.service';

export const ENQUIRY_MAX = 1000;

export interface Enquiry {
  id: number;
  status: 'open' | 'declined' | 'blocked';
  /** The patient's pseudonym; never their real name. */
  other_party: { psychologist_id: null; name: string };
  opened_at: string;
  last_message_at: string | null;
  can_send: boolean;
}

export interface EnquiryDetail extends Enquiry {
  messages: { body: string; is_mine: boolean; created_at: string }[];
  safety_notice: string;
}

const base = '/messaging/enquiries/';
export const listEnquiries = (page = 1) => apiFetch<Page<Enquiry>>(`${base}?page=${page}`);
export const getEnquiry = (id: number) => apiFetch<EnquiryDetail>(`${base}${id}/`);
export const replyToEnquiry = (id: number, body: string) =>
  apiFetch<EnquiryDetail>(`${base}${id}/messages/`, { method: 'POST', body: JSON.stringify({ body }) });
export const declineEnquiry = (id: number) => apiFetch<unknown>(`${base}${id}/decline/`, { method: 'POST' });
/** Can't be undone. The patient only sees "declined". */
export const blockEnquiry = (id: number) => apiFetch<unknown>(`${base}${id}/block/`, { method: 'POST' });
