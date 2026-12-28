// ============================================================
// MindCare — Sign out after 30 minutes without activity, with a
// warning 2 minutes before. Activity in any tab counts.
// ============================================================

import React, { useEffect, useState } from 'react';
import Sheet from './Sheet';
import { IDLE_KEY, useAuth } from '../../utils/auth';

const LIMIT = 30 * 60_000;
const WARN_BEFORE = 2 * 60_000;
const EVENTS = ['pointerdown', 'pointermove', 'keydown', 'wheel', 'touchstart', 'scroll'];

const IdleLogout: React.FC = () => {
  const { session, signOut } = useAuth();
  const user = session?.userId;
  /** Seconds left, while the warning shows. */
  const [left, setLeft] = useState<number | null>(null);

  const stamp = () => localStorage.setItem(IDLE_KEY, `${user}:${Date.now()}`);

  useEffect(() => {
    setLeft(null);
    if (!user) return;
    const lastActive = () => {
      const [who, at] = (localStorage.getItem(IDLE_KEY) ?? '').split(':');
      return who === user ? Number(at) : null;
    };
    let warning = false;
    const check = () => {
      // Signing in again clears the stamp: start a new one.
      if (lastActive() === null) stamp();
      const remaining = lastActive()! + LIMIT - Date.now();
      if (remaining <= 0) return signOut({ idle: true });
      warning = remaining <= WARN_BEFORE;
      setLeft(warning ? Math.ceil(remaining / 1000) : null);
    };
    // While the warning shows, only its buttons (or another tab) count.
    const active = () => {
      if (!warning && Date.now() - (lastActive() ?? 0) > 5000) {
        // Waking a sleeping computer must not count as activity after the limit.
        if (Date.now() - (lastActive() ?? Date.now()) >= LIMIT) check();
        else stamp();
      }
    };
    check();
    const timer = window.setInterval(check, 1000);
    EVENTS.forEach((e) => window.addEventListener(e, active, { passive: true, capture: true }));
    return () => {
      window.clearInterval(timer);
      EVENTS.forEach((e) => window.removeEventListener(e, active, { capture: true }));
    };
  }, [user, signOut]);

  const stay = () => {
    stamp();
    setLeft(null);
  };

  return (
    <Sheet open={left !== null} onClose={stay} labelledBy="idle-title">
      <div className="p-6 sm:p-8">
        <h2 id="idle-title" className="text-xl font-black text-gray-900 mb-2 pr-8">
          Still there?
        </h2>
        <p className="text-sm text-gray-600 mb-5">
          You’ll be signed out in {left !== null && `${Math.floor(left / 60)}:${String(left % 60).padStart(2, '0')}`} to protect patient information. Anything not saved will be lost.
        </p>
        <div className="flex flex-wrap justify-end gap-3">
          <button type="button" onClick={() => signOut()} className="border border-gray-200 bg-white text-gray-700 text-sm font-semibold px-4 py-2.5 rounded-xl hover:border-gray-400">
            Sign out
          </button>
          <button type="button" onClick={stay} className="bg-gray-900 text-white text-sm font-semibold px-4 py-2.5 rounded-xl hover:bg-gray-800">
            Stay signed in
          </button>
        </div>
      </div>
    </Sheet>
  );
};

export default IdleLogout;
