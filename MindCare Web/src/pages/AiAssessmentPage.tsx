// ============================================================
// MindCare — Therapist Console: AI anxiety-risk assessment
// Decision support for approved psychologists. The psychologist
// enters a patient's answers; the backend forwards them to the AI
// service (POST /ai/anxiety-prediction/). Nothing is stored and the
// result is never shown to the patient.
// ============================================================

import React, { useState } from 'react';
import Sheet from '../components/common/Sheet';
import { ExerciseCartoon, NutritionCartoon, SleepCartoon } from '../components/therapist/CareCartoons';
import { AlertTriangle, Apple, Dumbbell, Info, Moon, RotateCcw, Sparkles } from 'lucide-react';
import TherapistLayout from '../components/therapist/TherapistLayout';
import { ErrorPanel, WakingHint } from '../components/therapist/ApiStates';
import { flattenFieldErrors } from '../services/api.service';
import type { ApiResponse } from '../types';
import {
  AI_OCCUPATIONS,
  AI_WAKING_MESSAGE,
  NOT_APPROVED_MESSAGE,
  predictAnxiety,
  type AnxietyPrediction,
  type AnxietyPredictionInput,
  type RiskClass,
} from '../services/psychologist.service';

type OptionalKey = 'Gender' | 'Alcohol Consumption (drinks/week)';
type NumericKey = Exclude<keyof AnxietyPredictionInput, 'Occupation' | 'Family History of Anxiety' | OptionalKey>;

const GENDERS = ['Female', 'Male', 'Other'] as const;
const ALCOHOL_KEY = 'Alcohol Consumption (drinks/week)';

interface NumberField {
  key: NumericKey;
  label: string;
  /** Field name used in validation-rules.md messages, when it differs from the label. */
  ruleLabel?: string;
  hint?: string;
  min: number;
  max: number;
  step: number;
  /** Whole numbers only (the other fields accept decimals). */
  whole?: boolean;
}

const AGE: NumberField = { key: 'Age', label: 'Age', hint: 'The model supports ages 18–49', min: 18, max: 49, step: 1, whole: true };

const BASICS: NumberField[] = [
  { key: 'Sleep Hours', label: 'Sleep (hours/night)', ruleLabel: 'Sleep hours', min: 0, max: 24, step: 0.5 },
  { key: 'Physical Activity (hrs/week)', label: 'Physical activity (hours/week)', ruleLabel: 'Physical activity', min: 0, max: 168, step: 0.5 },
  { key: 'Diet Quality (1-10)', label: 'Diet quality (1–10)', ruleLabel: 'Diet quality', min: 1, max: 10, step: 1 },
  { key: 'Therapy Sessions (per month)', label: 'Therapy sessions (per month)', ruleLabel: 'Therapy sessions', min: 0, max: 31, step: 1 },
];

const VITALS: NumberField[] = [
  { key: 'Heart Rate (bpm)', label: 'Resting heart rate (bpm)', ruleLabel: 'Heart rate', min: 30, max: 220, step: 1 },
  { key: 'Breathing Rate (breaths/min)', label: 'Breathing rate (breaths/min)', ruleLabel: 'Breathing rate', min: 5, max: 60, step: 1 },
];

const CAFFEINE: NumberField[] = [
  { key: 'cups_of_coffee', label: 'Cups of coffee', min: 0, max: 20, step: 1, whole: true },
  { key: 'cups_of_tea', label: 'Cups of tea', min: 0, max: 20, step: 1, whole: true },
  { key: 'energy_drinks', label: 'Energy drinks', min: 0, max: 20, step: 1, whole: true },
  { key: 'cans_of_soda', label: 'Cans of soda', min: 0, max: 20, step: 1, whole: true },
];

