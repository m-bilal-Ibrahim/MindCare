// ============================================================
// MindCare — Therapist Console: care plan for one current patient
// /therapist/care-plans/:patientId (patientId = relationship id).
// Goals with tasks and adherence, add / edit forms, achieve / drop
// goals, archive tasks (nothing is deleted), the patient's
// completions with notes, and the saved version history.
// ============================================================

import React, { useCallback, useEffect, useState } from 'react';
import Panels from '../components/common/Panels';
import { Skeleton, SkeletonBox, SkeletonLines, SkeletonRows, SkeletonStats, SkeletonText } from '../components/common/Skeleton';
import { Link, useParams } from 'react-router-dom';
import { ArrowLeft, ChevronDown, ChevronRight, Pencil, Plus } from 'lucide-react';
import TherapistLayout from '../components/therapist/TherapistLayout';
import { ErrorPanel, LoadingPanel } from '../components/therapist/ApiStates';
import { CONSOLE_ROUTES, buildPatientNotesRoute } from '../constants/therapistConsole';
import { latest, flattenFieldErrors } from '../services/api.service';
import { getPatient } from '../services/notes.service';
import type { ApiResponse } from '../types';
import type { AssignedPatient } from '../services/psychologist.service';
import {
  addGoal,
  addTask,
  getCompletions,
  getPlan,
  getVersions,
  listWellnessItems,
  updateGoal,
  updateTask,
  type Adherence,
  type AdherenceDays,
  type CarePlan,
  type CarePlanGoal,
  type CarePlanTask,
  type Completion,
  type GoalCategory,
  type GoalInput,
  type GoalStatus,
  type PlanVersion,
  type TaskFrequency,
  type TaskInput,
  type WellnessItem,
} from '../services/carePlan.service';
import { useUnsavedWarning } from '../hooks/useUnsavedWarning';

const CATEGORIES: Record<GoalCategory, string> = {
  exercise: 'Exercise',
  sleep: 'Sleep',
  diet: 'Diet',
  mindfulness: 'Mindfulness',
  social: 'Social',
  therapy_homework: 'Therapy homework',
  other: 'Other',
};

const FREQUENCIES: Record<TaskFrequency, string> = { once: 'Once', daily: 'Daily', weekly: 'Weekly' };

const GOAL_STATUS_STYLES: Record<GoalStatus, string> = {
  active: 'bg-emerald-100 text-emerald-700',
  achieved: 'bg-sky-100 text-sky-700',
  dropped: 'bg-gray-100 text-gray-600',
};

const WINDOWS: AdherenceDays[] = [7, 30, 90];

const input =
  'w-full rounded-xl border border-gray-200 bg-white px-4 py-2.5 text-sm text-gray-900 focus:outline-none focus:ring-2 focus:ring-gray-900';
const label = 'block text-xs font-bold text-gray-700 uppercase tracking-wide mb-2';
const primaryBtn = 'bg-gray-900 text-white text-sm font-semibold px-4 py-2.5 rounded-xl hover:bg-gray-800 disabled:opacity-50';
const secondaryBtn = 'text-sm font-semibold text-gray-700 border border-gray-200 bg-white px-4 py-2.5 rounded-xl hover:border-gray-400';
const smallBtn = 'text-xs font-semibold text-gray-700 border border-gray-200 bg-white px-3 py-1.5 rounded-lg hover:border-gray-400 disabled:opacity-50';

