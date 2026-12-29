// ============================================================
// MindCare — Therapist Registration Wizard (reusable)
// The 4-step psychologist application: Identity → Credentials →
// Practice → Review. Submits POST /accounts/register/ with role
// "psychologist" and the nested profile the backend expects. The
// account starts "pending" until an admin approves it.
// Used on /therapist/apply and on the Get started page; its layout
// follows the width of its own container (container queries), so it
// works in a full-width page or a half-width column.
// ============================================================

import React, { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { AnimatePresence, motion } from 'framer-motion';
import { Check, ArrowRight, ArrowLeft, Eye, EyeOff, CheckCircle2, Pencil } from 'lucide-react';
import Button from '../common/Button';
import { WakingHint } from './ApiStates';
import { AdultConfirm, ChipGroup, SelectField, TextAreaField, TextField } from '../forms/Fields';
import CityField from '../forms/CityField';
import AuthBand, { BandAccent } from '../motion/AuthBand';
import FileField from '../forms/FileField';
import {
  ROUTES,
  THERAPIST_ONBOARDING_STEPS,
} from '../../constants';
import { register, flattenFieldErrors, sendSignupEmailCode, verifySignupEmailCode } from '../../services/api.service';
import {
  ahpcNumberError,
  authorityError,
  bioError,
  cityError,
  cnicError,
  formatCnic,
  licenseNumberError,
  passwordError,
  qualificationsError,
  yearsError,
  PASSWORD_MIN,
} from '../forms/rules';
import {
  validateRequiredText,
  validatePersonName,
  validateCredentialFile,
  CREDENTIAL_FILE_ACCEPT,
  CREDENTIAL_FILE_MAX_MB,
  normalizeSingleLine,
  validateEmail,
  validatePasswordConfirmation,
  sanitizeText,
  MAX_LENGTHS,
} from '../../utils/validation';
import {
  COMMON_LANGUAGE_CODES,
  COUNTRY_OPTIONS,
  DEFAULT_TIMEZONE,
  LANGUAGE_OPTIONS,
  SPECIALIZATION_FALLBACK,
  TIMEZONE_OPTIONS,
  sortCountries,
  type Option,
} from '../../utils/locale';
import { useReferenceOptions } from '../../hooks/useReferenceOptions';
import type { PsychologistProfile, RegisterPayload, TherapistRegisterStep } from '../../types';

const MIN_SPECIALIZATIONS = 1;
const MAX_SPECIALIZATIONS = 6;


// Backend choices (core.choices.Gender); optional — empty is sent as null.
const GENDER_OPTIONS: Option[] = [
  { value: '', label: 'Not specified' },
  { value: 'female', label: 'Female' },
  { value: 'male', label: 'Male' },
  { value: 'other', label: 'Other' },
  { value: 'prefer_not_to_say', label: 'Prefer not to say' },
];

// Backend field limits (PsychologistRegistrationProfileSerializer)
const LIMITS = { license: 64, authority: 150, qualifications: 1000, city: 100, bio: 2000 };

interface FormState {
  full_name: string;
  email: string;
  password: string;
  confirm: string;
  adult: boolean;
  ahpc_registration_number: string;
  cnic: string;
  license_number: string;
  license_issuing_country: string;
  license_issuing_authority: string;
  degree: string;
  university: string;
  graduation_year: string;
  specializations: string[];
  consent: boolean;
  years_of_experience: string;
  languages: string[];
  country: string;
  city: string;
  timezone: string;
  gender: string;
  bio: string;
}

const initialForm: FormState = {
  full_name: '',
  email: '',
  password: '',
  confirm: '',
  adult: false,
  ahpc_registration_number: '',
  cnic: '',
  license_number: '',
  license_issuing_country: 'PK',
  license_issuing_authority: '',
  degree: '',
  university: '',
  graduation_year: '',
  specializations: [],
  consent: false,
  years_of_experience: '',
  languages: [],
  country: 'PK',
  city: '',
  timezone: DEFAULT_TIMEZONE,
  gender: '',
  bio: '',
};

type Errors = Record<string, string | undefined>;

// Credential files (sent as multipart with the application; only admins can open them).
type DocKey = 'license_document' | 'degree_document' | 'other_documents';
const DOC_LABELS: Record<DocKey, string> = {
  license_document: 'License document',
  degree_document: 'Degree certificate',
  other_documents: 'Other document',
};
const MAX_OTHER_DOCUMENTS = 3;

// Which step each error key belongs to (contract paths + client-only keys),
// so a 400 from the backend takes the user straight to the right step.
const STEP_OF: Record<string, TherapistRegisterStep> = {
  full_name: 'identity',
  email: 'identity',
  email_code: 'identity',
  password: 'identity',
  confirm: 'identity',
  is_adult_confirmed: 'identity',
  role: 'identity',
  'profile.ahpc_registration_number': 'credentials',
  'profile.cnic': 'credentials',
  'profile.license_number': 'credentials',
  'profile.license_issuing_country': 'credentials',
  'profile.license_issuing_authority': 'credentials',
  'profile.qualifications': 'credentials',
  degree: 'credentials',
  'profile.specializations': 'credentials',
  license_document: 'credentials',
  degree_document: 'credentials',
  other_documents: 'credentials',
  consent: 'credentials',
  'profile.years_of_experience': 'practice',
  'profile.languages': 'practice',
  'profile.country': 'practice',
  'profile.city': 'practice',
  'profile.timezone': 'practice',
  'profile.gender': 'practice',
  'profile.bio': 'practice',
};

const STEP_ORDER: TherapistRegisterStep[] = ['identity', 'credentials', 'practice', 'review'];

const qualificationsOf = (f: FormState) =>
  [sanitizeText(f.degree), sanitizeText(f.university), f.graduation_year.trim()].filter(Boolean).join(', ');

const TherapistRegisterWizard: React.FC = () => {
  const rootRef = useRef<HTMLDivElement>(null);
  const [activeStep, setActiveStep] = useState<TherapistRegisterStep>('identity');
  const [form, setForm] = useState<FormState>(initialForm);
  const [errors, setErrors] = useState<Errors>({});
  const [honeypot, setHoneypot] = useState('');
  const [formError, setFormError] = useState<string | null>(null);
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [submitted, setSubmitted] = useState<{ pending: boolean } | null>(null);
  const [docs, setDocs] = useState<Record<DocKey, File[]>>({ license_document: [], degree_document: [], other_documents: [] });

  // Check each picked file (same rules as the backend) before keeping it.
  const addDocs = async (key: DocKey, picked: File[]) => {
    for (const file of picked) {
      const problem = await validateCredentialFile(file, DOC_LABELS[key]);
      if (problem) {
        setErrors((prev) => ({ ...prev, [key]: problem }));
        return;
      }
    }
    setDocs((prev) => ({ ...prev, [key]: [...prev[key], ...picked] }));
    setErrors((prev) => ({ ...prev, [key]: undefined }));
  };
  const removeDoc = (key: DocKey, index: number) =>
    setDocs((prev) => ({ ...prev, [key]: prev[key].filter((_, i) => i !== index) }));

  const stepIndex = STEP_ORDER.indexOf(activeStep);
  // +1 moving forward, -1 going back: the next step slides in from that side.
  const lastIndex = useRef(stepIndex);
  const direction = stepIndex >= lastIndex.current ? 1 : -1;
  useEffect(() => {
    lastIndex.current = stepIndex;
  }, [stepIndex]);

  // Live reference lists (the API only accepts values from these)
  const { options: SPECIALIZATION_OPTIONS } = useReferenceOptions('specializations', SPECIALIZATION_FALLBACK);
  const { options: allLanguages } = useReferenceOptions('languages', LANGUAGE_OPTIONS);
  const { options: countries } = useReferenceOptions('countries', COUNTRY_OPTIONS, sortCountries);
  const commonLanguages = COMMON_LANGUAGE_CODES.map((c) => allLanguages.find((l) => l.value === c)).filter(Boolean) as Option[];
  // Quick-pick chips: common languages plus any other language already chosen
  const languageChips = [
    ...commonLanguages,
    ...form.languages
      .filter((c) => !COMMON_LANGUAGE_CODES.includes(c))
      .map((c) => allLanguages.find((l) => l.value === c) ?? { value: c, label: c }),
  ];
  const otherLanguages = allLanguages.filter((l) => !languageChips.some((c) => c.value === l.value));

  const set = <K extends keyof FormState>(key: K, value: FormState[K], errorKey: string = key) => {
    setForm((prev) => ({ ...prev, [key]: value }));
    if (errors[errorKey]) setErrors((prev) => ({ ...prev, [errorKey]: undefined }));
  };
  const setProfile = <K extends keyof FormState>(key: K) => (value: FormState[K]) => set(key, value, `profile.${key}`);

  // Functional update, so quick successive taps never overwrite each other.
  const toggle = (key: 'specializations' | 'languages', value: string, max = Infinity) => {
    setForm((prev) => {
      const list = prev[key];
      const next = list.includes(value) ? list.filter((v) => v !== value) : list.length >= max ? list : [...list, value];
      return { ...prev, [key]: next };
    });
    if (errors[`profile.${key}`]) setErrors((prev) => ({ ...prev, [`profile.${key}`]: undefined }));
  };

  const goToStep = (step: TherapistRegisterStep) => {
    setActiveStep(step);
    rootRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  };

  // ——— Email code (proves the email is real before the account exists) ———
  const email = form.email.trim().toLowerCase();
  const [code, setCode] = useState('');
  const [codeSentTo, setCodeSentTo] = useState<string | null>(null);
  const [verifiedFor, setVerifiedFor] = useState<string | null>(null);
  // The backend answers 404 while sign-up codes are switched off: register without one.
  const [codeOff, setCodeOff] = useState(false);
  const [codeBusy, setCodeBusy] = useState(false);
  const [resendIn, setResendIn] = useState(0);
  const codeOpen = !codeOff && codeSentTo === email && verifiedFor !== email;
  const emailVerified = !codeOff && verifiedFor === email;

  useEffect(() => {
    if (resendIn <= 0) return;
    const t = setTimeout(() => setResendIn((n) => n - 1), 1000);
    return () => clearTimeout(t);
  }, [resendIn]);

  const skipCode = () => {
    setCodeOff(true);
    goToStep('credentials');
  };

  const sendCode = async () => {
    setCodeBusy(true);
    const res = await sendSignupEmailCode(email, 'psychologist');
    setCodeBusy(false);
    if (res.status === 404) return skipCode();
    if (!res.data && res.status !== 200) {
      const fe = flattenFieldErrors(res.errorBody);
      setErrors((prev) => ({ ...prev, email: fe.email ?? (fe._ || res.error || 'Couldn’t send the code. Please try again.') }));
      return;
    }
    setCode('');
    setCodeSentTo(email);
    setResendIn(res.data?.resend_in ?? 60);
    setErrors((prev) => ({ ...prev, email_code: undefined }));
  };

  const checkCode = async (value = code) => {
    if (!/^\d{6}$/.test(value)) {
      setErrors((prev) => ({ ...prev, email_code: 'Enter the 6-digit code from the email.' }));
      return;
    }
    setCodeBusy(true);
    const res = await verifySignupEmailCode(email, value);
    setCodeBusy(false);
    if (res.status === 404) return skipCode();
    if (res.data?.verified) {
      setVerifiedFor(email);
      setErrors((prev) => ({ ...prev, email_code: undefined }));
      goToStep('credentials');
      return;
    }
    const fe = flattenFieldErrors(res.errorBody);
    setErrors((prev) => ({ ...prev, email_code: fe.code ?? fe.email_code ?? fe._ ?? res.error ?? 'That code didn’t work. Check it and try again.' }));
  };

  // Identity → Credentials: check the fields, then the email code.
  const continueIdentity = () => {
    const found = Object.fromEntries(Object.entries(checkIdentity()).filter(([, v]) => v)) as Errors;
    setErrors((prev) => ({ ...prev, ...checkIdentity(), ...found }));
    if (Object.keys(found).length) return;
    if (codeOff || emailVerified) goToStep('credentials');
    else if (codeOpen) checkCode();
    else sendCode();
  };

  // ——— Client-side checks per step (the backend re-validates everything) ———
  const checkIdentity = (): Errors => ({
    full_name: validatePersonName(form.full_name, 'Full name') ?? undefined,
    email: validateEmail(form.email) ?? undefined,
    password: passwordError(form.password) ?? undefined,
    confirm: validatePasswordConfirmation(form.password, form.confirm) ?? undefined,
    is_adult_confirmed: form.adult ? undefined : 'You must be 18 or older to join MindCare.',
  });

  const checkCredentials = (): Errors => ({
    'profile.ahpc_registration_number': ahpcNumberError(form.ahpc_registration_number) ?? undefined,
    'profile.cnic': cnicError(form.cnic) ?? undefined,
    'profile.license_number': licenseNumberError(form.license_number) ?? undefined,
    'profile.license_issuing_country': form.license_issuing_country ? undefined : 'Choose the issuing country.',
    'profile.license_issuing_authority': authorityError(form.license_issuing_authority) ?? undefined,
    // Degree, university and year are sent together as "qualifications".
    degree: validateRequiredText(form.degree, 'Degree') ?? qualificationsError(qualificationsOf(form)) ?? undefined,
    'profile.specializations':
      form.specializations.length >= MIN_SPECIALIZATIONS ? undefined : 'Pick at least one area you work with.',
    license_document: docs.license_document.length ? undefined : 'Upload your license document.',
    degree_document: docs.degree_document.length ? undefined : 'Upload your degree certificate.',
    consent: form.consent ? undefined : 'Please consent to verification to continue.',
  });

  const checkPractice = (): Errors => ({
    'profile.years_of_experience': yearsError(form.years_of_experience) ?? undefined,
    'profile.languages': form.languages.length ? undefined : 'Pick at least one language.',
    'profile.country': form.country ? undefined : 'Choose your country.',
    'profile.city': cityError(form.city) ?? undefined,
    'profile.timezone': form.timezone ? undefined : 'Choose your time zone.',
    'profile.bio': bioError(form.bio) ?? undefined,
  });

  const proceed = (check: () => Errors, next: TherapistRegisterStep) => {
    const found = Object.fromEntries(Object.entries(check()).filter(([, v]) => v)) as Errors;
    setErrors((prev) => ({ ...prev, ...check(), ...found }));
    if (Object.keys(found).length === 0) goToStep(next);
  };

  // ——— Submit ———
  const buildPayload = (): RegisterPayload => {
    const profile: PsychologistProfile = {
      ahpc_registration_number: normalizeSingleLine(form.ahpc_registration_number).toUpperCase(),
      cnic: form.cnic,
      license_number: form.license_number.trim(),
      license_issuing_country: form.license_issuing_country,
      license_issuing_authority: sanitizeText(form.license_issuing_authority),
      qualifications: qualificationsOf(form),
      specializations: form.specializations,
      years_of_experience: Number(form.years_of_experience),
      languages: form.languages,
      country: form.country,
      city: sanitizeText(form.city),
      timezone: form.timezone,
      gender: (form.gender || null) as PsychologistProfile['gender'],
      bio: sanitizeText(form.bio),
    };
    if (!profile.bio) delete (profile as Partial<PsychologistProfile>).bio; // optional
    return {
      email: form.email.trim().toLowerCase(),
      password: form.password,
      full_name: normalizeSingleLine(form.full_name),
      role: 'psychologist',
      is_adult_confirmed: true,
      ...(emailVerified ? { email_code: code } : {}),
      profile,
    };
  };

  const handleSubmit = async () => {
    // Bots fill every field, including hidden ones — pretend success.
    if (honeypot) return setSubmitted({ pending: true });
    const all = { ...checkIdentity(), ...checkCredentials(), ...checkPractice() };
    const firstBad = STEP_ORDER.find((s) => Object.entries(all).some(([k, v]) => v && STEP_OF[k] === s));
    if (firstBad) {
      setErrors(all);
      goToStep(firstBad);
      return;
    }
    if (!codeOff && !emailVerified) {
      goToStep('identity');
      return;
    }

    setSubmitting(true);
    setFormError(null);
    const res = await register(buildPayload(), {
      license: docs.license_document[0],
      degree: docs.degree_document[0],
      others: docs.other_documents,
    });
    setSubmitting(false);

    if (res.data) {
      setSubmitted({ pending: res.data.approval_status !== 'approved' });
      rootRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' });
      return;
    }

    if (res.status === 400 && res.errorBody) {
      const fieldErrors = flattenFieldErrors(res.errorBody);
      // "other_documents.1" → shown on the Other documents field
      for (const k of Object.keys(fieldErrors)) {
        if (k.startsWith('other_documents.')) {
          fieldErrors.other_documents ??= fieldErrors[k];
          delete fieldErrors[k];
        }
      }
      // "qualifications" is built from degree/university/year
      if (fieldErrors['profile.qualifications']) fieldErrors.degree = fieldErrors['profile.qualifications'];
      // The code box closes, so say it on the email field instead.
      const codeProblem = fieldErrors.email_code;
      if (codeProblem) {
        fieldErrors.email = `${codeProblem} Verify your email again.`;
        delete fieldErrors.email_code;
      }
      setErrors(fieldErrors);
      if (codeProblem) {
        // Expired or used code, or codes were switched on since we asked: start again.
        setVerifiedFor(null);
        setCodeSentTo(null);
        setCodeOff(false);
      }
      const unplaced = Object.entries(fieldErrors).filter(([k]) => !STEP_OF[k]);
      setFormError(
        unplaced.length
          ? unplaced.map(([k, v]) => (k === '_' ? v : `${k.replace(/^profile\./, '')}: ${v}`)).join(' ')
          : codeProblem
            ? 'Verify your email again: press Continue on the first step to get a new code.'
            : 'Please fix the highlighted fields.'
      );
      const step = STEP_ORDER.find((s) => Object.keys(fieldErrors).some((k) => STEP_OF[k] === s));
      if (step) goToStep(step);
      return;
    }
    setFormError(res.error ?? 'Something went wrong. Please try again.'); // e.g. rate limit, offline
  };

  const e = (key: string) => errors[key];

  return (
    <div ref={rootRef} className="@container scroll-mt-24">
    {submitted ? (
      <div className="bg-white rounded-3xl shadow-sm border border-gray-100 p-8 sm:p-10 text-center">
        <CheckCircle2 size={48} className="mx-auto text-emerald-500 mb-5" aria-hidden="true" />
        <h2 className="text-2xl sm:text-3xl font-black text-gray-900 mb-3">Application received.</h2>
        {submitted.pending ? (
          <p className="text-gray-600 max-w-md mx-auto mb-8">
            Your account is <strong>pending admin approval</strong>. You&apos;ll be able to sign in
            with <strong>{form.email.trim().toLowerCase()}</strong> once an admin has approved it.
          </p>
        ) : (
          <p className="text-gray-600 max-w-md mx-auto mb-8">Your account is ready. You can sign in now.</p>
        )}
        <Link to={ROUTES.THERAPIST_LOGIN}>
          <Button variant="primary" size="md" className="rounded-full">
            Go to sign in <ArrowRight size={14} />
          </Button>
        </Link>
      </div>
    ) : (
      <>
        <div data-enter className="bg-white rounded-3xl shadow-xl shadow-gray-900/5 border border-gray-100">
          <AuthBand eyebrow="Psychologist application" titleKey={stepIndex}>
            {STEP_LEAD[stepIndex]} <BandAccent>{STEP_ACCENT[stepIndex]}</BandAccent>
          </AuthBand>

          {/* Honeypot — invisible to real users; tabIndex/aria keep it out of keyboard + screen-reader flow. */}
          <input
            type="text"
            name="hp_contact_reference"
            value={honeypot}
            onChange={(ev) => setHoneypot(ev.target.value)}
            tabIndex={-1}
            autoComplete="off"
            aria-hidden="true"
            className="absolute -left-[9999px] w-px h-px opacity-0"
          />

          {/* Progress: done steps can be revisited */}
          <div className="px-6 sm:px-8 pt-5">
            <div className="flex items-center justify-between gap-3 mb-2">
              <div className="flex items-center gap-3 text-xs font-semibold">
                {THERAPIST_ONBOARDING_STEPS.map((step, i) => (
                  <button
                    key={step.id}
                    type="button"
                    disabled={i >= stepIndex} title={(i >= stepIndex) ? 'Finish this step first' : undefined}
                    onClick={() => goToStep(step.id as TherapistRegisterStep)}
                    className={`items-center gap-1 ${
                      i === stepIndex
                        ? 'inline-flex text-gray-900'
                        : `hidden @md:inline-flex ${i < stepIndex ? 'text-emerald-700 hover:text-gray-900' : 'text-gray-400'}`
                    }`}
                  >
                    {i < stepIndex && <Check size={12} aria-hidden="true" />}
                    {step.label}
                  </button>
                ))}
              </div>
              <span className="text-xs font-semibold text-gray-500 shrink-0">Step {stepIndex + 1} of {STEP_ORDER.length}</span>
            </div>
            <div className="relative h-1.5 rounded-full bg-gray-100 overflow-hidden">
              <motion.div
                className="absolute inset-y-0 left-0 rounded-full bg-gradient-to-r from-orange-500 via-rose-500 to-purple-500 overflow-hidden"
                animate={{ width: `${((stepIndex + 1) / STEP_ORDER.length) * 100}%` }}
                transition={{ duration: 0.6, ease: [0.16, 1, 0.3, 1] }}
              >
                <motion.span
                  className="absolute inset-y-0 w-1/3 bg-gradient-to-r from-transparent via-white/70 to-transparent"
                  animate={{ x: ['-105%', '330%'] }}
                  transition={{ duration: 1.8, repeat: Infinity, repeatDelay: 1.2, ease: 'easeInOut' }}
                />
              </motion.div>
            </div>
          </div>

          <div className="p-6 sm:p-8" style={{ perspective: 1200 }}>
          {formError && (
            <p role="alert" className="mb-6 text-sm text-red-700 bg-red-50 border border-red-100 rounded-xl px-4 py-3">
              {formError}
            </p>
          )}

          <AnimatePresence mode="wait" initial={false} custom={direction}>
          <motion.div
            key={activeStep}
            custom={direction}
            variants={stepSlide}
            initial="enter"
            animate="center"
            exit="exit"
          >
          {activeStep === 'identity' && (
            <>
              <StepHeader title="Identity" n={1} note="Your name, sign-in email and a password for your account." />
              <div className="grid grid-cols-1 @lg:grid-cols-2 gap-5 mb-5">
                <TextField
                  fieldClassName="@lg:col-span-2"
                  label="Full name"
                  required
                  value={form.full_name}
                  onValue={(v) => set('full_name', v)}
                  error={e('full_name')}
                  autoComplete="name"
                  maxLength={MAX_LENGTHS.shortText}
                  placeholder="Dr. Saima Hashmi"
                />
                <TextField
                  fieldClassName="@lg:col-span-2"
                  label="Email"
                  required
                  type="email"
                  inputMode="email"
                  value={form.email}
                  onValue={(v) => set('email', v)}
                  error={e('email')}
                  autoComplete="email"
                  maxLength={MAX_LENGTHS.email}
                  placeholder="saima.hashmi@example.com"
                                    hint={emailVerified ? '✓ Email verified' : "You'll sign in with this email once approved."}
                />
                <div>
                  <TextField
                    label="Password"
                    required
                    type={showPassword ? 'text' : 'password'}
                    value={form.password}
                    onValue={(v) => set('password', v)}
                    error={e('password')}
                    hint={`At least ${PASSWORD_MIN} characters, not only numbers.`}
                    autoComplete="new-password"
                    maxLength={MAX_LENGTHS.password}
                  />
                </div>
                <TextField
                  label="Confirm password"
                  required
                  type={showPassword ? 'text' : 'password'}
                  value={form.confirm}
                  onValue={(v) => set('confirm', v)}
                  error={e('confirm')}
                  autoComplete="new-password"
                  maxLength={MAX_LENGTHS.password}
                />
              </div>
              <button
                type="button"
                onClick={() => setShowPassword((v) => !v)}
                className="mb-6 inline-flex items-center gap-1.5 text-xs font-semibold text-gray-500 hover:text-gray-900"
              >
                {showPassword ? <EyeOff size={14} /> : <Eye size={14} />} {showPassword ? 'Hide' : 'Show'} passwords
              </button>
              <div className="mb-8">
                <AdultConfirm checked={form.adult} onChange={(v) => set('adult', v, 'is_adult_confirmed')} error={e('is_adult_confirmed')} />
              </div>
              <AnimatePresence initial={false}>
                {codeOpen && (
                  <motion.div
                    key="code"
                    initial={{ opacity: 0, height: 0 }}
                    animate={{ opacity: 1, height: 'auto' }}
                    exit={{ opacity: 0, height: 0 }}
                    transition={{ duration: 0.35, ease: [0.16, 1, 0.3, 1] }}
                    className="overflow-hidden"
                  >
                    <div className="mb-8 rounded-2xl border border-orange-100 bg-orange-50/60 p-5">
                      <p className="text-sm font-bold text-gray-900 mb-1">Check your email</p>
                      <p className="text-sm text-gray-600 mb-4">
                        If this email can be used, a code is on its way to <strong>{email}</strong>. It has 6 digits and expires in 15
                        minutes. Already have a MindCare account?{' '}
                        <Link to={ROUTES.THERAPIST_LOGIN} className="font-semibold text-gray-900 underline underline-offset-2">
                          Sign in
                        </Link>{' '}
                        or{' '}
                        <Link to={ROUTES.FORGOT_PASSWORD} state={{ email }} className="font-semibold text-gray-900 underline underline-offset-2">
                          reset your password
                        </Link>
                        .
                      </p>
                      <label htmlFor="email-code" className="block text-xs font-bold tracking-wide uppercase text-gray-700 mb-2">
                        Verification code
                      </label>
                      <input
                        id="email-code"
                        value={code}
                        onChange={(ev) => {
                          const v = ev.target.value.replace(/\D/g, '').slice(0, 6);
                          setCode(v);
                          if (errors.email_code) setErrors((prev) => ({ ...prev, email_code: undefined }));
                          if (v.length === 6) checkCode(v);
                        }}
                        inputMode="numeric"
                        autoComplete="one-time-code"
                        maxLength={6}
                        aria-invalid={!!e('email_code')}
                        aria-describedby={e('email_code') ? 'email-code-error' : undefined}
                        placeholder="••••••"
                        className="w-full max-w-[15rem] rounded-xl border border-gray-200 bg-white px-4 py-3 text-center text-2xl font-black tracking-[0.5em] text-gray-900 focus:outline-none focus:ring-2 focus:ring-orange-400"
                      />
                      {e('email_code') && (
                        <p id="email-code-error" role="alert" className="mt-2 text-xs font-semibold text-red-600">
                          {e('email_code')}
                        </p>
                      )}
                      <div className="mt-4 flex flex-wrap items-center gap-4 text-xs font-semibold">
                        <button
                          type="button"
                          onClick={sendCode}
                          disabled={resendIn > 0 || codeBusy} title={(resendIn > 0 || codeBusy) ? resendIn > 0 ? `You can resend in ${resendIn}s` : 'Please wait…' : undefined}
                          className="text-gray-700 underline underline-offset-2 disabled:text-gray-400 disabled:no-underline"
                        >
                          {resendIn > 0 ? `Resend code in ${resendIn}s` : 'Resend code'}
                        </button>
                        <button type="button" onClick={() => setCodeSentTo(null)} className="text-gray-500 hover:text-gray-900">
                          Use a different email
                        </button>
                      </div>
                    </div>
                  </motion.div>
                )}
              </AnimatePresence>
              <StepNav
                onContinue={continueIdentity}
                loading={codeBusy}
                continueLabel={codeOpen ? 'Verify email' : 'Continue · Credentials'}
              />
            </>
          )}

          {activeStep === 'credentials' && (
            <>
              <StepHeader title="Credentials" n={2} note="Your licence and training. An admin checks these before approving you." />
              <div className="grid grid-cols-1 @lg:grid-cols-2 gap-5 mb-5">
                <TextField
                  label="AHPC registration number"
                  required
                  value={form.ahpc_registration_number}
                  onValue={setProfile('ahpc_registration_number')}
                  error={e('profile.ahpc_registration_number')}
                  hint="From the Allied Health Professionals Council."
                  maxLength={LIMITS.license}
                  autoCapitalize="characters"
                  autoComplete="off"
                  placeholder="AHPC-CP-001"
                />
                <TextField
                  label="CNIC / NICOP number"
                  required
                  inputMode="numeric"
                  autoComplete="off"
                  value={form.cnic}
                  onValue={(v) => setProfile('cnic')(formatCnic(v))}
                  error={e('profile.cnic')}
                  hint="Used only to verify your registration, then deleted."
                  placeholder="12345-1234567-1"
                />
                <TextField
                  label="License number"
                  required
                  value={form.license_number}
                  onValue={setProfile('license_number')}
                  error={e('profile.license_number')}
                  maxLength={MAX_LENGTHS.shortText}
                  hint="As on the license you upload below. It can be the same as your AHPC number."
                />
                <SelectField
                  label="Issuing country"
                  required
                  value={form.license_issuing_country}
                  onValue={setProfile('license_issuing_country')}
                  options={countries}
                  error={e('profile.license_issuing_country')}
                />
                <TextField
                  fieldClassName="@lg:col-span-2"
                  label="Issuing authority"
                  required
                  value={form.license_issuing_authority}
                  onValue={setProfile('license_issuing_authority')}
                  error={e('profile.license_issuing_authority')}
                  maxLength={MAX_LENGTHS.shortText}
                />
              </div>
              <div className="grid grid-cols-1 @lg:grid-cols-3 gap-5 mb-8">
                <TextField
                  label="Degree"
                  required
                  value={form.degree}
                  onValue={(v) => set('degree', v)}
                  error={e('degree')}
                  maxLength={MAX_LENGTHS.shortText}
                  placeholder="MS Clinical Psychology"
                />
                <TextField
                  label="University"
                  value={form.university}
                  onValue={(v) => set('university', v)}
                  maxLength={MAX_LENGTHS.shortText}
                  placeholder="University of the Punjab"
                />
                <TextField
                  label="Year"
                  inputMode="numeric"
                  value={form.graduation_year}
                  onValue={(v) => set('graduation_year', v.replace(/\D/g, '').slice(0, 4))}
                  placeholder="2014"
                />
              </div>
              <div className="mb-8">
                <p className="text-sm font-bold text-gray-900 mb-1">Documents for verification</p>
                <p className="text-xs text-gray-500 mb-4">
                  PDF, JPG or PNG, up to {CREDENTIAL_FILE_MAX_MB} MB each. Only MindCare admins can open them.
                </p>
                <div className="grid grid-cols-1 @lg:grid-cols-2 gap-5">
                  <FileField
                    label="License document"
                    required
                    accept={CREDENTIAL_FILE_ACCEPT}
                    files={docs.license_document}
                    onAdd={(f) => addDocs('license_document', f)}
                    onRemove={(i) => removeDoc('license_document', i)}
                    error={e('license_document')}
                  />
                  <FileField
                    label="Degree certificate"
                    required
                    accept={CREDENTIAL_FILE_ACCEPT}
                    files={docs.degree_document}
                    onAdd={(f) => addDocs('degree_document', f)}
                    onRemove={(i) => removeDoc('degree_document', i)}
                    error={e('degree_document')}
                  />
                  <div className="@lg:col-span-2">
                    <FileField
                      label={`Other documents · up to ${MAX_OTHER_DOCUMENTS}`}
                      hint="Optional: e.g. a transcript or experience letter."
                      accept={CREDENTIAL_FILE_ACCEPT}
                      max={MAX_OTHER_DOCUMENTS}
                      files={docs.other_documents}
                      onAdd={(f) => addDocs('other_documents', f)}
                      onRemove={(i) => removeDoc('other_documents', i)}
                      error={e('other_documents')}
                    />
                  </div>
                </div>
              </div>
              <div className="mb-8">
                <ChipGroup
                  label={`I work with · pick ${MIN_SPECIALIZATIONS}–${MAX_SPECIALIZATIONS}`}
                  required
                  options={SPECIALIZATION_OPTIONS}
                  selected={form.specializations}
                  onToggle={(v) => toggle('specializations', v, MAX_SPECIALIZATIONS)}
                  error={e('profile.specializations')}
                />
              </div>
              <div className="mb-8">
                <label className="flex items-start gap-3 bg-[#EFE9DF] rounded-xl px-4 py-4 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={form.consent}
                    onChange={(ev) => set('consent', ev.target.checked)}
                    aria-invalid={!!e('consent')}
                    className="w-4 h-4 mt-0.5 rounded border-gray-300 accent-gray-900 shrink-0"
                  />
                  <span className="text-sm text-gray-700">
                    I consent to MindCare verifying my licence and qualifications, and understand an
                    admin may contact me for supporting documents before approving my account.
                  </span>
                </label>
                {e('consent') && (
                  <p role="alert" className="text-xs text-red-600 mt-1.5">
                    {e('consent')}
                  </p>
                )}
              </div>
              <StepNav
                onBack={() => goToStep('identity')}
                backLabel="Back to Identity"
                onContinue={() => proceed(checkCredentials, 'practice')}
                continueLabel="Continue · Practice"
              />
            </>
          )}

          {activeStep === 'practice' && (
            <>
              <StepHeader title="Practice" n={3} note="How and where you practise, and a short bio patients will see." />
              <div className="grid grid-cols-1 @lg:grid-cols-2 gap-5 mb-6">
                <TextField
                  label="Years of experience"
                  required
                  inputMode="numeric"
                  value={form.years_of_experience}
                  onValue={(v) => setProfile('years_of_experience')(v.replace(/\D/g, '').slice(0, 2))}
                  error={e('profile.years_of_experience')}
                  placeholder="5"
                />
                <SelectField
                  label="Gender"
                  value={form.gender}
                  onValue={setProfile('gender')}
                  options={GENDER_OPTIONS}
                  error={e('profile.gender')}
                  hint="Optional."
                />
                <SelectField
                  label="Country"
                  required
                  value={form.country}
                  onValue={(code) => {
                    // A city belongs to one country, so a new country clears it.
                    if (code !== form.country) set('city', '', 'profile.city');
                    setProfile('country')(code);
                  }}
                  options={countries}
                  error={e('profile.country')}
                />
                <CityField
                  label="City"
                  required
                  country={form.country}
                  value={form.city}
                  onValue={setProfile('city')}
                  error={e('profile.city')}
                  maxLength={LIMITS.city}
                  placeholder="Lahore"
                />
                <SelectField
                  fieldClassName="@lg:col-span-2"
                  label="Time zone"
                  required
                  value={form.timezone}
                  onValue={setProfile('timezone')}
                  options={TIMEZONE_OPTIONS}
                  error={e('profile.timezone')}
                  hint="Used to show session times correctly."
                />
              </div>
              <div className="mb-6">
                <ChipGroup
                  label="Languages you practise in"
                  required
                  options={languageChips}
                  selected={form.languages}
                  onToggle={(v) => toggle('languages', v)}
                  error={e('profile.languages')}
                />
                {otherLanguages.length > 0 && (
                  <div className="mt-3 max-w-xs">
                    <SelectField
                      label="Add another language"
                      value=""
                      onValue={(v) => v && toggle('languages', v)}
                      options={otherLanguages}
                      placeholder="Choose…"
                    />
                  </div>
                )}
              </div>
              <div className="mb-8">
                <TextAreaField data-multiline
                  label="Short bio"
                  rows={4}
                  value={form.bio}
                  onValue={setProfile('bio')}
                  error={e('profile.bio')}
                  hint="Optional. Patients see this on your profile."
                  maxLength={LIMITS.bio}
                  placeholder="e.g. CBT-focused therapist working with anxiety and burnout."
                />
              </div>
              <StepNav
                onBack={() => goToStep('credentials')}
                backLabel="Back to Credentials"
                onContinue={() => proceed(checkPractice, 'review')}
                continueLabel="Continue · Review"
              />
            </>
          )}

          {activeStep === 'review' && (
            <>
              <StepHeader title="Review" n={4} note="Check your details, then submit your application for approval." />
              <ReviewSection title="Identity" onEdit={() => goToStep('identity')} rows={[
                ['Full name', form.full_name],
                ['Email', form.email.trim().toLowerCase()],
                ['18 or older', form.adult ? 'Confirmed' : '—'],
              ]} />
              <ReviewSection title="Credentials" onEdit={() => goToStep('credentials')} rows={[
                ['AHPC number', normalizeSingleLine(form.ahpc_registration_number).toUpperCase()],
                ['CNIC / NICOP', form.cnic && `•••••-•••••••-${form.cnic.slice(-1)}`],
                ['License', `${form.license_number} · ${labelOf(countries, form.license_issuing_country)}`],
                ['Issued by', form.license_issuing_authority],
                ['Qualifications', qualificationsOf(form)],
                ['Works with', form.specializations.map((s) => labelOf(SPECIALIZATION_OPTIONS, s)).join(', ')],
                ['Documents', [...docs.license_document, ...docs.degree_document, ...docs.other_documents].map((f) => f.name).join(', ')],
              ]} />
              <ReviewSection title="Practice" onEdit={() => goToStep('practice')} rows={[
                ['Experience', form.years_of_experience ? `${form.years_of_experience} years` : '—'],
                ['Languages', form.languages.map((l) => labelOf(allLanguages, l)).join(', ')],
                ['Location', [form.city, labelOf(countries, form.country)].filter(Boolean).join(', ')],
                ['Time zone', form.timezone],
                ['Gender', form.gender ? labelOf(GENDER_OPTIONS, form.gender) : 'Not specified'],
                ['Bio', form.bio],
              ]} />
              <StepNav
                onBack={() => goToStep('practice')}
                backLabel="Back to Practice"
                onContinue={handleSubmit}
                continueLabel="Submit application"
                loading={submitting}
              />
            </>
          )}
          </motion.div>
          </AnimatePresence>
          </div>
        </div>
      </>
    )}
    </div>
  );
};

// ——— Sub-components ———

const labelOf = (options: Option[], value: string) => options.find((o) => o.value === value)?.label ?? value;

// The step's title and number are shown in the band above; this keeps the short note.
const StepHeader: React.FC<{ title: string; n: number; note: string }> = ({ n, note }) => (
  <p className="text-sm text-gray-500 mb-8">
    <span className="block text-[11px] font-bold tracking-[0.2em] uppercase text-orange-600 mb-1">Step {n}</span>
    {note}
  </p>
);

const stepSlide = {
  enter: (dir: number) => ({ opacity: 0, x: dir * 60, rotateY: dir * 8 }),
  center: { opacity: 1, x: 0, rotateY: 0, transition: { duration: 0.45, ease: [0.16, 1, 0.3, 1] as const } },
  exit: (dir: number) => ({ opacity: 0, x: dir * -60, rotateY: dir * -8, transition: { duration: 0.25, ease: 'easeIn' as const } }),
};

const STEP_ACCENT = ['identity.', 'credentials.', 'practice.', 'application.'];
const STEP_LEAD = ['Your', 'Your', 'Your', 'Review your'];

const StepNav: React.FC<{
  onBack?: () => void;
  backLabel?: string;
  onContinue: () => void;
  continueLabel: string;
  loading?: boolean;
}> = ({ onBack, backLabel = 'Back', onContinue, continueLabel, loading }) => (
  <div className="sticky bottom-0 z-10 -mx-6 sm:-mx-8 -mb-6 sm:-mb-8 px-6 sm:px-8 py-4 rounded-b-3xl bg-white/97 flex flex-col-reverse @md:flex-row items-stretch @md:items-center justify-between gap-4 border-t border-gray-100">
    {onBack ? (
      <button type="button" onClick={onBack} className="text-sm font-semibold text-gray-600 hover:text-gray-900 flex items-center justify-center gap-1.5">
        <ArrowLeft size={14} /> {backLabel}
      </button>
    ) : (
      <span />
    )}
    <Button variant="primary" size="md" data-enter-go onClick={onContinue} loading={loading}>
      {continueLabel} <ArrowRight size={14} />
    </Button>
    <WakingHint active={!!loading} />
  </div>
);

const ReviewSection: React.FC<{ title: string; rows: [string, string][]; onEdit: () => void }> = ({ title, rows, onEdit }) => (
  <section className="mb-6 rounded-2xl border border-gray-100 bg-[#FBF8F3] p-5">
    <div className="flex items-center justify-between mb-3">
      <h3 className="text-sm font-bold text-gray-900">{title}</h3>
      <button type="button" onClick={onEdit} className="inline-flex items-center gap-1 text-xs font-semibold text-gray-500 hover:text-gray-900">
        <Pencil size={12} /> Edit
      </button>
    </div>
    <dl className="grid grid-cols-1 @lg:grid-cols-[140px_1fr] gap-x-4 gap-y-2 text-sm">
      {rows.map(([k, v]) => (
        <React.Fragment key={k}>
          <dt className="text-gray-500">{k}</dt>
          <dd className="text-gray-900 break-words">{v || '—'}</dd>
        </React.Fragment>
      ))}
    </dl>
  </section>
);
export default TherapistRegisterWizard;
