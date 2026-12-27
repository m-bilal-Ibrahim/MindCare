// ============================================================
// MindCare — Admin API: SOS helplines and hospitals
// Contract: MindCare Backend/docs/handoff/integration-gaps.md.
// DELETE deactivates; PATCH {is_active: true} brings one back.
// ============================================================

import { apiFetch } from './api.service';
import type { Page } from './admin.service';

export type DirectoryKind = 'helplines' | 'hospitals';

export interface DirectoryEntry {
  id: number;
  name: string;
  is_active: boolean;
  /** helplines: null = works anywhere */
  country: string | null;
  number?: string;
  description?: string;
  sort_order?: number;
  city?: number;
  city_name?: string;
  phone?: string;
  address?: string;
  opening_hours?: string;
  latitude?: number | null;
  longitude?: number | null;
}

const base = (kind: DirectoryKind) => `/emergency/admin/${kind}`;

export function listDirectory(kind: DirectoryKind, filter: { page: number; search?: string; active?: '' | 'true' | 'false' }) {
  const q = new URLSearchParams({ page: String(filter.page) });
  if (filter.search) q.set('search', filter.search);
  if (filter.active) q.set('is_active', filter.active);
  return apiFetch<Page<DirectoryEntry>>(`${base(kind)}/?${q}`);
}

/** POST when `id` is null, otherwise PATCH. */
export const saveDirectoryEntry = (kind: DirectoryKind, id: number | null, body: Record<string, unknown>) =>
  apiFetch<DirectoryEntry>(id == null ? `${base(kind)}/` : `${base(kind)}/${id}/`, {
    method: id == null ? 'POST' : 'PATCH',
    body: JSON.stringify(body),
  });

export const deactivateDirectoryEntry = (kind: DirectoryKind, id: number) => apiFetch<null>(`${base(kind)}/${id}/`, { method: 'DELETE' });