const dateTime = (iso: string | null) =>
  iso ? new Date(iso).toLocaleString('en-GB', { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' }) : '';

/** A plain "YYYY-MM-DD" shown as "5 Nov 2026" (no time zone shift). */
const day = (d: string | null) =>
  d ? new Date(`${d}T00:00:00`).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' }) : '';

/** today + 1 year, for the date pickers' max. */
const oneYearFrom = (today: string) => {
  const [y, m, d] = today.split('-');
  return `${Number(y) + 1}-${m}-${d}`;
};

const pct = (v: number | null) => (v == null ? '—' : `${v}%`);

function errorsOf<T>(res: ApiResponse<T>): Record<string, string> {
  if (res.status === 400 && res.errorBody) return flattenFieldErrors(res.errorBody);
  return { _: res.error ?? 'That didn’t work. Please try again.' };
}

const ErrorText: React.FC<{ msg?: string }> = ({ msg }) =>
  msg ? (
    <p role="alert" className="text-xs text-red-600 mt-1.5">
      {msg}
    </p>
  ) : null;

function frequencyText(t: Pick<CarePlanTask, 'frequency' | 'times_per_week'>) {
  if (t.frequency === 'weekly') return t.times_per_week ? `${t.times_per_week}× a week` : 'Weekly';
  return FREQUENCIES[t.frequency];
}

type Save<T> = (body: T) => Promise<Record<string, string> | null>;

// ——— Forms ———

const GoalForm: React.FC<{ goal?: CarePlanGoal; today: string; onSave: Save<GoalInput>; onCancel: () => void }> = ({
  goal,
  today,
  onSave,
  onCancel,
}) => {
  const [form, setForm] = useState({
    title: goal?.title ?? '',
    category: goal?.category ?? '',
    description: goal?.description ?? '',
    target_date: goal?.target_date ?? '',
  });
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const set = (k: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) =>
    setForm((f) => ({ ...f, [k]: e.target.value }));
  const [initial] = useState(() => JSON.stringify(form));
  useUnsavedWarning(JSON.stringify(form) !== initial);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    const body: GoalInput = {
      title: form.title,
      category: (form.category || undefined) as GoalCategory | undefined,
      target_date: form.target_date || null,
    };
    if (goal || form.description) body.description = form.description;
    setBusy(true);
    const errs = await onSave(body);
    setBusy(false);
    setErrors(errs ?? {});
  };

  return (
    <form onSubmit={submit} noValidate className="space-y-4">
      <label className="block">
        <span className={label}>Title</span>
        <input value={form.title} onChange={set('title')} maxLength={120} className={input} />
        <ErrorText msg={errors.title} />
      </label>
      <div className="grid gap-4 sm:grid-cols-2">
        <label className="block">
          <span className={label}>Category</span>
          <select value={form.category} onChange={set('category')} className={input}>
            <option value="">Choose a category</option>
            {Object.entries(CATEGORIES).map(([v, l]) => (
              <option key={v} value={v}>
                {l}
              </option>
            ))}
          </select>
          <ErrorText msg={errors.category} />
        </label>
        <label className="block">
          <span className={label}>Target date (optional)</span>
          <input type="date" value={form.target_date} onChange={set('target_date')} min={today} max={oneYearFrom(today)} className={input} />
          <ErrorText msg={errors.target_date} />
        </label>
      </div>
      <label className="block">
        <span className={label}>Description (optional)</span>
        <textarea data-multiline rows={3} value={form.description} onChange={set('description')} maxLength={1000} className={input} />
        <ErrorText msg={errors.description} />
      </label>
      <ErrorText msg={errors._ ?? errors.non_field_errors} />
      <div className="flex gap-3">
        <button type="submit" disabled={busy} title={busy ? 'Please wait…' : undefined} className={primaryBtn}>
          {busy ? 'Saving…' : goal ? 'Save goal' : 'Add goal'}
        </button>
        <button type="button" onClick={onCancel} className={secondaryBtn}>
          Cancel
        </button>
      </div>
    </form>
  );
};

const TaskForm: React.FC<{ task?: CarePlanTask; today: string; onSave: Save<TaskInput>; onCancel: () => void }> = ({
  task,
  today,
  onSave,
  onCancel,
}) => {
  const [form, setForm] = useState({
    title: task?.title ?? '',
    frequency: task?.frequency ?? '',
    times_per_week: task?.times_per_week?.toString() ?? '',
    instructions: task?.instructions ?? '',
    start_date: task?.start_date ?? '',
    end_date: task?.end_date ?? '',
    content: task?.content?.id.toString() ?? '',
  });
  const [library, setLibrary] = useState<WellnessItem[] | null>(null);
  const [libraryError, setLibraryError] = useState<string | null>(null);
  useEffect(() => {
    listWellnessItems().then((r) => (r.data ? setLibrary(r.data) : setLibraryError(r.error ?? 'Couldn’t load the wellness library.')));
  }, []);
  // The linked item may have been hidden since: keep it selectable, and don't re-send it.
  const hiddenLink = task?.content && library && !library.some((i) => i.id === task.content!.id) ? task.content : null;
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const set = (k: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) =>
    setForm((f) => ({ ...f, [k]: e.target.value }));
  const [initial] = useState(() => JSON.stringify(form));
  useUnsavedWarning(JSON.stringify(form) !== initial);
  const weekly = form.frequency === 'weekly';

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    const body: TaskInput = {
      title: form.title,
      frequency: (form.frequency || undefined) as TaskFrequency | undefined,
      times_per_week: weekly && form.times_per_week ? Number(form.times_per_week) : null,
      start_date: form.start_date || null,
      end_date: form.end_date || null,
    };
    if (task || form.instructions) body.instructions = form.instructions;
    // Only send the link when it changed: the server refuses ids that are no longer published.
    if (form.content !== (task?.content?.id.toString() ?? '')) body.content = form.content ? Number(form.content) : null;
    setBusy(true);
    const errs = await onSave(body);
    setBusy(false);
    setErrors(errs ?? {});
  };

  return (
    <form onSubmit={submit} noValidate className="space-y-4">
      <label className="block">
        <span className={label}>Task</span>
        <input value={form.title} onChange={set('title')} maxLength={120} className={input} />
        <ErrorText msg={errors.title} />
      </label>
      <div className="grid gap-4 sm:grid-cols-2">
        <label className="block">
          <span className={label}>How often</span>
          <select value={form.frequency} onChange={set('frequency')} className={input}>
            <option value="">Choose</option>
            {Object.entries(FREQUENCIES).map(([v, l]) => (
              <option key={v} value={v}>
                {l}
              </option>
            ))}
          </select>
          <ErrorText msg={errors.frequency} />
        </label>
        {weekly && (
          <label className="block">
            <span className={label}>Times per week</span>
            <select value={form.times_per_week} onChange={set('times_per_week')} className={input}>
              <option value="">Choose</option>
              {[1, 2, 3, 4, 5, 6, 7].map((n) => (
                <option key={n} value={n}>
                  {n}
                </option>
              ))}
            </select>
            <ErrorText msg={errors.times_per_week} />
          </label>
        )}
      </div>
      {!weekly && <ErrorText msg={errors.times_per_week} />}
      <div className="grid gap-4 sm:grid-cols-2">
        <label className="block">
          <span className={label}>Start date (optional)</span>
          <input type="date" value={form.start_date} onChange={set('start_date')} min={today} max={oneYearFrom(today)} className={input} />
          <ErrorText msg={errors.start_date} />
        </label>
        <label className="block">
          <span className={label}>End date (optional)</span>
          <input type="date" value={form.end_date} onChange={set('end_date')} min={form.start_date || today} max={oneYearFrom(today)} className={input} />
          <ErrorText msg={errors.end_date} />
        </label>
      </div>
      <label className="block">
        <span className={label}>Instructions (optional)</span>
        <textarea data-multiline rows={3} value={form.instructions} onChange={set('instructions')} maxLength={1000} className={input} />
        <ErrorText msg={errors.instructions} />
      </label>
      <label className="block">
        <span className={label}>Wellness library item (optional)</span>
        <select value={form.content} onChange={set('content')} disabled={!library} title={!library ? 'Loading the wellness library…' : undefined} className={input}>
          <option value="">{library ? 'No linked item' : libraryError ? 'Library unavailable' : 'Loading library…'}</option>
          {hiddenLink && <option value={hiddenLink.id}>{hiddenLink.title ?? hiddenLink.message ?? 'Linked item'}</option>}
          {library?.map((i) => (
            <option key={i.id} value={i.id}>
              {i.title} · {i.kind}
              {i.duration_minutes ? ` · ${i.duration_minutes} min` : ''}
            </option>
          ))}
        </select>
        {library?.length === 0 && <span className="block text-xs text-gray-500 mt-1.5">Nothing is published in the wellness library yet.</span>}
        <ErrorText msg={libraryError ?? errors.content} />
      </label>
      <ErrorText msg={errors._ ?? errors.non_field_errors} />
      <div className="flex gap-3">
        <button type="submit" disabled={busy} title={busy ? 'Please wait…' : undefined} className={primaryBtn}>
          {busy ? 'Saving…' : task ? 'Save task' : 'Add task'}
        </button>
        <button type="button" onClick={onCancel} className={secondaryBtn}>
          Cancel
        </button>
      </div>
    </form>
  );
};

