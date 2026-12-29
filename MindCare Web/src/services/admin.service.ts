// ============================================================
// MindCare — Admin console API: approvals, overview, users,
// psychologist directory and admin accounts.
// MindCare Backend/docs/handoff/admin-panel.md, admin-panel-2.md.
// ============================================================

import { apiFetch, flattenFieldErrors } from './api.service';
import type { ApiResponse } from '../types';
import type { AhpcFields, CodeName } from './psychologist.service';

/** 400s as the backend words them, without the field key in front. */
function explain<T>(res: ApiResponse<T>): ApiResponse<T> {
  if (res.status === 400 && res.errorBody) return { ...res, error: Object.values(flattenFieldErrors(res.errorBody)).join(' ') };
  return res;
}

export interface PendingPsychologist {
  id: number;
  email: string;
  full_name: string;
  role: 'psychologist';
  approval_status: 'pending';
  created_at: string;
  psychologist_profile: (AhpcFields & {
    /** admin user id */
    verified_by: number | null;
    /** Another psychologist account has the same AHPC number. */
    ahpc_number_duplicate: boolean;
    /** True while the CNIC can still be shown (until the decision). */
    cnic_available: boolean;
    ahpc_verification_url: string;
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
    /** Credential files uploaded at registration (metadata only; open with openCredentialDocument). */
    documents?: CredentialDocument[];
  }) | null;
}

export interface CredentialDocument {
  id: number;
  kind: 'license' | 'degree' | 'other';
  file_type: string;
  size: number;
  uploaded_at: string;
}

/**
 * GET /accounts/admin/documents/{id}/ — a signed link to one credential file,
 * valid for a few minutes. The backend records every opening in the audit trail.
 */
export async function openCredentialDocument(documentId: number) {
  const res = await apiFetch<{ id: number; kind: string; file_type: string; url: string; expires_in: number }>(
    `/accounts/admin/documents/${documentId}/`
  );
  if (res.status === 404) return { ...res, data: null, error: 'This document wasn’t found.' };
  return res;
}

export const REJECT_REASONS = [
  { value: 'license_unverified', label: 'License couldn’t be verified' },
  { value: 'incomplete_details', label: 'Details incomplete or incorrect' },
  { value: 'not_eligible', label: 'Not eligible (not a licensed psychologist)' },
  { value: 'other', label: 'Other' },
] as const;

export type RejectReason = (typeof REJECT_REASONS)[number]['value'];

/** GET /accounts/admin/pending/?role=psychologist — oldest first. */
export const getPendingPsychologists = () => apiFetch<PendingPsychologist[]>('/accounts/admin/pending/?role=psychologist');

// ——— NGO applications (same approve / reject endpoints as psychologists) ———

export interface PendingNgo {
  id: number;
  email: string;
  full_name: string;
  role: 'ngo';
  approval_status: 'pending';
  created_at: string;
  /** NGOProfileOwnerSerializer */
  ngo_profile: {
    representative_name: string;
    organization_name: string;
    registration_number: string;
    registration_country: CodeName | null;
    registering_authority: string;
    country: CodeName | null;
    city: { id?: number; name: string } | null;
    timezone: string;
    official_phone: string;
    official_email: string;
    website: string | null;
    description: string;
    service_areas: { country: CodeName | null; city: { id?: number; name: string } | null }[];
  } | null;
}

/** Same reason codes as psychologists; NGO wording. */
export const NGO_REJECT_REASONS = [
  { value: 'license_unverified', label: 'Registration couldn’t be verified' },
  { value: 'incomplete_details', label: 'Details incomplete or incorrect' },
  { value: 'not_eligible', label: 'Not eligible' },
  { value: 'other', label: 'Other' },
] as const;

/** GET /accounts/admin/pending/?role=ngo — oldest first. */
export const getPendingNgos = () => apiFetch<PendingNgo[]>('/accounts/admin/pending/?role=ngo');

/** GET /accounts/admin/{id}/cnic/ — audited on every call: only on a click, never keep the answer. */
export async function revealCnic(userId: number) {
  const res = await apiFetch<{ cnic: string }>(`/accounts/admin/${userId}/cnic/`);
  if (res.status === 404) return { ...res, data: null, error: 'This CNIC is no longer available.' };
  return res;
}

