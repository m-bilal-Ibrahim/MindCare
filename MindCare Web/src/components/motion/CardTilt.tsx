// ============================================================
// MindCare — The homepage cards' hover (TiltCard) for every other card:
// lifts, tilts towards the pointer, and a warm light follows it.
// One listener for the whole site; the look is under [data-tilt] in index.css.
// ============================================================

import { useEffect } from 'react';
import { getPreference } from '../../utils/preferences';

const CARD = [
  '[data-card]',
  ':is(.rounded-2xl, .rounded-3xl):is(.bg-white, .p-4, .p-5, .p-6, .p-8)',
  ':is(div, li).rounded-xl.border:is(.p-3, .p-4)',
].join(',');
const NOT_A_CARD = '.absolute, .fixed, [role="dialog"], [data-tilt-own], .px-4.py-3';
const FIELD = 'input:not([type="checkbox"], [type="radio"]), textarea, select';

const CardTilt: React.FC = () => {
  useEffect(() => {
    const calm = window.matchMedia('(prefers-reduced-motion: reduce)');
    let card: HTMLElement | null = null;
    let box = new DOMRect(); // where the card rests, so lifting it can't slide it off the pointer

    const drop = () => {
      card?.setAttribute('data-tilt', 'off');
      card = null;
    };

    const onMove = (e: PointerEvent) => {
      if (e.pointerType !== 'mouse' || calm.matches || getPreference('calm') || e.buttons) return;
      const found = (e.target as Element).closest?.<HTMLElement>(`${CARD}, [data-tilt-own]`) ?? null;
      const next = found && !found.matches(NOT_A_CARD) ? found : null;
      const overRest = e.clientX >= box.left && e.clientX <= box.right && e.clientY >= box.top && e.clientY <= box.bottom;
      if (next !== card && !(card && !next && !found && overRest)) {
        drop();
        if (!next) return;
        card = next;
        box = next.getBoundingClientRect();
      }
      if (!card) return;

      const x = Math.min(1, Math.max(0, (e.clientX - box.left) / box.width));
      const y = Math.min(1, Math.max(0, (e.clientY - box.top) / box.height));
      const size = Math.max(box.width, box.height);
      // Big cards turn less, so their edges move as far as a small card's. A card being typed in stays flat.
      const typing = document.activeElement?.matches(FIELD) && card.contains(document.activeElement);
      const turn = typing ? 0 : Math.min(1, 420 / size) * (card.querySelector(FIELD) ? 0.5 : 1);
      const s = card.style;
      s.setProperty('--tilt-x', `${(0.5 - y) * 16 * turn}deg`);
      s.setProperty('--tilt-y', `${(x - 0.5) * 18 * turn}deg`);
      s.setProperty('--tilt-depth', `${Math.max(900, size * 2)}px`);
      s.setProperty('--tilt-scale', `${typing ? 1 : 1 + Math.min(0.025, 10 / size)}`);
      s.setProperty('--tilt-lift', typing ? '0px' : '-10px');
      s.setProperty('--light-x', `${x * 100}%`);
      s.setProperty('--light-y', `${y * 100}%`);
      card.setAttribute('data-tilt', 'on');
    };

    document.addEventListener('pointermove', onMove, { passive: true });
    document.addEventListener('scroll', drop, { passive: true, capture: true });
    document.documentElement.addEventListener('pointerleave', drop);
    return () => {
      document.removeEventListener('pointermove', onMove);
      document.removeEventListener('scroll', drop, { capture: true });
      document.documentElement.removeEventListener('pointerleave', drop);
    };
  }, []);
  return null;
};

export default CardTilt;