const PSS_QUESTIONS: { key: NumericKey; text: string }[] = [
  { key: 'pss_uncontrollable', text: 'felt that they were unable to control the important things in their life?' },
  { key: 'pss_confident', text: 'felt confident about their ability to handle personal problems?' },
  { key: 'pss_going_your_way', text: 'felt that things were going their way?' },
  { key: 'pss_difficulties_piling_up', text: 'felt difficulties were piling up so high that they could not overcome them?' },
];

const PSS_ANSWERS = ['Never', 'Almost never', 'Sometimes', 'Fairly often', 'Very often'];

type FormState = Record<NumericKey, string> & {
  Occupation: string;
  'Family History of Anxiety': string;
  Gender: string;
  [ALCOHOL_KEY]: string;
};

const EMPTY_FORM: FormState = {
  Age: '',
  'Sleep Hours': '',
  'Physical Activity (hrs/week)': '',
  cups_of_coffee: '0',
  cups_of_tea: '0',
  energy_drinks: '0',
  cans_of_soda: '0',
  pss_uncontrollable: '',
  pss_confident: '',
  pss_going_your_way: '',
  pss_difficulties_piling_up: '',
  'Heart Rate (bpm)': '',
  'Breathing Rate (breaths/min)': '',
  'Therapy Sessions (per month)': '0',
  'Diet Quality (1-10)': '',
  Occupation: '',
  'Family History of Anxiety': '',
  Gender: '',
  [ALCOHOL_KEY]: '',
};

const numberFields = (withAge: boolean) => [...(withAge ? [AGE] : []), ...BASICS, ...VITALS, ...CAFFEINE];

const REQUIRED = 'This field is required.';

/** Client-side check with the bounds and messages of validation-rules.md; returns errors by key. */
function validate(form: FormState, withAge: boolean): Record<string, string> {
  const errors: Record<string, string> = {};
  for (const f of numberFields(withAge)) {
    const raw = form[f.key].trim();
    const n = Number(raw);
    if (raw === '') errors[f.key] = REQUIRED;
    else if (Number.isNaN(n) || n < f.min || n > f.max || (f.whole && !Number.isInteger(n)))
      errors[f.key] = `${f.ruleLabel ?? f.label} must be a ${f.whole ? 'whole ' : ''}number between ${f.min} and ${f.max}.`;
  }
  for (const q of PSS_QUESTIONS) if (form[q.key] === '') errors[q.key] = REQUIRED;
  if (!form.Occupation) errors.Occupation = REQUIRED;
  if (!form['Family History of Anxiety']) errors['Family History of Anxiety'] = REQUIRED;
  const alcohol = form[ALCOHOL_KEY].trim();
  if (alcohol !== '') {
    const n = Number(alcohol);
    if (Number.isNaN(n) || n < 0 || n > 100) errors[ALCOHOL_KEY] = 'Alcohol consumption must be a number between 0 and 100.';
  }
  return errors;
}

function toPayload(form: FormState, withAge: boolean): AnxietyPredictionInput {
  const out: Record<string, unknown> = {};
  for (const f of numberFields(withAge)) out[f.key] = Number(form[f.key]);
  for (const q of PSS_QUESTIONS) out[q.key] = Number(form[q.key]);
  out.Occupation = form.Occupation;
  out['Family History of Anxiety'] = form['Family History of Anxiety'];
  // Optional: only sent when filled in (they only word the recommendations).
  if (form.Gender) out.Gender = form.Gender;
  if (form[ALCOHOL_KEY].trim() !== '') out[ALCOHOL_KEY] = Number(form[ALCOHOL_KEY]);
  return out as unknown as AnxietyPredictionInput;
}

const RISK_STYLES: Record<RiskClass, { card: string; text: string }> = {
  Low: { card: 'bg-emerald-50 border-emerald-200', text: 'text-emerald-800' },
  Medium: { card: 'bg-amber-50 border-amber-200', text: 'text-amber-800' },
  High: { card: 'bg-red-50 border-red-200', text: 'text-red-800' },
};

const inputClass =
  'w-full rounded-xl border bg-white px-4 py-2.5 text-sm text-gray-900 focus:outline-none focus:ring-2 focus:ring-gray-900';

