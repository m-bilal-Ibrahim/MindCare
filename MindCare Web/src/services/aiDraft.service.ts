// ============================================================
// MindCare — AI drafts for one current patient (module 6.6, psychologist only).
// MindCare Backend/docs/handoff/ai-recommendations.md, "Part 2".
// Generate → edit → approve into the care plan, or reject. The patient never
// sees a draft or any AI text. Errors are shown as the backend sends them.
// ============================================================

import { apiFetch } from './api.service';
import type { TaskFrequency } from './carePlan.service';
import type { AnxietyPrediction, AnxietyPredictionInput } from './psychologist.service';
import { normalizeSingleLine, validateFreeText } from '../utils/validation';

export type DraftStatus = 'draft' | 'approved' | 'rejected' | 'discarded' | 'expired';
export type DraftCategory = 'exercise' | 'sleep' | 'diet';

/** Labels match the goals the backend creates on approval. */
export const DRAFT_CATEGORIES: Record<DraftCategory, string> = { exercise: 'Exercise', sleep: 'Sleep schedule', diet: 'Nutrition' };

export const DRAFT_REJECT_REASONS = [
  { value: 'not_appropriate', label: 'Not appropriate for this patient' },
  { value: 'too_generic', label: 'Too generic' },
  { value: 'conflicts_with_care', label: 'Conflicts with current care' },
  { value: 'other', label: 'Other' },
];

export interface DraftItem {
  category: DraftCategory;
  title: string;
  instructions: string;
  frequency: TaskFrequency;
  times_per_week: number | null;
  /** Which AI suggestion this came from: sent back as received; absent on added items. */
  source_index?: number | null;
}

export interface DraftSummary {
  id: number;
  status: DraftStatus;
  predicted_class: string | null;
  estimated_severity_tier: string | null;
  created_at: string;
  expires_at: string;
  finalised_at: string | null;
}

export interface DraftDetail extends DraftSummary {
  assessment: AnxietyPrediction;
  input: Record<string, unknown>;
  suggested_items: DraftItem[];
  items: DraftItem[];
  /** Lines that describe the patient ("Current: 6.5 hrs"): read only, never tasks. */
  notes?: { category: DraftCategory; text: string }[];
  final_items: DraftItem[] | null;
  change_summary: { accepted: number; edited: number; dropped: number; added: number } | null;
  reject_reason: string;
  reject_note: string;
}

const MAX_PER_CATEGORY = 10;
const MAX_ITEMS = 30;

/** validation-rules.md, "draft items[]": errors keyed like the backend's ("items.0.title"); {} = valid. */
export function validateDraftItems(items: DraftItem[]): Record<string, string> {
  const errors: Record<string, string> = {};
  items.forEach((it, i) => {
    const title = normalizeSingleLine(it.title);
    const titleError = title ? validateFreeText(title, 'Title', 3, 120) : 'This field may not be blank.';
    if (titleError) errors[`items.${i}.title`] = titleError;
    const instructionsError = validateFreeText(it.instructions, 'Instructions', 10, 1000);
    if (instructionsError) errors[`items.${i}.instructions`] = instructionsError;
    if (it.frequency === 'weekly' && it.times_per_week == null) errors[`items.${i}.times_per_week`] = 'Choose how many times a week (1 to 7).';
  });
  const tooMany = (Object.keys(DRAFT_CATEGORIES) as DraftCategory[]).some((c) => items.filter((it) => it.category === c).length > MAX_PER_CATEGORY);
  if (tooMany || items.length > MAX_ITEMS) errors.items = `A draft can have at most ${MAX_PER_CATEGORY} items per category and ${MAX_ITEMS} in total.`;
  return errors;
}

const base = (rel: number) => `/recommendations/psychologist/patients/${rel}/ai-drafts`;
const send = (method: string, body?: unknown) => ({ method, body: body === undefined ? undefined : JSON.stringify(body) });

export const listDrafts = (rel: number) => apiFetch<DraftSummary[]>(`${base(rel)}/`);
export const getDraft = (rel: number, id: number) => apiFetch<DraftDetail>(`${base(rel)}/${id}/`);
/** No Age: the backend works it out from the date of birth (and refuses the key). */
export const createDraft = (rel: number, input: Omit<AnxietyPredictionInput, 'Age'>) => apiFetch<DraftDetail>(`${base(rel)}/`, send('POST', input));
/** Replaces the whole list. */
export const saveDraftItems = (rel: number, id: number, items: DraftItem[]) => apiFetch<DraftDetail>(`${base(rel)}/${id}/`, send('PATCH', { items }));
export const approveDraft = (rel: number, id: number) => apiFetch<DraftDetail>(`${base(rel)}/${id}/approve/`, send('POST'));
export const rejectDraft = (rel: number, id: number, reason: string, note: string) =>
  apiFetch<DraftDetail>(`${base(rel)}/${id}/reject/`, send('POST', note ? { reason, note } : { reason }));
export const discardDraft = (rel: number, id: number) => apiFetch<null>(`${base(rel)}/${id}/`, send('DELETE'));