/** What the approving admin states about a psychologist's AHPC registration. */
export interface AhpcCheck {
  checked_on_ahpc_portal: true;
  registration_expiry_date?: string;
}

/** POST /accounts/admin/{id}/approve/ — `check` for psychologists only; NGOs send no body. */
export async function approveAccount(userId: number, check?: AhpcCheck) {
  return explain(
    await apiFetch<{ id: number; approval_status: string }>(`/accounts/admin/${userId}/approve/`, {
      method: 'POST',
      ...(check ? { body: JSON.stringify(check) } : {}),
    })
  );
}

/** POST /accounts/admin/{id}/reject/ — reason optional. */
export async function rejectAccount(userId: number, reason: RejectReason | null) {
  return explain(
    await apiFetch<{ id: number; approval_status: string }>(`/accounts/admin/${userId}/reject/`, {
      method: 'POST',
      body: JSON.stringify(reason ? { reason } : {}),
    })
  );
}

// ============================================================
// Overview + Users
// ============================================================

export type AccountRole = 'patient' | 'psychologist' | 'ngo';
export type AccountStatus = 'active' | 'pending' | 'rejected' | 'deactivated';

/** The backend hides counts of 1 to 4: show the string as it is, never add it up. */
export type Count = number | '<5';

/** Adds only real numbers: a "+" says hidden counts were left out, "—" that all of them were. */
export function totalCount(counts: Count[]): number | string {
  if (counts.length === 1) return counts[0];
  const sum = counts.reduce<number>((t, c) => (typeof c === 'number' ? t + c : t), 0);
  if (!counts.includes('<5')) return sum;
  return sum ? `${sum.toLocaleString()}+` : '—';
}

interface RoleCounts {
  total: Count;
  active: Count;
  pending: number;
  rejected: Count;
  deactivated: Count;
}

export interface AdminOverview {
  users: Record<AccountRole, RoleCounts>;
  pending_approvals: { psychologist: number; ngo: number };
  relationships: Record<string, Count>;
  open_reports: number;
  open_sos_count: number;
  weekly_signups: { week_start: string; patient: Count; psychologist: Count; ngo: Count }[];
  sessions_per_day: { date: string; sessions: Count }[];
  top_communities: { id: number; name: string; members: Count }[];
  recent_account_actions: {
    id: number;
    role: AccountRole;
    display_name: string;
    is_real_name: boolean;
    action: 'deactivated' | 'rejected';
    at: string;
  }[];
}

export interface AdminUserRow {
  id: number;
  role: AccountRole;
  display_name: string;
  /** false for a private patient: display_name is their pseudonym */
  is_real_name: boolean;
  /** null for a private patient */
  email: string | null;
  approval_status: 'approved' | 'pending' | 'rejected';
  is_active: boolean;
  created_at: string;
  last_login: string | null;
}

export interface AdminUserDetail {
  id: number;
  role: AccountRole;
  identity: { id: number; role: string; display_name: string; is_real_name: boolean };
  email: string;
  approval_status: 'approved' | 'pending' | 'rejected';
  is_active: boolean;
  created_at: string;
  last_login: string | null;
  patient: { pseudonym: string; is_profile_public: boolean; country: string | null } | null;
  psychologist_profile: PendingPsychologist['psychologist_profile'];
  ngo_profile: Record<string, unknown> | null;
}

export interface Page<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

export interface AdminUsersQuery {
  role?: AccountRole;
  status?: AccountStatus;
  search?: string;
  page?: number;
  pageSize?: number;
}

export const DEACTIVATE_REASONS = [
  { value: 'policy_violation', label: 'Broke platform policies' },
  { value: 'report_upheld', label: 'A report against them was upheld' },
  { value: 'user_request', label: 'The user asked for it' },
  { value: 'other', label: 'Other' },
] as const;

export type DeactivateReason = (typeof DEACTIVATE_REASONS)[number]['value'];

const ACCOUNT_NOT_FOUND = 'This account wasn’t found. It may have been removed — refresh the list.';

