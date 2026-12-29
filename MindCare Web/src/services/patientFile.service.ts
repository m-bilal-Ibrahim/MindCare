// ============================================================
// MindCare — Psychologist home + patient file reads that have no
// other service: SOS alerts, unread messages, a patient's moods and
// history. Backend: docs/handoff/sos.md, mood-check-ins.md.
// ============================================================

import { apiFetch } from './api.service';
import type { Page } from './admin.service';
import type { SosStatus } from './sos.service';

export interface PsychologistAlert {
  id: number;
  created_at: string;
  status: SosStatus;
  relationship_id: number;
  patient_name: string;
}

export interface MoodCheckIn {
  id: number;
  local_date: string;
  mood: number; // 1–5
  tags: string[];
}

export interface MoodWindow {
  check_ins: number;
  average_mood: number | null;
  top_tags: { tag: string; count: number }[];
}

export interface PatientMoods {
  check_ins: MoodCheckIn[];
  insights: { today: string; streak: number; windows: Record<'7' | '30' | '90', MoodWindow> };
}

export interface PatientHistory {
  concerns: { slug: string; name: string }[];
  previous_diagnosis: string | null;
  current_medication: string | null;
  previous_therapy: string | null;
  notes: string;
  is_empty: boolean;
  updated_at: string | null;
}

/** GET /emergency/psychologist/alerts/ — current patients, last 30 days (audited). */
export const getMyAlerts = () => apiFetch<PsychologistAlert[]>('/emergency/psychologist/alerts/');

export const getUnreadCount = () => apiFetch<{ count: number }>('/messaging/unread-count/');

/** GET moods for a current patient (mood and feelings only, never notes). */
export const getMoods = (rel: number, days: 7 | 30 | 90) =>
  apiFetch<PatientMoods>(`/journals/psychologist/patients/${rel}/moods/?days=${days}`);

export interface SharedEntry {
  id: number;
  local_date: string;
  title: string;
  body: string;
  tags: string[];
  mood: number | null;
  shared_at: string | null;
}

/** GET journal entries the patient shared with you, newest first (audited; read only). */
export const getSharedEntries = (rel: number, page = 1) =>
  apiFetch<Page<SharedEntry>>(`/journals/psychologist/patients/${rel}/entries/?page=${page}`);

export const getPatientHistory = (rel: number) => apiFetch<PatientHistory>(`/relationships/patients/${rel}/history/`);

export const initialsOf = (name: string) =>
  name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((w) => w[0].toUpperCase())
    .join('') || '?';
