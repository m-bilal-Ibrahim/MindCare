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

function identifierError(value: string, label: string, missing: string): string | null {
  const text = normalizeSingleLine(value);
  if (!text) return missing;
  if (!/^[\p{L}\p{M}\p{N} ./-]+$/u.test(text)) {
    return `${label} can only contain letters, numbers, spaces, dots (.), slashes (/) and hyphens (-).`;
  }
  if (text.length < 3 || text.length > 64) return `${label} must be between 3 and 64 characters.`;
  if (!/\p{N}/u.test(text)) return `${label} must contain at least one number.`;
  return null;
}

export const licenseNumberError = (value: string) => identifierError(value, 'License number', 'License number is required.');

export const ahpcNumberError = (value: string) =>
  identifierError(value, 'AHPC registration number', 'Enter your AHPC registration number.');

/** Digits as typed or pasted → 12345-1234567-1. */
export function formatCnic(value: string): string {
  const d = value.replace(/\D/g, '').slice(0, 13);
  return [d.slice(0, 5), d.slice(5, 12), d.slice(12)].filter(Boolean).join('-');
}

export function cnicError(value: string): string | null {
  if (!value) return 'Enter your CNIC or NICOP number.';
  return /^\d{5}-\d{7}-\d$/.test(value) ? null : 'Enter a 13-digit CNIC or NICOP number (e.g. 12345-1234567-1).';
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