const Section: React.FC<{ title: string; note?: string; children: React.ReactNode }> = ({ title, note, children }) => (
  <section className="bg-white rounded-2xl shadow-sm border border-gray-100 p-6">
    <h2 className="font-bold text-gray-900">{title}</h2>
    {note && <p className="text-sm text-gray-500 mt-0.5">{note}</p>}
    <div className="mt-4">{children}</div>
  </section>
);

/**
 * The AI form, shared with the per-patient AI draft page. Without `withAge` the Age
 * field is left out of the form and the payload (the backend uses the date of birth).
 */
export const AssessmentForm: React.FC<{
  withAge?: boolean;
  submitLabel: string;
  onSubmit: (input: AnxietyPredictionInput) => Promise<ApiResponse<unknown>>;
  onReset?: () => void;
  /** Shown under an error the server gave for the whole form (not one field). */
  refusedAction?: React.ReactNode;
}> = ({ withAge = false, submitLabel, onSubmit, onReset, refusedAction }) => {
  const [form, setForm] = useState<FormState>(EMPTY_FORM);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [submitting, setSubmitting] = useState(false);
  const [apiError, setApiError] = useState<string | null>(null);
  const [refused, setRefused] = useState(false);

  const set = (key: keyof FormState, value: string) => {
    setForm((prev) => ({ ...prev, [key]: value }));
    setErrors((prev) => {
      if (!prev[key]) return prev;
      const next = { ...prev };
      delete next[key];
      return next;
    });
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const found = validate(form, withAge);
    setErrors(found);
    setRefused(false);
    if (Object.keys(found).length) {
      setApiError('Some answers are missing or out of range — see the highlighted fields.');
      return;
    }
    setSubmitting(true);
    setApiError(null);
    const res = await onSubmit(toPayload(form, withAge));
    setSubmitting(false);
    if (res.data) return;
    const server = res.status === 400 && res.errorBody ? flattenFieldErrors(res.errorBody) : {};
    const { _: general, ...fields } = server;
    setErrors(fields);
    setRefused(!!general);
    setApiError(general ?? res.error ?? 'The prediction failed. Please try again.');
  };

  const reset = () => {
    setForm(EMPTY_FORM);
    setErrors({});
    setApiError(null);
    setRefused(false);
    onReset?.();
  };

  const numberInput = (f: NumberField) => (
    <label key={f.key} className="block">
      <span className="block text-sm font-medium text-gray-700 mb-1.5">{f.label}</span>
      <input
        type="number"
        inputMode="decimal"
        min={f.min}
        max={f.max}
        step={f.step}
        value={form[f.key]}
        onChange={(e) => set(f.key, e.target.value)}
        aria-invalid={!!errors[f.key]}
        className={`${inputClass} ${errors[f.key] ? 'border-red-400' : 'border-gray-200'}`}
      />
      {errors[f.key] ? (
        <span className="block text-xs text-red-600 mt-1">{errors[f.key]}</span>
      ) : (
        f.hint && <span className="block text-xs text-gray-400 mt-1">{f.hint}</span>
      )}
    </label>
  );

  const waking = apiError === AI_WAKING_MESSAGE;

  return (
          <form onSubmit={handleSubmit} noValidate className="space-y-5">
            <Section title="About the patient">
              <div className="grid gap-4 sm:grid-cols-2">
                {withAge && numberInput(AGE)}
                {BASICS.map(numberInput)}
                <label className="block">
                  <span className="block text-sm font-medium text-gray-700 mb-1.5">Occupation</span>
                  <select
                    value={form.Occupation}
                    onChange={(e) => set('Occupation', e.target.value)}
                    aria-invalid={!!errors.Occupation}
                    className={`${inputClass} ${errors.Occupation ? 'border-red-400' : 'border-gray-200'}`}
                  >
                    <option value="">Choose…</option>
                    {AI_OCCUPATIONS.map((o) => (
                      <option key={o} value={o}>
                        {o}
                      </option>
                    ))}
                  </select>
                  {errors.Occupation && <span className="block text-xs text-red-600 mt-1">{errors.Occupation}</span>}
                </label>
                <div>
                  <span className="block text-sm font-medium text-gray-700 mb-1.5">Family history of anxiety</span>
                  <div className="flex gap-2" role="radiogroup" aria-label="Family history of anxiety">
                    {(['Yes', 'No'] as const).map((v) => (
                      <button
                        key={v}
                        type="button"
                        role="radio"
                        aria-checked={form['Family History of Anxiety'] === v}
                        onClick={() => set('Family History of Anxiety', v)}
                        className={`flex-1 text-sm font-semibold px-4 py-2.5 rounded-xl border transition-colors ${
                          form['Family History of Anxiety'] === v
                            ? 'bg-gray-900 text-white border-gray-900'
                            : `bg-white text-gray-700 hover:border-gray-400 ${
                                errors['Family History of Anxiety'] ? 'border-red-400' : 'border-gray-200'
                              }`
                        }`}
                      >
                        {v}
                      </button>
                    ))}
                  </div>
                  {errors['Family History of Anxiety'] && (
                    <span className="block text-xs text-red-600 mt-1">{errors['Family History of Anxiety']}</span>
                  )}
                </div>
              </div>
            </Section>

            <Section title="Vitals">
              <div className="grid gap-4 sm:grid-cols-2">{VITALS.map(numberInput)}</div>
            </Section>

            <Section title="Caffeine per day" note="Typical servings on an ordinary day.">
              <div className="grid gap-4 grid-cols-2 sm:grid-cols-4">{CAFFEINE.map(numberInput)}</div>
            </Section>

            <Section title="Perceived stress (PSS-4)" note="In the last month, how often has the patient…">
              <div className="space-y-5">
                {PSS_QUESTIONS.map((q, i) => (
                  <div key={q.key} role="radiogroup" aria-label={`Question ${i + 1}: ${q.text}`}>
                    <p className="text-sm text-gray-800 mb-2">
                      <span className="font-semibold">{i + 1}.</span> …{q.text}
                    </p>
                    <div className="flex flex-wrap gap-2">
                      {PSS_ANSWERS.map((label, value) => {
                        const selected = form[q.key] === String(value);
                        return (
                          <button
                            key={label}
                            type="button"
                            role="radio"
                            aria-checked={selected}
                            onClick={() => set(q.key, String(value))}
                            className={`text-xs sm:text-sm font-semibold px-3 py-2 rounded-full border transition-colors ${
                              selected
                                ? 'bg-gray-900 text-white border-gray-900'
                                : `bg-white text-gray-700 hover:border-gray-400 ${errors[q.key] ? 'border-red-400' : 'border-gray-200'}`
                            }`}
                          >
                            {label}
                          </button>
                        );
                      })}
                    </div>
                    {errors[q.key] && <span className="block text-xs text-red-600 mt-1">{errors[q.key]}</span>}
                  </div>
                ))}
              </div>
            </Section>

            <Section
              title="For the recommendations (optional)"
              note="Not used by the model — only to word the lifestyle recommendations. Leave blank if unknown."
            >
              <div className="grid gap-4 sm:grid-cols-2">
                <label className="block">
                  <span className="block text-sm font-medium text-gray-700 mb-1.5">Gender</span>
                  <select
                    value={form.Gender}
                    onChange={(e) => set('Gender', e.target.value)}
                    className={`${inputClass} border-gray-200`}
                  >
                    <option value="">Not provided</option>
                    {GENDERS.map((g) => (
                      <option key={g} value={g}>
                        {g}
                      </option>
                    ))}
                  </select>
                </label>
                <label className="block">
                  <span className="block text-sm font-medium text-gray-700 mb-1.5">Alcohol (drinks/week)</span>
                  <input
                    type="number"
                    inputMode="decimal"
                    min={0}
                    max={100}
                    step={1}
                    value={form[ALCOHOL_KEY]}
                    onChange={(e) => set(ALCOHOL_KEY, e.target.value)}
                    aria-invalid={!!errors[ALCOHOL_KEY]}
                    placeholder="Not provided"
                    className={`${inputClass} ${errors[ALCOHOL_KEY] ? 'border-red-400' : 'border-gray-200'}`}
                  />
                  {errors[ALCOHOL_KEY] && <span className="block text-xs text-red-600 mt-1">{errors[ALCOHOL_KEY]}</span>}
                </label>
              </div>
            </Section>

            {apiError && (
              <div
                role="alert"
                className={`rounded-xl border px-4 py-3 text-sm ${
                  waking ? 'bg-amber-50 border-amber-200 text-amber-800' : 'bg-red-50 border-red-200 text-red-700'
                }`}
              >
                {apiError}
                {refused && refusedAction}
              </div>
            )}

            <div className="flex flex-wrap items-center gap-3">
              <button
                type="submit"
                disabled={submitting} title={submitting ? 'Please wait…' : undefined}
                className="inline-flex items-center gap-2 bg-gray-900 text-white text-sm font-semibold px-6 py-3 rounded-xl hover:bg-gray-800 disabled:opacity-50"
              >
                {submitting ? (
                  <span className="w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin" aria-hidden="true" />
                ) : (
                  <Sparkles size={15} aria-hidden="true" />
                )}
                {submitting ? 'Assessing…' : waking ? 'Try again' : submitLabel}
              </button>
              <button
                type="button"
                onClick={reset}
                disabled={submitting} title={submitting ? 'Please wait…' : undefined}
                className="inline-flex items-center gap-2 border border-gray-200 bg-white text-gray-700 text-sm font-semibold px-5 py-3 rounded-xl hover:border-gray-400 disabled:opacity-50"
              >
                <RotateCcw size={14} aria-hidden="true" /> Clear form
              </button>
            </div>
            {submitting && <WakingHint active />}
          </form>
  );
};

