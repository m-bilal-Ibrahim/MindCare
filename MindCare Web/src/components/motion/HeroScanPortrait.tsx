// ============================================================
// MindCare — Hero portrait with an anatomy scan
// The portrait focuses in, then a glowing line sweeps from the left and stops in
// the middle: behind it the face becomes skull and brain (half face, half anatomy).
// Afterwards the line follows the pointer, and the card tilts in 3D.
// Images: public/hero-face.jpg and public/hero-anatomy.jpg (same framing, AI-generated
// by the MindCare team). Decorative: hidden from screen readers.
// ============================================================

import React, { useEffect, useRef, useState } from 'react';
import { imgSkeleton } from '../common/Skeleton';
import { animate, motion, useMotionValue, useReducedMotion, useSpring, useTransform } from 'framer-motion';

const EASE = [0.16, 1, 0.3, 1] as const;

const HeroScanPortrait: React.FC<{ play?: boolean; delay?: number }> = ({ play = true, delay = 1.1 }) => {
  const reduce = useReducedMotion();
  const ref = useRef<HTMLDivElement>(null);
  const [ready, setReady] = useState(false); // sweep finished: pointer now drives the line

  // Scan position, 0..100 (% from the left). The spring makes pointer moves glide.
  const target = useMotionValue(0);
  const scan = useSpring(target, { stiffness: 140, damping: 24, mass: 0.6 });
  const clip = useTransform(scan, (p) => `inset(0 ${100 - p}% 0 0)`);
  const lineX = useTransform(scan, (p) => `${p}%`);
  const lineOpacity = useTransform(scan, [0, 3], [0, 1]);

  // Tilt and parallax from the pointer (0..1 in each axis, 0.5 = centre).
  const mx = useMotionValue(0.5);
  const my = useMotionValue(0.5);
  const springy = { stiffness: 160, damping: 20 };
  const rotateY = useSpring(useTransform(mx, [0, 1], [-7, 7]), springy);
  const rotateX = useSpring(useTransform(my, [0, 1], [6, -6]), springy);
  const shiftX = useSpring(useTransform(mx, [0, 1], [10, -10]), springy);
  const shiftY = useSpring(useTransform(my, [0, 1], [8, -8]), springy);
  // A soft light twice the card's size, slid around under the pointer (never repainted).
  const glareX = useTransform(mx, [0, 1], ['-50%', '0%']);
  const glareY = useTransform(my, [0, 1], ['-50%', '0%']);

  useEffect(() => {
    if (!play) return;
    if (reduce) {
      target.jump(50);
      scan.jump(50);
      setReady(true);
      return;
    }
    const controls = animate(target, 50, { duration: 2.2, delay, ease: [0.65, 0, 0.35, 1] });
    controls.then(() => setReady(true));
    return () => controls.stop();
  }, [play, delay, reduce, scan, target]);

  const onMove = (e: React.PointerEvent) => {
    if (reduce || e.pointerType !== 'mouse') return;
    const r = ref.current?.getBoundingClientRect();
    if (!r) return;
    const x = (e.clientX - r.left) / r.width;
    const y = (e.clientY - r.top) / r.height;
    mx.set(x);
    my.set(y);
    if (ready) target.set(Math.min(94, Math.max(6, x * 100)));
  };
  const onLeave = () => {
    mx.set(0.5);
    my.set(0.5);
    if (ready) target.set(50);
  };

  const layer = { x: shiftX, y: shiftY };
  const imgClass = 'absolute inset-0 h-full w-full object-cover';

  return (
    <motion.div
      ref={ref}
      onPointerMove={onMove}
      onPointerLeave={onLeave}
      aria-hidden="true"
      className="relative mx-auto h-full aspect-[4/5] max-w-full"
      style={{ perspective: 1100 }}
      initial={{ opacity: 0, y: 50, scale: 0.9 }}
      animate={{ opacity: 1, y: 0, scale: 1 }}
      transition={{ duration: 1.3, ease: EASE }}
    >
      {/* Warm halo behind the card */}
      <div className="absolute -inset-6 rounded-[3rem] bg-gradient-to-br from-orange-300/40 via-rose-300/30 to-purple-300/30 blur-3xl" />

      <motion.div
        className="relative h-full w-full rounded-[2rem] overflow-hidden shadow-2xl shadow-gray-900/30 ring-1 ring-black/5 bg-[#E7D4C3]"
        style={{ rotateX, rotateY }}
      >
        {/* Face */}
        <motion.div className="mc-skeleton absolute inset-[-3%]" style={layer} initial={{ scale: 1.25 }} animate={{ scale: 1 }} transition={{ duration: 2, ease: EASE }}>
          <img src="/hero-face.jpg" alt="" {...imgSkeleton} className={imgClass} />
        </motion.div>

        {/* Anatomy, shown only left of the line */}
        <motion.div className="absolute inset-0" style={{ clipPath: clip }}>
          <motion.div className="absolute inset-[-3%]" style={layer} initial={{ scale: 1.25 }} animate={{ scale: 1 }} transition={{ duration: 2, ease: EASE }}>
            <img src="/hero-anatomy.jpg" alt="" className={imgClass} />
          </motion.div>
          {/* Fine scan lines and a cool tint on the scanned side */}
          <div
            className="absolute inset-0 opacity-20"
            style={{ backgroundImage: 'repeating-linear-gradient(0deg, rgba(255,255,255,0.35) 0 1px, transparent 1px 4px)' }}
          />
          <div className="absolute inset-0 bg-gradient-to-r from-sky-500/15 to-transparent" />
        </motion.div>

        {/* The scanning line */}
        <motion.div className="absolute inset-0" style={{ x: lineX, opacity: lineOpacity }}>
          <div className="absolute inset-y-0 right-full w-28 bg-gradient-to-l from-orange-200/35 to-transparent" />
          <div className="absolute inset-y-0 -left-px w-[3px] bg-white shadow-[0_0_14px_3px_rgba(255,255,255,0.9),0_0_40px_8px_rgba(251,146,60,0.75)]" />
          {/* Handle: appears once the line can be moved */}
          <motion.div
            className="absolute top-1/2 -left-5 -mt-5 w-10 h-10 rounded-full bg-white/95 shadow-lg flex items-center justify-center text-gray-900 text-xs font-black"
            initial={{ scale: 0, opacity: 0 }}
            animate={ready ? { scale: 1, opacity: 1 } : { scale: 0, opacity: 0 }}
            transition={{ type: 'spring', stiffness: 320, damping: 18 }}
          >
            ‹ ›
          </motion.div>
        </motion.div>

        {/* Pointer glare and a soft bottom shade */}
        <motion.div
          className="absolute top-0 left-0 w-[200%] h-[200%] pointer-events-none will-change-transform"
          style={{ x: glareX, y: glareY, background: 'radial-gradient(closest-side, rgba(255,255,255,0.22), transparent 60%)' }}
        />
        <div className="absolute inset-x-0 bottom-0 h-1/3 bg-gradient-to-t from-gray-900/35 to-transparent pointer-events-none" />

        {/* Status chip */}
        <div className="absolute top-4 left-4 flex items-center gap-2 rounded-full bg-gray-900/80 px-3 py-1.5 text-[10px] font-bold tracking-widest uppercase text-white">
          <span className="relative flex h-2 w-2">
            <span className="absolute inline-flex h-full w-full rounded-full bg-orange-400 opacity-75 animate-ping" />
            <span className="relative inline-flex h-2 w-2 rounded-full bg-orange-400" />
          </span>
          {ready ? 'Mind · body' : 'Scanning'}
        </div>
      </motion.div>
    </motion.div>
  );
};

export default HeroScanPortrait;
