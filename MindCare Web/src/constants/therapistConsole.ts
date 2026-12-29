// ============================================================
// MindCare — Therapist Console routes and navigation
// ============================================================

import type {
  TherapistNavItem,
} from '../types/therapistConsole';

// ——— Console routes ———
export const CONSOLE_ROUTES = {
  TODAY: '/therapist/today',
  PATIENTS: '/therapist/patients',
  PATIENT_DETAIL: '/therapist/patients/:patientId',
  SCHEDULE: '/therapist/schedule',
  REQUESTS: '/therapist/requests',
  IN_SESSION: '/therapist/session',
  CARE_PLAN: '/therapist/care-plans/:patientId',
  MESSAGES: '/therapist/messages',
  ENQUIRIES: '/therapist/enquiries',
  WEEKLY_REPORT: '/therapist/reports/:patientId',
  CIRCLES: '/therapist/circles',
  ALERTS: '/therapist/alerts',
  PROFILE: '/therapist/profile',
  SETTINGS: '/therapist/settings',
  PATIENT_NOTES: '/therapist/patients/:rel/notes',
  PATIENT_AI_DRAFT: '/therapist/patients/:rel/ai-draft',
  AI_ASSESSMENT: '/therapist/ai-assessment',
} as const;

export const buildPatientDetailRoute = (patientId: string) => `/therapist/patients/${patientId}`;
export const buildPatientNotesRoute = (relationshipId: number) => `/therapist/patients/${relationshipId}/notes`;
export const buildAiDraftRoute = (relationshipId: number) => `/therapist/patients/${relationshipId}/ai-draft`;
export const buildCarePlanRoute = (patientId: string) => `/therapist/care-plans/${patientId}`;
export const buildWeeklyReportRoute = (patientId: string) => `/therapist/reports/${patientId}`;

// ——— Sidebar navigation ———
export const THERAPIST_NAV_PRACTICE: TherapistNavItem[] = [
  { id: 'today', label: 'Today', route: CONSOLE_ROUTES.TODAY, icon: 'home' },
  { id: 'patients', label: 'Patients', route: CONSOLE_ROUTES.PATIENTS, icon: 'users' },
  { id: 'schedule', label: 'Schedule', route: CONSOLE_ROUTES.SCHEDULE, icon: 'calendar' },
  { id: 'requests', label: 'Requests', route: CONSOLE_ROUTES.REQUESTS, icon: 'inbox' },
  { id: 'messages', label: 'Messages', route: CONSOLE_ROUTES.MESSAGES, icon: 'message' },
  { id: 'enquiries', label: 'Enquiries', route: CONSOLE_ROUTES.ENQUIRIES, icon: 'mail' },
];

export const THERAPIST_NAV_CARE: TherapistNavItem[] = [
  { id: 'alerts', label: 'SOS alerts', route: CONSOLE_ROUTES.ALERTS, icon: 'alert' },
  { id: 'ai-assessment', label: 'AI assessment', route: CONSOLE_ROUTES.AI_ASSESSMENT, icon: 'sparkles' },
  { id: 'circles', label: 'Community', route: CONSOLE_ROUTES.CIRCLES, icon: 'circle-users' },
  { id: 'care-plans', label: 'Care plans', route: CONSOLE_ROUTES.PATIENTS, icon: 'clipboard' }, // plans are per patient: open one from Patients
  { id: 'reports', label: 'Reports', route: CONSOLE_ROUTES.PATIENTS, icon: 'file' }, // reports are per patient: open one from Patients
];

export const THERAPIST_NAV_ACCOUNT: TherapistNavItem[] = [
  { id: 'profile', label: 'Profile & availability', route: CONSOLE_ROUTES.PROFILE, icon: 'sun' },
  { id: 'settings', label: 'Settings', route: CONSOLE_ROUTES.SETTINGS, icon: 'settings' },
];