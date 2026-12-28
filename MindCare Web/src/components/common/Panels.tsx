// ============================================================
// MindCare — Side-by-side panels that share a row.
// Each panel is only as tall as its content. The shorter one stays still while
// the longer one scrolls; which one that is can change with the data.
// ============================================================

import React, { useEffect, useRef } from 'react';
import { cn } from '../../utils/cn';

interface PanelsProps {
  /** The grid and its columns. */
  className: string;
  children: React.ReactNode;
  /** Space kept above and below a still panel, in px. */
  gap?: number;
  as?: 'div' | 'main';
}

/** A panel with its own full-height background: mark it `data-fill` and give it one child, which stays still instead. */
const stillPart = (panel: Element) => (panel.hasAttribute('data-fill') ? panel.firstElementChild : panel) as HTMLElement | null;

const Panels: React.FC<PanelsProps> = ({ className, children, gap = 24, as: Tag = 'div' }) => {
  const ref = useRef<HTMLDivElement & HTMLElement>(null);

  useEffect(() => {
    const grid = ref.current;
    if (!grid) return;
    const header = document.querySelector('header');

    const place = () => {
      const stays = header && ['sticky', 'fixed'].includes(getComputedStyle(header).position);
      const under = (stays ? header.offsetHeight : 0) + gap;
      for (const panel of grid.children) {
        const el = stillPart(panel);
        // Taller than the screen: scroll until its end is visible, then hold it there.
        el?.style.setProperty('--panel-top', `${Math.min(under, window.innerHeight - el.offsetHeight - gap)}px`);
      }
    };

    const sizes = new ResizeObserver(place);
    const watch = () => {
      sizes.disconnect();
      if (header) sizes.observe(header);
      for (const panel of grid.children) {
        const el = stillPart(panel);
        if (el) sizes.observe(el);
      }
    };
    watch();
    const swaps = new MutationObserver(watch); // a panel replaced by another one
    swaps.observe(grid, { childList: true });
    window.addEventListener('resize', place);
    return () => {
      sizes.disconnect();
      swaps.disconnect();
      window.removeEventListener('resize', place);
    };
  }, [gap]);

  return (
    <Tag ref={ref} className={cn('mc-panels', className)}>
      {children}
    </Tag>
  );
};

export default Panels;
