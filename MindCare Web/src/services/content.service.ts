// ============================================================
// MindCare — Admin API: content (quotes, duas, surahs, wellness items)
// Contracts: MindCare Backend/docs/handoff/admin-panel-2.md §4, wellness.md
// ============================================================

import { apiFetch } from './api.service';
import type { Page } from './admin.service';
import { API_BASE_URL } from '../constants';

export const DJANGO_ADMIN_URL = `${API_BASE_URL.replace(/\/api\/v1\/?$/, '')}/admin/`;

export type ContentBase = 'motivation/admin/quotes' | 'motivation/admin/duas' | 'motivation/admin/surahs' | 'wellness/admin/items';
export type MediaKind = 'audio' | 'image';

/** One row of any content kind; the field configs say which keys it has. */
export interface ContentItem {
  id: number;
  audio_url?: string | null;
  image_url?: string | null;
  [key: string]: unknown;
}

export function listContent(base: ContentBase, params: Record<string, string>) {
  return apiFetch<Page<ContentItem>>(`/${base}/?${new URLSearchParams(params)}`);
}

export function getContent(base: ContentBase, id: number) {
  return apiFetch<ContentItem>(`/${base}/${id}/`);
}

/** POST when `id` is null, otherwise PATCH. */
export function saveContent(base: ContentBase, id: number | null, body: Record<string, unknown>) {
  return apiFetch<ContentItem>(id == null ? `/${base}/` : `/${base}/${id}/`, {
    method: id == null ? 'POST' : 'PATCH',
    body: JSON.stringify(body),
  });
}

export function deleteContent(base: ContentBase, id: number) {
  return apiFetch<null>(`/${base}/${id}/`, { method: 'DELETE' });
}

export function uploadMedia(base: ContentBase, id: number, kind: MediaKind, file: File) {
  const form = new FormData();
  form.append(kind, file);
  return apiFetch<ContentItem>(`/${base}/${id}/${kind}/`, { method: 'PUT', body: form });
}

export function removeMedia(base: ContentBase, id: number, kind: MediaKind) {
  return apiFetch<ContentItem>(`/${base}/${id}/${kind}/`, { method: 'DELETE' });
}