/** Two-step button for actions that change status (drop, archive, achieve). */
const ConfirmAction: React.FC<{ text: string; question: string; danger?: boolean; onConfirm: () => Promise<string | null> }> = ({
  text,
  question,
  danger,
  onConfirm,
}) => {
  const [asking, setAsking] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  if (!asking)
    return (
      <button type="button" onClick={() => setAsking(true)} className={smallBtn}>
        {text}
      </button>
    );
  return (
    <span className="inline-flex flex-wrap items-center gap-2">
      <span className="text-xs text-gray-600">{question}</span>
      <button
        type="button"
        disabled={busy} title={busy ? 'Please wait…' : undefined}
        onClick={async () => {
          setBusy(true);
          const err = await onConfirm();
          setBusy(false);
          if (err) setError(err);
          else setAsking(false);
        }}
        className={`text-xs font-semibold px-3 py-1.5 rounded-lg disabled:opacity-50 ${danger ? 'bg-red-600 text-white hover:bg-red-700' : 'bg-gray-900 text-white hover:bg-gray-800'}`}
      >
        {busy ? 'Saving…' : 'Yes'}
      </button>
      <button type="button" onClick={() => { setAsking(false); setError(null); }} className={smallBtn}>
        No
      </button>
      {error && (
        <span role="alert" className="text-xs text-red-600">
          {error}
        </span>
      )}
    </span>
  );
};

