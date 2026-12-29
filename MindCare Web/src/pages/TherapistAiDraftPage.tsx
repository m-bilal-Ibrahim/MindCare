// ============================================================
// MindCare — Therapist Console: AI draft for one current patient (module 6.6)
// /therapist/patients/:rel/ai-draft (rel = relationship id).
// AI form (no Age) → review: caveat first, suggested items as an editable
// list → save edits, then approve into the care plan or reject with a reason.
// One open draft per patient. The patient never sees a draft or any AI text.
// ============================================================

import React, { useCallback, useEffect, useState } from 'react';
import Panels from '../components/common/Panels';
import { Link, useParams } from 'react-router-dom';
import { ArrowLeft, BookOpen, CheckCircle2, Info, Plus, Send, Trash2 } from 'lucide-react';
import TherapistLayout from '../components/therapist/TherapistLayout';
import ConfirmSheet from '../components/therapist/ConfirmSheet';
import LibraryPicker from '../components/therapist/LibraryPicker';
import { ErrorPanel, LoadingPanel, formatDate } from '../components/therapist/ApiStates';
import { SkeletonBox, SkeletonFields, SkeletonRows } from '../components/common/Skeleton';
import { sheetInputClass } from '../components/common/Sheet';
import { CONSOLE_ROUTES, buildCarePlanRoute } from '../constants/therapistConsole';
import { flattenFieldErrors } from '../services/api.service';
import { getPatient } from '../services/notes.service';
import type { TaskFrequency } from '../services/carePlan.service';
import type { AnxietyPredictionInput, AssignedPatient } from '../services/psychologist.service';
import type { ApiResponse } from '../types';
import { normalizeSingleLine, validateFreeText } from '../utils/validation';
import {
  DRAFT_CATEGORIES,
  DRAFT_REJECT_REASONS,
  approveDraft,
  createDraft,
  discardDraft,
  getDraft,
  listDrafts,
  rejectDraft,
  saveDraftItems,
  validateDraftItems,
  type DraftCategory,
  type DraftDetail,
  type DraftItem,
  type DraftStatus,
  type DraftSummary,
} from '../services/aiDraft.service';
import { AssessmentForm, ResultCard } from './AiAssessmentPage';

const STATUS_LABELS: Record<DraftStatus, string> = {
  draft: 'Open',
  approved: 'Approved',
  rejected: 'Rejected',
  discarded: 'Discarded',
  expired: 'Expired',
};
/** The backend's drafts have three categories; breathing, yoga and relaxation sit with the exercises. */
const LIBRARY_CATEGORY: Record<string, DraftCategory> = { sleep: 'sleep', nutrition: 'diet' };
const FREQUENCIES: Record<TaskFrequency, string> = { once: 'Once', daily: 'Daily', weekly: 'Weekly' };

const card = 'bg-white rounded-2xl shadow-sm border border-gray-100 p-6';
const input = 'w-full rounded-xl border border-gray-200 bg-white px-3 py-2 text-sm text-gray-900 focus:outline-none focus:ring-2 focus:ring-gray-900';
const label = 'block text-xs font-bold text-gray-700 uppercase tracking-wide mb-1.5';
const primaryBtn = 'bg-gray-900 text-white text-sm font-semibold px-4 py-2.5 rounded-xl hover:bg-gray-800 disabled:opacity-50';
const lightBtn = 'text-sm font-semibold text-gray-700 border border-gray-200 bg-white px-4 py-2.5 rounded-xl hover:border-gray-400 disabled:opacity-50';

const errorsOf = <T,>(res: ApiResponse<T>): Record<string, string> =>
  res.status === 400 && res.errorBody ? flattenFieldErrors(res.errorBody) : { _: res.error ?? 'That didn’t work. Please try again.' };
const messageOf = <T,>(res: ApiResponse<T>) => Object.values(errorsOf(res)).join(' ');

const ErrorText: React.FC<{ msg?: string }> = ({ msg }) =>
  msg ? (
    <p role="alert" className="text-xs text-red-600 mt-1">
      {msg}
    </p>
  ) : null;

// ——— Review of the open draft ———

