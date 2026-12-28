// ============================================================
// MindCare — Card with a heavy hover: lifts, tilts towards the pointer in 3D,
// and a warm light follows the pointer. Children can use the "rest" / "hover"
// variants (e.g. an image that zooms, an icon that pops).
// ============================================================

import React, { useRef } from 'react';
import { motion, useMotionValue, useReducedMotion, useSpring, useTransform } from 'framer-motion';
import { cn } from '../../utils/cn';

const TiltCard: React.FC<{ children: React.ReactNode; className?: string }> = ({ children, className }) => {
  const reduce = useReducedMotion();
  const ref = useRef<HTMLElement>(null);
  const mx = useMotionValue(0.5);
  const my = useMotionValue(0.5);
  const springy = { stiffness: 220, damping: 18 };
  const rotateY = useSpring(useTransform(mx, [0, 1], [-9, 9]), springy);
  const rotateX = useSpring(useTransform(my, [0, 1], [8, -8]), springy);
  const light = useTransform([mx, my], ([x, y]: number[]) =>
    `radial-gradient(380px circle at ${x * 100}% ${y * 100}%, rgba(251,146,60,0.16), rgba(244,63,94,0.06) 40%, transparent 65%)`
  );

  const onMove = (e: React.PointerEvent) => {
    if (reduce || e.pointerType !== 'mouse') return;
    const r = ref.current?.getBoundingClientRect();
    if (!r) return;
    mx.set((e.clientX - r.left) / r.width);
    my.set((e.clientY - r.top) / r.height);
  };
  const onLeave = () => {
    mx.set(0.5);
    my.set(0.5);
  };

  return (
    <motion.article
      ref={ref}
      data-tilt-own
      onPointerMove={onMove}
      onPointerLeave={onLeave}
      className={cn('relative h-full', className)}
      style={reduce ? undefined : { rotateX, rotateY, transformPerspective: 900 }}
      initial="rest"
      animate="rest"
      whileHover="hover"
      variants={{
        rest: { y: 0, scale: 1, boxShadow: '0 1px 3px rgba(17,24,39,0.06)' },
        hover: { y: -10, scale: 1.025, boxShadow: '0 28px 50px -18px rgba(124,45,18,0.35)' },
      }}
      transition={{ type: 'spring', stiffness: 260, damping: 20 }}
    >
      {children}
      <motion.span
        aria-hidden="true"
        className="pointer-events-none absolute inset-0 rounded-[inherit]"
        style={{ background: light }}
        variants={{ rest: { opacity: 0 }, hover: { opacity: 1 } }}
        transition={{ duration: 0.3 }}
      />
    </motion.article>
  );
};

/** Icon or badge inside a TiltCard: pops and tilts when the card is hovered. */
export const hoverPop = {
  rest: { scale: 1, rotate: 0 },
  hover: { scale: 1.15, rotate: -8, transition: { type: 'spring', stiffness: 400, damping: 12 } },
} as const;

export default TiltCard;
