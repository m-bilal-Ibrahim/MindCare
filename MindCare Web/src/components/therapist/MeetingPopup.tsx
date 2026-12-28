// ============================================================
// MindCare — Pop-up on every console page while a confirmed
// session can be joined. Dismissing it hides that session only.
// ============================================================

import React, { useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { X } from 'lucide-react';
import JoinButton, { isJoinable, useNow } from './JoinButton';
import { CONSOLE_ROUTES } from '../../constants/therapistConsole';
import { usePolling } from '../../hooks/usePolling';
import { PROVIDER_LABELS, listSessions, type BookingSession } from '../../services/booking.service';

const DISMISSED = 'mc.meeting.dismissed';
// Kept between pages, so the pop-up doesn't blink on every navigation.
let kept: BookingSession[] = [];

const clock = (iso: string) => new Date(iso).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' });

const MeetingPopup: React.FC = () => {
  const { pathname } = useLocation();
  const [sessions, setSessions] = useState(kept);
  const [dismissed, setDismissed] = useState(() => sessionStorage.getItem(DISMISSED));
  const now = useNow();

  usePolling(async () => {
    const res = await listSessions('upcoming');
    if (res.data) {
      kept = res.data;
      setSessions(kept);
    }
    return res.status;
  }, 60_000);

  const session = sessions
    .filter((s) => s.status === 'confirmed' && isJoinable(s, now))
    .sort((a, b) => a.starts_at.localeCompare(b.starts_at))[0];
  // The session room has its own Join button.
  if (!session || dismissed === String(session.id) || pathname === CONSOLE_ROUTES.IN_SESSION) return null;

  const dismiss = () => {
    sessionStorage.setItem(DISMISSED, String(session.id));
    setDismissed(String(session.id));
  };
  const started = Date.parse(session.starts_at) <= now;

  return (
    <aside
      role="status"
      aria-label="Session ready to join"
      className="print:hidden fixed z-50 bottom-4 left-4 right-4 sm:left-auto sm:w-96 bg-white rounded-2xl shadow-2xl border border-gray-200 p-5"
    >
      <button type="button" onClick={dismiss} aria-label="Dismiss" className="absolute top-3 right-3 p-1.5 rounded-full text-gray-400 hover:text-gray-900">
        <X size={15} />
      </button>
      <p className="text-xs font-semibold tracking-widest text-emerald-700 uppercase mb-1">{started ? 'Session in progress' : 'Starting soon'}</p>
      <p className="font-bold text-gray-900 pr-6 break-words">{session.patient.display_name}</p>
      <p className="text-sm text-gray-600">
        {clock(session.starts_at)} · {session.duration_minutes} min
        {session.meeting_provider && ` · ${PROVIDER_LABELS[session.meeting_provider]}`}
      </p>
      {session.meeting_provider === 'jitsi' && (
        <p className="text-xs text-gray-500 mt-1">Join first and sign in on Jitsi, so the room opens for your patient.</p>
      )}
      <div className="flex flex-wrap items-center gap-3 mt-3">
        <JoinButton session={session} />
        <Link to={`${CONSOLE_ROUTES.IN_SESSION}?session=${session.id}`} className="text-xs font-semibold text-gray-700 underline underline-offset-2">
          Session room
        </Link>
      </div>
    </aside>
  );
};

export default MeetingPopup;
