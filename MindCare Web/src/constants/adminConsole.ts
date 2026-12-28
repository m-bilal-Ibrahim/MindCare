// ============================================================
// MindCare — Admin Console routes and navigation
// ============================================================

import type {
  AdminNavItem,
} from '../types/adminConsole';

// ——— Routes ———
export const ADMIN_ROUTES = {
  SIGN_IN: '/admin/sign-in',
  OVERVIEW: '/admin/overview',
  VERIFICATIONS: '/admin/verifications',
  THERAPISTS: '/admin/therapists',
  USERS: '/admin/users',
  MODERATION: '/admin/moderation',
  SAFETY: '/admin/safety',
  NGO_PARTNERS: '/admin/ngo-partners',
  BILLING: '/admin/billing',
  SETTINGS: '/admin/settings',
  ADMINS: '/admin/admins',
  CITIES: '/admin/cities',
  CHAT_FLAGS: '/admin/chat-flags',
  CONTENT: '/admin/content',
  DELETIONS: '/admin/deletion-requests',
} as const;

// ——— Sidebar navigation ———
/** Shown only to super-admins (the sidebar checks GET /accounts/admin/admins/). */
export const ADMIN_NAV_ADMINS: AdminNavItem = { id: 'admins', label: 'Admins', route: ADMIN_ROUTES.ADMINS, icon: 'key', hint: 'Add, promote or pause admin accounts' };

export const ADMIN_NAV_OPERATIONS: AdminNavItem[] = [
  { id: 'overview', label: 'Overview', route: ADMIN_ROUTES.OVERVIEW, icon: 'overview', hint: 'Today’s numbers: people, sign-ups and what is waiting' },
  { id: 'verifications', label: 'Verifications', route: ADMIN_ROUTES.VERIFICATIONS, icon: 'verify', hint: 'Check licences and approve psychologists and NGOs' },
  { id: 'therapists', label: 'Therapists', route: ADMIN_ROUTES.THERAPISTS, icon: 'therapist', hint: 'Every psychologist, their patients and availability' },
  { id: 'users', label: 'Users', route: ADMIN_ROUTES.USERS, icon: 'users', hint: 'Find any account and see or change its status' },
];

export const ADMIN_NAV_TRUST_SAFETY: AdminNavItem[] = [
  { id: 'moderation', label: 'Moderation', route: ADMIN_ROUTES.MODERATION, icon: 'moderate', hint: 'Review reported posts, comments and communities' },
  { id: 'safety-sos', label: 'Safety / SOS', route: ADMIN_ROUTES.SAFETY, icon: 'siren', hint: 'People who pressed SOS and still need a follow-up' },
  { id: 'chat-flags', label: 'Chat flags', route: ADMIN_ROUTES.CHAT_FLAGS, icon: 'chat', hint: 'Chats the safety check marked as worrying' },
  { id: 'deletions', label: 'Deletion requests', route: ADMIN_ROUTES.DELETIONS, icon: 'delete', hint: 'People who asked for their account to be deleted' },
  { id: 'ngo-partners', label: 'NGO partners', route: ADMIN_ROUTES.NGO_PARTNERS, icon: 'handshake', hint: 'Partner organisations we hand people over to' },
];

export const ADMIN_NAV_PLATFORM: AdminNavItem[] = [
  { id: 'billing', label: 'Payments', route: ADMIN_ROUTES.BILLING, icon: 'money', hint: 'Confirm transfers, refunds and receipts' },
  { id: 'content', label: 'Content', route: ADMIN_ROUTES.CONTENT, icon: 'book', hint: 'Quotes, duas, surahs and other app content' },
  { id: 'settings', label: 'Settings', route: ADMIN_ROUTES.SETTINGS, icon: 'gear', hint: 'Options for the whole platform' },
  { id: 'cities', label: 'Cities', route: ADMIN_ROUTES.CITIES, icon: 'pin', hint: 'Check and add the cities people can choose' },
];

