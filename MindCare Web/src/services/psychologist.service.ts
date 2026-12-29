// ============================================================
// MindCare — Psychologist console API (live backend)
// Inbox / accept / decline, assigned patients, end relationship,
// "accepting new patients" switch, and the AI anxiety-risk form.
//
// Every endpoint here needs an APPROVED psychologist: the backend
// answers 403 otherwise, which callers show as NOT_APPROVED_MESSAGE.
// ============================================================

import { apiFetch, reusedGet } from './api.service';
import type { ApiResponse } from '../types';

export const NOT_APPROVED_MESSAGE =
  'Your account is still waiting for admin approval. Patient tools unlock once it’s approved.';
export const AI_WAKING_MESSAGE = 'AI is waking up, try again in a minute.';

/** Replace the generic 403 text with the approval explanation. */
function explain<T>(res: ApiResponse<T>): ApiResponse<T> {
  if (res.status === 403) return { ...res, error: NOT_APPROVED_MESSAGE };
  return res;
}

// ——— Shared shapes ———

export interface CodeName {
  code: string;
  name: string;
}

export interface InboxItem {
  id: number;
  requested_at: string;
  expires_at: string;
  requester: {
    pseudonym: string;
    preferred_language: CodeName | null;
    timezone: string;
    country: CodeName | null;
    gender: string | null;
    age: number | null;
  };
}

export interface AssignedPatient {
  relationship_id: number;
  /** Patient profile id, as used by messaging. */
  patient_id: number;
  accepted_at: string | null;
  full_name: string;
  pseudonym: string;
  age: number | null;
  gender: string | null;
  phone_number: string | null;
  country: CodeName | null;
  city: { id?: number; name: string } | null;
  preferred_language: CodeName | null;
  timezone: string;
}

export interface HistoryItem {
  relationship_id: number;
  pseudonym: string;
  accepted_at: string | null;
  ended_at: string | null;
  ended_by: string;
  end_reason: string;
}

// Reason choices mirror the backend's TextChoices.
export const DECLINE_REASONS = [
  { value: 'outside_specializations', label: 'Outside my specializations' },
  { value: 'language_or_timezone_mismatch', label: 'Language or time-zone mismatch' },
  { value: 'case_type_not_taken', label: 'Not taking this type of case' },
  { value: 'other', label: 'Other' },
] as const;

export const END_REASONS = [
  { value: 'treatment_completed', label: 'Treatment completed' },
  { value: 'referred_elsewhere', label: 'Referred to another professional' },
  { value: 'other', label: 'Other' },
] as const;

export const NOT_ACCEPTING_REASONS = [
  { value: 'fully_booked', label: 'Fully booked' },
  { value: 'away', label: 'Away / on leave' },
  { value: 'other', label: 'Other' },
] as const;

export type DeclineReason = (typeof DECLINE_REASONS)[number]['value'];
export type EndReason = (typeof END_REASONS)[number]['value'];
export type NotAcceptingReason = (typeof NOT_ACCEPTING_REASONS)[number]['value'];

// ——— Requests inbox ———

/** GET /relationships/inbox/ — pending, unexpired requests (pseudonym only, no name). */
export async function getInbox() {
  return explain(await apiFetch<InboxItem[]>('/relationships/inbox/'));
}

/** POST /relationships/requests/{id}/accept/ */
export async function acceptRequest(id: number) {
  return explain(
    await apiFetch<{ id: number; status: string }>(`/relationships/requests/${id}/accept/`, { method: 'POST' })
  );
}

/** POST /relationships/requests/{id}/decline/ — reason is optional. */
export async function declineRequest(id: number, reason: DeclineReason | null) {
  return explain(
    await apiFetch<{ id: number; status: string }>(`/relationships/requests/${id}/decline/`, {
      method: 'POST',
      body: JSON.stringify(reason ? { reason } : {}),
    })
  );
}

// ——— Patients ———

