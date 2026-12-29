// ============================================================
// MindCare — API Service Layer
// All HTTP calls live here.
// ============================================================

import { API_BASE_URL } from '../constants';
import { getAccessToken, getRefreshToken, isExpired, saveTokens, setMustChangePassword, decodeClaims } from './tokens';

/** The backend's 403 for an admin still on a temporary password (code password_change_required). */
export const PASSWORD_CHANGE_REQUIRED_DETAIL = 'Change your temporary password before continuing.';
/** Fired on window when that 403 arrives, so the session can send the user to the password screen. */
export const PASSWORD_CHANGE_REQUIRED_EVENT = 'mc:password-change-required';
import type {
  RegisterPayload,
  RegisteredUser,
  ApiResponse,
  StoryEntry,
  StorySubmission,
  ContactMessage,
  PlatformStats,
} from '../types';

// ——— Generic fetch wrapper ———
// Auth is a Bearer JWT (no cookies), so requests go without credentials —
// the backend's CORS config (CORS_ALLOW_CREDENTIALS = False) requires that.

/** Turn a DRF error body into one readable message, shown to the user as-is. */
function errorMessage(body: unknown, status: number): string {
  if (body && typeof body === 'object') {
    const b = body as Record<string, unknown>;
    const first = (v: unknown) => (Array.isArray(v) ? String(v[0]) : typeof v === 'string' ? v : null);
    const detail = first(b.detail) ?? first(b.non_field_errors) ?? first(b.message);
    if (detail) return detail;
    const [field, value] = Object.entries(b)[0] ?? [];
    const fieldMsg = first(value);
    if (field && fieldMsg) return `${field}: ${fieldMsg}`;
  }
  return `Request failed (${status}).`;
}

/** Fired when the backend no longer accepts the refresh token (expired or revoked). */
export const SESSION_ENDED_EVENT = 'mc:session-ended';

// One refresh at a time, shared by concurrent requests.
let refreshing: Promise<boolean> | null = null;

/** Swap the refresh token for a new pair (POST /accounts/refresh/). */
export function refreshTokens(): Promise<boolean> {
  refreshing ??= (async () => {
    const refresh = getRefreshToken();
    if (!refresh) return false;
    if (isExpired(refresh, 0)) {
      window.dispatchEvent(new Event(SESSION_ENDED_EVENT));
      return false;
    }
    try {
      const res = await fetch(`${API_BASE_URL}/accounts/refresh/`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ refresh }),
      });
      if (res.status === 401) {
        // Another tab may have just swapped this token for a new pair: then ours is simply old.
        const current = getRefreshToken();
        if (current && current !== refresh) return true;
        window.dispatchEvent(new Event(SESSION_ENDED_EVENT));
      }
      if (!res.ok) return false; // server asleep or failing: the session itself is still good
      const data = (await res.json()) as { access?: string; refresh?: string };
      if (!data.access) return false;
      saveTokens(data.access, data.refresh ?? refresh); // refresh tokens rotate
      return true;
    } catch {
      return false;
    }
  })().finally(() => {
    refreshing = null;
  });
  return refreshing;
}

// Recent answers of reads that many screens repeat, so going back to a page is instant.
const REUSE_MS = 60_000;
const recent = new Map<string, { at: number; answer: Promise<ApiResponse<unknown>> }>();

/**
 * GET that reuses an answer from the last minute (and shares one that is still loading).
 * Any change sent to the backend forgets them all. Not for data that must be live
 * (SOS alerts, requests, messages, notes).
 */
export function reusedGet<T>(endpoint: string): Promise<ApiResponse<T>> {
  const key = `${decodeClaims(getAccessToken())?.userId ?? ''} ${endpoint}`;
  // A cancellable read is never shared: cancelling it would leave the others waiting.
  if (latestKey) return apiFetch<T>(endpoint);
  const hit = recent.get(key);
  if (hit && Date.now() - hit.at < REUSE_MS) return hit.answer as Promise<ApiResponse<T>>;
  const answer = apiFetch<T>(endpoint);
  recent.set(key, { at: Date.now(), answer });
  answer.then((res) => {
    if (res.error && recent.get(key)?.answer === answer) recent.delete(key); // let "Try again" really try
  });
  return answer;
}

// Set while a `latest()` call starts its request.
let latestKey: string | null = null;
const inFlight = new Map<string, AbortController>();

/**
 * Runs a list read and cancels the earlier one with the same key and path (a search or
 * filter that was changed). The cancelled call's promise never settles, so stale rows can't land.
 */
export function latest<T>(key: string, call: () => Promise<T>): Promise<T> {
  latestKey = key;
  try {
    return call(); // apiFetch reads the key before its first await
  } finally {
    latestKey = null;
  }
}

