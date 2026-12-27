// ============================================================
// MindCare — SOS alerts (psychologist and admin). Module 6.12,
// MindCare Backend/docs/handoff/sos.md, "Admin".
// The list shows private patients by pseudonym. Opening one alert reveals the
// patient and their contact details, and is audited: open it only to follow up.
// ============================================================

import { apiFetch } from './api.service';
import type { Page } from './admin.service';

export type SosStatus = 'open' | 'cancelled' | 'followed_up' | 'closed';

export const SOS_STATUS_LABELS: Record<SosStatus, string> = {
  open: 'Open',
  cancelled: 'Cancelled by the patient',
  followed_up: 'Followed up',
  closed: 'Closed',
};

export const SOS_OUTCOMES = [
  { value: 'patient_safe', label: 'Patient confirmed safe' },
  { value: 'contacted_patient', label: 'Contacted the patient' },
  { value: 'referred_emergency_services', label: 'Referred to emergency services' },
  { value: 'false_alarm', label: 'False alarm' },
  { value: 'unreachable', label: 'Couldn’t reach the patient' },
  { value: 'other', label: 'Other' },
];

export const LOCATION_SOURCES: Record<string, string> = {
  device: 'from the patient’s device',
  profile_city: 'city on their profile, not a live location',
  profile_country: 'country on their profile, not a live location',
  none: 'no location',
};

export interface SosAlert {
  id: number;
  status: SosStatus;
  outcome: string;
  created_at: string;
  cancelled_at: string | null;
  followed_up_at: string | null;
  closed_at: string | null;
  patient: { id: number; role: string; display_name: string; is_real_name: boolean };
  city: string | null;
  country: string | null;
  location_source: string;
  has_coordinates: boolean;
  contacts_notified: number;
  psychologist_notified: boolean;
}

export interface SosAlertDetail extends SosAlert {
  /** Rounded to 3 decimals (about 100 m); cleared after 90 days. */
  latitude: number | null;
  longitude: number | null;
  patient_email: string;
  patient_phone: string | null;
}

const base = '/emergency/admin/sos';

/** status=open comes oldest first; everything else newest first. */
export const listSosAlerts = (status: SosStatus | '', page: number) =>
  apiFetch<Page<SosAlert>>(`${base}/?page=${page}${status ? `&status=${status}` : ''}`);
export const getSosAlert = (id: number) => apiFetch<SosAlertDetail>(`${base}/${id}/`);
export const followUpSos = (id: number) => apiFetch<SosAlert>(`${base}/${id}/follow-up/`, { method: 'POST' });
export const closeSos = (id: number, outcome: string) =>
  apiFetch<SosAlert>(`${base}/${id}/close/`, { method: 'POST', body: JSON.stringify({ outcome }) });

/** A current patient's alert from the last 30 days, as their psychologist sees it. */
export interface PatientSosAlert {
  id: number;
  created_at: string;
  status: SosStatus;
  relationship_id: number;
  patient_name: string;
}

export const listPatientSosAlerts = () => apiFetch<PatientSosAlert[]>('/emergency/psychologist/alerts/');
