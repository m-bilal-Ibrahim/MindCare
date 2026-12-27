// ============================================================
// MindCare — Admin API: AI chat safety flags (no message text, by design)
// Contract: MindCare Backend/docs/handoff/ai-chat.md, Admin
// ============================================================

import { apiFetch } from './api.service';
import type { Page } from './admin.service';

export type FlagLevel = 'crisis' | 'concern';
export type FlagStatus = 'open' | 'reviewed';

export interface ChatFlag {
  id: number;
  level: FlagLevel;
  status: FlagStatus;
  created_at: string;
  patient: { id: number; role: string; display_name: string; is_real_name: boolean };
  psychologist_notified: boolean;
  sos_event_id: number | null;
  reviewed_by_id: number | null;
  reviewed_at: string | null;
}

export interface ChatFlagDetail extends ChatFlag {
  patient_email: string;
  patient_phone: string | null;
}

export function listChatFlags(filter: { level: FlagLevel; status?: FlagStatus; page: number }) {
  const q = new URLSearchParams({ level: filter.level });
  if (filter.status) q.set('status', filter.status);
  if (filter.page > 1) q.set('page', String(filter.page));
  return apiFetch<Page<ChatFlag>>(`/chat/admin/flags/?${q}`);
}

/** Audited, and reveals a private patient. */
export function getChatFlag(id: number) {
  return apiFetch<ChatFlagDetail>(`/chat/admin/flags/${id}/`);
}

export function reviewChatFlag(id: number) {
  return apiFetch<ChatFlagDetail>(`/chat/admin/flags/${id}/review/`, { method: 'POST' });
}