async function apiFetch<T>(
  endpoint: string,
  options: RequestInit & { skipAuth?: boolean } = {}
): Promise<ApiResponse<T>> {
  if (!API_BASE_URL) {
    return { data: null, error: 'API base URL is not configured (VITE_API_BASE_URL).', loading: false };
  }
  const { skipAuth, ...init } = options;
  const changes = !!init.method && init.method !== 'GET';
  if (changes) recent.clear();

  // With the path: two lists on one page (helplines, hospitals) must never cancel each other.
  const key = changes || !latestKey ? null : `${latestKey} ${endpoint.split('?')[0]}`;
  latestKey = null;
  let cancel: AbortController | undefined;
  if (key) {
    inFlight.get(key)?.abort();
    cancel = new AbortController();
    inFlight.set(key, cancel);
    init.signal = cancel.signal;
  }
  const cancelled = () => new Promise<never>(() => {});

  const send = async () => {
    const token = skipAuth ? null : getAccessToken();
    return fetch(`${API_BASE_URL}${endpoint}`, {
      ...init,
      headers: {
        // FormData sets its own multipart Content-Type (with the boundary).
        ...(init.body instanceof FormData ? {} : { 'Content-Type': 'application/json' }),
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
        ...init.headers,
      },
    });
  };

  try {
    if (!skipAuth && getRefreshToken() && isExpired(getAccessToken())) await refreshTokens();
    let response = await send();
    // Access token rejected (expired early / rotated) — refresh once and retry.
    if (response.status === 401 && !skipAuth && getRefreshToken() && (await refreshTokens())) {
      response = await send();
    }

    const body = await response.json().catch(() => null);
    if (cancel?.signal.aborted) return cancelled();
    if (changes) recent.clear(); // drop reads that raced with the change
    if (response.status === 403 && (body as { detail?: unknown } | null)?.detail === PASSWORD_CHANGE_REQUIRED_DETAIL) {
      setMustChangePassword(true);
      window.dispatchEvent(new Event(PASSWORD_CHANGE_REQUIRED_EVENT));
    }
    if (!response.ok) {
      return { data: null, error: errorMessage(body, response.status), errorBody: body, status: response.status, loading: false };
    }
    return { data: body as T, error: null, status: response.status, loading: false };
  } catch {
    if (cancel?.signal.aborted) return cancelled();
    return {
      data: null,
      error: 'Couldn’t reach MindCare’s servers. Check your connection and try again.',
      status: 0,
      loading: false,
    };
  }
}

// ——— Auth ———

/**
 * POST /accounts/login/ → { access, refresh, must_change_password }. The access token
 * carries a "role" claim; must_change_password is true only for an admin a
 * super-admin just created (temporary password).
 */
export function login(email: string, password: string) {
  return apiFetch<{ access: string; refresh: string; must_change_password?: boolean }>('/accounts/login/', {
    method: 'POST',
    body: JSON.stringify({ email, password }),
    skipAuth: true,
  });
}

/** POST /accounts/login/google/ — approved psychologists only (docs/google-sign-in-api-contract.md). Same answer as login. */
export function loginWithGoogle(credential: string) {
  return apiFetch<{ access: string; refresh: string; must_change_password?: boolean }>('/accounts/login/google/', {
    method: 'POST',
    body: JSON.stringify({ credential }),
    skipAuth: true,
  });
}

/**
 * POST /accounts/password/change/ — any signed-in user. 200 = a new token pair
 * (every other session, on every device, is signed out). 400 bodies are keyed
 * current_password / new_password with the backend's messages.
 */
export function changePassword(currentPassword: string, newPassword: string) {
  return apiFetch<{ access: string; refresh: string; must_change_password?: boolean }>('/accounts/password/change/', {
    method: 'POST',
    body: JSON.stringify({ current_password: currentPassword, new_password: newPassword }),
  });
}

/**
 * POST /accounts/password/reset/ — emails a 6-digit reset code. Always 200 (same answer
 * whether or not the email has an account); 400 only for a malformed email.
 */
export function requestPasswordReset(email: string) {
  return apiFetch<{ detail: string }>('/accounts/password/reset/', {
    method: 'POST',
    body: JSON.stringify({ email }),
    skipAuth: true,
  });
}

/** POST /accounts/password/reset/confirm/ — 200 signs every session out. 400 keys: code, new_password, email. */
export function confirmPasswordReset(email: string, code: string, newPassword: string) {
  return apiFetch<{ detail: string }>('/accounts/password/reset/confirm/', {
    method: 'POST',
    body: JSON.stringify({ email, code, new_password: newPassword }),
    skipAuth: true,
  });
}

