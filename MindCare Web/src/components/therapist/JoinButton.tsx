// ============================================================
// MindCare — Join a session's meeting. Enabled from
// `joinable_from` (10 minutes before) until the session ends.
// ============================================================

import React, { useEffect, useState } from 'react';
import { Video } from 'lucide-react';
import type { BookingSession } from '../../services/booking.service';

/** The current time, refreshed so buttons enable themselves. */
export function useNow(ms = 20_000) {
  const [now, setNow] = useState(Date.now);
  useEffect(() => {
    const t = window.setInterval(() => setNow(Date.now()), ms);
    return () => window.clearInterval(t);
  }, [ms]);
  return now;
}

export const isJoinable = (s: BookingSession, now: number) =>
  !!s.video_link && !!s.joinable_from && now >= Date.parse(s.joinable_from) && now < Date.parse(s.ends_at);

const opensAt = (iso: string) => {
  const d = new Date(iso);
  const time = d.toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' });
  return d.toDateString() === new Date().toDateString() ? time : `${d.toLocaleDateString('en-GB', { day: 'numeric', month: 'short' })}, ${time}`;
};

const JoinButton: React.FC<{ session: BookingSession; big?: boolean }> = ({ session, big }) => {
  const now = useNow();
  const size = big ? 'gap-2 text-sm px-5 py-3 rounded-xl' : 'gap-1.5 text-xs px-3 py-2 rounded-lg';
  const icon = <Video size={big ? 16 : 13} aria-hidden="true" />;

  if (isJoinable(session, now))
    return (
      <a
        href={session.video_link!}
        target="_blank"
        rel="noopener noreferrer"
        className={`inline-flex items-center shrink-0 font-semibold bg-emerald-600 text-white hover:bg-emerald-700 transition-colors ${size}`}
      >
        {icon} Join
      </a>
    );

  const why =
    Date.parse(session.ends_at) <= now
      ? 'This session has ended'
      : session.joinable_from && session.video_link
        ? `Join opens at ${opensAt(session.joinable_from)}`
        : 'No meeting link yet';
  return (
    <button
      type="button"
      disabled
      title={why}
      className={`inline-flex items-center shrink-0 font-semibold border border-gray-200 bg-white text-gray-600 disabled:cursor-not-allowed ${size}`}
    >
      {icon} {big ? why : 'Join'}
    </button>
  );
};

export default JoinButton;
