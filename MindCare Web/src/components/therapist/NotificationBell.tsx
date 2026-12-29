// ============================================================
// MindCare — Console notification bell: unread badge (polled every
// 60 s and on tab focus) and the list. MindCare Backend/docs/handoff/notifications.md.
// ============================================================

import React, { useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Bell, Trash2 } from 'lucide-react';
import { WakingHint, relativeTime } from './ApiStates';
import { CONSOLE_ROUTES } from '../../constants/therapistConsole';
import { usePolling } from '../../hooks/usePolling';
import { useAuth } from '../../utils/auth';
import { getPreference } from '../../utils/preferences';
import { SkeletonLines } from '../common/Skeleton';
import {
  deleteNotification,
  getUnreadNotificationCount,
  listNotifications,
  markAllNotificationsRead,
  markNotificationRead,
  type AppNotification,
} from '../../services/notifications.service';
import { confirmLeave } from '../../hooks/useUnsavedWarning';

/** Where a tap goes for a psychologist, or null when there is nothing to open. */
function routeFor(n: AppNotification): string | null {
  switch (n.target_type) {
    case 'session':
      // The 15-minute reminder opens the room for that session.
      return n.type === 'session_reminder' && n.target_id ? `${CONSOLE_ROUTES.IN_SESSION}?session=${n.target_id}` : CONSOLE_ROUTES.SCHEDULE;
    case 'care_relationship':
      return CONSOLE_ROUTES.REQUESTS;
    case 'sos_event':
      return CONSOLE_ROUTES.ALERTS;
    case 'conversation':
      return n.target_id ? `${CONSOLE_ROUTES.MESSAGES}?conversation=${n.target_id}` : CONSOLE_ROUTES.MESSAGES;
    case 'enquiry':
      return n.target_id ? `${CONSOLE_ROUTES.ENQUIRIES}?enquiry=${n.target_id}` : CONSOLE_ROUTES.ENQUIRIES;
    default:
      return n.type === 'account_approved' || n.type === 'account_rejected' ? CONSOLE_ROUTES.TODAY : null;
  }
}

// Every console page has its own header, so the last state is kept here: the bell is
// right at once on the next page. `user` stops it leaking to another account.
let kept: { user: string; count: number; items: AppNotification[] | null } = { user: '', count: 0, items: null };