/** POST /accounts/logout/ — blacklists the refresh token server-side. Best effort. */
export async function logoutRequest(): Promise<void> {
  const refresh = getRefreshToken();
  if (refresh) await apiFetch('/accounts/logout/', { method: 'POST', body: JSON.stringify({ refresh }) });
}

/**
 * GET /reference/{kind}/ — public lists the register form must pick from.
 * Rows are { slug, name } (specializations) or { code, name } (languages,
 * countries); normalised to { value, label }. Returns null on failure.
 */
export async function getReferenceList(
  kind: 'specializations' | 'languages' | 'countries'
): Promise<{ value: string; label: string }[] | null> {
  const res = await apiFetch<{ slug?: string; code?: string; name?: string }[]>(`/reference/${kind}/`, {
    method: 'GET',
    skipAuth: true,
  });
  if (!Array.isArray(res.data)) return null;
  return res.data
    .map((r) => ({ value: String(r.slug ?? r.code ?? ''), label: String(r.name ?? r.slug ?? r.code ?? '') }))
    .filter((o) => o.value);
}

export interface CityOption {
  id: number;
  name: string;
}

const cityCache = new Map<string, CityOption[]>();

/**
 * GET /reference/cities/?country=PK&search=lah — public, verified cities only,
 * names starting with `search`, at most 20. Returns null on failure (the
 * field then just works as free text).
 */
export async function searchCities(country: string, search: string): Promise<CityOption[] | null> {
  const key = `${country.toUpperCase()}|${search.trim().toLowerCase()}`;
  const hit = cityCache.get(key);
  if (hit) return hit;
  const params = new URLSearchParams({ country: country.toUpperCase() });
  if (search.trim()) params.set('search', search.trim());
  const res = await apiFetch<{ id: number; name: string }[]>(`/reference/cities/?${params}`, { method: 'GET', skipAuth: true });
  if (!Array.isArray(res.data)) return null;
  const rows = res.data.map((c) => ({ id: c.id, name: c.name }));
  cityCache.set(key, rows);
  return rows;
}

/** Provinces and territories of Pakistan, for NGO coverage. */
export const getProvinces = () => apiFetch<{ code: string; name: string }[]>('/reference/provinces/', { skipAuth: true });

/**
 * POST /accounts/register/ — JSON body per the backend contract.
 * 201 on success (no tokens: sign in afterwards). Psychologist and NGO
 * accounts come back approval_status "pending" until an admin approves.
 */
export interface CredentialFiles {
  license?: File | null;
  degree?: File | null;
  /** at most 3 */
  others?: File[];
}

/**
 * POST /accounts/register/email-code/ — emails a 6-digit sign-up code
 * (docs/signup-email-code-api-contract.md). 404 means the backend doesn't offer it yet.
 */
export function sendSignupEmailCode(email: string, role: 'psychologist' | 'ngo' | 'patient') {
  return apiFetch<{ detail?: string; resend_in?: number }>('/accounts/register/email-code/', {
    method: 'POST',
    body: JSON.stringify({ email, role }),
    skipAuth: true,
  });
}

/** POST /accounts/register/email-code/verify/ — checks the code without using it up. */
export function verifySignupEmailCode(email: string, code: string) {
  return apiFetch<{ verified: boolean }>('/accounts/register/email-code/verify/', {
    method: 'POST',
    body: JSON.stringify({ email, code }),
    skipAuth: true,
  });
}

export function register(payload: RegisterPayload, files?: CredentialFiles) {
  const hasFiles = !!(files && (files.license || files.degree || files.others?.length));
  if (!hasFiles) {
    return apiFetch<RegisteredUser>('/accounts/register/', {
      method: 'POST',
      body: JSON.stringify(payload),
      skipAuth: true,
    });
  }
  // Psychologist with credential files: multipart, the JSON body in a "data" part
  // plus license_document, degree_document and up to 3 other_documents.
  const body = new FormData();
  body.append('data', JSON.stringify(payload));
  if (files!.license) body.append('license_document', files!.license);
  if (files!.degree) body.append('degree_document', files!.degree);
  for (const f of files!.others ?? []) body.append('other_documents', f);
  return apiFetch<RegisteredUser>('/accounts/register/', { method: 'POST', body, skipAuth: true });
}

/**
 * Flatten a DRF 400 body into { "email": msg, "profile.city": msg,
 * "profile.service_areas.1.city": msg, … } so forms can show each error
 * next to its field. Non-field errors land under "_".
 */
