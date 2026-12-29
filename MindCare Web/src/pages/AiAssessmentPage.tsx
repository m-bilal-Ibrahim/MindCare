// ============================================================
// MindCare — Therapist Console: AI anxiety-risk assessment
// Decision support for approved psychologists. The psychologist
// enters a patient's answers; the backend forwards them to the AI
// service (POST /ai/anxiety-prediction/). Nothing is stored and the
// result is never shown to the patient.
// ============================================================

import React, { useState } from 'react';
import Sheet from '../components/common/Sheet';
import AddToPlan from '../components/therapist/AddToPlan';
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
  const [answers, setAnswers] = useState<AnxietyPredictionInput | null>(null);
  const [open, setOpen] = useState(false);
  const [notApproved, setNotApproved] = useState(false);

  const assess = async (input: AnxietyPredictionInput) => {
    setResult(null);
    const res = await predictAnxiety(input);
    if (res.data) {
      setResult(res.data);
      setAnswers(input);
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
          <div className="p-6 sm:p-8 lg:py-6 lg:flex lg:flex-col lg:max-h-[92dvh]">
            <h2 id="ai-result-title" className="text-3xl font-black text-gray-900 mb-1 pr-10">
              Assessment <span className="italic font-serif font-normal">result.</span>
            </h2>
            <p className="text-sm text-gray-500 mb-4">Not saved, and never shown to the patient.</p>
            {answers && result.recommendation_bundle && (
              <div className="mb-6 lg:mb-4">
                <AddToPlan input={answers} />
              </div>
            )}
            {/* On a computer only the suggestions scroll; the result stays in view (and scrolls itself only if it can't fit). */}
            <div className={`grid gap-6 lg:min-h-0 lg:grid-rows-[minmax(0,1fr)] ${result.recommendation_bundle ? 'lg:grid-cols-2' : ''}`}>
              <div className="min-w-0 lg:overflow-y-auto">
                <ResultCard result={result} />
              </div>
              {result.recommendation_bundle && (
                <div className="min-w-0 lg:overflow-y-auto lg:pr-2" tabIndex={0} role="region" aria-label="Suggested recommendations">
                  <RecommendationsCard result={result} />
                </div>
              )}
            </div>
          </div>
        )}
      </Sheet>
    </TherapistLayout>
  );
};

const REVIEW_REASONS: Record<string, string> = {
  model_p_high: 'The model sees a meaningful chance of High',
  severe_sleep: 'Sleep under 5 hours',
  abnormal_vital_signs: 'Abnormal vital sign: consider medical follow-up',
};

