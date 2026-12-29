// ============================================================
// MindCare — In-app notifications.
// MindCare Backend/docs/handoff/notifications.md.
// ============================================================

import { apiFetch } from './api.service';
import type { Page } from './admin.service';

export interface AppNotification {
  id: number;
  type: string;
  title: string;
  body: string;
  target_type: string;
  target_id: number | null;
  is_read: boolean;
  read_at: string | null;
  created_at: string;
}

export const listNotifications = (page = 1) => apiFetch<Page<AppNotification>>(`/notifications/?page=${page}&page_size=20`);
export const getUnreadNotificationCount = () => apiFetch<{ count: number }>('/notifications/unread-count/');
export const markNotificationRead = (id: number) => apiFetch<AppNotification>(`/notifications/${id}/read/`, { method: 'POST' });
export const markAllNotificationsRead = () => apiFetch<{ updated: number }>('/notifications/read-all/', { method: 'POST' });
export const deleteNotification = (id: number) => apiFetch<null>(`/notifications/${id}/`, { method: 'DELETE' });

/** The switches that concern a psychologist; the others are the patient's (docs/handoff/reminders.md). */
export interface NotificationPreferences {
  session_reminder_emails: boolean;
  community_notifications: boolean;
  /** Stored only: nothing is sent yet. */
  product_updates: boolean;
}
export const getNotificationPreferences = () => apiFetch<NotificationPreferences>('/notifications/preferences/');
export const saveNotificationPreferences = (body: Partial<NotificationPreferences>) =>
  apiFetch<NotificationPreferences>('/notifications/preferences/', { method: 'PATCH', body: JSON.stringify(body) });