/** GET /relationships/patients/ — accepted patients, with real identity. `search` matches the name. */
export async function getPatients(search = '') {
  const q = search ? `?${new URLSearchParams({ search })}` : '';
  return explain(await reusedGet<AssignedPatient[]>(`/relationships/patients/${q}`));
}

/** POST /relationships/patients/{id}/end/ — a reason is required. */
export async function endRelationship(relationshipId: number, reason: EndReason) {
  return explain(
    await apiFetch<HistoryItem>(`/relationships/patients/${relationshipId}/end/`, {
      method: 'POST',
      body: JSON.stringify({ reason }),
    })
  );
}

/** GET /relationships/history/ — ended relationships (pseudonym only). */
export async function getHistory() {
  return explain(await reusedGet<HistoryItem[]>('/relationships/history/'));
}

// ——— Availability ———

export interface Availability {
  accepting: boolean;
  reason: NotAcceptingReason | null;
}

/** GET /psychologists/me/availability/ */
export async function getAvailability() {
  return explain(await reusedGet<Availability>('/psychologists/me/availability/'));
}

/** PUT /psychologists/me/availability/ — a reason is required when accepting is false. */
export async function setAvailability(value: Availability) {
  return explain(
    await apiFetch<Availability>('/psychologists/me/availability/', {
      method: 'PUT',
      body: JSON.stringify(value.accepting ? { accepting: true } : value),
    })
  );
}

// ——— AI anxiety-risk prediction (decision support) ———

export const AI_OCCUPATIONS = [
  'Artist',
  'Athlete',
  'Chef',
  'Doctor',
  'Engineer',
  'Freelancer',
  'Lawyer',
  'Musician',
  'Nurse',
  'Scientist',
  'Student',
  'Teacher',
  'Other',
] as const;

/** Keys are the AI service's exact column names (with spaces). */
export interface AnxietyPredictionInput {
  Age: number;
  'Sleep Hours': number;
  'Physical Activity (hrs/week)': number;
  cups_of_coffee: number;
  cups_of_tea: number;
  energy_drinks: number;
  cans_of_soda: number;
  pss_uncontrollable: number;
  pss_confident: number;
  pss_going_your_way: number;
  pss_difficulties_piling_up: number;
  'Heart Rate (bpm)': number;
  'Breathing Rate (breaths/min)': number;
  'Therapy Sessions (per month)': number;
  'Diet Quality (1-10)': number;
  Occupation: (typeof AI_OCCUPATIONS)[number];
  'Family History of Anxiety': 'Yes' | 'No';
  /** Optional, recommendation wording only — the model never uses them. */
  Gender?: 'Female' | 'Male' | 'Other';
  'Alcohol Consumption (drinks/week)'?: number;
}

/** Optional keys an older backend (before the /patient-summary switch) rejects as unknown. */
const OPTIONAL_AI_KEYS = ['Gender', 'Alcohol Consumption (drinks/week)'] as const;

export type RiskClass = 'Low' | 'Medium' | 'High';

export type SeverityTier = 'Minimal (1-2)' | 'Mild (3-4)' | 'Moderate (5-6)' | 'High (7-8)' | 'Severe (9-10)';

export interface AnxietyPrediction {
  predicted_class: RiskClass;
  probabilities: Record<RiskClass, number>;
  uncertainty_flag: boolean;
  /** Why the flag is set: model_p_high, severe_sleep, abnormal_vital_signs. Drafts saved before 2026-11 lack it. */
  review_reasons?: string[];
  /** What the model and the safety rules reacted to, in order. Not causes. Drafts saved before 2026-12-27 lack it. */
  /** Whether a high heart or breathing rate was measured while moving. Context only: it never changes the class. */
  activity_check?: { state: 'active' | 'not_active' | 'unknown'; high_vitals: string[]; text: string };
  key_factors?: { feature: string; text: string; source: 'safety_rule' | 'model' }[];
  warnings: string[];
  estimated_caffeine_mg: number;
  estimated_stress_level: number;
  confidence: number;
  confidence_label: 'confident' | 'borderline';
  borderline_reasons: string[];
  borderline_between: string[] | null;
  // From the AI's /patient-summary. Absent until the backend forwards them
  // (docs/ai-recommendations-api-contract.md), so the page treats them as optional.
  caveat?: string;
  estimated_severity_tier?: SeverityTier;
  severity_tier_basis?: {
    method: string;
    share_of_matching_patients: number | null;
    matching_patients: number;
  };
  recommendation_bundle?: {
    exercises: string;
    sleep_schedule: string;
    nutrition: string;
  };
}