/** "Sleep: 2.5 hours" → ["Sleep", "2.5 hours"]; anything else stays whole. */
const labelAndValue = (text: string): [string, string] => {
  const m = /^([^:(]{2,40}): (.+)$/.exec(text);
  return m ? [m[1], m[2]] : [text, ''];
};

const Fold: React.FC<{ label: string; children: React.ReactNode }> = ({ label, children }) => (
  <details className="mt-1">
    <summary className="cursor-pointer w-fit text-xs font-semibold text-gray-600 underline underline-offset-2">{label}</summary>
    <div className="mt-1.5 text-xs text-gray-700 leading-relaxed whitespace-pre-line">{children}</div>
  </details>
);

export const ResultCard: React.FC<{ result: AnxietyPrediction }> = ({ result }) => {
  const style = RISK_STYLES[result.predicted_class];
  const reviewReasons = (result.review_reasons ?? []).filter((r) => r in REVIEW_REASONS);
  // The AI's safety rule raised or adjusted the class.
  const setBySleepRule = result.borderline_reasons.some((r) => r.startsWith('severe sleep safety rule'));
  // Not repeated when it is already listed under "What raised this result".
  const facts = [
    { feature: 'Stress Level (1-10)', name: 'Stress level', value: `${result.estimated_stress_level} / 10` },
    { feature: 'Caffeine Intake (mg/day)', name: 'Caffeine', value: `${Math.round(result.estimated_caffeine_mg)} mg/day` },
  ].filter((x) => !result.key_factors?.some((f) => f.feature === x.feature));
  // The box above already gives a safety rule's reason: its long wording opens on a tap.
  const isExplained = (w: string) => result.uncertainty_flag && reviewReasons.length > 0 && w.includes('safety rule');
  const explained = result.warnings.filter(isExplained);
  const warnings = result.warnings.filter((w) => !isExplained(w));
  return (
    <div className={`rounded-2xl border p-4 sm:p-5 space-y-3.5 ${style.card}`}>
      {/* The caveat comes first; its full text is one tap away. */}
      <div className="flex items-start gap-2 text-sm text-gray-800">
        <Info size={15} className="shrink-0 mt-0.5 text-gray-500" aria-hidden="true" />
        <div>
          <strong>An estimate for your review,</strong> not validated clinical advice.
          <Fold label="Read the full note">
            {result.caveat && <p className="mb-2">{result.caveat}</p>}
            <p>A result without “Borderline” means the model is sure of its top class, not that the patient is safe.</p>
          </Fold>
        </div>
      </div>

      <div>
        <p className="text-[11px] font-semibold tracking-widest text-gray-500 uppercase mb-1">Predicted social anxiety level</p>
        <div className="flex flex-wrap items-center gap-3">
          <p className={`text-5xl leading-none font-black ${style.text}`}>{result.predicted_class}</p>
          {result.confidence_label === 'borderline' && (
            <span className="text-xs font-semibold bg-amber-100 text-amber-800 px-3 py-1 rounded-full">Borderline</span>
          )}
        </div>
        {setBySleepRule && (
          <p className="text-sm font-semibold text-amber-800 mt-1">Set by the low-sleep safety rule, not by the model alone.</p>
        )}
      </div>

      {result.uncertainty_flag && (
        <div className="flex items-start gap-2.5 bg-white border border-red-200 border-l-4 border-l-red-600 text-red-900 rounded-xl px-4 py-2.5 text-sm">
          <AlertTriangle size={17} className="shrink-0 mt-0.5" aria-hidden="true" />
          <div>
            <p className="font-bold">Priority review recommended</p>
            <ul className="mt-1 space-y-0.5 text-gray-800">
              {reviewReasons.map((r) => (
                <li key={r}>{REVIEW_REASONS[r]}</li>
              ))}
            </ul>
            {explained.length > 0 && <Fold label="Details">{explained.join('\n\n')}</Fold>}
          </div>
        </div>
      )}

      {result.key_factors && (
        <div>
          <h3 className="text-sm font-bold text-gray-900 mb-2">What raised this result</h3>
          {result.key_factors.length > 0 ? (
            <ul className="grid grid-cols-2 gap-2">
              {result.key_factors.map((f) => {
                const [name, value] = labelAndValue(f.text);
                const rule = f.source === 'safety_rule';
                return (
                  <li key={f.feature} className={`bg-white rounded-xl border px-3 py-2 ${rule ? 'border-red-300' : 'border-gray-200'}`}>
                    <p className="flex flex-wrap justify-between gap-x-2 text-xs text-gray-500">
                      {name}
                      {rule && <span className="font-semibold text-red-700">Safety rule</span>}
                    </p>
                    {value && <p className="font-bold text-gray-900 break-words">{value}</p>}
                  </li>
                );
              })}
            </ul>
          ) : (
            <p className="text-sm text-gray-700">No single answer stood out. This does not mean the patient is safe.</p>
          )}
        </div>
      )}

      {result.activity_check && (result.activity_check.state !== 'unknown' || result.activity_check.high_vitals.length > 0) && (
        <div className="bg-white/70 rounded-xl px-3 py-2 text-sm">
          <h3 className="text-xs text-gray-500">Movement check</h3>
          <p className="text-gray-900">{result.activity_check.text}</p>
        </div>
      )}

      {warnings.length > 0 && (
        <div className="bg-white border border-amber-300 rounded-xl px-4 py-3">
          <h3 className="text-sm font-bold text-amber-900 mb-1">{warnings.length === 1 ? 'Warning' : 'Warnings'}</h3>
          <ul className="space-y-2 text-sm text-amber-900">
            {warnings.map((w) => {
              const [first, ...rest] = w.split(/(?<=\.) (?=[A-Z])/);
              return (
                <li key={w}>
                  {first}
                  {rest.length > 0 && <Fold label="More">{rest.join(' ')}</Fold>}
                </li>
              );
            })}
          </ul>
        </div>
      )}

      <dl className="grid grid-cols-2 gap-2 text-sm">
        {result.estimated_severity_tier && (
          <div className={`bg-white/70 rounded-xl px-3 py-2 ${facts.length === 1 ? '' : 'col-span-2'}`}>
            <dt className="text-xs text-gray-500">Severity (estimated)</dt>
            <dd className="font-bold text-gray-900">{result.estimated_severity_tier}</dd>
            {result.severity_tier_basis && (
              <dd>
                <Fold label="How it was estimated">{tierBasisText(result.severity_tier_basis)}</Fold>
              </dd>
            )}
          </div>
        )}
        {facts.map(({ name, value }) => (
          <div key={name} className="bg-white/70 rounded-xl px-3 py-2">
            <dt className="text-xs text-gray-500">{name}</dt>
            <dd className="font-bold text-gray-900">{value}</dd>
          </div>
        ))}
      </dl>
    </div>
  );
};

/** Explains that the tier is estimated from similar training rows, not predicted by the model. */
function tierBasisText(b: NonNullable<AnxietyPrediction['severity_tier_basis']>): string {
  const share = b.share_of_matching_patients != null ? ` (${Math.round(b.share_of_matching_patients * 100)}%)` : '';
  return `Estimated, not predicted: most common tier among ${b.matching_patients.toLocaleString()} similar patients in the training data${share}.`;
}

const RECOMMENDATION_SECTIONS = [
  { key: 'exercises', label: 'Exercise', icon: Dumbbell, Cartoon: ExerciseCartoon, box: 'bg-orange-50 border-orange-200' },
  { key: 'sleep_schedule', label: 'Sleep schedule', icon: Moon, Cartoon: SleepCartoon, box: 'bg-indigo-50 border-indigo-200' },
  { key: 'nutrition', label: 'Nutrition', icon: Apple, Cartoon: NutritionCartoon, box: 'bg-emerald-50 border-emerald-200' },
] as const;

/** One suggestion → its name and how much. Exercises: "Brisk Walking 30 min/day" → "Brisk Walking", "30 min/day". */
function suggestionParts(text: string, exercise: boolean): [string, string] {
  const [name, value] = labelAndValue(text);
  if (value || !exercise) return [name, value];
  const m = /^(.*?[A-Za-z)])\s+(\d.*|as needed|during .*)$/.exec(text);
  return m ? [m[1], m[2]] : [text, ''];
}

