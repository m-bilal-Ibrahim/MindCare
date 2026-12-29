// ============================================================
// MindCare — Therapist Console: Enquiries
// Questions from people who are not patients yet, sent from the public profile.
// They show under a pseudonym. Reply, decline, or block (can't be undone).
// ============================================================

import React, { useEffect, useRef, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { ArrowLeft, Ban, MailQuestion, SendHorizontal, ShieldAlert, X } from 'lucide-react';
import TherapistLayout from '../components/therapist/TherapistLayout';
import ConfirmSheet from '../components/therapist/ConfirmSheet';
import { ErrorPanel, LoadingPanel, relativeTime } from '../components/therapist/ApiStates';
import { SkeletonChat, SkeletonRows } from '../components/common/Skeleton';
import { CONSOLE_ROUTES } from '../constants/therapistConsole';
import { usePolling } from '../hooks/usePolling';
import { flattenFieldErrors } from '../services/api.service';
import {
  ENQUIRY_MAX,
  blockEnquiry,
  declineEnquiry,
  getEnquiry,
  listEnquiries,
  replyToEnquiry,
  type Enquiry,
  type EnquiryDetail,
} from '../services/enquiry.service';

const sentAt = (iso: string) =>
  new Date(iso).toLocaleString('en-GB', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });

const STATUS = {
  open: ['Open', 'bg-emerald-100 text-emerald-800'],
  declined: ['Declined', 'bg-gray-200 text-gray-600'],
  blocked: ['Blocked', 'bg-red-100 text-red-700'],
} as const;

const StatusPill: React.FC<{ status: Enquiry['status'] }> = ({ status }) => (
  <span className={`text-[11px] font-semibold px-2 py-0.5 rounded-full shrink-0 ${STATUS[status][1]}`}>{STATUS[status][0]}</span>
);

// ——— One enquiry (remounted per id) ———

