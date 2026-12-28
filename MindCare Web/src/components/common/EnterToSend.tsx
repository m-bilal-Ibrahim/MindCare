// ============================================================
// MindCare — Enter sends, everywhere.
// Text boxes: Enter sends the form, Shift+Enter starts a new line.
// `data-multiline` (clinical notes and other long text): Enter is a new line and
// Ctrl+Enter sends, so nobody saves half a note by accident.
// Fields outside a <form>: wrap them in [data-enter] and mark the button data-enter-go.
// ============================================================

import { useEffect } from 'react';
import { getPreference } from '../../utils/preferences';

const EnterToSend: React.FC = () => {
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== 'Enter' || e.isComposing || e.defaultPrevented || e.altKey) return;
      const el = e.target;
      const area = el instanceof HTMLTextAreaElement;
      const line = el instanceof HTMLInputElement && !/^(checkbox|radio|button|submit|file|range)$/.test(el.type);
      if (!area && !line) return;
      if (area) {
        if (e.shiftKey) return;
        const asked = e.ctrlKey || e.metaKey;
        if (!asked && (el.hasAttribute('data-multiline') || !getPreference('enterSends'))) return;
      } else if (el.form) return; // the browser already does this

      const go = el.form
        ? el.form.querySelector<HTMLButtonElement>('button[type="submit"], button:not([type])')
        : el.closest('[data-enter]')?.querySelector<HTMLButtonElement>('button[data-enter-go]');
      if (!go) return;
      e.preventDefault();
      if (!e.repeat) go.click(); // a disabled button ignores this
    };
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, []);
  return null;
};

export default EnterToSend;
