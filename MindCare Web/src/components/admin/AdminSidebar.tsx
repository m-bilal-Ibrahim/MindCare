// ============================================================
// MindCare — Admin Console Sidebar (shared across all admin screens)
// ============================================================

import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Home,
  Shield,
  Code,
  Users,
  Flag,
  AlertTriangle,
  Heart,
  FileText,
  Sun,
  KeyRound,
  type LucideIcon,
} from 'lucide-react';
import ConsoleSidebar from '../console/ConsoleSidebar';
import {
  ADMIN_NAV_OPERATIONS,
  ADMIN_NAV_TRUST_SAFETY,
  ADMIN_NAV_PLATFORM,
  ADMIN_NAV_ADMINS,
  ADMIN_ROUTES,
} from '../../constants/adminConsole';
import { isSuperAdmin } from '../../services/admin.service';
import { useAdminAuth } from '../../utils/adminAuthGuard';
import type { AdminNavItem } from '../../types/adminConsole';

const ICON_MAP: Record<AdminNavItem['icon'], LucideIcon> = {
  home: Home,
  shield: Shield,
  code: Code,
  users: Users,
  flag: Flag,
  'alert-triangle': AlertTriangle,
  heart: Heart,
  file: FileText,
  sun: Sun,
  key: KeyRound,
};

const AdminSidebar: React.FC = () => {
  const navigate = useNavigate();
  const { admin, logout } = useAdminAuth();
  const [superAdmin, setSuperAdmin] = useState(false);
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