const AiAssessmentPage: React.FC = () => {
  const [result, setResult] = useState<AnxietyPrediction | null>(null);
  const [open, setOpen] = useState(false);
  const [notApproved, setNotApproved] = useState(false);

  const assess = async (input: AnxietyPredictionInput) => {
    setResult(null);
    const res = await predictAnxiety(input);
    if (res.data) {
      setResult(res.data);
      setOpen(true);
    }
    if (res.error === NOT_APPROVED_MESSAGE) setNotApproved(true);
    return res;
  };

  return (
    <TherapistLayout breadcrumb={['Care', 'AI assessment']}>
      <h1 className="text-5xl font-black text-gray-900 mb-2">
        Social anxiety <span className="italic font-serif font-normal">assessment.</span>
      </h1>
      <p className="text-gray-500 mb-4 max-w-5xl">
        Enter a patient’s answers to get the AI model’s social-anxiety estimate. It supports your judgement — it doesn’t
        replace it.
      </p>
      <div className="flex items-start gap-3 bg-white/70 border border-gray-200 rounded-xl px-4 py-3 mb-8 max-w-3xl text-sm text-gray-600">
        <Info size={16} className="shrink-0 mt-0.5 text-gray-500" aria-hidden="true" />
        <span>
          Decision support only. Nothing you enter is saved, and the result is never shown to the patient. Every
          prediction needs your clinical review.
        </span>
      </div>

      {notApproved ? (
        <ErrorPanel message={NOT_APPROVED_MESSAGE} />
      ) : (
        <div className="max-w-5xl">
          {result && (
            <div className="flex flex-wrap items-center justify-between gap-3 bg-white rounded-2xl shadow-sm border border-gray-100 p-5 mb-6">
              <p className="text-sm text-gray-700">
                Your last result: <span className="font-bold text-gray-900">{result.predicted_class}</span>
              </p>
              <button type="button" onClick={() => setOpen(true)} className="bg-gray-900 text-white text-sm font-semibold px-4 py-2.5 rounded-xl">
                Open the result
              </button>
            </div>
          )}
          <AssessmentForm withAge submitLabel="Get assessment" onSubmit={assess} onReset={() => setResult(null)} />
        </div>
      )}

      <Sheet open={open && !!result} onClose={() => setOpen(false)} labelledBy="ai-result-title" wide>
        {result && (
          <div className="p-6 sm:p-8">
            <h2 id="ai-result-title" className="text-3xl font-black text-gray-900 mb-1 pr-10">
              Assessment <span className="italic font-serif font-normal">result.</span>
            </h2>
            <p className="text-sm text-gray-500 mb-6">Not saved, and never shown to the patient.</p>
            <div className={result.recommendation_bundle ? 'grid gap-6 lg:grid-cols-2 items-start' : ''}>
              <ResultCard result={result} />
              {result.recommendation_bundle && <RecommendationsCard result={result} />}
            </div>
          </div>
        )}
      </Sheet>
    </TherapistLayout>
  );
};

