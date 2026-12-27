// ============================================================
// MindCare — Admin API: city verification
// Contract: MindCare Backend/docs/handoff/admin-panel-2.md §3
// ============================================================

import { apiFetch } from './api.service';
import type { Page } from './admin.service';

export type CityStatus = 'unverified' | 'verified' | 'all';

export interface AdminCity {
  id: number;
  name: string;
  country: string;
  country_name: string;
  is_verified: boolean;
  usage_count: number;
}

export function listAdminCities(filter: { status: CityStatus; country?: string; search?: string; page: number }) {
  const q = new URLSearchParams({ status: filter.status, page: String(filter.page) });
  if (filter.country) q.set('country', filter.country);
  if (filter.search) q.set('search', filter.search);
  return apiFetch<Page<AdminCity>>(`/reference/admin/cities/?${q}`);
}

export function verifyCity(id: number) {
  return apiFetch<AdminCity>(`/reference/admin/cities/${id}/verify/`, { method: 'POST' });
}

/** Moves everything using `id` to `into`, deletes `id`, returns the target. */
export function mergeCity(id: number, into: number) {
  return apiFetch<AdminCity>(`/reference/admin/cities/${id}/merge/`, { method: 'POST', body: JSON.stringify({ into }) });
}

export function rejectCity(id: number) {
  return apiFetch<null>(`/reference/admin/cities/${id}/reject/`, { method: 'POST' });
}

/** Merge targets: verified cities of one country. Uncached, so a just-verified city shows up. */
export function findVerifiedCities(country: string, search: string) {
  const q = new URLSearchParams({ country });
  if (search) q.set('search', search);
  return apiFetch<{ id: number; name: string }[]>(`/reference/cities/?${q}`, { skipAuth: true });
}
