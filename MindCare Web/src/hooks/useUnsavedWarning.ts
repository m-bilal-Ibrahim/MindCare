// ============================================================
// MindCare — Warn before unsaved typing is lost: reload/close,
// links, browser Back, and anything that calls confirmLeave().
// (BrowserRouter has no useBlocker, so this listens itself.)
// ============================================================

import { useEffect } from 'react';

const QUESTION = 'You have unsaved changes. Leave without saving them?';
const dirtyForms = new Set<symbol>();

/** True when nothing is unsaved, or the person agrees to lose it. Call before leaving from code. */
export function confirmLeave() {
  if (!dirtyForms.size) return true;
  if (!window.confirm(QUESTION)) return false;
  dirtyForms.clear();
  return true;
}

const onBeforeUnload = (e: BeforeUnloadEvent) => {
  if (dirtyForms.size) e.preventDefault();
};

const onClick = (e: MouseEvent) => {
  if (!dirtyForms.size || e.button !== 0 || e.ctrlKey || e.metaKey || e.shiftKey) return;
  const link = (e.target as Element).closest?.('a[href]') as HTMLAnchorElement | null;
  if (!link || link.target === '_blank' || link.hasAttribute('download')) return;
  if (link.href === window.location.href || link.getAttribute('href')!.startsWith('#')) return;
  if (!confirmLeave()) {
    e.preventDefault();
    e.stopPropagation();
  }
};

// The router numbers history entries (state.idx), which says how to step back again.
let index = 0;
let returning = false;
const onPopState = (e: PopStateEvent) => {
  if (returning) {
    returning = false;
    e.stopImmediatePropagation(); // the router never saw us leave
    return;
  }
  const delta = index - (window.history.state?.idx ?? index);
  if (delta && !confirmLeave()) {
    e.stopImmediatePropagation();
    returning = true;
    window.history.go(delta);
  }
};

window.addEventListener('beforeunload', onBeforeUnload);
document.addEventListener('click', onClick, true);
window.addEventListener('popstate', onPopState, true);

export function useUnsavedWarning(dirty: boolean) {
  useEffect(() => {
    if (!dirty) return;
    const key = Symbol();
    index = window.history.state?.idx ?? 0;
    dirtyForms.add(key);
    return () => {
      dirtyForms.delete(key);
    };
  }, [dirty]);
}