export function flattenFieldErrors(body: unknown, prefix = ''): Record<string, string> {
  const out: Record<string, string> = {};
  const walk = (value: unknown, path: string) => {
    if (typeof value === 'string') {
      out[path || '_'] ??= value;
    } else if (Array.isArray(value)) {
      if (value.every((v) => typeof v === 'string')) {
        if (value.length) out[path || '_'] ??= value.join(' ');
      } else {
        value.forEach((v, i) => walk(v, path ? `${path}.${i}` : String(i)));
      }
    } else if (value && typeof value === 'object') {
      for (const [k, v] of Object.entries(value)) {
        const key = k === 'non_field_errors' || k === 'detail' ? path : path ? `${path}.${k}` : k;
        walk(v, key);
      }
    }
  };
  walk(body, prefix);
  return out;
}

export async function getTherapists(): Promise<ApiResponse<{ id: string; name: string; specialty: string }[]>> {
  // TODO: return apiFetch('/therapists');
  return new Promise((resolve) =>
    setTimeout(() => {
      resolve({
        data: [
          { id: 't1', name: 'Dr. Tariq', specialty: 'Anxiety' },
          { id: 't2', name: 'Dr. Aisha', specialty: 'Depression' },
          { id: 't3', name: 'Dr. Sana', specialty: 'Trauma' },
        ],
        error: null,
        loading: false,
      });
    }, 600)
  );
}

// ——— Stories ———
// Until the backend exposes a stories endpoint, submissions are kept on this
// device so the author sees their story (marked "awaiting review") right away.

const MY_STORIES_KEY = 'mc_my_stories';
const STORY_COLORS = ['bg-emerald-700', 'bg-rose-400', 'bg-amber-600', 'bg-violet-500', 'bg-sky-600', 'bg-orange-500'];

export function getMyStories(): StoryEntry[] {
  try {
    const raw = localStorage.getItem(MY_STORIES_KEY);
    const parsed: unknown = raw ? JSON.parse(raw) : [];
    return Array.isArray(parsed) ? (parsed as StoryEntry[]) : [];
  } catch {
    return [];
  }
}

export async function submitStory(payload: StorySubmission): Promise<ApiResponse<StoryEntry>> {
  // TODO: return apiFetch('/stories', { method: 'POST', body: JSON.stringify(payload) });
  const name = payload.name.trim() || 'Anonymous';
  const story: StoryEntry = {
    id: `my-story-${Date.now()}`,
    quote: payload.quote.trim(),
    name,
    age: payload.age,
    location: payload.location.trim(),
    tag: payload.tag,
    avatarInitials: `${name.charAt(0).toUpperCase()}${payload.age ? Math.floor(payload.age / 10) : ''}`,
    avatarColor: STORY_COLORS[Math.floor(Math.random() * STORY_COLORS.length)],
    pending: true,
  };

  return new Promise((resolve) =>
    setTimeout(() => {
      try {
        localStorage.setItem(MY_STORIES_KEY, JSON.stringify([story, ...getMyStories()]));
      } catch {
        // Storage unavailable (private mode) — the story still shows for this visit.
      }
      resolve({ data: story, error: null, loading: false });
    }, 700)
  );
}

// ——— Public platform stats ———
// Backend contract: GET /stats/public/ → { people_in_care, verified_therapists, cities }
// (aggregate counts only, no auth). Until that endpoint is live, or if it
// fails, every count shows 0 rather than a made-up figure.

export const EMPTY_PLATFORM_STATS: PlatformStats = { people_in_care: 0, verified_therapists: 0, cities: 0 };

const toCount = (v: unknown) => (typeof v === 'number' && Number.isFinite(v) && v > 0 ? Math.floor(v) : 0);

export async function getPlatformStats(): Promise<PlatformStats> {
  const res = await apiFetch<Partial<PlatformStats>>('/stats/public/');
  if (!res.data) return EMPTY_PLATFORM_STATS;
  return {
    people_in_care: toCount(res.data.people_in_care),
    verified_therapists: toCount(res.data.verified_therapists),
    cities: toCount(res.data.cities),
  };
}

// ——— App download link (Get started page) ———

export async function requestAppLink(email: string): Promise<ApiResponse<{ sent: true }>> {
  // TODO: needs a backend endpoint that emails the download link; until then nothing is sent.
  void email;
  return new Promise((resolve) =>
    setTimeout(() => resolve({ data: { sent: true }, error: null, loading: false }), 600)
  );
}

// ——— Contact ———

/** POST /contact/ — public. Spec for the backend: docs/contact-api-contract.md (404 until it exists). */
export function sendContactMessage(payload: ContactMessage) {
  return apiFetch<{ detail: string }>('/contact/', {
    method: 'POST',
    body: JSON.stringify(payload),
    skipAuth: true,
  });
}

export { apiFetch };
