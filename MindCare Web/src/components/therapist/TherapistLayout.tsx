// ============================================================
// MindCare — Therapist Console Layout (sidebar + topbar shell)
// ============================================================

import React, { type ReactNode } from 'react';
import NotificationBell from './NotificationBell';
import TherapistSidebar from './TherapistSidebar';
import { SignedInChip } from '../console/SessionStatus';

interface TherapistLayoutProps {
  breadcrumb: string[];
  headerAction?: ReactNode;
  children: ReactNode;
}

const TherapistLayout: React.FC<TherapistLayoutProps> = ({ breadcrumb, headerAction, children }) => {
  return (
    <div className="mc-console min-h-screen bg-[#F5F0E8] flex flex-col lg:flex-row">
      <TherapistSidebar />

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

          <div className="ml-auto flex flex-wrap items-center gap-3">
            <NotificationBell />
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