/** A 404 here means the account is gone; other errors keep the backend's message. */
function adminExplain<T>(res: ApiResponse<T>): ApiResponse<T> {
  if (res.status === 404) return { ...res, data: null, error: ACCOUNT_NOT_FOUND };
  return explain(res);
}

/** GET /accounts/admin/overview/ — counts only, no names or health data. */
export async function getAdminOverview(range?: { days: 7 | 30 | 90; weeks: 4 | 12 | 26 | 52 }) {
  const q = range ? `?days=${range.days}&weeks=${range.weeks}` : '';
  return apiFetch<AdminOverview>(`/accounts/admin/overview/${q}`);
}

/** GET /dashboard/admin-overview/ — the overview (30 days, 12 weeks), the oldest applications and open moderation cases in one call. */
export const getAdminDashboard = () =>
  apiFetch<{
    overview: AdminOverview;
    pending_applications: {
      id: number;
      role: 'psychologist' | 'ngo';
      full_name: string;
      organization_name: string | null;
      submitted_at: string;
    }[];
    open_content_cases: number;
  }>('/dashboard/admin-overview/');

function usersParams(q: AdminUsersQuery) {
  const p = new URLSearchParams();
  if (q.role) p.set('role', q.role);
  if (q.status) p.set('status', q.status);
  if (q.search?.trim()) p.set('search', q.search.trim());
  if (q.page && q.page > 1) p.set('page', String(q.page));
  if (q.pageSize) p.set('page_size', String(q.pageSize));
  const s = p.toString();
  return s ? `?${s}` : '';
}

/** GET /accounts/admin/users/ — newest first, 20 per page. Patients are found by pseudonym only. */
export async function listAdminUsers(q: AdminUsersQuery) {
  return apiFetch<Page<AdminUserRow>>(`/accounts/admin/users/${usersParams(q)}`);
}

/** Every row matching the filters (50 per request), for Export. */
export async function listAllAdminUsers(q: Omit<AdminUsersQuery, 'page' | 'pageSize'>): Promise<ApiResponse<AdminUserRow[]>> {
  const rows: AdminUserRow[] = [];
  for (let page = 1; page <= 200; page++) {
    const res = await listAdminUsers({ ...q, page, pageSize: 50 });
    if (!res.data) return { ...res, data: null };
    rows.push(...res.data.results);
    if (!res.data.next) break;
  }
  return { data: rows, error: null, status: 200, loading: false };
}

/** GET /accounts/admin/users/{id}/ — opening a private patient reveals them; the backend audits it. */
export async function getAdminUser(userId: number) {
  return adminExplain(await apiFetch<AdminUserDetail>(`/accounts/admin/users/${userId}/`));
}

/** POST /accounts/admin/users/{id}/deactivate/ — ends their care relationships. */
export async function deactivateUser(userId: number, reason: DeactivateReason | null) {
  return adminExplain(
    await apiFetch<{ id: number; approval_status: string; is_active: boolean }>(`/accounts/admin/users/${userId}/deactivate/`, {
      method: 'POST',
      body: JSON.stringify(reason ? { reason } : {}),
    })
  );
}

/** POST /accounts/admin/users/{id}/reactivate/ — care relationships that ended stay ended. */
export async function reactivateUser(userId: number) {
  return adminExplain(
    await apiFetch<{ id: number; approval_status: string; is_active: boolean }>(`/accounts/admin/users/${userId}/reactivate/`, {
      method: 'POST',
    })
  );
}

// ============================================================
// Managing admins (super-admins only) — backend PR #67,
// docs/handoff/admin-panel-2.md §2. Ordinary admins get 403
// "Only a super-admin can do this." on every call.
// ============================================================

export interface AdminAccount {
  id: number;
  email: string;
  full_name: string;
  is_super_admin: boolean;
  is_active: boolean;
  must_change_password: boolean;
  /** Set only for an admin who hasn't used their invite link yet. */
  invite_status?: 'pending' | 'expired' | 'revoked' | null;
  created_at: string;
  last_login: string | null;
}

export const NOT_SUPER_ADMIN = 'Only a super-admin can do this.';

function superExplain<T>(res: ApiResponse<T>): ApiResponse<T> {
  if (res.status === 404) return { ...res, data: null, error: 'No admin with that id.' };
  return res;
}

