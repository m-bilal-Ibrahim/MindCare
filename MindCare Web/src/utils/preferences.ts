// ============================================================
// MindCare — Settings kept on this device only (localStorage).
// Settings the backend stores are not here.
// ============================================================

import { useSyncExternalStore } from 'react';

const DEFAULTS = { enterSends: true, calm: false, desktopAlerts: false };
export type Preference = keyof typeof DEFAULTS;

const listeners = new Set<() => void>();
const keyOf = (name: Preference) => `mc_pref_${name}`;

export function getPreference(name: Preference): boolean {
  try {
    const saved = localStorage.getItem(keyOf(name));
    return saved === null ? DEFAULTS[name] : saved === '1';
  } catch {
    return DEFAULTS[name]; // storage blocked
  }
}

/** Calm mode switches every animation off, like the system's "reduce motion" (see index.css). */
const applyCalm = () => document.documentElement.classList.toggle('mc-calm', getPreference('calm'));
applyCalm();

export function setPreference(name: Preference, on: boolean) {
  try {
    localStorage.setItem(keyOf(name), on ? '1' : '0');
  } catch {
    return;
  }
  applyCalm();
  listeners.forEach((run) => run());
}

const subscribe = (run: () => void) => {
  listeners.add(run);
  window.addEventListener('storage', run);
  return () => {
    listeners.delete(run);
    window.removeEventListener('storage', run);
  };
};

export const usePreference = (name: Preference) => useSyncExternalStore(subscribe, () => getPreference(name));