const DraftReview: React.FC<{
  rel: number;
  draft: DraftDetail;
  onApproved: () => void;
  /** Rejected or discarded: back to the form. */
  onClosed: (notice: string) => void;
}> = ({ rel, draft, onApproved, onClosed }) => {
  const [items, setItems] = useState<DraftItem[]>(draft.items);
  const [dirty, setDirty] = useState(false);
  const [saved, setSaved] = useState(false);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [action, setAction] = useState<'approve' | 'reject' | 'discard' | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [note, setNote] = useState('');
  const [library, setLibrary] = useState(false);

  const change = (next: DraftItem[]) => {
    setItems(next);
    setErrors({});
    setDirty(true);
    setSaved(false);
  };
  const edit = (i: number, patch: Partial<DraftItem>) => change(items.map((it, n) => (n === i ? { ...it, ...patch } : it)));

  /** Returns true when the server has the items on screen. */
  const save = async () => {
    const found = validateDraftItems(items);
    setErrors(found);
    if (Object.keys(found).length) return false;
    setBusy(true);
    const res = await saveDraftItems(
      rel,
      draft.id,
      items.map((it) => ({ ...it, title: normalizeSingleLine(it.title), instructions: it.instructions.trim() }))
    );
    setBusy(false);
    if (!res.data) {
      setErrors(errorsOf(res));
      return false;
    }
    setItems(res.data.items);
    setDirty(false);
    setSaved(true);
    return true;
  };

  const openSheet = (kind: 'approve' | 'reject' | 'discard') => {
    setActionError(null);
    if (kind === 'approve') {
      const found = items.length ? validateDraftItems(items) : { _: 'Keep at least one item before you send the plan.' };
      setErrors(found);
      if (Object.keys(found).length) return;
    }
    setAction(kind);
  };

  const confirm = async (reason: string | null) => {
    setActionError(null);
    if (action === 'approve' && dirty && !(await save())) return setAction(null); // the errors are shown on the list
    if (action === 'reject' && noteError) return setActionError(noteError);
    setBusy(true);
    const res: ApiResponse<unknown> =
      action === 'approve'
        ? await approveDraft(rel, draft.id)
        : action === 'reject'
          ? await rejectDraft(rel, draft.id, reason!, note.trim())
          : await discardDraft(rel, draft.id);
    setBusy(false);
    if (res.error) return setActionError(messageOf(res));
    if (action === 'approve') onApproved();
    else onClosed(action === 'reject' ? 'Draft rejected. Nothing was added to the care plan.' : 'Draft discarded.');
  };

  const noteError = validateFreeText(note, 'Note', 10, 500);

  return (
    <Panels className="grid grid-cols-1 gap-8 xl:grid-cols-[380px_minmax(0,1fr)]">
      {/* First in the page, so the caveat is read before the suggestions. */}
      <ResultCard result={draft.assessment} />

      <section className={card} aria-labelledby="items-title">
        <h2 id="items-title" className="font-bold text-gray-900">
          The patient’s plan
        </h2>
        <p className="text-sm text-gray-500 mt-0.5 mb-5">
          Everything the AI suggested is here. Change, delete or add items, then send it. The AI doesn’t say how often: every
          suggestion starts as “Daily”, so check each one. Open until {formatDate(draft.expires_at)}.
        </p>

        {items.length === 0 && <p className="text-sm text-gray-500 mb-4">No items. Add at least one before you send it.</p>}
        <ul className="space-y-4">
          {items.map((it, i) => (
            <li key={i} className="rounded-xl border border-gray-200 p-4">
              <div className="grid gap-3 sm:grid-cols-[150px_minmax(0,1fr)_auto] items-start">
                <label className="block">
                  <span className={label}>Category</span>
                  <select value={it.category} onChange={(e) => edit(i, { category: e.target.value as DraftCategory })} className={input}>
                    {Object.entries(DRAFT_CATEGORIES).map(([v, l]) => (
                      <option key={v} value={v}>
                        {l}
                      </option>
                    ))}
                  </select>
                  <ErrorText msg={errors[`items.${i}.category`]} />
                </label>
                <label className="block">
                  <span className={label}>Title</span>
                  <input value={it.title} onChange={(e) => edit(i, { title: e.target.value })} maxLength={120} className={input} />
                  <ErrorText msg={errors[`items.${i}.title`]} />
                </label>
                <button
                  type="button"
                  onClick={() => change(items.filter((_, n) => n !== i))}
                  aria-label={`Remove ${it.title || 'item'}`}
                  className="sm:mt-6 p-2 rounded-lg border border-gray-200 text-gray-500 hover:text-red-700 hover:border-red-200 justify-self-start"
                >
                  <Trash2 size={15} aria-hidden="true" />
                </button>
              </div>
              <label className="block mt-3">
                <span className={label}>Instructions (optional)</span>
                <textarea rows={2} value={it.instructions} onChange={(e) => edit(i, { instructions: e.target.value })} maxLength={1000} className={input} />
                <ErrorText msg={errors[`items.${i}.instructions`]} />
              </label>
              <div className="flex flex-wrap gap-3 mt-3">
                <label className="block w-40">
                  <span className={label}>Frequency</span>
                  <select
                    value={it.frequency}
                    onChange={(e) => edit(i, { frequency: e.target.value as TaskFrequency, times_per_week: null })}
                    className={input}
                  >
                    {Object.entries(FREQUENCIES).map(([v, l]) => (
                      <option key={v} value={v}>
                        {l}
                      </option>
                    ))}
                  </select>
                  <ErrorText msg={errors[`items.${i}.frequency`]} />
                </label>
                {it.frequency === 'weekly' && (
                  <label className="block w-40">
                    <span className={label}>Times per week</span>
                    <select
                      value={it.times_per_week ?? ''}
                      onChange={(e) => edit(i, { times_per_week: e.target.value ? Number(e.target.value) : null })}
                      className={input}
                    >
                      <option value="">Choose</option>
                      {[1, 2, 3, 4, 5, 6, 7].map((n) => (
                        <option key={n} value={n}>
                          {n}
                        </option>
                      ))}
                    </select>
                  </label>
                )}
              </div>
              <ErrorText msg={errors[`items.${i}.times_per_week`] ?? errors[`items.${i}`]} />
            </li>
          ))}
        </ul>

        {!!draft.notes?.length && (
          <div className="mt-4 rounded-xl bg-gray-50 px-4 py-3">
            <p className="text-xs font-bold text-gray-700 mb-1">Also noted by the AI (for you, not sent)</p>
            <ul className="text-sm text-gray-600 space-y-0.5">
              {draft.notes.map((n, i) => (
                <li key={i}>
                  {DRAFT_CATEGORIES[n.category] ?? n.category}: {n.text}
                </li>
              ))}
            </ul>
          </div>
        )}

        <button
          type="button"
          onClick={() => change([...items, { category: 'exercise', title: '', instructions: '', frequency: 'daily', times_per_week: null }])}
          className={`${lightBtn} inline-flex items-center gap-2 mt-4 mr-3`}
        >
          <Plus size={14} aria-hidden="true" /> Add my own
        </button>
        <button type="button" onClick={() => setLibrary(true)} className={`${lightBtn} inline-flex items-center gap-2 mt-4`}>
          <BookOpen size={14} aria-hidden="true" /> From library
        </button>
        <ErrorText msg={errors.items ?? errors._} />

        <div className="flex flex-wrap items-center gap-3 mt-6 pt-5 border-t border-gray-100">
          <button type="button" onClick={save} disabled={busy || !dirty} title={(busy || !dirty) ? busy ? 'Please wait…' : 'No changes to save' : undefined} className={lightBtn}>
            {busy && !action ? 'Saving…' : 'Save edits'}
          </button>
          <button type="button" onClick={() => openSheet('approve')} disabled={busy} title={busy ? 'Please wait…' : undefined} className={`${primaryBtn} inline-flex items-center gap-2`}>
            <Send size={14} aria-hidden="true" /> Send to patient
          </button>
          <button
            type="button"
            onClick={() => openSheet('reject')}
            disabled={busy} title={busy ? 'Please wait…' : undefined}
            className="text-sm font-semibold text-red-700 border border-red-200 bg-red-50 px-4 py-2.5 rounded-xl hover:bg-red-100 disabled:opacity-50"
          >
            Reject
          </button>
          <button type="button" onClick={() => openSheet('discard')} disabled={busy} title={busy ? 'Please wait…' : undefined} className="text-sm font-semibold text-gray-500 underline hover:text-gray-900 disabled:opacity-50">
            Discard (wrong form)
          </button>
          <span className="text-xs text-gray-500" aria-live="polite">
            {dirty ? 'Unsaved edits' : saved ? 'Saved.' : ''}
          </span>
        </div>
      </section>

      <LibraryPicker
        open={library}
        onClose={() => setLibrary(false)}
        onPick={(w) => {
          const summary = (w.summary ?? '').trim();
          change([
            ...items,
            {
              category: LIBRARY_CATEGORY[w.category] ?? 'exercise',
              title: w.title.slice(0, 120),
              instructions: summary.length >= 10 ? summary.slice(0, 1000) : '',
              frequency: 'daily',
              times_per_week: null,
            },
          ]);
          setLibrary(false);
        }}
      />
      <ConfirmSheet
        open={action === 'approve'}
        title="Send this plan to the patient?"
        body={`${items.length} item${items.length === 1 ? '' : 's'} ${items.length === 1 ? 'appears' : 'appear'} in the patient’s care plan, under one goal per category. They see these tasks, never the AI result.${dirty ? ' Your edits are saved first.' : ''}`}
        confirmLabel="Send to patient"
        busy={busy}
        error={actionError}
        onConfirm={confirm}
        onClose={() => setAction(null)}
      />
      <ConfirmSheet
        open={action === 'reject'}
        title="Reject this draft?"
        body={
          <>
            <p className="mb-4">Nothing is added to the care plan. The patient isn’t told.</p>
            <label className="block">
              <span className={label}>Note (optional)</span>
              <textarea rows={3} value={note} onChange={(e) => setNote(e.target.value)} maxLength={500} className={sheetInputClass} />
              <ErrorText msg={noteError ?? undefined} />
            </label>
          </>
        }
        confirmLabel="Reject"
        tone="danger"
        reasons={DRAFT_REJECT_REASONS}
        reasonRequired
        busy={busy}
        error={actionError}
        onConfirm={confirm}
        onClose={() => setAction(null)}
      />
      <ConfirmSheet
        open={action === 'discard'}
        title="Discard this draft?"
        body="Use this when the form was filled in wrongly. It can’t be reopened; you can generate a new draft."
        confirmLabel="Discard"
        tone="danger"
        busy={busy}
        error={actionError}
        onConfirm={confirm}
        onClose={() => setAction(null)}
      />
    </Panels>
  );
};