const firstError = (errs: Record<string, string> | null) => (errs ? Object.values(errs)[0] : null);

// ——— Task row ———

const TaskRow: React.FC<{ task: CarePlanTask; days: AdherenceDays; today: string; editable: boolean; onUpdate: Save<TaskInput> }> = ({
  task,
  days,
  today,
  editable,
  onUpdate,
}) => {
  const [editing, setEditing] = useState(false);
  const archived = task.status === 'archived';

  if (editing)
    return (
      <li className="rounded-xl border border-gray-200 p-4">
        <TaskForm
          task={task}
          today={today}
          onCancel={() => setEditing(false)}
          onSave={async (body) => {
            const errs = await onUpdate(body);
            if (!errs) setEditing(false);
            return errs;
          }}
        />
      </li>
    );

  const done =
    task.frequency === 'once'
      ? task.is_done
        ? 'Done'
        : 'Not done yet'
      : task.done_today
        ? 'Done today'
        : task.last_completed_on
          ? `Last done ${day(task.last_completed_on)}`
          : 'Not done yet';

  return (
    <li className={`rounded-xl border border-gray-100 p-4 ${archived ? 'bg-gray-50 text-gray-500' : 'bg-white'}`}>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <p className={`font-semibold ${archived ? 'text-gray-500' : 'text-gray-900'}`}>
            {task.title}
            {archived && <span className="ml-2 text-xs font-semibold text-gray-500">Archived</span>}
          </p>
          <p className="text-xs text-gray-500 mt-0.5">
            {frequencyText(task)}
            {task.start_date && ` · from ${day(task.start_date)}`}
            {task.end_date && ` · until ${day(task.end_date)}`}
            {!archived && ` · ${done}`}
          </p>
          {task.instructions && <p className="text-sm text-gray-600 mt-2 whitespace-pre-line">{task.instructions}</p>}
          {task.content && (
            <p className="text-xs text-gray-500 mt-2">
              Linked from the wellness library: {task.content.is_available ? task.content.title : task.content.message}
            </p>
          )}
        </div>
        {task.frequency !== 'once' && !archived && (
          <span className="text-sm font-bold text-gray-900" title={`Adherence, last ${days} days`}>
            {pct(task.adherence[String(days) as keyof Adherence])}
          </span>
        )}
      </div>
      {editable && !archived && (
        <div className="flex flex-wrap gap-2 mt-3">
          <button type="button" onClick={() => setEditing(true)} className={`${smallBtn} inline-flex items-center gap-1`}>
            <Pencil size={12} aria-hidden="true" /> Edit
          </button>
          <ConfirmAction
            text="Archive"
            question="Archive this task? The patient won’t see it any more."
            danger
            onConfirm={async () => firstError(await onUpdate({ status: 'archived' }))}
          />
        </div>
      )}
    </li>
  );
};

// ——— Goal card ———

