// ============================================================
// MindCare — Console side panel (therapist and admin consoles)
// Desktop: fixed to the height of the screen, so Sign out is always in view and
// only the page on the right scrolls. Below `lg`: a top bar with a menu button
// that slides the same panel in.
// ============================================================

import React, { useEffect, useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { KeyRound, LogOut, Menu, X, type LucideIcon } from 'lucide-react';
import Avatar from '../common/Avatar';
import { ROUTES } from '../../constants';

interface NavItem {
  id: string;
  label: string;
  route: string;
  icon: string;
  badge?: number | string;
}

interface ConsoleSidebarProps {
  label: string;
  groups: { title: string; items: NavItem[] }[];
  icons: Record<string, LucideIcon>;
  user: { name: string; initials: string; detail: string } | null;
  onSignOut: () => void;
}

const iconButton =
  'w-8 h-8 rounded-lg text-gray-400 hover:text-white hover:bg-white/10 flex items-center justify-center shrink-0';

const Brand = () => (
  <Link to="/" className="text-xl font-bold tracking-tight text-white">
    MindCare<span className="text-orange-500">.</span>
  </Link>
);

const ConsoleSidebar: React.FC<ConsoleSidebarProps> = ({ label, groups, icons, user, onSignOut }) => {
  const { pathname } = useLocation();
  const [open, setOpen] = useState(false);

  // Some items share a route (care plans and reports open from Patients): highlight only the first.
  const activeId = groups.flatMap((g) => g.items).find((i) => i.route === pathname)?.id;

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && setOpen(false);
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open]);

  return (
    <>
      <div className="print:hidden lg:hidden sticky top-0 z-30 flex items-center gap-3 bg-gray-950 px-4 py-3">
        <button type="button" onClick={() => setOpen(true)} aria-label="Open menu" aria-expanded={open} className={iconButton}>
          <Menu size={20} />
        </button>
        <Brand />
      </div>

      {open && <div className="lg:hidden fixed inset-0 z-40 bg-gray-900/50" onClick={() => setOpen(false)} aria-hidden="true" />}

      <aside
        className={`print:hidden fixed lg:sticky top-0 left-0 z-50 lg:z-20 h-dvh w-64 lg:w-60 xl:w-64 shrink-0 bg-gray-950 text-white flex flex-col px-4 py-5 transition-[translate,visibility] duration-300 lg:translate-x-0 lg:visible ${
          open ? 'translate-x-0' : '-translate-x-full invisible'
        }`}
      >
        <div className="flex items-center justify-between px-2 mb-1">
          <Brand />
          <button type="button" onClick={() => setOpen(false)} aria-label="Close menu" className={`lg:hidden ${iconButton}`}>
            <X size={18} />
          </button>
        </div>
        <p className="px-2 text-[11px] font-semibold tracking-widest text-gray-500 uppercase mb-5">{label}</p>

        <nav aria-label={label} className="mc-side-nav flex-1 min-h-0 overflow-y-auto overscroll-contain">
          {groups.map((group) => (
            <div key={group.title} className="mb-4 last:mb-0">
              <p className="px-3 text-[11px] font-semibold tracking-widest text-gray-500 uppercase mb-1.5">{group.title}</p>
              <ul className="space-y-0.5">
                {group.items.map((item) => {
                  const Icon = icons[item.icon];
                  const isActive = item.id === activeId;
                  return (
                    <li key={item.id}>
                      <Link
                        to={item.route}
                        aria-current={isActive ? 'page' : undefined}
                        className={`relative flex items-center justify-between gap-2 px-3 py-2 rounded-lg text-sm ${
                          isActive ? 'bg-white/10 text-white font-semibold' : 'text-gray-300 hover:bg-white/5 hover:text-white'
                        }`}
                      >
                        <span className="flex items-center gap-3">
                          <Icon size={16} aria-hidden="true" />
                          {item.label}
                        </span>
                        {item.badge ? (
                          <span className="min-w-[1.25rem] h-5 px-1.5 rounded-full bg-orange-500 text-white text-[11px] font-bold flex items-center justify-center">
                            {item.badge}
                          </span>
                        ) : null}
                      </Link>
                    </li>
                  );
                })}
              </ul>
            </div>
          ))}
        </nav>

        {user && (
          <div className="flex items-center gap-3 px-2 pt-4 border-t border-white/10">
            <span className="relative shrink-0">
              <Avatar initials={user.initials} color="bg-orange-600" size="sm" />
              <span className="absolute -bottom-0.5 -right-0.5 w-3 h-3 rounded-full bg-emerald-500 ring-2 ring-gray-950" aria-hidden="true" />
            </span>
            <div className="min-w-0 flex-1">
              <p className="text-sm font-semibold truncate">{user.name}</p>
              <p className="text-xs text-gray-500 truncate">{user.detail}</p>
            </div>
            <Link to={ROUTES.CHANGE_PASSWORD} aria-label="Change password" title="Change password" className={iconButton}>
              <KeyRound size={15} />
            </Link>
            <button type="button" onClick={onSignOut} aria-label="Sign out" title="Sign out" className={iconButton}>
              <LogOut size={15} />
            </button>
          </div>
        )}
      </aside>
    </>
  );
};

export default ConsoleSidebar;