// ——— Page ———

const TherapistAiDraftPage: React.FC = () => {
  const rel = Number(useParams().rel);
  const [patient, setPatient] = useState<AssignedPatient | null>(null);
  const [drafts, setDrafts] = useState<DraftSummary[] | null>(null);
  const [open, setOpen] = useState<DraftDetail | null>(null);
  const [approved, setApproved] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  /** Loads the list and, when one is open, its detail. */
  const load = useCallback(async () => {
    setError(null);
    setDrafts(null);
    setOpen(null);
    setApproved(false);
    const fail = (res: ApiResponse<unknown>) => setError(res.status === 404 ? 'This person isn’t one of your current patients.' : res.error ?? 'Couldn’t load the AI drafts.');
    const [p, list] = await Promise.all([getPatient(rel), listDrafts(rel)]);
    if (!p.data) return fail(p);
    if (!list.data) return fail(list);
    const current = list.data.find((d) => d.status === 'draft');
    if (current) {
      const detail = await getDraft(rel, current.id);
      if (!detail.data) return fail(detail);
      setOpen(detail.data);
    }
    setPatient(p.data);
    setDrafts(list.data);
  }, [rel]);

  useEffect(() => {
    load();
  }, [load]);

  const generate = async (form: AnxietyPredictionInput) => {
    setNotice(null);
    const res = await createDraft(rel, form);
    if (res.data) setOpen(res.data);
    else if (res.status === 400 && errorsOf(res)._) {
      // Refused as a whole: if a draft is already open (e.g. from another tab), show it with the reason.
      const list = await listDrafts(rel);
      if (list.data?.some((d) => d.status === 'draft')) {
        setNotice(errorsOf(res)._);
        load();
      }
    }
    return res;
  };

  const past = drafts?.filter((d) => d.status !== 'draft') ?? [];

  return (
    <TherapistLayout breadcrumb={['Practice', 'Patients', 'AI draft']}>
      <Link to={CONSOLE_ROUTES.PATIENTS} className="inline-flex items-center gap-1.5 text-sm text-gray-500 hover:text-gray-900 mb-4">
        <ArrowLeft size={14} aria-hidden="true" /> Patients
      </Link>
      <h1 className="text-5xl font-black text-gray-900 mb-2">
        {patient ? patient.full_name : 'Patient'} <span className="italic font-serif font-normal">AI draft.</span>
      </h1>
      <p className="text-gray-500 mb-4 max-w-5xl">
        Get AI suggestions for exercise, sleep and nutrition, change what you like, then send them to the patient’s care plan.
      </p>
      <div className="flex items-start gap-3 bg-white/70 border border-gray-200 rounded-xl px-4 py-3 mb-8 max-w-3xl text-sm text-gray-600">
        <Info size={16} className="shrink-0 mt-0.5 text-gray-500" aria-hidden="true" />
        <span>Decision support only. The draft is saved for your review and is never shown to the patient. Nothing reaches the care plan until you send it.</span>
      </div>

      {notice && (
        <div role="status" className="bg-amber-50 border border-amber-200 text-amber-900 text-sm rounded-xl px-4 py-3 mb-6">
          {notice}
        </div>
      )}

      {error ? (
        <ErrorPanel message={error} onRetry={load} />
      ) : !drafts ? (
        <LoadingPanel label="Loading AI drafts…">
          <div className="grid grid-cols-1 gap-8 xl:grid-cols-[minmax(0,1fr)_320px]">
            <div className="space-y-6">
              <SkeletonBox>
                <SkeletonFields n={6} />
              </SkeletonBox>
              <SkeletonBox>
                <SkeletonFields n={4} />
              </SkeletonBox>
            </div>
            <SkeletonBox>
              <SkeletonRows bare rows={3} />
            </SkeletonBox>
          </div>
        </LoadingPanel>
      ) : approved ? (
        <div role="status" className={`${card} text-center`}>
          <CheckCircle2 size={28} className="mx-auto mb-3 text-emerald-600" aria-hidden="true" />
          <p className="font-bold text-gray-900 mb-1">Sent to the patient</p>
          <p className="text-sm text-gray-500 mb-5">The new goals and tasks are in their care plan. You can refine them there.</p>
          <div className="flex flex-wrap justify-center gap-3">
            <Link to={buildCarePlanRoute(String(rel))} className={primaryBtn}>
              Open the care plan
            </Link>
            <button type="button" onClick={load} className={lightBtn}>
              New AI draft
            </button>
          </div>
        </div>
      ) : open ? (
        <DraftReview
          key={open.id}
          rel={rel}
          draft={open}
          onApproved={() => {
            setNotice(null);
            setApproved(true);
          }}
          onClosed={(msg) => {
            setNotice(msg);
            load();
          }}
        />
      ) : (
        <Panels className="grid grid-cols-1 gap-8 xl:grid-cols-[minmax(0,1fr)_320px]">
          <AssessmentForm
            submitLabel="Generate AI draft"
            onSubmit={generate}
            refusedAction={
              <Link to={buildCarePlanRoute(String(rel))} className="block mt-2 font-semibold underline">
                Open the care-plan editor
              </Link>
            }
          />
          <section className={card} aria-labelledby="past-title">
            <h2 id="past-title" className="font-bold text-gray-900 mb-3">
              Earlier drafts
            </h2>
            {past.length === 0 ? (
              <p className="text-sm text-gray-500">None yet.</p>
            ) : (
              <ul className="divide-y divide-gray-100">
                {past.map((d) => (
                  <li key={d.id} className="py-3">
                    <p className="text-sm font-semibold text-gray-900">
                      {STATUS_LABELS[d.status]} <span className="font-normal text-gray-500">· {formatDate(d.finalised_at ?? d.created_at)}</span>
                    </p>
                    {d.predicted_class && <p className="text-xs text-gray-500 mt-0.5">Predicted social anxiety: {d.predicted_class}</p>}
                    {d.estimated_severity_tier && <p className="text-xs text-gray-500">Tier (estimated, not predicted): {d.estimated_severity_tier}</p>}
                  </li>
                ))}
              </ul>
            )}
          </section>
        </Panels>
      )}
    </TherapistLayout>
  );
};

export default TherapistAiDraftPage;
