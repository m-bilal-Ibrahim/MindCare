// ============================================================
// MindCare — Care plan (psychologist side, current patients only).
// MindCare Backend/docs/handoff/care-plan-journal.md.
// Base /recommendations/psychologist/patients/{rel}/care-plan/ (rel = relationship id).
// Nothing is deleted: goals are dropped, tasks archived. Errors shown as the backend sends them.
// ============================================================

import { apiFetch } from './api.service';

export type GoalCategory = 'exercise' | 'sleep' | 'diet' | 'mindfulness' | 'social' | 'therapy_homework' | 'other';
export type GoalStatus = 'active' | 'achieved' | 'dropped';
export type TaskFrequency = 'once' | 'daily' | 'weekly';
export type TaskStatus = 'active' | 'archived';
/** Adherence % (0–100) per window '7' / '30' / '90'; null = nothing recurring scheduled. */
export type Adherence = Record<'7' | '30' | '90', number | null>;
export type AdherenceDays = 7 | 30 | 90;

export interface LinkedContent {
  id: number;
  is_available: boolean;
  kind: string | null;
  category: string | null;
  title: string | null;
  duration_minutes: number | null;
  message: string | null;
}

export interface CarePlanTask {
  id: number;
  title: string;
  instructions: string;
  frequency: TaskFrequency;
  times_per_week: number | null;
  start_date: string | null;
  end_date: string | null;
  status: TaskStatus;
  content: LinkedContent | null;
  created_at: string;
  updated_at: string;
  done_today: boolean;
  last_completed_on: string | null;
  is_done: boolean | null;
  adherence: Adherence;
}

export interface CarePlanGoal {
  id: number;
  title: string;
  description: string;
  category: GoalCategory;
  target_date: string | null;
  status: GoalStatus;
  created_at: string;
  updated_at: string;
  adherence: Adherence;
  tasks: CarePlanTask[];
}

export interface CarePlan {
  id: number | null;
  version: number;
  created_at: string | null;
  updated_at: string | null;
  can_track: boolean;
  today: string;
  psychologist: { id: number; name: string } | null;
  adherence: Adherence;
  goals: CarePlanGoal[];
}

export interface GoalInput {
  title?: string;
  description?: string;
  category?: GoalCategory;
  target_date?: string | null;
  status?: GoalStatus;
}

export interface TaskInput {
  title?: string;
  instructions?: string;
  frequency?: TaskFrequency;
  times_per_week?: number | null;
  start_date?: string | null;
  end_date?: string | null;
  status?: TaskStatus;
  /** Published wellness library item id; null removes the link. */
  content?: number | null;
}

export interface Completion {
  id: number;
  task: number;
  goal: number;
  local_date: string;
  note: string;
  difficulty: number | null;
  created_at: string;
}

export interface PlanVersion {
  version: number;
  saved_at: string;
  goals: Array<{
    id: number;
    title: string;
    description: string;
    category: string;
    target_date: string | null;
    status: string;
    tasks: Array<{
      id: number;
      title: string;
      instructions: string;
      frequency: string;
      times_per_week: number | null;
      start_date: string | null;
      end_date: string | null;
      status: string;
    }>;
  }>;
}

const base = (rel: number) => `/recommendations/psychologist/patients/${rel}/care-plan`;
const send = (method: string, body: unknown) => ({ method, body: JSON.stringify(body) });

export const getPlan = (rel: number) => apiFetch<CarePlan>(`${base(rel)}/`);
export const addGoal = (rel: number, body: GoalInput) => apiFetch<CarePlanGoal>(`${base(rel)}/goals/`, send('POST', body));
export const updateGoal = (rel: number, goalId: number, body: GoalInput) =>
  apiFetch<CarePlanGoal>(`${base(rel)}/goals/${goalId}/`, send('PATCH', body));
export const addTask = (rel: number, goalId: number, body: TaskInput) =>
  apiFetch<CarePlanTask>(`${base(rel)}/goals/${goalId}/tasks/`, send('POST', body));
export const updateTask = (rel: number, taskId: number, body: TaskInput) =>
  apiFetch<CarePlanTask>(`${base(rel)}/tasks/${taskId}/`, send('PATCH', body));
export const getCompletions = (rel: number, days: AdherenceDays) =>
  apiFetch<Completion[]>(`${base(rel)}/completions/?days=${days}`);
export const getVersions = (rel: number) => apiFetch<PlanVersion[]>(`${base(rel)}/versions/`);

export interface WellnessItem {
  id: number;
  kind: string;
  category: string;
  title: string;
  summary: string;
  duration_minutes: number | null;
}

/** Every published wellness library item (GET /wellness/items/, 50 a page). */
export async function listWellnessItems() {
  const items: WellnessItem[] = [];
  for (let page = 1; ; page++) {
    const res = await apiFetch<{ next: string | null; results: WellnessItem[] }>(`/wellness/items/?page=${page}&page_size=50`);
    if (!res.data) return { data: null, error: res.error };
    items.push(...res.data.results);
    if (!res.data.next) return { data: items, error: null };
  }
}
