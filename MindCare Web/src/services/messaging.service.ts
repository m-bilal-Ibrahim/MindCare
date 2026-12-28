// ============================================================
// MindCare — Secure messaging (psychologist side).
// MindCare Backend/docs/handoff/messaging.md. No websockets: poll.
// ============================================================

import { apiFetch } from './api.service';

export const MESSAGE_MAX = 2000;

export interface Conversation {
  id: number;
  /** id = the patient profile id (not the relationship id). */
  other_party: { id: number; role: string; name: string };
  /** Current care relationship; null once care ended. */
  relationship_id: number | null;
  last_message_at: string | null;
  unread_count: number;
  can_send: boolean;
}

export interface ConversationDetail extends Conversation {
  safety_notice: string;
}

export interface Message {
  id: number;
  body: string | null;
  is_mine: boolean;
  is_deleted: boolean;
  can_delete: boolean;
  created_at: string;
  read_at: string | null;
}

export interface MessagePage {
  /** newest first */
  results: Message[];
  next_before: number | null;
}

const base = (id: number) => `/messaging/conversations/${id}`;

export const listConversations = () => apiFetch<Conversation[]>('/messaging/conversations/');
export const getConversation = (id: number) => apiFetch<ConversationDetail>(`${base(id)}/`);
export const getMessages = (id: number, before?: number) =>
  apiFetch<MessagePage>(`${base(id)}/messages/${before ? `?before=${before}` : ''}`);
export const sendMessage = (id: number, body: string) =>
  apiFetch<Message>(`${base(id)}/messages/`, { method: 'POST', body: JSON.stringify({ body }) });
export const markConversationRead = (id: number) => apiFetch<{ count: number }>(`${base(id)}/read/`, { method: 'POST' });
export const deleteMessage = (id: number, messageId: number) =>
  apiFetch<null>(`${base(id)}/messages/${messageId}/`, { method: 'DELETE' });
