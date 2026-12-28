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
export const ADMIN_NAV_ADMINS: AdminNavItem = { id: 'admins', label: 'Admins', route: ADMIN_ROUTES.ADMINS, icon: 'key' };

export const ADMIN_NAV_OPERATIONS: AdminNavItem[] = [
  { id: 'overview', label: 'Overview', route: ADMIN_ROUTES.OVERVIEW, icon: 'home' },
  { id: 'verifications', label: 'Verifications', route: ADMIN_ROUTES.VERIFICATIONS, icon: 'shield' },
  { id: 'therapists', label: 'Therapists', route: ADMIN_ROUTES.THERAPISTS, icon: 'code' },
  { id: 'users', label: 'Users', route: ADMIN_ROUTES.USERS, icon: 'users' },
];

export const ADMIN_NAV_TRUST_SAFETY: AdminNavItem[] = [
  { id: 'moderation', label: 'Moderation', route: ADMIN_ROUTES.MODERATION, icon: 'flag' },
  { id: 'safety-sos', label: 'Safety / SOS', route: ADMIN_ROUTES.SAFETY, icon: 'alert-triangle' },
  { id: 'chat-flags', label: 'Chat flags', route: ADMIN_ROUTES.CHAT_FLAGS, icon: 'flag' },
  { id: 'deletions', label: 'Deletion requests', route: ADMIN_ROUTES.DELETIONS, icon: 'users' },
  { id: 'ngo-partners', label: 'NGO partners', route: ADMIN_ROUTES.NGO_PARTNERS, icon: 'heart' },
];

export const ADMIN_NAV_PLATFORM: AdminNavItem[] = [
  { id: 'billing', label: 'Payments', route: ADMIN_ROUTES.BILLING, icon: 'file' },
  { id: 'content', label: 'Content', route: ADMIN_ROUTES.CONTENT, icon: 'file' },
  { id: 'settings', label: 'Settings', route: ADMIN_ROUTES.SETTINGS, icon: 'sun' },
  { id: 'cities', label: 'Cities', route: ADMIN_ROUTES.CITIES, icon: 'sun' },
];