const NotificationBell: React.FC = () => {
  const navigate = useNavigate();
  const user = useAuth().session?.userId ?? '';
  if (kept.user !== user) kept = { user, count: 0, items: null };
  const [count, setCount] = useState(kept.count);
  const [open, setOpen] = useState(false);
  const [items, setItems] = useState<AppNotification[] | null>(kept.items);
  const [page, setPage] = useState(1);
  const [hasMore, setHasMore] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const box = useRef<HTMLDivElement>(null);

  // Bumped by every tap, so an answer that was already on its way can't undo it.
  const changes = useRef(0);
  const checked = useRef(kept.items !== null);

  useEffect(() => {
    if (user) kept = { user, count, items };
  }, [user, count, items]);

  const load = async (p: number) => {
    const before = changes.current;
    setBusy(true);
    const res = await listNotifications(p);
    setBusy(false);
    if (!res.data) return setError(res.error ?? 'Couldn’t load notifications.');
    if (before !== changes.current) return;
    const rows = res.data.results;
    setItems((prev) => (p === 1 || !prev ? rows : [...prev, ...rows.filter((r) => !prev.some((x) => x.id === r.id))]));
    setPage(p);
    setHasMore(!!res.data.next);
  };

  // The list is fetched before anyone taps the bell, and again when the count changes.
  const refreshCount = usePolling(async () => {
    const before = changes.current;
    const res = await getUnreadNotificationCount();
    if (res.data && before === changes.current) {
      if (!kept.items || res.data.count !== kept.count) load(1);
      // Only news since this session's last check, never the first count.
      if (checked.current && res.data.count > kept.count && getPreference('desktopAlerts') && 'Notification' in window && Notification.permission === 'granted') {
        new Notification('MindCare', { body: 'You have a new notification.', tag: 'mindcare' });
      }
      checked.current = true;
      setCount(res.data.count);
    }
    return res.status;
  }, 60_000);

  const toggle = () => {
    if (!open) {
      setError(null);
      load(1);
    }
    setOpen(!open);
  };

  useEffect(() => {
    if (!open) return;
    const onDown = (e: MouseEvent) => !box.current?.contains(e.target as Node) && setOpen(false);
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && setOpen(false);
    document.addEventListener('mousedown', onDown);
    document.addEventListener('keydown', onKey);
    return () => {
      document.removeEventListener('mousedown', onDown);
      document.removeEventListener('keydown', onKey);
    };
  }, [open]);

  /** Show the result at once, then tell the backend; if it refuses, show what is really there. */
  const apply = async (items_: (prev: AppNotification[]) => AppNotification[], unread: number, send: () => Promise<{ status?: number; error: string | null }>, failed: string) => {
    changes.current += 1;
    setError(null);
    setItems((prev) => prev && items_(prev));
    setCount(Math.max(0, unread));
    const res = await send();
    if (res.error && res.status !== 404) {
      await load(1);
      refreshCount();
      setError(res.error || failed);
    }
  };

  const openItem = (n: AppNotification) => {
    if (!n.is_read) {
      apply((prev) => prev.map((x) => (x.id === n.id ? { ...x, is_read: true } : x)), count - 1, () => markNotificationRead(n.id), 'Couldn’t mark it as read.');
    }
    const to = routeFor(n);
    if (to && confirmLeave()) {
      setOpen(false);
      navigate(to);
    }
  };

  const markAll = () =>
    apply((prev) => prev.map((x) => ({ ...x, is_read: true })), 0, markAllNotificationsRead, 'Couldn’t mark them as read.');

  const remove = (n: AppNotification) =>
    apply((prev) => prev.filter((x) => x.id !== n.id), n.is_read ? count : count - 1, () => deleteNotification(n.id), 'Couldn’t delete it.');

  return (
    <div ref={box} className="relative shrink-0">
      <button
        type="button"
        onClick={toggle}
        aria-expanded={open}
        aria-label={count ? `Notifications, ${count} unread` : 'Notifications'}
        className="relative w-10 h-10 rounded-xl border border-gray-200 bg-white flex items-center justify-center text-gray-600 hover:border-gray-400"
      >
        <Bell size={16} />
        {count > 0 && (
          <span className="absolute -top-1.5 -right-1.5 min-w-[1.25rem] h-5 px-1 rounded-full bg-orange-500 text-white text-[11px] font-bold flex items-center justify-center">
            {count > 99 ? '99+' : count}
          </span>
        )}
      </button>

      {open && (
        <div
          role="dialog"
          aria-label="Notifications"
          className="fixed inset-x-4 sm:absolute sm:inset-x-auto sm:right-0 mt-2 sm:w-96 bg-white border border-gray-200 rounded-2xl shadow-xl z-30"
        >
          <div className="flex items-center justify-between gap-3 px-4 py-3 border-b border-gray-100">
            <p className="font-bold text-gray-900">Notifications</p>
            <button type="button" onClick={markAll} disabled={count === 0} title={(count === 0) ? 'Nothing unread' : undefined} className="text-xs font-semibold text-gray-600 hover:text-gray-900 disabled:opacity-40">
              Mark all as read
            </button>
          </div>
          {error && (
            <p role="alert" className="text-sm text-red-600 px-4 py-2">
              {error}{' '}
              <button
                type="button"
                onClick={() => {
                  setError(null);
                  load(1);
                }}
                className="font-semibold underline"
              >
                Reload
              </button>
            </p>
          )}
          <div className="max-h-[60vh] overflow-y-auto">
            {!items ? (
              !error && (
                <div className="p-5 text-center">
                  <SkeletonLines lines={4} label="Loading notifications…" />
                  <WakingHint active />
                </div>
              )
            ) : items.length === 0 ? (
              <p className="p-6 text-center text-sm text-gray-500">No notifications.</p>
            ) : (
              <ul className="divide-y divide-gray-100">
                {items.map((n) => (
                  <li key={n.id} className={`flex items-start gap-2 pr-2 ${n.is_read ? '' : 'bg-[#F5F0E8]'}`}>
                    <button type="button" onClick={() => openItem(n)} className="flex-1 min-w-0 text-left px-4 py-3">
                      <span className={`block text-sm text-gray-900 ${n.is_read ? '' : 'font-bold'}`}>
                        {n.title}
                        {!n.is_read && <span className="sr-only"> (unread)</span>}
                      </span>
                      <span className="block text-sm text-gray-600">{n.body}</span>
                      <span className="block text-xs text-gray-400 mt-1">{relativeTime(n.created_at)}</span>
                    </button>
                    <button type="button" onClick={() => remove(n)} aria-label={`Delete notification: ${n.title}`} className="mt-3 p-1.5 text-gray-400 hover:text-red-600 disabled:opacity-40">
                      <Trash2 size={14} />
                    </button>
                  </li>
                ))}
              </ul>
            )}
            {hasMore && (
              <button type="button" onClick={() => load(page + 1)} disabled={busy} title={busy ? 'Please wait…' : undefined} className="w-full py-3 text-xs font-semibold text-gray-600 hover:text-gray-900 disabled:opacity-40">
                {busy ? 'Loading…' : 'Load more'}
              </button>
            )}
          </div>
        </div>
      )}
    </div>
  );
};

export default NotificationBell;