const GoalCard: React.FC<{
  goal: CarePlanGoal;
  days: AdherenceDays;
  today: string;
  onGoal: Save<GoalInput>;
  onAddTask: Save<TaskInput>;
  onTask: (taskId: number) => Save<TaskInput>;
}> = ({ goal, days, today, onGoal, onAddTask, onTask }) => {
  const [editing, setEditing] = useState(false);
  const [adding, setAdding] = useState(false);
  const [showArchived, setShowArchived] = useState(false);
  const active = goal.status === 'active';
  const activeTasks = goal.tasks.filter((t) => t.status === 'active');
  const archivedTasks = goal.tasks.filter((t) => t.status === 'archived');

  return (
    <section className="bg-white rounded-2xl shadow-sm border border-gray-100 p-6" aria-label={goal.title}>
      {editing ? (
        <GoalForm
          goal={goal}
          today={today}
          onCancel={() => setEditing(false)}
          onSave={async (body) => {
            const errs = await onGoal(body);
            if (!errs) setEditing(false);
            return errs;
          }}
        />
      ) : (
        <>
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-2 mb-1">
                <span className="text-xs font-semibold bg-gray-100 text-gray-700 px-2.5 py-1 rounded-full">{CATEGORIES[goal.category]}</span>
                <span className={`text-xs font-semibold px-2.5 py-1 rounded-full capitalize ${GOAL_STATUS_STYLES[goal.status]}`}>{goal.status}</span>
                {goal.target_date && <span className="text-xs text-gray-500">Target {day(goal.target_date)}</span>}
              </div>
              <h3 className="text-lg font-bold text-gray-900">{goal.title}</h3>
              {goal.description && <p className="text-sm text-gray-600 mt-1 whitespace-pre-line">{goal.description}</p>}
            </div>
            {active && (
              <div className="text-right">
                <p className="text-2xl font-black text-gray-900">{pct(goal.adherence[String(days) as keyof Adherence])}</p>
                <p className="text-xs text-gray-500">last {days} days</p>
              </div>
            )}
          </div>
          <div className="flex flex-wrap gap-2 mt-4">
            <button type="button" onClick={() => setEditing(true)} className={`${smallBtn} inline-flex items-center gap-1`}>
              <Pencil size={12} aria-hidden="true" /> Edit goal
            </button>
            {active ? (
              <>
                <ConfirmAction text="Mark achieved" question="Mark this goal achieved?" onConfirm={async () => firstError(await onGoal({ status: 'achieved' }))} />
                <ConfirmAction
                  text="Drop"
                  question="Drop this goal? It stays in the history."
                  danger
                  onConfirm={async () => firstError(await onGoal({ status: 'dropped' }))}
                />
              </>
            ) : (
              <ConfirmAction text="Make active again" question="Make this goal active again?" onConfirm={async () => firstError(await onGoal({ status: 'active' }))} />
            )}
          </div>
        </>
      )}

      <h4 className="text-xs font-bold text-gray-700 uppercase tracking-wide mt-6 mb-2">Tasks</h4>
      {activeTasks.length === 0 && !adding && <p className="text-sm text-gray-500">No active tasks.</p>}
      <ul className="space-y-2">
        {activeTasks.map((t) => (
          <TaskRow key={t.id} task={t} days={days} today={today} editable onUpdate={onTask(t.id)} />
        ))}
      </ul>

      {active &&
        (adding ? (
          <div className="rounded-xl border border-gray-200 p-4 mt-3">
            <TaskForm
              today={today}
              onCancel={() => setAdding(false)}
              onSave={async (body) => {
                const errs = await onAddTask(body);
                if (!errs) setAdding(false);
                return errs;
              }}
            />
          </div>
        ) : (
          <button type="button" onClick={() => setAdding(true)} className={`${smallBtn} inline-flex items-center gap-1 mt-3`}>
            <Plus size={12} aria-hidden="true" /> Add task
          </button>
        ))}

      {archivedTasks.length > 0 && (
        <div className="mt-4">
          <button
            type="button"
            onClick={() => setShowArchived((s) => !s)}
            aria-expanded={showArchived}
            className="inline-flex items-center gap-1 text-xs font-semibold text-gray-500 hover:text-gray-900"
          >
            {showArchived ? <ChevronDown size={14} aria-hidden="true" /> : <ChevronRight size={14} aria-hidden="true" />}
            Archived tasks ({archivedTasks.length})
          </button>
          {showArchived && (
            <ul className="space-y-2 mt-2">
              {archivedTasks.map((t) => (
                <TaskRow key={t.id} task={t} days={days} today={today} editable={false} onUpdate={onTask(t.id)} />
              ))}
            </ul>
          )}
        </div>
      )}
    </section>
  );
};

