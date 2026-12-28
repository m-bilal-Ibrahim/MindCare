// ============================================================
// MindCare — Community moderation (admin). Module 6.8,
// MindCare Backend/docs/handoff/community.md, "Admin endpoints".
// Errors (400/403/404/429) are shown as the backend sends them.
// ============================================================

import { apiFetch } from './api.service';
import type { Page } from './admin.service';

export type ApplicationStatus = 'pending' | 'approved' | 'rejected' | 'revoked';
export type CommunityStatus = 'open' | 'closed' | 'removed';
export type CaseStatus = 'open' | 'dismissed' | 'removed';
export type ContentKind = 'post' | 'comment' | 'activity' | 'community';
export type BanDays = 7 | 15 | 30;

/** ContentReason in the backend (reports and bans). */
export const CONTENT_REASONS = {
  self_harm: 'Self-harm or suicide risk',
  threats_or_violence: 'Threats or violence',
  harassment: 'Harassment or bullying',
  hate_speech: 'Hate speech',
  dangerous_advice: 'Dangerous or medical advice',
  privacy_breach: 'Shared private information',
  spam: 'Spam or selling',
  inappropriate_content: 'Inappropriate content',
  other: 'Something else',
} as const;
export type ContentReason = keyof typeof CONTENT_REASONS;

export const TOPICS: Record<string, string> = {
  anxiety: 'Anxiety',
  depression: 'Depression',
  stress: 'Stress',
  loneliness: 'Loneliness',
  grief: 'Grief and loss',
  recovery: 'Recovery',
  new_parents: 'New parents',
  family: 'Family',
  relationships: 'Relationships',
  work_study: 'Work and study',
  faith: 'Faith',
  wins: 'Success stories',
  other: 'Something else',
};

export interface PersonRef {
  user_id: number;
  name: string;
}

export interface CreatorApplication {
  id: number;
  applicant: PersonRef;
  status: ApplicationStatus;
  created_at: string;
  reviewed_at: string | null;
}

export interface CreatorApplicationDetail extends CreatorApplication {
  story: string;
  motivation: string;
  review_reason: string;
}

export interface AdminCommunity {
  id: number;
  name: string;
  description: string;
  topic: string;
  status: CommunityStatus;
  creator: PersonRef;
  created_at: string;
}

export interface CaseCommunity {
  id: number;
  name: string;
  description: string;
  status: CommunityStatus;
}

export interface ContentCase {
  id: number;
  kind: ContentKind;
  status: CaseStatus;
  is_priority: boolean;
  community: CaseCommunity;
  report_count: number;
  reasons: ContentReason[];
  created_at: string;
  resolved_at: string | null;
}

export interface CaseAuthor {
  user_id: number;
  name: string;
  is_anonymous: boolean;
  is_creator: boolean;
}

export interface CaseEntry {
  id: number;
  body: string;
  created_at: string;
  deleted: boolean;
  removed_by: string;
  author: CaseAuthor;
}

export interface ContentCaseDetail {
  case: Omit<ContentCase, 'community' | 'report_count' | 'reasons'>;
  content: {
    post: CaseEntry | null;
    comments: CaseEntry[];
    activity: {
      id: number;
      title: string;
      description: string;
      meeting_place: string;
      city: string;
      starts_at: string;
      status: string;
    } | null;
    community: CaseCommunity;
  };
  author: CaseAuthor & { removed_before: number; bans_before: number };
  reports: Array<{ id: number; reporter_user_id: number; reason: ContentReason; description: string; created_at: string }>;
}

export interface CommunityBan {
  id: number;
  user_id: number;
  name: string;
  reason: ContentReason;
  days: number;
  ends_at: string;
  lifted_at: string | null;
  created_at: string;
}

const C = '/communities/admin';
const M = '/moderation/admin';
const post = (body?: unknown) => ({ method: 'POST', body: body === undefined ? undefined : JSON.stringify(body) });

/** shortcut: first 50 only (max page size); add paging if a queue ever grows past that. */
async function list<T>(path: string) {
  const res = await apiFetch<T[] | Page<T>>(`${path}${path.includes('?') ? '&' : '?'}page_size=50`);
  return { ...res, data: res.data == null ? null : Array.isArray(res.data) ? res.data : res.data.results };
}

const qs = (params: Record<string, string>) => {
  const q = new URLSearchParams(Object.entries(params).filter(([, v]) => v)).toString();
  return q ? `?${q}` : '';
};

// Creator applications
export const listApplications = (status: ApplicationStatus | '') => list<CreatorApplication>(`${C}/applications/${qs({ status })}`);
export const getApplication = (id: number) => apiFetch<CreatorApplicationDetail>(`${C}/applications/${id}/`);
export const approveApplication = (id: number) => apiFetch<unknown>(`${C}/applications/${id}/approve/`, post());
/** reject / revoke: the reason is optional and shown to the applicant. */
export const reviewApplication = (id: number, action: 'reject' | 'revoke', reason: string) =>
  apiFetch<unknown>(`${C}/applications/${id}/${action}/`, post(reason ? { reason } : {}));