const Thread: React.FC<{ id: number; onBack: () => void; onChanged: () => void }> = ({ id, onBack, onChanged }) => {
  const [detail, setDetail] = useState<EnquiryDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [draft, setDraft] = useState('');
  const [sending, setSending] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [asking, setAsking] = useState<'decline' | 'block' | null>(null);
  const [acting, setActing] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);
  const scroller = useRef<HTMLDivElement>(null);

  const refresh = usePolling(async () => {
    const res = await getEnquiry(id);
    if (res.data) {
      setDetail(res.data);
      setError(null);
    } else setError(res.error ?? 'Couldn’t load this enquiry.');
    return res.status;
  }, 15_000);

  const count = detail?.messages.length ?? 0;
  useEffect(() => {
    scroller.current?.scrollTo({ top: scroller.current.scrollHeight });
  }, [count]);

  const send = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!draft.trim() || sending) return;
    setSending(true);
    setNotice(null);
    const res = await replyToEnquiry(id, draft.trim());
    setSending(false);
    if (!res.data) {
      const fields = res.status === 400 && res.errorBody ? Object.values(flattenFieldErrors(res.errorBody)) : [];
      return setNotice(fields[0] ?? res.error ?? 'Couldn’t send your reply.');
    }
    setDraft('');
    setDetail(res.data);
    onChanged();
  };

  const act = async () => {
    if (!asking) return;
    setActing(true);
    setActionError(null);
    const res = await (asking === 'block' ? blockEnquiry(id) : declineEnquiry(id));
    setActing(false);
    if (res.error) {
      const fields = res.status === 400 && res.errorBody ? Object.values(flattenFieldErrors(res.errorBody)) : [];
      return setActionError(fields[0] ?? res.error);
    }
    setAsking(null);
    refresh();
    onChanged();
  };

  if (!detail)
    return (
      <div className="p-6">
        {error ? (
          <ErrorPanel message={error} onRetry={refresh} />
        ) : (
          <LoadingPanel label="Loading enquiry…">
            <SkeletonChat />
          </LoadingPanel>
        )}
      </div>
    );

  const ask = (action: 'decline' | 'block') => {
    setActionError(null);
    setAsking(action);
  };

  return (
    <>
      <div className="flex items-center gap-2 px-3 sm:px-5 py-2.5 bg-[#F7F3EC] border-b border-black/5">
        <button type="button" onClick={onBack} aria-label="Back to enquiries" className="lg:hidden w-9 h-9 rounded-full flex items-center justify-center text-gray-700">
          <ArrowLeft size={20} />
        </button>
        <div className="flex-1 min-w-0">
          <p className="font-bold text-gray-900 truncate">{detail.other_party.name}</p>
          <p className="text-xs text-gray-500">Not your patient yet · asked {relativeTime(detail.opened_at)}</p>
        </div>
        {detail.status === 'open' && (
          <button type="button" onClick={() => ask('decline')} className="inline-flex items-center gap-1.5 h-10 px-3 rounded-full text-sm font-semibold text-gray-700 hover:bg-black/5">
            <X size={17} aria-hidden="true" /> Decline
          </button>
        )}
        {detail.status !== 'blocked' && (
          <button type="button" onClick={() => ask('block')} className="inline-flex items-center gap-1.5 h-10 px-3 rounded-full text-sm font-semibold text-red-700 hover:bg-red-50">
            <Ban size={16} aria-hidden="true" /> Block
          </button>
        )}
      </div>

      <div ref={scroller} className="flex-1 min-h-0 overflow-y-auto overscroll-contain px-4 sm:px-10 py-4 mc-chat-paper">
        {detail.messages.map((m, i) => (
          <div key={i} className={`flex mt-2 ${m.is_mine ? 'justify-end' : 'justify-start'}`}>
            <div className={`mc-bubble mc-bubble-tail ${m.is_mine ? 'mc-bubble-mine' : 'mc-bubble-theirs'}`}>
              {m.body}
              <span className="mc-bubble-meta">{sentAt(m.created_at)}</span>
            </div>
          </div>
        ))}
      </div>

      <form onSubmit={send} className="bg-[#F7F3EC] px-3 sm:px-4 pt-2 pb-3">
        <p className="flex items-start gap-2 text-xs text-amber-900 mb-2 px-1">
          <ShieldAlert size={14} className="shrink-0 mt-0.5 text-amber-600" aria-hidden="true" />
          <span>{detail.safety_notice}</span>
        </p>
        {(notice || error) && (
          <p role="alert" className="text-xs text-red-700 mb-2 px-1">
            {notice ?? `Couldn’t refresh: ${error}`}
          </p>
        )}
        {detail.can_send ? (
          <div className="flex items-end gap-2">
            <textarea
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
              maxLength={ENQUIRY_MAX}
              rows={2}
              aria-label="Your reply"
              placeholder="Write a reply"
              className="flex-1 min-w-0 rounded-2xl bg-white px-4 py-3 text-base sm:text-sm resize-none shadow-sm focus:outline-none focus:ring-2 focus:ring-emerald-600"
            />
            <button
              type="submit"
              disabled={!draft.trim() || sending}
              title={sending ? 'Sending…' : !draft.trim() ? 'Write a reply first' : undefined}
              aria-label="Send reply"
              className="w-12 h-12 rounded-full bg-emerald-600 text-white flex items-center justify-center shrink-0 disabled:opacity-40"
            >
              <SendHorizontal size={20} />
            </button>
          </div>
        ) : (
          <p className="text-sm text-gray-600 px-1 py-2">
            {detail.status === 'open' ? 'You can’t reply to this enquiry now.' : `You ${STATUS[detail.status][0].toLowerCase()} this enquiry, so it is closed.`}
          </p>
        )}
      </form>

      {asking && (
        <ConfirmSheet
          open
          title={asking === 'block' ? `Block ${detail.other_party.name}?` : 'Decline this enquiry?'}
          body={
            asking === 'block'
              ? 'They can’t send you enquiries again. This can’t be undone. They only see that the enquiry was declined.'
              : 'The enquiry closes and they are told it was declined.'
          }
          confirmLabel={asking === 'block' ? 'Block' : 'Decline enquiry'}
          tone="danger"
          busy={acting}
          error={actionError}
          onConfirm={act}
          onClose={() => !acting && setAsking(null)}
        />
      )}
    </>
  );
};

// ——— Page ———

