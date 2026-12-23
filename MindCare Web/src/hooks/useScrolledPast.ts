// ============================================================
// MindCare — Custom Hook: useScrolledPast
// True once the page is scrolled past `px`. Re-renders only when that changes,
// not on every scroll step.
// ============================================================

import { useState, useEffect } from 'react';

export function useScrolledPast(px: number): boolean {
  const [past, setPast] = useState(false);

  useEffect(() => {
    const check = () => setPast(window.scrollY > px);
    check();
    window.addEventListener('scroll', check, { passive: true });
    return () => window.removeEventListener('scroll', check);
  }, [px]);

  return past;
}