const RecommendationsCard: React.FC<{ result: AnxietyPrediction }> = ({ result }) => {
  const bundle = result.recommendation_bundle!;
  return (
    <div className="bg-white rounded-2xl border border-gray-100 p-5 sm:p-6">
      <h2 className="text-lg font-bold text-gray-900">
        Suggested recommendations
      </h2>
      <p className="text-xs text-gray-500 mt-0.5 mb-5">
        For the {result.estimated_severity_tier ?? 'estimated'} tier. Review and adapt before sharing anything with the patient.
      </p>
      <div className="space-y-6">
        {RECOMMENDATION_SECTIONS.map(({ key, label, icon: Icon, Cartoon, box }, i) => {
          // The AI sends one text per section, with ";" between the suggestions.
          const items = (bundle[key] ?? '').split(/[;\n]/).map((x) => x.trim()).filter(Boolean);
          return (
            <div key={key} className="mc-toon-in" style={{ animationDelay: `${0.15 + i * 0.15}s` }}>
              <div className="flex items-center gap-3 mb-3">
                <div className="w-20 shrink-0">
                  <Cartoon />
                </div>
                <h3 className="flex items-center gap-2 font-bold text-gray-900">
                  <Icon size={16} className="text-gray-500" aria-hidden="true" /> {label}
                </h3>
              </div>
              {items.length > 0 ? (
                <ul className="grid gap-2 sm:grid-cols-2">
                  {items.map((item) => {
                    const [name, amount] = suggestionParts(item, key === 'exercises');
                    return (
                      <li key={item} className={`rounded-xl border px-3.5 py-2.5 text-sm ${box}`}>
                        <p className="font-semibold text-gray-900 break-words">{name}</p>
                        {amount && <p className="text-gray-700 break-words">{amount}</p>}
                      </li>
                    );
                  })}
                </ul>
              ) : (
                <p className="text-sm text-gray-500">No suggestions.</p>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
};

export default AiAssessmentPage;
