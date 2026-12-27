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
import {
  deleteNotification,
  getUnreadNotificationCount,
  listNotifications,
  markAllNotificationsRead,
  markNotificationRead,
  type AppNotification,
} from '../../services/notifications.service';

/** Where a tap goes for a psychologist, or null when there is nothing to open. */
function routeFor(n: AppNotification): string | null {
  switch (n.target_type) {
    case 'session':
      return CONSOLE_ROUTES.SCHEDULE;
    case 'care_relationship':
      return CONSOLE_ROUTES.REQUESTS;
    case 'sos_event':
      return CONSOLE_ROUTES.ALERTS;
    case 'conversation':
      return n.target_id ? `${CONSOLE_ROUTES.MESSAGES}?conversation=${n.target_id}` : CONSOLE_ROUTES.MESSAGES;
    default:
      return n.type === 'account_approved' || n.type === 'account_rejected' ? CONSOLE_ROUTES.TODAY : null;
  }
}

const NotificationBell: React.FC = () => {
  const navigate = useNavigate();
  const [count, setCount] = useState(0);
  const [open, setOpen] = useState(false);
  const [items, setItems] = useState<AppNotification[] | null>(null);
  const [page, setPage] = useState(1);
  const [hasMore, setHasMore] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const box = useRef<HTMLDivElement>(null);

  const refreshCount = usePolling(async () => {
    const res = await getUnreadNotificationCount();
    if (res.data) setCount(res.data.count);
    return res.status;
  }, 60_000);

  const load = async (p: number) => {
    setBusy(true);
    setError(null);
    const res = await listNotifications(p);
    setBusy(false);
    if (!res.data) return setError(res.error ?? 'Couldn’t load notifications.');
    const rows = res.data.results;
    setItems((prev) => (p === 1 || !prev ? rows : [...prev, ...rows.filter((r) => !prev.some((x) => x.id === r.id))]));
    setPage(p);
    setHasMore(!!res.data.next);
  };

  const toggle = () => {
    if (!open) {
      load(1);
      refreshCount();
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

  const openItem = async (n: AppNotification) => {
    if (!n.is_read) {
      const res = await markNotificationRead(n.id);
      if (res.data) {
        setItems((prev) => prev?.map((x) => (x.id === n.id ? res.data! : x)) ?? null);
        setCount((c) => Math.max(0, c - 1));
      }
    }
    const to = routeFor(n);
    if (to) {
      setOpen(false);
      navigate(to);
    }
  };

  const markAll = async () => {
    setBusy(true);
    const res = await markAllNotificationsRead();
    setBusy(false);
    if (!res.data) return setError(res.error ?? 'Couldn’t mark them as read.');
    setError(null);
    setItems((prev) => prev?.map((x) => ({ ...x, is_read: true })) ?? null);
    setCount(0);
  };

  const remove = async (n: AppNotification) => {
    setBusy(true);
    const res = await deleteNotification(n.id);
    setBusy(false);
    if (res.status !== 204 && res.status !== 404) return setError(res.error ?? 'Couldn’t delete it.');
    setError(null);
    setItems((prev) => prev?.filter((x) => x.id !== n.id) ?? null);
    refreshCount();
  };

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
            <button type="button" onClick={markAll} disabled={busy || count === 0} className="text-xs font-semibold text-gray-600 hover:text-gray-900 disabled:opacity-40">
              Mark all as read
            </button>
          </div>
          {error && (
            <p role="alert" className="text-sm text-red-600 px-4 py-2">
              {error}{' '}
              <button type="button" onClick={() => load(1)} className="font-semibold underline">
                Reload
              </button>
            </p>
          )}
          <div className="max-h-[60vh] overflow-y-auto">
            {!items ? (
              !error && (
                <div className="p-6 text-center text-sm text-gray-500" role="status">
                  Loading…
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
                    <button type="button" onClick={() => remove(n)} disabled={busy} aria-label={`Delete notification: ${n.title}`} className="mt-3 p-1.5 text-gray-400 hover:text-red-600 disabled:opacity-40">
                      <Trash2 size={14} />
                    </button>
                  </li>
                ))}
              </ul>
            )}
            {hasMore && (
              <button type="button" onClick={() => load(page + 1)} disabled={busy} className="w-full py-3 text-xs font-semibold text-gray-600 hover:text-gray-900 disabled:opacity-40">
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