// Communities
export const listCommunities = (search: string, status: CommunityStatus | '') =>
  list<AdminCommunity>(`${C}/communities/${qs({ search, status })}`);
export const removeCommunity = (id: number) => apiFetch<unknown>(`${C}/communities/${id}/remove/`, post());

// Content cases
export const listCases = (status: CaseStatus | '') => list<ContentCase>(`${M}/content-cases/${qs({ status })}`);
export const getCase = (id: number) => apiFetch<ContentCaseDetail>(`${M}/content-cases/${id}/`);
export const dismissCase = (id: number) => apiFetch<unknown>(`${M}/content-cases/${id}/dismiss/`, post());
export const removeCase = (id: number) => apiFetch<unknown>(`${M}/content-cases/${id}/remove/`, post());
export const removeAndBan = (id: number, days: BanDays, reason: ContentReason) =>
  apiFetch<unknown>(`${M}/content-cases/${id}/remove-and-ban/`, post({ days, reason }));

// User reports and complaints (6.3, docs/handoff/admin-panel.md §4)
export type ReportStatus = 'open' | 'dismissed' | 'actioned';
export interface ReportParty {
  id: number;
  role: string;
  display_name: string;
  is_real_name: boolean;
}
export interface UserReport {
  id: number;
  reason: string;
  status: ReportStatus;
  created_at: string;
  resolved_at: string | null;
  reporter: ReportParty;
  reported_user: ReportParty;
  has_description: boolean;
}
export interface UserReportDetail extends UserReport {
  description: string;
  relationship_id: number;
  resolved_by_id: number | null;
  reported_user_is_active: boolean;
}
/** status=open comes oldest first. */
export const listReports = (status: ReportStatus | '') => list<UserReport>(`${M}/reports/${qs({ status })}`);
/** Opening a report reveals both people (audited). */
export const getReport = (id: number) => apiFetch<UserReportDetail>(`${M}/reports/${id}/`);
export const dismissReport = (id: number) => apiFetch<UserReport>(`${M}/reports/${id}/dismiss/`, post());
export const upholdReport = (id: number) => apiFetch<UserReport>(`${M}/reports/${id}/uphold/`, post());

// Bans
export const listBans = () => list<CommunityBan>(`${M}/community-bans/`);
export const liftBan = (id: number) => apiFetch<unknown>(`${M}/community-bans/${id}/lift/`, post());

// ——— Community for psychologists ———
// Same endpoints and shapes as patients (docs/handoff/community.md). Until the backend
// lets psychologists in it answers 403: docs/psychologist-community-api-contract.md.
export interface Community {
  id: number;
  name: string;
  description: string;
  topic: string;
  status: CommunityStatus;
  creator_name: string;
  member_count: number;
  created_at: string;
}
interface Author {
  name: string;
  is_anonymous: boolean;
  is_mine: boolean;
  is_creator: boolean;
  is_psychologist?: boolean;
}
export interface CommunityPost {
  id: number;
  body: string;
  author: Author;
  comment_count: number;
  reactions: { heart: number; hug: number };
  created_at: string;
}
export interface CommunityComment {
  id: number;
  body: string;
  author: Author;
  created_at: string;
}
export interface CommunityActivity {
  id: number;
  activity_type: string;
  title: string;
  description: string;
  meeting_place: string | null;
  starts_at: string;
  spots: number;
}
export interface ActivityInput {
  activity_type: string;
  title: string;
  description: string;
  meeting_place: string;
  city: number;
  starts_at: string;
  spots: number;
}
export const ACTIVITY_TYPES: Record<string, string> = { walk: 'Walk', coffee: 'Coffee', meal: 'Meal', hike: 'Hike', other: 'Other' };

const B = '/communities';
export const browseCommunities = (search: string, topic: string) => list<Community>(`${B}/${qs({ search, topic })}`);
export const listPosts = (id: number) => list<CommunityPost>(`${B}/${id}/posts/`);
/** A psychologist always writes under their own name. */
export const createPost = (id: number, body: string) => apiFetch<CommunityPost>(`${B}/${id}/posts/`, post({ body, is_anonymous: false }));
export const deletePost = (id: number) => apiFetch<null>(`${B}/posts/${id}/`, { method: 'DELETE' });
export const listComments = (postId: number) => list<CommunityComment>(`${B}/posts/${postId}/comments/`);
export const createComment = (postId: number, body: string) =>
  apiFetch<CommunityComment>(`${B}/posts/${postId}/comments/`, post({ body, is_anonymous: false }));
export const listActivities = (id: number) => list<CommunityActivity>(`${B}/${id}/activities/`);
export const createActivity = (id: number, body: ActivityInput) => apiFetch<CommunityActivity>(`${B}/${id}/activities/`, post(body));
export const reportPost = (id: number, reason: ContentReason) => apiFetch<unknown>(`${B}/reports/`, post({ target: 'post', id, reason }));
