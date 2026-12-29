// ============================================================
// MindCare — Therapist Console Sidebar (shared across all console screens)
// ============================================================

import React from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Home,
  Users,
  Calendar,
  Inbox,
  MessageSquare,
  MailQuestion,
  ClipboardList,
  UsersRound,
  FileText,
  Sun,
  Sparkles,
  AlertTriangle,
  Settings,
  type LucideIcon,
} from 'lucide-react';
import ConsoleSidebar from '../console/ConsoleSidebar';
import {
  THERAPIST_NAV_PRACTICE,
  THERAPIST_NAV_CARE,
  THERAPIST_NAV_ACCOUNT,
} from '../../constants/therapistConsole';
import { ROUTES } from '../../constants';
import { useTherapistAuth } from '../../utils/authGuard';
import type { TherapistNavItem } from '../../types/therapistConsole';
import { confirmLeave } from '../../hooks/useUnsavedWarning';

const ICON_MAP: Record<TherapistNavItem['icon'], LucideIcon> = {
  home: Home,
  users: Users,
  calendar: Calendar,
  inbox: Inbox,
  message: MessageSquare,
  mail: MailQuestion,
  clipboard: ClipboardList,
  'circle-users': UsersRound,
  file: FileText,
  sun: Sun,
  sparkles: Sparkles,
  alert: AlertTriangle,
  settings: Settings,
};

const TherapistSidebar: React.FC = () => {
  const navigate = useNavigate();
  const { therapist, logout } = useTherapistAuth();

  const handleSignOut = () => {
    if (!confirmLeave()) return;
    logout();
    navigate(ROUTES.THERAPIST_LOGIN, { replace: true });
  };

  return (
    <ConsoleSidebar
      label="Therapist console"
      groups={[
        { title: 'Practice', items: THERAPIST_NAV_PRACTICE },
        { title: 'Care', items: THERAPIST_NAV_CARE },
        { title: 'Account', items: THERAPIST_NAV_ACCOUNT },
      ]}
      icons={ICON_MAP}
      user={therapist && { name: therapist.name, initials: therapist.initials, detail: 'Psychologist' }}
      onSignOut={handleSignOut}
    />
  );
};

export default TherapistSidebar;