const post = (input: Partial<AnxietyPredictionInput>) =>
  apiFetch<AnxietyPrediction>('/ai/anxiety-prediction/', { method: 'POST', body: JSON.stringify(input) });

/** True if a 400 only complains that the optional keys "can't be set". */
function rejectedOnlyOptionalKeys(body: unknown): boolean {
  if (!body || typeof body !== 'object') return false;
  const keys = Object.keys(body);
  return keys.length > 0 && keys.every((k) => (OPTIONAL_AI_KEYS as readonly string[]).includes(k));
}

/** POST /ai/anxiety-prediction/ — 503 means the AI service is asleep. */
export async function predictAnxiety(input: AnxietyPredictionInput) {
  let res = await post(input);
  // An older backend refuses Gender / alcohol: retry with just the model's 17 inputs.
  if (res.status === 400 && rejectedOnlyOptionalKeys(res.errorBody)) {
    const required: Partial<AnxietyPredictionInput> = { ...input };
    for (const k of OPTIONAL_AI_KEYS) delete required[k];
    res = await post(required);
  }
  res = explain(res);
  if (res.status === 503) return { ...res, error: AI_WAKING_MESSAGE };
  return res;
}

// ——— Own profile ———

/** AHPC registration, read-only. "Verified" only when verified_at is set. */
export interface AhpcFields {
  /** "" on accounts from before AHPC numbers were asked for */
  ahpc_registration_number: string;
  ahpc_number_missing: boolean;
  verification_method: '' | 'manual_admin' | 'api';
  verified_at: string | null;
  registration_expiry_date: string | null;
  verification_failure_reason: string;
}

export interface MyPsychologistProfile extends AhpcFields {
  full_name: string;
  license_number: string;
  license_issuing_country: CodeName | null;
  license_issuing_authority: string;
  qualifications: string;
  specializations: { slug: string; name: string }[];
  years_of_experience: number | null;
  languages: CodeName[];
  country: CodeName | null;
  city: { id?: number; name: string } | null;
  timezone: string;
  gender: string | null;
  bio: string;
  /** Signed link that expires after a few minutes. */
  photo_url: string | null;
  documents: CredentialDocument[];
}

export interface CredentialDocument {
  id: number;
  kind: 'license' | 'degree' | 'other';
  file_type: string;
  size: number;
  uploaded_at: string;
}

/** What PATCH /psychologists/me/ can change. Licence fields are locked after registration. */
export interface ProfileUpdate {
  specializations: string[];
  years_of_experience: number;
  languages: string[];
  country: string;
  city: string;
  timezone: string;
  gender: string | null;
  bio: string;
}

/** GET /psychologists/me/ — works for pending psychologists too. */
export function getMyProfile() {
  return reusedGet<MyPsychologistProfile>('/psychologists/me/');
}

/** PATCH /psychologists/me/ */
export function updateMyProfile(changes: Partial<ProfileUpdate>) {
  return apiFetch<MyPsychologistProfile>('/psychologists/me/', { method: 'PATCH', body: JSON.stringify(changes) });
}

/** PUT /psychologists/me/photo/ — multipart, field "photo" (JPG, PNG or WEBP, 5 MB). */
export function setMyPhoto(file: File) {
  const body = new FormData();
  body.append('photo', file);
  return apiFetch<MyPsychologistProfile>('/psychologists/me/photo/', { method: 'PUT', body });
}

/** DELETE /psychologists/me/photo/ */
export function removeMyPhoto() {
  return apiFetch<MyPsychologistProfile>('/psychologists/me/photo/', { method: 'DELETE' });
}