const REVIEW_REASONS: Record<string, string> = {
  model_p_high: 'The model sees a meaningful chance of High social anxiety',
  severe_sleep: 'Sleep under 5 hours (safety rule)',
  abnormal_vital_signs: 'Abnormal heart or breathing rate (safety rule)',
};

export const ResultCard: React.FC<{ result: AnxietyPrediction }> = ({ result }) => {
  const style = RISK_STYLES[result.predicted_class];
  const reviewReasons = (result.review_reasons ?? []).filter((r) => r in REVIEW_REASONS);
  // The AI's safety rule raised or adjusted the class.
  const setBySleepRule = result.borderline_reasons.some((r) => r.startsWith('severe sleep safety rule'));
  return (
    <div className={`rounded-2xl border p-6 ${style.card}`}>
      {result.caveat && (
        <div className="flex items-start gap-2 bg-white border border-gray-200 rounded-xl px-3 py-2.5 text-xs text-gray-700 mb-5">
          <Info size={14} className="shrink-0 mt-0.5 text-gray-500" aria-hidden="true" />
          <span className="whitespace-pre-line">{result.caveat}</span>
        </div>
      )}
      <p className="text-[11px] font-semibold tracking-widest text-gray-500 uppercase mb-1">Predicted social anxiety level</p>
      <div className="mb-5">
        <p className={`text-5xl font-black mb-1 ${style.text}`}>{result.predicted_class}</p>
        {result.confidence_label === 'borderline' && <p className="text-sm font-semibold text-amber-700">Borderline</p>}

        {result.key_factors && (
          <div className="mt-4">
            <h3 className="text-sm font-semibold text-gray-900 mb-1">What raised this result</h3>
            {result.key_factors.length > 0 ? (
              <ul className="list-disc pl-4 space-y-1 text-sm text-gray-700">
                {result.key_factors.map((f) => (
                  <li key={f.feature}>
                    {f.text}
                    {f.source === 'safety_rule' && ' (safety rule)'}
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-sm text-gray-700">
                No single answer stood out. This does not mean the patient is safe.
              </p>
            )}
          </div>
        )}
      </div>

      {result.uncertainty_flag && (
        <div className="flex items-start gap-2 bg-white border border-red-200 text-red-800 rounded-xl px-3 py-2.5 text-sm mb-3">
          <AlertTriangle size={15} className="shrink-0 mt-0.5" aria-hidden="true" />
          <span>
            <span className="font-semibold">Priority review recommended</span>
            {reviewReasons.map((r) => (
              <span key={r} className="block">
                {REVIEW_REASONS[r]}
              </span>
            ))}
          </span>
        </div>
      )}

      {setBySleepRule && (
        <p className="text-sm font-semibold text-amber-800 mb-3">
          Result set by the low-sleep safety rule, not by the model alone.
        </p>
      )}

      {result.warnings.length > 0 && (
        <div className="bg-white border border-amber-200 rounded-xl px-3 py-2.5 mb-3">
          <p className="text-xs font-semibold tracking-widest text-amber-700 uppercase mb-1">Warnings</p>
          <ul className="list-disc pl-4 space-y-1 text-sm text-amber-900">
            {result.warnings.map((w) => (
              <li key={w}>{w}</li>
            ))}
          </ul>
        </div>
      )}

      <dl className="grid grid-cols-2 gap-3 pt-4 mt-1 border-t border-black/5 text-sm">
        <div>
          <dt className="text-xs text-gray-500">Estimated caffeine</dt>
          <dd className="font-semibold text-gray-900">{Math.round(result.estimated_caffeine_mg)} mg/day</dd>
        </div>
        <div>
          <dt className="text-xs text-gray-500">Stress level used</dt>
          <dd className="font-semibold text-gray-900">{result.estimated_stress_level} / 10</dd>
        </div>
        {result.estimated_severity_tier && (
          <div className="col-span-2">
            <dt className="text-xs text-gray-500">Estimated severity tier</dt>
            <dd className="font-semibold text-gray-900">{result.estimated_severity_tier}</dd>
            <dd className="text-xs text-gray-500 mt-0.5">
              {result.severity_tier_basis ? tierBasisText(result.severity_tier_basis) : 'Estimated, not predicted.'}
            </dd>
          </div>
        )}
      </dl>
      <p className="text-xs text-gray-500 mt-4">
        A result without “Borderline” means the model is sure of its top class, not that the patient is safe.
      </p>
    </div>
  );
};

/** Explains that the tier is estimated from similar training rows, not predicted by the model. */
function tierBasisText(b: NonNullable<AnxietyPrediction['severity_tier_basis']>): string {
  const share = b.share_of_matching_patients != null ? ` (${Math.round(b.share_of_matching_patients * 100)}%)` : '';
  return `Estimated, not predicted: most common tier among ${b.matching_patients.toLocaleString()} similar patients in the training data${share}.`;
}

const RECOMMENDATION_SECTIONS = [
  { key: 'exercises', label: 'Exercise', icon: Dumbbell, Cartoon: ExerciseCartoon },
  { key: 'sleep_schedule', label: 'Sleep schedule', icon: Moon, Cartoon: SleepCartoon },
  { key: 'nutrition', label: 'Nutrition', icon: Apple, Cartoon: NutritionCartoon },
] as const;

const RecommendationsCard: React.FC<{ result: AnxietyPrediction }> = ({ result }) => {
  const bundle = result.recommendation_bundle!;
  return (
    <section className="bg-white rounded-2xl shadow-sm border border-gray-100 p-6" aria-labelledby="ai-recs-title">
      <h2 id="ai-recs-title" className="font-bold text-gray-900">
        Suggested recommendations
      </h2>
      <p className="text-xs text-gray-500 mt-0.5 mb-4">
        For the {result.estimated_severity_tier ?? 'estimated'} tier. Review and adapt before sharing anything with the patient.
      </p>
      <div className="space-y-4">
        {RECOMMENDATION_SECTIONS.map(({ key, label, icon: Icon, Cartoon }, i) => (
          <div key={key} className="mc-toon-in flex flex-col sm:flex-row gap-4" style={{ animationDelay: `${0.15 + i * 0.15}s` }}>
            <div className="w-40 shrink-0">
              <Cartoon />
            </div>
            <div className="min-w-0">
              <p className="flex items-center gap-2 text-sm font-semibold text-gray-900 mb-1">
                <Icon size={15} className="text-gray-500" aria-hidden="true" /> {label}
              </p>
              <p className="text-sm text-gray-700 whitespace-pre-line">{bundle[key] || '—'}</p>
            </div>
          </div>
        ))}
      </div>
    </section>
  );
};

export default AiAssessmentPage;