/** GET /accounts/admin/admins/ — oldest first. 403 = the caller isn't a super-admin. */
export async function listAdmins() {
  return apiFetch<AdminAccount[]>('/accounts/admin/admins/');
}

let superAdminCheck: Promise<boolean> | null = null;
let superAdminKnown = false;
/** The last answer, at once: the menu then has the same items from its first frame. */
export const knownSuperAdmin = () => superAdminKnown;
/** True if the signed-in admin is a super-admin (one call per page load, as the handoff suggests). */
export function isSuperAdmin(): Promise<boolean> {
  superAdminCheck ??= listAdmins().then((r) => {
    if (r.status === 0 || (r.status ?? 0) >= 500) superAdminCheck = null; // retry later on network errors
    superAdminKnown = !!r.data;
    return superAdminKnown;
  });
  return superAdminCheck;
}
export function resetSuperAdminCheck() {
  superAdminCheck = null;
  superAdminKnown = false;
}

/** POST /accounts/admin/admins/ — emails an invite link; with ADMIN_INVITES_ENABLED off, returns temporary_password once instead. */
export async function createAdmin(email: string, fullName: string) {
  return apiFetch<AdminAccount & { temporary_password?: string }>('/accounts/admin/admins/', {
    method: 'POST',
    body: JSON.stringify({ email, full_name: fullName }),
  });
}

const adminAction = async (path: string) =>
  superExplain(await apiFetch<AdminAccount>(path, { method: 'POST' }));

/** POST /accounts/admin/admins/{id}/promote/ */
export const promoteAdmin = (id: number) => adminAction(`/accounts/admin/admins/${id}/promote/`);
/** POST /accounts/admin/admins/me/demote/ — step down yourself (not the last super-admin). */
export const demoteSelf = () => adminAction('/accounts/admin/admins/me/demote/');
/** POST /accounts/admin/admins/{id}/deactivate/ — ordinary admins only; signs them out. */
export const deactivateAdmin = (id: number) => adminAction(`/accounts/admin/admins/${id}/deactivate/`);
/** POST /accounts/admin/admins/{id}/reactivate/ */
export const reactivateAdmin = (id: number) => adminAction(`/accounts/admin/admins/${id}/reactivate/`);
/** New link (also restores a revoked invite); the old one stops working. */
export const resendInvite = (id: number) => adminAction(`/accounts/admin/admins/${id}/invite/resend/`);
/** Kills the link and deactivates the account. */
export const revokeInvite = (id: number) => adminAction(`/accounts/admin/admins/${id}/invite/revoke/`);

/** POST /accounts/admin/activate/ — public; the token comes from the invite email. */
export const activateAdmin = (token: string, newPassword: string) =>
  apiFetch<{ detail: string }>('/accounts/admin/activate/', {
    method: 'POST',
    body: JSON.stringify({ token, new_password: newPassword }),
    skipAuth: true,
  });

// ——— Psychologist directory (counts only, never which patients) ———

export interface AdminPsychologist {
  id: number;
  full_name: string;
  email: string;
  approval_status: 'approved' | 'pending' | 'rejected';
  is_active: boolean;
  is_accepting_patients: boolean;
  not_accepting_reason: string | null;
  current_patient_count: number;
  pending_request_count: number;
  last_active: 'today' | 'this_week' | 'this_month' | 'over_a_month' | 'never';
  /** country code */
  country: string | null;
  city: string | null;
  years_of_experience: number | null;
  specializations: string[];
  created_at: string;
  ahpc_number_missing: boolean;
  verified_at: string | null;
  registration_expiry_date: string | null;
}

/** GET /accounts/admin/psychologists/ — by name, 20 per page. */
export function listAdminPsychologists(q: { status?: AccountStatus; accepting?: boolean; search?: string; page?: number }) {
  const p = new URLSearchParams();
  if (q.status) p.set('status', q.status);
  if (q.accepting !== undefined) p.set('accepting', String(q.accepting));
  if (q.search?.trim()) p.set('search', q.search.trim());
  if (q.page && q.page > 1) p.set('page', String(q.page));
  return apiFetch<Page<AdminPsychologist>>(`/accounts/admin/psychologists/?${p}`);
}