// ——— Side panels ———

const CompletionsPanel: React.FC<{ rel: number; days: AdherenceDays; plan: CarePlan }> = ({ rel, days, plan }) => {
  const [rows, setRows] = useState<Completion[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setRows(null);
    setError(null);
    latest('completions', () => getCompletions(rel, days)).then((r) => (r.data ? setRows(r.data) : setError(r.error ?? 'Couldn’t load completions.')));
  }, [rel, days, plan.version]);

  const taskTitle = (id: number) => plan.goals.flatMap((g) => g.tasks).find((t) => t.id === id)?.title ?? 'A task';

  return (
    <section className="bg-white rounded-2xl shadow-sm border border-gray-100 p-6" aria-labelledby="completions-title">
      <h2 id="completions-title" className="font-bold text-gray-900">
        Completions
      </h2>
      <p className="text-xs text-gray-500 mt-0.5 mb-3">What the patient marked done in the last {days} days, with their notes.</p>
      {error ? (
        <p role="alert" className="text-sm text-red-600">
          {error}
        </p>
      ) : !rows ? (
        <SkeletonLines />
      ) : rows.length === 0 ? (
        <p className="text-sm text-gray-500">Nothing marked done in this period.</p>
      ) : (
        <ul className="divide-y divide-gray-100">
          {rows.map((c) => (
            <li key={c.id} className="py-3">
              <div className="flex items-baseline justify-between gap-3">
                <p className="text-sm font-semibold text-gray-900">{taskTitle(c.task)}</p>
                <span className="text-xs text-gray-500 whitespace-nowrap">{day(c.local_date)}</span>
              </div>
              {c.difficulty != null && <p className="text-xs text-gray-500 mt-0.5">Difficulty {c.difficulty}/5</p>}
              {c.note && <p className="text-sm text-gray-600 mt-1 whitespace-pre-line">“{c.note}”</p>}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
};

const VersionsPanel: React.FC<{ rel: number; planVersion: number }> = ({ rel, planVersion }) => {
  const [versions, setVersions] = useState<PlanVersion[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [open, setOpen] = useState<number | null>(null);

  useEffect(() => {
    setError(null);
    getVersions(rel).then((r) => (r.data ? setVersions(r.data) : setError(r.error ?? 'Couldn’t load the history.')));
  }, [rel, planVersion]);

  return (
    <section className="bg-white rounded-2xl shadow-sm border border-gray-100 p-6" aria-labelledby="versions-title">
      <h2 id="versions-title" className="font-bold text-gray-900 mb-3">
        Version history
      </h2>
      {error ? (
        <p role="alert" className="text-sm text-red-600">
          {error}
        </p>
      ) : !versions ? (
        <SkeletonLines />
      ) : versions.length === 0 ? (
        <p className="text-sm text-gray-500">No versions saved yet.</p>
      ) : (
        <ul className="divide-y divide-gray-100">
          {versions.map((v) => (
            <li key={v.version} className="py-2">
              <button
                type="button"
                onClick={() => setOpen(open === v.version ? null : v.version)}
                aria-expanded={open === v.version}
                className="w-full flex items-center justify-between gap-3 text-left text-sm"
              >
                <span className="font-semibold text-gray-900">Version {v.version}</span>
                <span className="inline-flex items-center gap-1 text-xs text-gray-500">
                  {dateTime(v.saved_at)}
                  {open === v.version ? <ChevronDown size={14} aria-hidden="true" /> : <ChevronRight size={14} aria-hidden="true" />}
                </span>
              </button>
              {open === v.version && (
                <div className="mt-2 space-y-2">
                  {v.goals.length === 0 && <p className="text-xs text-gray-500">No goals.</p>}
                  {v.goals.map((g) => (
                    <div key={g.id} className="rounded-lg bg-gray-50 p-3">
                      <p className="text-sm font-semibold text-gray-900">
                        {g.title} <span className="text-xs font-normal text-gray-500 capitalize">· {g.status}</span>
                      </p>
                      <ul className="mt-1 space-y-0.5">
                        {g.tasks.map((t) => (
                          <li key={t.id} className={`text-xs ${t.status === 'archived' ? 'text-gray-400 line-through' : 'text-gray-600'}`}>
                            {t.title} · {frequencyText(t as Pick<CarePlanTask, 'frequency' | 'times_per_week'>)}
                          </li>
                        ))}
                      </ul>
                    </div>
                  ))}
                </div>
              )}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
};

// ——— Page ———

const CarePlanEditorPage: React.FC = () => {
  const rel = Number(useParams().patientId);
  const [patient, setPatient] = useState<AssignedPatient | null>(null);
  const [plan, setPlan] = useState<CarePlan | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [days, setDays] = useState<AdherenceDays>(30);
  const [addingGoal, setAddingGoal] = useState(false);
  const [showClosed, setShowClosed] = useState(false);

  const reload = useCallback(async () => {
    const res = await getPlan(rel);
    if (res.data) setPlan(res.data);
  }, [rel]);

  const load = useCallback(async () => {
    setError(null);
    setPlan(null);
    if (!Number.isInteger(rel) || rel <= 0) return setError('This person isn’t one of your current patients.');
    const [p, c] = await Promise.all([getPatient(rel), getPlan(rel)]);
    if (!p.data) return setError(p.status === 404 ? 'This person isn’t one of your current patients.' : p.error ?? 'Couldn’t load this patient.');
    if (!c.data) return setError(c.status === 404 ? 'This person isn’t one of your current patients.' : c.error ?? 'Couldn’t load the care plan.');
    setPatient(p.data);
    setPlan(c.data);
  }, [rel]);

  useEffect(() => {
    load();
  }, [load]);

  /** Run a write, then reload the plan (adherence and version change on every save). */
  const write = async <T,>(call: Promise<ApiResponse<T>>) => {
    const res = await call;
    if (!res.data) return errorsOf(res);
    await reload();
    return null;
  };

  const activeGoals = plan?.goals.filter((g) => g.status === 'active') ?? [];
  const closedGoals = plan?.goals.filter((g) => g.status !== 'active') ?? [];
  const goalCard = (g: CarePlanGoal) => (
    <GoalCard
      key={g.id}
      goal={g}
      days={days}
      today={plan!.today}
      onGoal={(body) => write(updateGoal(rel, g.id, body))}
      onAddTask={(body) => write(addTask(rel, g.id, body))}
      onTask={(taskId) => (body) => write(updateTask(rel, taskId, body))}
    />
  );

  return (
    <TherapistLayout breadcrumb={['Care', 'Care plans']}>
      <Link to={CONSOLE_ROUTES.PATIENTS} className="inline-flex items-center gap-1.5 text-sm text-gray-500 hover:text-gray-900 mb-4">
        <ArrowLeft size={14} aria-hidden="true" /> Patients
      </Link>
      <h1 className="text-5xl font-black text-gray-900 mb-2">
        {patient ? patient.full_name : 'Care'} <span className="italic font-serif font-normal">care plan.</span>
      </h1>
      <p className="text-gray-500 mb-4 max-w-5xl">
        Goals and tasks the patient follows in the MindCare app. Every change is saved as a new version and the patient gets a “care plan updated” notification.
        Nothing is deleted: drop a goal or archive a task instead.
      </p>

      {error ? (
        <ErrorPanel message={error} onRetry={load} />
      ) : !plan ? (
        <LoadingPanel label="Loading care plan…">
          <div className="grid grid-cols-1 gap-6 xl:grid-cols-[minmax(0,1fr)_380px]">
            <div className="space-y-4">
              <SkeletonBox>
                <SkeletonStats n={3} inner className="grid grid-cols-3 gap-4" />
              </SkeletonBox>
              <Skeleton className="h-11 w-32 rounded-xl" />
              <SkeletonBox>
                <SkeletonRows bare rows={3} pill buttons={1} />
              </SkeletonBox>
            </div>
            <SkeletonBox>
              <SkeletonText lines={5} />
            </SkeletonBox>
          </div>
        </LoadingPanel>
      ) : (
        <Panels className="grid grid-cols-1 gap-6 xl:grid-cols-[minmax(0,1fr)_380px]">
          <div className="space-y-4">
            <section className="bg-white rounded-2xl shadow-sm border border-gray-100 p-6" aria-labelledby="adherence-title">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <h2 id="adherence-title" className="font-bold text-gray-900">
                  Adherence
                </h2>
                <div role="group" aria-label="Period" className="inline-flex rounded-xl border border-gray-200 p-1">
                  {WINDOWS.map((w) => (
                    <button
                      key={w}
                      type="button"
                      onClick={() => setDays(w)}
                      aria-pressed={days === w}
                      className={`text-xs font-semibold px-3 py-1.5 rounded-lg ${days === w ? 'bg-gray-900 text-white' : 'text-gray-600 hover:text-gray-900'}`}
                    >
                      {w} days
                    </button>
                  ))}
                </div>
              </div>
              <dl className="grid grid-cols-3 gap-4 mt-4">
                {WINDOWS.map((w) => (
                  <div key={w} className={`rounded-xl p-4 ${days === w ? 'bg-gray-900 text-white' : 'bg-gray-50 text-gray-900'}`}>
                    <dt className={`text-xs ${days === w ? 'text-gray-300' : 'text-gray-500'}`}>Last {w} days</dt>
                    <dd className="text-2xl font-black mt-1">{pct(plan.adherence[String(w) as keyof Adherence])}</dd>
                  </div>
                ))}
              </dl>
              <p className="text-xs text-gray-500 mt-3">
                Share of recurring tasks done when scheduled. One-off tasks show done / not done instead.
                {plan.id != null && ` Version ${plan.version}, updated ${dateTime(plan.updated_at)}.`}
              </p>
              {/* A plan that doesn't exist yet also says can_track: false, but nothing is paused. */}
              {plan.id != null && !plan.can_track && (
                <p className="text-sm text-amber-800 bg-amber-50 rounded-xl px-4 py-3 mt-3">
                  The patient can’t mark tasks done right now (care is paused or has ended).
                </p>
              )}
            </section>

            <div className="flex flex-wrap items-center gap-3">
              {!addingGoal && (
                <button type="button" onClick={() => setAddingGoal(true)} className={`${primaryBtn} inline-flex items-center gap-2`}>
                  <Plus size={15} aria-hidden="true" /> Add goal
                </button>
              )}
              <Link to={buildPatientNotesRoute(rel)} className={secondaryBtn}>
                Therapy notes
              </Link>
            </div>

            {addingGoal && (
              <section className="bg-white rounded-2xl shadow-sm border border-gray-100 p-6" aria-label="New goal">
                <h2 className="font-bold text-gray-900 mb-4">New goal</h2>
                <GoalForm
                  today={plan.today}
                  onCancel={() => setAddingGoal(false)}
                  onSave={async (body) => {
                    const errs = await write(addGoal(rel, body));
                    if (!errs) setAddingGoal(false);
                    return errs;
                  }}
                />
              </section>
            )}

            {activeGoals.length === 0 && !addingGoal && (
              <div className="bg-white rounded-2xl shadow-sm border border-gray-100 p-12 text-center text-gray-500">
                {plan.id == null ? 'No care plan yet. Add a first goal to start one.' : 'No active goals.'}
              </div>
            )}
            {activeGoals.map(goalCard)}

            {closedGoals.length > 0 && (
              <div>
                <button
                  type="button"
                  onClick={() => setShowClosed((s) => !s)}
                  aria-expanded={showClosed}
                  className="inline-flex items-center gap-1 text-sm font-semibold text-gray-500 hover:text-gray-900"
                >
                  {showClosed ? <ChevronDown size={16} aria-hidden="true" /> : <ChevronRight size={16} aria-hidden="true" />}
                  Achieved and dropped goals ({closedGoals.length})
                </button>
                {showClosed && <div className="space-y-4 mt-3">{closedGoals.map(goalCard)}</div>}
              </div>
            )}
          </div>

          <div className="space-y-6">
            <CompletionsPanel rel={rel} days={days} plan={plan} />
            {plan.id != null && <VersionsPanel rel={rel} planVersion={plan.version} />}
          </div>
        </Panels>
      )}
    </TherapistLayout>
  );
};

export default CarePlanEditorPage;
