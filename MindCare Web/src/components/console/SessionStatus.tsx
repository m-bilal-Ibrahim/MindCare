// ============================================================
// MindCare — "Am I still signed in?" at a glance
// SessionTabIcon: the browser tab's icon gets a green dot while signed in and a
// red one once the session has ended; the tab title says the same in words.
// SignedInChip: the same status inside the console header.
// SessionLink: takes the place of "Get started" on the public pages while signed in;
//   opens the person's own dashboard.
// SessionEndedNotice: why the sign-in page is showing.
// ============================================================

import React, { useEffect } from 'react';
import { Link } from 'react-router-dom';
import Avatar from '../common/Avatar';
import { homeForRole, useAuth } from '../../utils/auth';

const BASE_ICON = '/mindcare-mark.png';
const BASE_TITLE = document.title;

function drawIcon(dot: string): Promise<string> {
  return new Promise((resolve) => {
    const img = new Image();
    img.onerror = () => resolve(BASE_ICON);
    img.onload = () => {
      const canvas = document.createElement('canvas');
      canvas.width = canvas.height = 64;
      const ctx = canvas.getContext('2d');
      if (!ctx) return resolve(BASE_ICON);
      ctx.drawImage(img, 0, 0, 64, 64);
      ctx.beginPath();
      ctx.arc(47, 47, 15, 0, Math.PI * 2);
      ctx.fillStyle = dot;
      ctx.fill();
      ctx.lineWidth = 4;
      ctx.strokeStyle = '#fff';
      ctx.stroke();
      resolve(canvas.toDataURL('image/png'));
    };
    img.src = BASE_ICON;
  });
}

export const SessionTabIcon: React.FC = () => {
  const { session, sessionEnded } = useAuth();
  const status = session ? 'in' : sessionEnded ? 'ended' : 'out';

  useEffect(() => {
    let alive = true;
    document.title = { in: 'Signed in · MindCare', ended: 'Session ended · MindCare', out: BASE_TITLE }[status];
    const link = document.querySelector<HTMLLinkElement>('link[rel="icon"]');
    if (!link) return;
    if (status === 'out') link.href = BASE_ICON;
    else drawIcon(status === 'in' ? '#10b981' : '#dc2626').then((href) => alive && (link.href = href));
    return () => {
      alive = false;
    };
  }, [status]);

  return null;
};

export const SignedInChip: React.FC = () => (
  <span title="Signed in" className="inline-flex items-center gap-2 h-10 px-3 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs font-semibold shrink-0">
    <span className="w-2 h-2 rounded-full bg-emerald-500" aria-hidden="true" />
    {/* Small laptops: just the dot, so the header stays on one line */}
    <span className="lg:max-xl:sr-only">Signed in</span>
  </span>
);

export const SessionLink: React.FC<{ onClick?: () => void }> = ({ onClick }) => {
  const { session } = useAuth();
  if (!session) return null;
  return (
    <Link
      to={homeForRole(session.role)}
      onClick={onClick}
      aria-label={`You are signed in as ${session.name}. Open your dashboard`}
      className="flex items-center gap-2.5 rounded-full bg-white border border-emerald-300 shadow-sm p-1 sm:pr-4 text-left hover:shadow-md"
    >
      <span className="relative shrink-0">
        <Avatar initials={session.initials} color="bg-orange-600" size="sm" />
        <span className="absolute -bottom-0.5 -right-0.5 w-3 h-3 rounded-full bg-emerald-500 ring-2 ring-white" aria-hidden="true" />
      </span>
      <span className="leading-tight min-w-0 max-sm:sr-only">
        <span className="block text-sm font-bold text-gray-900 truncate max-w-[8rem]">{session.name}</span>
        <span className="block text-[11px] font-semibold text-emerald-700">In session</span>
      </span>
    </Link>
  );
};

export const SessionEndedNotice: React.FC = () =>
  useAuth().sessionEnded ? (
    <p role="status" className="flex items-center gap-2.5 bg-red-50 border border-red-200 text-red-800 text-sm rounded-xl px-4 py-3 mb-6">
      <span className="w-2 h-2 rounded-full bg-red-600 shrink-0" aria-hidden="true" />
      Your session has ended. Please sign in again.
    </p>
  ) : null;
