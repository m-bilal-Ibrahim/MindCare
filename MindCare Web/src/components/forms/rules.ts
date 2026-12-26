// ============================================================
// MindCare — Psychologist form rules
// Same order and messages as MindCare Backend/docs/validation-rules.md.
// The backend checks everything again (and also "too common" and
// "too similar to your name / email" passwords).
// ============================================================

import { normalizeSingleLine, validateFreeText, validatePersonName } from '../../utils/validation';

export const PASSWORD_MIN = 8;

/** Backend password rules that can be checked while typing. */
export function passwordError(value: string): string | null {
  if (!value) return 'Password is required.';
  if (value.length < PASSWORD_MIN) return `This password is too short. It must contain at least ${PASSWORD_MIN} characters.`;
  if (/^\d+$/.test(value)) return 'This password is entirely numeric.';
  return null;
}

export function licenseNumberError(value: string): string | null {
  const text = normalizeSingleLine(value);
  if (!text) return 'License number is required.';
  if (!/^[\p{L}\p{M}\p{N} ./-]+$/u.test(text)) {
    return 'License number can only contain letters, numbers, spaces, dots (.), slashes (/) and hyphens (-).';
  }
  if (text.length < 3 || text.length > 64) return 'License number must be between 3 and 64 characters.';
  if (!/\p{N}/u.test(text)) return 'License number must contain at least one number.';
  return null;
}

export function authorityError(value: string): string | null {
  const text = normalizeSingleLine(value);
  if (!text) return 'Issuing authority is required.';
  if (!/^[\p{L}\p{M}\p{N} &,.'’()/-]+$/u.test(text)) {
    return "Issuing authority can only contain letters, numbers, spaces and & , . ' - ( ) /";
  }
  if (text.length < 2 || text.length > 150) return 'Issuing authority must be between 2 and 150 characters.';
  if ((text.match(/\p{L}/gu) ?? []).length < 2) return 'Issuing authority must contain at least 2 letters.';
  return null;
}

export function qualificationsError(value: string): string | null {
  if (!value.trim()) return 'Qualifications is required.';
  return validateFreeText(value, 'Qualifications', 10, 1000);
}

export function yearsError(value: string): string | null {
  const years = Number(value);
  return value.trim() === '' || !Number.isInteger(years) || years < 0 || years > 60
    ? 'Years of experience must be a whole number between 0 and 60.'
    : null;
}

export const cityError = (value: string) => validatePersonName(value, 'City');

/** Optional field: empty passes. */
export const bioError = (value: string) => validateFreeText(value, 'Bio', 30, 2000);
