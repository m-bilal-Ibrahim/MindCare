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

/** Reminder switches. Only session_reminder_emails matters to a psychologist (docs/handoff/reminders.md). */
export interface ReminderPreferences {
  session_reminder_emails: boolean;
}
export const getReminderPreferences = () => apiFetch<ReminderPreferences>('/notifications/preferences/');
export const saveReminderPreferences = (body: ReminderPreferences) =>
  apiFetch<ReminderPreferences>('/notifications/preferences/', { method: 'PATCH', body: JSON.stringify(body) });
