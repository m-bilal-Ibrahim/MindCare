// ============================================================
// MindCare — Admin API: account deletion requests from patients
// Contract: MindCare Backend/docs/handoff/integration-gaps.md.
// Completing anonymises the account and cannot be undone.
// ============================================================

import { apiFetch } from './api.service';
import type { Page } from './admin.service';

export type DeletionStatus = 'open' | 'completed' | 'declined' | 'withdrawn';

export interface DeletionRequest {
  id: number;
  status: DeletionStatus;
  created_at: string;
  handled_at: string | null;
  user_id: number;
  patient: { display_name: string; is_real_name: boolean };
}

const BASE = '/patients/admin/deletion-requests';

export const listDeletionRequests = (status: DeletionStatus, page: number) =>
  apiFetch<Page<DeletionRequest>>(`${BASE}/?${new URLSearchParams({ status, page: String(page) })}`);

export const completeDeletion = (id: number) =>
  apiFetch<DeletionRequest>(`${BASE}/${id}/complete/`, { method: 'POST', body: JSON.stringify({ confirm: true }) });

export const declineDeletion = (id: number) => apiFetch<DeletionRequest>(`${BASE}/${id}/decline/`, { method: 'POST' });
