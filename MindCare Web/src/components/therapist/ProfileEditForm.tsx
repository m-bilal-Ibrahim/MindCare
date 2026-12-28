// ============================================================
// MindCare — Edit your profile (PATCH /psychologists/me/).
// Licence number, issuer and qualifications are locked by the
// backend after registration, so they're shown read-only.
// ============================================================

import React, { useState } from 'react';
import Button from '../common/Button';
import CityField from '../forms/CityField';
import { ChipGroup, SelectField, TextAreaField, TextField } from '../forms/Fields';
import { bioError, cityError, yearsError } from '../forms/rules';
import { useReferenceOptions } from '../../hooks/useReferenceOptions';
import { flattenFieldErrors } from '../../services/api.service';
import { updateMyProfile, type MyPsychologistProfile } from '../../services/psychologist.service';
import {
  COUNTRY_OPTIONS,
  LANGUAGE_OPTIONS,
  SPECIALIZATION_FALLBACK,
  TIMEZONE_OPTIONS,
  sortCountries,
} from '../../utils/locale';
import { useUnsavedWarning } from '../../hooks/useUnsavedWarning';

const GENDER_OPTIONS = [
  { value: '', label: 'Not specified' },
  { value: 'female', label: 'Female' },
  { value: 'male', label: 'Male' },
  { value: 'other', label: 'Other' },
  { value: 'prefer_not_to_say', label: 'Prefer not to say' },
];

const toForm = (p: MyPsychologistProfile) => ({
  specializations: p.specializations.map((s) => s.slug),
  years_of_experience: p.years_of_experience?.toString() ?? '',
  languages: p.languages.map((l) => l.code),
  country: p.country?.code ?? '',
  city: p.city?.name ?? '',
  timezone: p.timezone,
  gender: p.gender ?? '',
  bio: p.bio,
});

type Form = ReturnType<typeof toForm>;

interface Props {
  profile: MyPsychologistProfile;
  onSaved: (profile: MyPsychologistProfile) => void;
}

const ProfileEditForm: React.FC<Props> = ({ profile, onSaved }) => {
  const [form, setForm] = useState<Form>(() => toForm(profile));
  const [errors, setErrors] = useState<Record<string, string | undefined>>({});
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<{ ok: boolean; text: string } | null>(null);
  useUnsavedWarning(JSON.stringify(form) !== JSON.stringify(toForm(profile)));

  const { options: specializations } = useReferenceOptions('specializations', SPECIALIZATION_FALLBACK);
  const { options: languages } = useReferenceOptions('languages', LANGUAGE_OPTIONS);
  const { options: countries } = useReferenceOptions('countries', COUNTRY_OPTIONS, sortCountries);
  const timezones = TIMEZONE_OPTIONS.some((t) => t.value === form.timezone)
    ? TIMEZONE_OPTIONS
    : [{ value: form.timezone, label: form.timezone }, ...TIMEZONE_OPTIONS];

  const set = <K extends keyof Form>(key: K, value: Form[K]) => {
    setForm((prev) => ({ ...prev, [key]: value }));
    setErrors((prev) => ({ ...prev, [key]: undefined }));
    setMessage(null);
  };
  const toggle = (key: 'specializations' | 'languages', value: string) =>
    set(key, form[key].includes(value) ? form[key].filter((v) => v !== value) : [...form[key], value]);

  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    const found = {
      years_of_experience: yearsError(form.years_of_experience) ?? undefined,
      specializations: form.specializations.length ? undefined : 'Pick at least one area you work with.',
      languages: form.languages.length ? undefined : 'Pick at least one language.',
      country: form.country ? undefined : 'Choose your country.',
      city: cityError(form.city) ?? undefined,
      bio: bioError(form.bio) ?? undefined,
    };
    setErrors(found);
    setMessage(null);
    if (Object.values(found).some(Boolean)) return;

    setSaving(true);
    const res = await updateMyProfile({
      ...form,
      years_of_experience: Number(form.years_of_experience),
      gender: form.gender || null,
    });
    setSaving(false);
    if (res.data) {
      setForm(toForm(res.data));
      onSaved(res.data);
      setMessage({ ok: true, text: 'Profile saved.' });
      return;
    }
    const fields = res.status === 400 ? flattenFieldErrors(res.errorBody) : {};
    setErrors(fields);
    const unplaced = Object.entries(fields).filter(([k]) => !(k in form));
    setMessage({
      ok: false,
      text: unplaced.length
        ? unplaced.map(([, v]) => v).join(' ')
        : Object.keys(fields).length
          ? 'Please fix the highlighted fields.'
          : res.error ?? 'Couldn’t save. Please try again.',
    });
  };

  return (
    <form onSubmit={save} noValidate className="bg-white rounded-2xl shadow-sm border border-gray-100 p-6 space-y-6">
      <h2 className="font-bold text-gray-900">Edit your profile</h2>

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-5">
        <TextField
          label="Years of experience"
          required
          inputMode="numeric"
          value={form.years_of_experience}
          onValue={(v) => set('years_of_experience', v.replace(/\D/g, '').slice(0, 2))}
          error={errors.years_of_experience}
        />
        <SelectField label="Gender" value={form.gender} onValue={(v) => set('gender', v)} options={GENDER_OPTIONS} error={errors.gender} />
        <SelectField
          label="Country"
          required
          value={form.country}
          onValue={(v) => {
            if (v !== form.country) set('city', ''); // a city belongs to one country
            set('country', v);
          }}
          options={countries}
          error={errors.country}
        />
        <CityField
          label="City"
          required
          country={form.country}
          value={form.city}
          onValue={(v) => set('city', v)}
          error={errors.city}
          maxLength={100}
        />
        <SelectField
          fieldClassName="sm:col-span-2"
          label="Time zone"
          required
          value={form.timezone}
          onValue={(v) => set('timezone', v)}
          options={timezones}
          error={errors.timezone}
        />
      </div>

      <ChipGroup
        label="I work with"
        required
        options={specializations}
        selected={form.specializations}
        onToggle={(v) => toggle('specializations', v)}
        error={errors.specializations}
      />
      <ChipGroup
        label="Languages you practise in"
        required
        options={languages}
        selected={form.languages}
        onToggle={(v) => toggle('languages', v)}
        error={errors.languages}
      />
      <TextAreaField data-multiline
        label="Short bio"
        rows={4}
        value={form.bio}
        onValue={(v) => set('bio', v)}
        error={errors.bio}
        hint="Optional, 30–2000 characters. Patients see this on your profile."
        maxLength={2000}
      />

      <div className="flex flex-wrap items-center gap-4">
        <Button type="submit" variant="primary" size="md" loading={saving}>
          Save changes
        </Button>
        {message && (
          <p role={message.ok ? 'status' : 'alert'} className={`text-sm ${message.ok ? 'text-emerald-700' : 'text-red-700'}`}>
            {message.text}
          </p>
        )}
      </div>
    </form>
  );
};

export default ProfileEditForm;
