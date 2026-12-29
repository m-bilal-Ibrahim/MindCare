// ============================================================
// MindCare — NGO sign-up (For NGOs page)
// Submits POST /accounts/register/ with role "ngo" and the nested
// profile the backend expects. NGO accounts start "pending" until an
// admin approves them.
// ============================================================

import React, { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { CheckCircle2, X } from 'lucide-react';
import Button from '../common/Button';
import PasswordStrengthMeter from '../common/PasswordStrengthMeter';
import { SkeletonLines } from '../common/Skeleton';
import { AdultConfirm, ChipGroup, SelectField, TextAreaField, TextField } from '../forms/Fields';
import CityField from '../forms/CityField';
import { ROUTES } from '../../constants';
import { register, flattenFieldErrors, getProvinces, sendSignupEmailCode, type CityOption } from '../../services/api.service';
import {
  validateEmail,
  validatePassword,
  validatePasswordConfirmation,
  validateRequiredText,
  sanitizeText,
  MAX_LENGTHS,
} from '../../utils/validation';
import { COUNTRY_OPTIONS, DEFAULT_TIMEZONE, TIMEZONE_OPTIONS, sortCountries, toE164, type Option } from '../../utils/locale';
import { useReferenceOptions } from '../../hooks/useReferenceOptions';
import type { NgoProfile, RegisterPayload } from '../../types';

// Same rule as the backend's contact_phone: Pakistani mobile (+92 3…) or landline / UAN.
const PK_PHONE = /^\+92(3\d{9}|[24-9]\d{7,10})$/;
const toPkPhone = (raw: string) => toE164(raw.trim()).replace(/^00/, '+').replace(/^0(?=[1-9])/, '+92');

const initial = {
  full_name: '',
  email: '',
  password: '',
  confirm: '',
  adult: false,
  organization_name: '',
  registration_number: '',
  registration_country: 'PK',
  registering_authority: '',
  country: 'PK',
  city: '',
  timezone: DEFAULT_TIMEZONE,
  contact_phone: '',
  official_email: '',
  website: '',
  description: '',
  nationwide: false,
  provinces: [] as string[],
  cities: [] as CityOption[],
};

type FormState = typeof initial;
type Errors = Record<string, string | undefined>;

// Backend field limits (NGORegistrationProfileSerializer)
const LIMITS = { org: 200, regNumber: 64, authority: 200, city: 120, description: 2000 };

const NgoRegisterForm: React.FC = () => {
  const [form, setForm] = useState<FormState>(initial);
  const [errors, setErrors] = useState<Errors>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [honeypot, setHoneypot] = useState(''); // hidden field — real users never fill this in
  const [submitting, setSubmitting] = useState(false);
  const [submitted, setSubmitted] = useState(false);
  // Live country list — the API only accepts codes from it
  const { options: countries } = useReferenceOptions('countries', COUNTRY_OPTIONS, sortCountries);
  const [provinces, setProvinces] = useState<Option[] | null>(null);
  const [citySearch, setCitySearch] = useState('');
  useEffect(() => {
    getProvinces().then((res) => setProvinces(res.data?.map((p) => ({ value: p.code, label: p.name })) ?? []));
  }, []);

  // Email code: sent on the first Continue; 404 means the backend doesn't ask for one.
  const [codeOff, setCodeOff] = useState(false);
  const [codeSentTo, setCodeSentTo] = useState<string | null>(null);
  const [code, setCode] = useState('');
  const [resendIn, setResendIn] = useState(0);
  const codeInput = useRef<HTMLInputElement>(null);
  const email = form.email.trim().toLowerCase();
  const codeOpen = !codeOff && codeSentTo === email;
  useEffect(() => {
    if (resendIn <= 0) return;
    const t = setTimeout(() => setResendIn((n) => n - 1), 1000);
    return () => clearTimeout(t);
  }, [resendIn]);
  useEffect(() => {
    if (codeSentTo) codeInput.current?.focus();
  }, [codeSentTo]);

  const clear = (key: string) => errors[key] && setErrors((prev) => ({ ...prev, [key]: undefined }));
  const set = <K extends keyof FormState>(key: K, errorKey: string = `profile.${key}`) => (value: FormState[K]) => {
    setForm((prev) => ({ ...prev, [key]: value }));
    clear(errorKey);
  };
  const setCoverage = (patch: Partial<Pick<FormState, 'nationwide' | 'provinces' | 'cities'>>) => {
    setForm((prev) => ({ ...prev, ...patch }));
    setErrors((prev) => Object.fromEntries(Object.entries(prev).filter(([k]) => !k.startsWith('profile.coverage'))));
  };

  const validate = (): Errors => {
    const next: Errors = {
      full_name: validateRequiredText(form.full_name, 'Contact name') ?? undefined,
      email: validateEmail(form.email) ?? undefined,
      password: validatePassword(form.password) ?? undefined,
      confirm: validatePasswordConfirmation(form.password, form.confirm) ?? undefined,
      is_adult_confirmed: form.adult ? undefined : 'You must be 18 or older to register.',
      'profile.organization_name': validateRequiredText(form.organization_name, 'Organisation name', LIMITS.org) ?? undefined,
      'profile.registration_number':
        validateRequiredText(form.registration_number, 'Registration number', LIMITS.regNumber) ?? undefined,
      'profile.registering_authority':
        validateRequiredText(form.registering_authority, 'Registering authority', LIMITS.authority) ?? undefined,
      'profile.city': validateRequiredText(form.city, 'City', LIMITS.city) ?? undefined,
      'profile.contact_phone': PK_PHONE.test(toPkPhone(form.contact_phone))
        ? undefined
        : 'Enter a Pakistani mobile or landline number (e.g. 03001234567 or 0421234567).',
      'profile.official_email': validateEmail(form.official_email) ?? undefined,
      'profile.website':
        form.website.trim() && !/^https?:\/\/[^\s.]+\.[^\s]+$/i.test(form.website.trim())
          ? 'Enter a full web address starting with https://'
          : undefined,
      'profile.description':
        form.description.length > LIMITS.description ? `Keep this under ${LIMITS.description} characters.` : undefined,
    };
    if (!form.nationwide && !form.provinces.length && !form.cities.length)
      next['profile.coverage'] = 'Choose all of Pakistan, at least one province or at least one city.';
    return next;
  };

  const buildPayload = (): RegisterPayload => {
    const profile: NgoProfile = {
      organization_name: sanitizeText(form.organization_name),
      registration_number: form.registration_number.trim(),
      registration_country: form.registration_country,
      registering_authority: sanitizeText(form.registering_authority),
      country: form.country,
      city: sanitizeText(form.city),
      timezone: form.timezone,
      contact_phone: toPkPhone(form.contact_phone),
      official_email: form.official_email.trim().toLowerCase(),
      website: form.website.trim(),
      description: sanitizeText(form.description),
      coverage: form.nationwide ? { nationwide: true } : { provinces: form.provinces, cities: form.cities.map((c) => c.id) },
    };
    // Optional fields: leave the keys out when empty.
    if (!profile.website) delete profile.website;
    if (!profile.description) delete profile.description;
    return {
      email,
      ...(codeOpen ? { email_code: code } : {}),
      password: form.password,
      full_name: sanitizeText(form.full_name),
      role: 'ngo',
      is_adult_confirmed: true,
      profile,
    };
  };

  /** True when the backend doesn't ask for codes and sign-up can go straight on. */
  const sendCode = async (): Promise<boolean> => {
    setSubmitting(true);
    setFormError(null);
    const res = await sendSignupEmailCode(email, 'ngo');
    setSubmitting(false);
    if (res.status === 404) {
      setCodeOff(true);
      return true;
    }
    if (!res.data) {
      const fe = flattenFieldErrors(res.errorBody);
      if (fe.email) setErrors((prev) => ({ ...prev, email: fe.email }));
      setFormError(fe.email ? 'Please fix the highlighted fields.' : res.error ?? 'Couldn’t send the code. Please try again.');
      return false;
    }
    setCode('');
    setCodeSentTo(email);
    setResendIn(res.data.resend_in ?? 60);
    setErrors((prev) => ({ ...prev, email_code: undefined }));
    return false;
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    // Bots fill every field, including hidden ones — pretend success.
    if (honeypot) {
      setSubmitted(true);
      return;
    }

    const found = validate();
    if (Object.values(found).some(Boolean)) {
      setErrors(found);
      setFormError('Please fix the highlighted fields.');
      return;
    }

    setErrors({});
    if (!codeOff && !codeOpen && !(await sendCode())) return;
    if (codeOpen && !/^\d{6}$/.test(code)) {
      setErrors({ email_code: 'Enter the 6-digit code from the email.' });
      return;
    }

    setSubmitting(true);
    setFormError(null);
    const res = await register(buildPayload());
    setSubmitting(false);

    if (res.data) {
      setSubmitted(true);
      return;
    }
    if (res.status === 400 && res.errorBody) {
      const fieldErrors = flattenFieldErrors(res.errorBody);
      setErrors(fieldErrors);
      setFormError(fieldErrors._ ?? (fieldErrors.email_code ? 'Check the code from your email, or ask for a new one.' : 'Please fix the highlighted fields.'));
      return;
    }
    setFormError(res.error ?? 'Something went wrong. Please try again.');
  };

  if (submitted) {
    return (
      <div className="py-6 text-center">
        <CheckCircle2 size={44} className="mx-auto text-emerald-500 mb-4" aria-hidden="true" />
        <p className="text-gray-900 font-semibold mb-2">Registration received.</p>
        <p className="text-sm text-gray-500 max-w-sm mx-auto">
          Your NGO account is <strong>pending admin approval</strong>. We&apos;ll be in touch at{' '}
          {form.email.trim().toLowerCase() || 'your email'} once it has been reviewed.
        </p>
      </div>
    );
  }

  const e = (key: string) => errors[key];
  // The backend may answer on coverage itself or on one of its lists.
  const coverageError = Object.entries(errors).find(([k, v]) => v && k.startsWith('profile.coverage'))?.[1];

  return (
    <form onSubmit={handleSubmit} className="space-y-8" noValidate>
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

      {formError && (
        <p role="alert" className="text-sm text-red-700 bg-red-50 border border-red-100 rounded-xl px-4 py-3">
          {formError}
        </p>
      )}

      <Section title="Contact person" note="The person who will sign in for your organisation.">
        <TextField fieldClassName="sm:col-span-2" label="Full name" required value={form.full_name} onValue={set('full_name', 'full_name')} error={e('full_name')} autoComplete="name" maxLength={MAX_LENGTHS.shortText} />
        <TextField fieldClassName="sm:col-span-2" label="Sign-in email" required type="email" inputMode="email" value={form.email} onValue={set('email', 'email')} error={e('email')} autoComplete="email" maxLength={MAX_LENGTHS.email} />
        <div>
          <TextField label="Password" required type="password" value={form.password} onValue={set('password', 'password')} error={e('password')} autoComplete="new-password" maxLength={MAX_LENGTHS.password} />
          <PasswordStrengthMeter password={form.password} />
        </div>
        <TextField label="Confirm password" required type="password" value={form.confirm} onValue={set('confirm', 'confirm')} error={e('confirm')} autoComplete="new-password" maxLength={MAX_LENGTHS.password} />
      </Section>

      <Section title="Organisation">
        <TextField fieldClassName="sm:col-span-2" label="Organisation name" required value={form.organization_name} onValue={set('organization_name')} error={e('profile.organization_name')} autoComplete="organization" maxLength={MAX_LENGTHS.shortText} />
        <TextField label="Registration number" required value={form.registration_number} onValue={set('registration_number')} error={e('profile.registration_number')} maxLength={LIMITS.regNumber} placeholder="SECP-0001" />
        <SelectField label="Registered in" required value={form.registration_country} onValue={set('registration_country')} options={countries} error={e('profile.registration_country')} />
        <TextField fieldClassName="sm:col-span-2" label="Registering authority" required value={form.registering_authority} onValue={set('registering_authority')} error={e('profile.registering_authority')} maxLength={MAX_LENGTHS.shortText} placeholder="SECP" />
        <SelectField label="Country" required value={form.country} onValue={set('country')} options={countries} error={e('profile.country')} />
        <TextField label="City" required value={form.city} onValue={set('city')} error={e('profile.city')} autoComplete="address-level2" maxLength={MAX_LENGTHS.shortText} placeholder="Karachi" />
        <SelectField fieldClassName="sm:col-span-2" label="Time zone" required value={form.timezone} onValue={set('timezone')} options={TIMEZONE_OPTIONS} error={e('profile.timezone')} />
        <TextField label="Contact phone" required type="tel" inputMode="tel" value={form.contact_phone} onValue={set('contact_phone')} error={e('profile.contact_phone')} autoComplete="tel" placeholder="03001234567" hint="The Pakistani number people in need will call." />
        <TextField label="Official email" required type="email" inputMode="email" value={form.official_email} onValue={set('official_email')} error={e('profile.official_email')} maxLength={MAX_LENGTHS.email} placeholder="info@yourngo.org" />
        <TextField fieldClassName="sm:col-span-2" label="Website" type="url" inputMode="url" value={form.website} onValue={set('website')} error={e('profile.website')} autoComplete="url" placeholder="https://yourngo.org" hint="Optional." />
        <TextAreaField data-multiline fieldClassName="sm:col-span-2" label="What you do" rows={4} value={form.description} onValue={set('description')} error={e('profile.description')} maxLength={LIMITS.description} placeholder="In one paragraph: who you serve, and what you offer." hint="Optional." />
      </Section>

      <div className="space-y-5">
        <div>
          <h3 className="text-xs font-bold tracking-widest text-gray-900 uppercase mb-1">Where you help people</h3>
          <p className="text-xs text-gray-500">We show your number to people in these places when they ask for help.</p>
        </div>
        <ChipGroup
          label="Coverage"
          required
          options={[
            { value: 'all', label: 'All of Pakistan' },
            { value: 'some', label: 'Some provinces or cities' },
          ]}
          selected={[form.nationwide ? 'all' : 'some']}
          onToggle={(v) => setCoverage({ nationwide: v === 'all' })}
          error={coverageError}
        />
        {!form.nationwide && (
          <>
            {provinces === null ? (
              <SkeletonLines lines={2} />
            ) : provinces.length > 0 ? (
              <ChipGroup
                label="Provinces and territories"
                options={provinces}
                selected={form.provinces}
                onToggle={(v) =>
                  setCoverage({ provinces: form.provinces.includes(v) ? form.provinces.filter((x) => x !== v) : [...form.provinces, v] })
                }
              />
            ) : (
              <p className="text-xs text-gray-500">The province list couldn’t load. Choose cities below, or reload the page.</p>
            )}
            <div>
              <CityField
                label="Cities"
                country="PK"
                value={citySearch}
                onValue={setCitySearch}
                onPick={(city) => {
                  setCitySearch('');
                  if (!form.cities.some((c) => c.id === city.id)) setCoverage({ cities: [...form.cities, city] });
                }}
                hint="Search and pick as many as you need."
                placeholder="Lahore"
              />
              {form.cities.length > 0 && (
                <ul className="mt-3 flex flex-wrap gap-2" aria-label="Chosen cities">
                  {form.cities.map((c) => (
                    <li key={c.id} className="inline-flex items-center gap-1.5 rounded-full bg-gray-900 text-white text-sm font-semibold pl-4 pr-2 py-1.5">
                      {c.name}
                      <button
                        type="button"
                        onClick={() => setCoverage({ cities: form.cities.filter((x) => x.id !== c.id) })}
                        aria-label={`Remove ${c.name}`}
                        className="p-1 rounded-full hover:bg-white/20"
                      >
                        <X size={13} />
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </>
        )}
      </div>

      <AdultConfirm checked={form.adult} onChange={set('adult', 'is_adult_confirmed')} error={e('is_adult_confirmed')} />

      {codeOpen && (
        <div className="rounded-2xl border border-orange-100 bg-orange-50/60 p-5">
          <p className="text-sm font-bold text-gray-900 mb-1">Check your email</p>
          <p className="text-sm text-gray-600 mb-4">
            If this email can be used, a code is on its way to <strong>{email}</strong>. It has 6 digits and expires in 15 minutes. Already
            have a MindCare account?{' '}
            <Link to={ROUTES.THERAPIST_LOGIN} className="font-semibold text-gray-900 underline underline-offset-2">
              Sign in
            </Link>{' '}
            or{' '}
            <Link to={ROUTES.FORGOT_PASSWORD} state={{ email }} className="font-semibold text-gray-900 underline underline-offset-2">
              reset your password
            </Link>
            .
          </p>
          <label htmlFor="ngo-email-code" className="block text-xs font-bold tracking-wide uppercase text-gray-700 mb-2">
            Verification code
          </label>
          <input
            id="ngo-email-code"
            ref={codeInput}
            value={code}
            onChange={(ev) => {
              setCode(ev.target.value.replace(/\D/g, '').slice(0, 6));
              clear('email_code');
            }}
            inputMode="numeric"
            autoComplete="one-time-code"
            maxLength={6}
            aria-invalid={!!e('email_code')}
            aria-describedby={e('email_code') ? 'ngo-email-code-error' : undefined}
            placeholder="••••••"
            className="w-full max-w-[15rem] rounded-xl border border-gray-200 bg-white px-4 py-3 text-center text-2xl font-black tracking-[0.5em] text-gray-900 focus:outline-none focus:ring-2 focus:ring-orange-400"
          />
          {e('email_code') && (
            <p id="ngo-email-code-error" role="alert" className="mt-2 text-xs font-semibold text-red-600">
              {e('email_code')}
            </p>
          )}
          <button
            type="button"
            onClick={sendCode}
            disabled={resendIn > 0 || submitting}
            title={resendIn > 0 ? `You can resend in ${resendIn}s` : submitting ? 'Please wait…' : undefined}
            className="mt-4 block text-xs font-semibold text-gray-700 underline underline-offset-2 disabled:text-gray-400 disabled:no-underline"
          >
            {resendIn > 0 ? `Resend code in ${resendIn}s` : 'Resend code'}
          </button>
        </div>
      )}

      <div className="flex flex-col sm:flex-row items-stretch sm:items-center justify-between gap-4 pt-2">
        <p className="text-xs text-gray-500">An admin reviews every NGO before the account is activated.</p>
        <Button type="submit" variant="primary" size="md" className="shrink-0" loading={submitting}>
          {codeOpen || codeOff ? 'Register →' : 'Continue →'}
        </Button>
      </div>
    </form>
  );
};

const Section: React.FC<{ title: string; note?: string; children: React.ReactNode }> = ({ title, note, children }) => (
  <div>
    <h3 className="text-xs font-bold tracking-widest text-gray-900 uppercase mb-1">{title}</h3>
    {note && <p className="text-xs text-gray-500 mb-4">{note}</p>}
    <div className={`grid grid-cols-1 sm:grid-cols-2 gap-4 ${note ? '' : 'mt-4'}`}>{children}</div>
  </div>
);

export default NgoRegisterForm;
