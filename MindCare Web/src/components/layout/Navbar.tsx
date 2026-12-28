// ============================================================
// MindCare — Navbar Component
// ============================================================

import React, { useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { motion } from 'framer-motion';
import { Menu, X } from 'lucide-react';
import Logo from '../common/Logo';
import Button from '../common/Button';
import { NAV_ITEMS, ROUTES } from '../../constants';
import { useScrolledPast } from '../../hooks/useScrolledPast';
import { cn } from '../../utils/cn';
import { useAuth } from '../../utils/auth';
import { SessionLink } from '../console/SessionStatus';

interface NavLink {
  label: string;
  to: string;
}

interface NavbarProps {
  /** Main button on the right. Defaults to "Get started" (app download + sign-up). */
  cta?: NavLink;
  /** Optional quieter link shown before the button (e.g. "Sign in"). */
  secondary?: NavLink;
}

const DEFAULT_CTA: NavLink = { label: 'Get started →', to: ROUTES.CLIENT_APP };

const Navbar: React.FC<NavbarProps> = ({ cta = DEFAULT_CTA, secondary }) => {
  const scrolled = useScrolledPast(20);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [hovered, setHovered] = useState<string | null>(null);
  const { pathname } = useLocation();
  const signedIn = !!useAuth().session;

  return (
    <header
      role="banner"
      className={cn(
        'fixed top-0 left-0 right-0 z-50 transition-colors duration-300',
        scrolled
          ? 'bg-[#F5F0E8]/97 shadow-sm border-b border-gray-200/60'
          : 'bg-transparent'
      )}
    >
      <nav
        className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 flex items-center justify-between h-16"
        aria-label="Main navigation"
      >
        {/* Logo */}
        <Logo />

        {/* Desktop Nav */}
        {/* A white pill slides to the hovered link, and rests on the current page's link */}
        <ul className="hidden lg:flex items-center gap-1" role="list" onMouseLeave={() => setHovered(null)}>
          {NAV_ITEMS.map((item) => {
            const current = item.href === pathname;
            const pill = (hovered ?? NAV_ITEMS.find((i) => i.href === pathname)?.label) === item.label;
            const className = cn(
              'relative block px-3 py-2 text-sm transition-colors',
              current || pill ? 'text-gray-900' : 'text-gray-600 hover:text-gray-900'
            );
            const content = (
              <>
                {pill && (
                  <motion.span
                    layoutId="nav-pill"
                    className="absolute inset-0 rounded-full bg-white shadow-sm"
                    transition={{ type: 'spring', stiffness: 420, damping: 34 }}
                  />
                )}
                <span className="relative">{item.label}</span>
              </>
            );
            return (
              <li key={item.label} onMouseEnter={() => setHovered(item.label)}>
                {item.href.startsWith('/') ? (
                  <Link to={item.href} className={className} aria-current={current ? 'page' : undefined}>
                    {content}
                  </Link>
                ) : (
                  <a href={item.href} className={className}>
                    {content}
                  </a>
                )}
              </li>
            );
          })}
        </ul>

        {/* Right side */}
        <div className="hidden lg:flex items-center gap-3">
          {signedIn && <SessionLink />}
          {!signedIn && secondary && (
            <Link to={secondary.to} className="px-3 py-2 text-sm font-semibold text-gray-700 hover:text-gray-900 transition-colors">
              {secondary.label}
            </Link>
          )}
          {!signedIn && (
            <Link to={cta.to}>
              <Button size="sm" variant="primary" className="rounded-full px-5">
                {cta.label}
              </Button>
            </Link>
          )}
        </div>

        {/* Mobile menu toggle */}
        {signedIn && (
          <div className="lg:hidden ml-auto mr-2">
            <SessionLink />
          </div>
        )}
        <button
          className="lg:hidden p-2 rounded-lg text-gray-700 hover:bg-gray-100 transition-colors"
          onClick={() => setMobileOpen((v) => !v)}
          aria-expanded={mobileOpen}
          aria-label="Toggle menu"
        >
          {mobileOpen ? <X size={20} /> : <Menu size={20} />}
        </button>
     </nav>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="lg:hidden bg-[#F5F0E8]/98 border-t border-gray-200 px-4 pb-6">
          <ul className="flex flex-col gap-1 mt-3" role="list">
            {NAV_ITEMS.map((item) => (
              <li key={item.label}>
                {item.href.startsWith('/') ? (
                  <Link
                    to={item.href}
                    onClick={() => setMobileOpen(false)}
                    className="block px-3 py-3 text-sm text-gray-700 hover:text-gray-900 hover:bg-gray-100 rounded-lg transition-colors"
                  >
                    {item.label}
                  </Link>
                ) : (
                  <a
                    href={item.href}
                    onClick={() => setMobileOpen(false)}
                    className="block px-3 py-3 text-sm text-gray-700 hover:text-gray-900 hover:bg-gray-100 rounded-lg transition-colors"
                  >
                    {item.label}
                  </a>
                )}
              </li>
            ))}
          </ul>
          {/* While signed in, the session button is already in the bar above */}
          <div className={signedIn ? 'hidden' : 'mt-4 flex flex-col gap-3'}>
            <Link to={cta.to} onClick={() => setMobileOpen(false)}>
              <Button variant="primary" fullWidth size="md">
                {cta.label}
              </Button>
            </Link>
            {secondary && (
              <Link to={secondary.to} onClick={() => setMobileOpen(false)}>
                <Button variant="secondary" fullWidth size="md">
                  {secondary.label}
                </Button>
              </Link>
            )}
          </div>
        </div>
      )}
    </header>
  );
};

export default Navbar;