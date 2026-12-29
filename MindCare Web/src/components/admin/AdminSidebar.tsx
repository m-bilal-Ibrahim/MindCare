// ============================================================
// MindCare — Admin Console Sidebar (shared across all admin screens)
// ============================================================

import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  BadgeCheck,
  Banknote,
  BookOpen,
  Gavel,
  Handshake,
  KeyRound,
  LayoutDashboard,
  MapPin,
  MessageSquareWarning,
  Settings,
  Siren,
  Stethoscope,
  UserX,
  Users,
} from 'lucide-react';
import ConsoleSidebar, { type NavIcon } from '../console/ConsoleSidebar';
import {
  ADMIN_NAV_OPERATIONS,
  ADMIN_NAV_TRUST_SAFETY,
  ADMIN_NAV_PLATFORM,
  ADMIN_NAV_ADMINS,
  ADMIN_ROUTES,
} from '../../constants/adminConsole';
import { isSuperAdmin, knownSuperAdmin } from '../../services/admin.service';
import { useAdminAuth } from '../../utils/adminAuthGuard';

// One icon, colour and movement per page (movements: .mc-ico-* in index.css).
const ICON_MAP: Record<string, NavIcon> = {
  overview: { icon: LayoutDashboard, tint: 'bg-sky-500/35 text-sky-100', move: 'mc-ico-pulse' },
  verify: { icon: BadgeCheck, tint: 'bg-emerald-500/35 text-emerald-100', move: 'mc-ico-stamp' },
  therapist: { icon: Stethoscope, tint: 'bg-violet-500/35 text-violet-100', move: 'mc-ico-swing' },
  users: { icon: Users, tint: 'bg-cyan-500/35 text-cyan-100', move: 'mc-ico-bob' },
  moderate: { icon: Gavel, tint: 'bg-amber-500/35 text-amber-100', move: 'mc-ico-knock' },
  siren: { icon: Siren, tint: 'bg-red-500/35 text-red-100', move: 'mc-ico-alarm' },
  chat: { icon: MessageSquareWarning, tint: 'bg-orange-500/35 text-orange-100', move: 'mc-ico-talk' },
  delete: { icon: UserX, tint: 'bg-rose-500/35 text-rose-100', move: 'mc-ico-leave' },
  handshake: { icon: Handshake, tint: 'bg-pink-500/35 text-pink-100', move: 'mc-ico-shake' },
  money: { icon: Banknote, tint: 'bg-green-500/35 text-green-100', move: 'mc-ico-flip' },
  book: { icon: BookOpen, tint: 'bg-indigo-500/35 text-indigo-100', move: 'mc-ico-page' },
  gear: { icon: Settings, tint: 'bg-slate-400/35 text-slate-100', move: 'mc-ico-spin' },
  pin: { icon: MapPin, tint: 'bg-fuchsia-500/35 text-fuchsia-100', move: 'mc-ico-drop' },
  key: { icon: KeyRound, tint: 'bg-yellow-500/35 text-yellow-100', move: 'mc-ico-turn' },
};

const AdminSidebar: React.FC = () => {
  const navigate = useNavigate();
  const { admin, logout } = useAdminAuth();
  const [superAdmin, setSuperAdmin] = useState(knownSuperAdmin);
  useEffect(() => {
    let alive = true;
    if (admin) isSuperAdmin().then((v) => alive && setSuperAdmin(v));
    return () => {
      alive = false;
    };
  }, [admin]);

  const handleSignOut = () => {
    logout();
    navigate(ADMIN_ROUTES.SIGN_IN, { replace: true });
  };

  return (
    <ConsoleSidebar
      label="Admin console"
      groups={[
        { title: 'Operations', items: ADMIN_NAV_OPERATIONS },
        { title: 'Trust & safety', items: ADMIN_NAV_TRUST_SAFETY },
        { title: 'Platform', items: superAdmin ? [...ADMIN_NAV_PLATFORM, ADMIN_NAV_ADMINS] : ADMIN_NAV_PLATFORM },
      ]}
      icons={ICON_MAP}
      user={admin && { name: admin.name, initials: admin.initials, detail: admin.role }}
      onSignOut={handleSignOut}
    />
  );
};

export default AdminSidebar;