const EnquiriesPage: React.FC = () => {
  const [params, setParams] = useSearchParams();
  const [rows, setRows] = useState<Enquiry[] | null>(null);
  const [pages, setPages] = useState(1);
  const [hasMore, setHasMore] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const activeId = Number(params.get('enquiry')) || null;

  // Every page already opened is read again, so new enquiries can't repeat or hide rows.
  const load = async (upTo: number) => {
    const all: Enquiry[] = [];
    let next: string | null = null;
    for (let page = 1; page <= upTo; page++) {
      const res = await listEnquiries(page);
      if (!res.data) {
        setError(res.error ?? 'Couldn’t load your enquiries.');
        return res.status;
      }
      all.push(...res.data.results);
      next = res.data.next;
      if (!next) break;
    }
    setRows([...new Map(all.map((r) => [r.id, r])).values()]);
    setHasMore(!!next);
    setError(null);
    return 200;
  };
  const reload = usePolling(() => load(pages), 30_000);

  const open = (id: number | null) => setParams(id ? { enquiry: String(id) } : {}, { replace: !id });

  return (
    <TherapistLayout breadcrumb={['Practice', 'Enquiries']}>
      <div className="flex overflow-hidden rounded-[1.25rem] border border-black/5 shadow-xl shadow-gray-900/10 bg-white h-[calc(100dvh-12rem)] lg:h-[calc(100dvh-9rem)] min-h-[30rem]">
        <div className={`${activeId ? 'max-lg:hidden' : ''} w-full lg:w-80 xl:w-[24rem] shrink-0 flex flex-col min-h-0 border-r border-black/5`}>
          <div className="px-4 pt-4 pb-3 border-b border-gray-100">
            <h1 className="text-2xl font-black text-gray-900">Enquiries</h1>
            <p className="text-sm text-gray-500 mt-1">Questions from people who found your public profile.</p>
          </div>
          <div className="flex-1 min-h-0 overflow-y-auto overscroll-contain">
            {error && rows && (
              <p role="alert" className="text-xs text-red-600 px-4 py-2">
                Couldn’t refresh: {error}
              </p>
            )}
            {error && !rows && (
              <div className="p-4">
                <ErrorPanel message={error} onRetry={reload} />
              </div>
            )}
            {!rows && !error && (
              <div className="px-4">
                <SkeletonRows bare rows={6} />
              </div>
            )}
            {rows?.length === 0 && (
              <p className="text-sm text-gray-500 px-6 py-8 text-center">
                No enquiries yet. They arrive only while your profile is public. You can change that in{' '}
                <Link to={CONSOLE_ROUTES.SETTINGS} className="font-semibold underline text-gray-900">
                  Settings
                </Link>
                .
              </p>
            )}
            {rows?.map((r) => (
              <button
                key={r.id}
                type="button"
                onClick={() => open(r.id)}
                aria-current={r.id === activeId}
                className={`w-full text-left px-4 py-3.5 border-b border-gray-100 ${r.id === activeId ? 'bg-[#F5F0E8]' : 'hover:bg-[#FBF8F3]'}`}
              >
                <span className="flex items-center justify-between gap-2">
                  <span className="font-semibold text-gray-900 truncate">{r.other_party.name}</span>
                  <StatusPill status={r.status} />
                </span>
                <span className="block text-sm text-gray-500 mt-0.5">Last message {relativeTime(r.last_message_at ?? r.opened_at)}</span>
              </button>
            ))}
            {hasMore && (
              <button
                type="button"
                onClick={() => {
                  setPages((n) => n + 1);
                  load(pages + 1);
                }}
                className="w-full py-3.5 text-sm font-semibold text-gray-700 hover:bg-[#FBF8F3]"
              >
                Show more
              </button>
            )}
          </div>
        </div>

        <div className={`${activeId ? '' : 'max-lg:hidden'} flex-1 min-w-0 flex flex-col min-h-0`}>
          {activeId ? (
            <Thread key={activeId} id={activeId} onBack={() => open(null)} onChanged={reload} />
          ) : (
            <p className="m-auto p-12 text-center text-sm text-gray-500">
              <MailQuestion size={40} className="mx-auto mb-4 text-emerald-600" aria-hidden="true" />
              Choose an enquiry to read it.
            </p>
          )}
        </div>
      </div>
    </TherapistLayout>
  );
};

export default EnquiriesPage;
