// ============================================================
// MindCare — Therapist Console Layout (sidebar + topbar shell)
// ============================================================

import React, { useState, type ReactNode } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { Search } from 'lucide-react';
import NotificationBell from './NotificationBell';
import MeetingPopup from './MeetingPopup';
import TherapistSidebar from './TherapistSidebar';
import { SignedInChip } from '../console/SessionStatus';
import { CONSOLE_ROUTES } from '../../constants/therapistConsole';
import { confirmLeave } from '../../hooks/useUnsavedWarning';

interface TherapistLayoutProps {
  breadcrumb: string[];
  headerAction?: ReactNode;
  children: ReactNode;
}

const TherapistLayout: React.FC<TherapistLayoutProps> = ({ breadcrumb, headerAction, children }) => {
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const [search, setSearch] = useState(() => params.get('search') ?? '');
  // The backend searches patients only (by name).
  const findPatients = (e: React.FormEvent) => {
    e.preventDefault();
    if (!confirmLeave()) return;
    const query = search.trim();
    navigate(query ? `${CONSOLE_ROUTES.PATIENTS}?search=${encodeURIComponent(query)}` : CONSOLE_ROUTES.PATIENTS);
  };

  return (
    <div className="mc-console min-h-screen bg-[#F5F0E8] flex flex-col lg:flex-row">
      <TherapistSidebar />
      <MeetingPopup />

      {/* Main column */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Topbar */}
        <header className="print:hidden lg:sticky lg:top-0 z-10 flex flex-wrap items-center gap-3 px-4 sm:px-6 xl:px-8 py-3 lg:py-4 border-b border-gray-200 bg-[#F5F0E8]">
          <nav aria-label="Breadcrumb" className="text-sm text-gray-500 w-full sm:w-auto">
            {breadcrumb.map((crumb, i) => (
              <span key={crumb}>
                {i > 0 && <span className="mx-1.5">/</span>}
                <span className={i === breadcrumb.length - 1 ? 'text-gray-900 font-medium' : ''}>{crumb}</span>
              </span>
            ))}
          </nav>

          <form role="search" onSubmit={findPatients} className="flex-1 min-w-[11rem] max-w-md xl:ml-4">
            <label htmlFor="console-search" className="sr-only">
              Search your patients by name
            </label>
            <div className="relative">
              <Search size={15} className="absolute left-3.5 top-1/2 -translate-y-1/2 text-gray-400" aria-hidden="true" />
              <input
                id="console-search"
                type="search"
                value={search}
                onChange={(e) => setSearch(e.target.value.slice(0, 100))}
                placeholder="Search your patients…"
                className="w-full pl-9 pr-4 py-2.5 text-sm border border-gray-200 rounded-xl bg-white focus:outline-none focus:ring-2 focus:ring-gray-900"
              />
            </div>
          </form>

          <NotificationBell />

          <div className="ml-auto flex flex-wrap items-center gap-3">
            <SignedInChip />
            {headerAction}
          </div>
        </header>

        {/* Page content */}
        <main className="mc-console-main flex-1 w-full max-w-[120rem] p-4 sm:p-6 xl:p-8">{children}</main>
      </div>
    </div>
  );
};

export default TherapistLayout;
