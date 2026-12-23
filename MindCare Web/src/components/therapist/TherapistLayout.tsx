// ============================================================
// MindCare — Therapist Console Layout (sidebar + topbar shell)
// ============================================================

import React, { useState, type ReactNode } from 'react';
import { Bell, Search } from 'lucide-react';
import TherapistSidebar from './TherapistSidebar';
import { SignedInChip } from '../console/SessionStatus';
import { sanitizeText, MAX_LENGTHS } from '../../utils/validation';

interface TherapistLayoutProps {
  breadcrumb: string[];
  headerAction?: ReactNode;
  children: ReactNode;
}

const TherapistLayout: React.FC<TherapistLayoutProps> = ({ breadcrumb, headerAction, children }) => {
  const [search, setSearch] = useState('');

  const handleSearchChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    // UX-only cap; a real search endpoint must independently validate/sanitize
    // and must scope results to this therapist's own patients server-side.
    setSearch(e.target.value.slice(0, MAX_LENGTHS.shortText));
  };

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const query = sanitizeText(search);
    if (!query) return;
    // TODO: wire to real search endpoint (patients, sessions, notes)
    // eslint-disable-next-line no-console
    console.info('[MindCare] Console search submitted:', query);
  };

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

          <form onSubmit={handleSearchSubmit} role="search" className="flex-1 min-w-[11rem] max-w-md xl:ml-4">
            <label htmlFor="console-search" className="sr-only">
              Search patients, sessions, notes
            </label>
            <div className="relative">
              <Search size={15} className="absolute left-3.5 top-1/2 -translate-y-1/2 text-gray-400" aria-hidden="true" />
              <input
                id="console-search"
                type="search"
                value={search}
                onChange={handleSearchChange}
                maxLength={MAX_LENGTHS.shortText}
                placeholder="Search patients, sessions, notes…"
                className="w-full pl-9 pr-4 py-2.5 text-sm border border-gray-200 rounded-xl bg-white focus:outline-none focus:ring-2 focus:ring-gray-900"
              />
            </div>
          </form>

          <button
            type="button"
            className="w-10 h-10 rounded-xl border border-gray-200 bg-white flex items-center justify-center text-gray-600 hover:border-gray-400 shrink-0"
            aria-label="Notifications"
          >
            <Bell size={16} />
          </button>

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
