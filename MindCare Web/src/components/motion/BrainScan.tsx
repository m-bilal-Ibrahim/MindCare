// ============================================================
// MindCare — Hero "head scan": a bright line sweeps across the card and, behind it,
// reveals a head with its brain showing (x-ray style). Holds, fades, repeats.
// Picture: Pixabay #2836404 by geralt, Pixabay Content License (background made
// transparent and cropped). Decorative only.
// ============================================================

import React, { useEffect } from 'react';
import { animate, motion, useMotionValue, useTransform } from 'framer-motion';

const SWEEP = 2.4; // seconds for the line to cross
const HOLD = 3.5; // seconds the revealed head stays
const PAUSE = 2; // seconds of plain video before the next scan

const BrainScan: React.FC<{ delay?: number }> = ({ delay = 0.8 }) => {
  const progress = useMotionValue(0); // 0..100: how far the line has travelled
  const shown = useMotionValue(1); // fades the revealed layer out between scans
  const clip = useTransform(progress, (p) => `inset(0 ${100 - p}% 0 0)`);
  const left = useTransform(progress, (p) => `${p}%`);
  const lineOpacity = useTransform(progress, [0, 4, 96, 100], [0, 1, 1, 0]);

  useEffect(() => {
    let stopped = false;
    const wait = (s: number) => new Promise((r) => setTimeout(r, s * 1000));
    (async () => {
      await wait(delay);
      while (!stopped) {
        shown.set(1);
        await animate(progress, 100, { duration: SWEEP, ease: [0.45, 0, 0.55, 1] });
        await wait(HOLD);
        if (stopped) break;
        await animate(shown, 0, { duration: 0.8, ease: 'easeInOut' });
        progress.set(0);
        await wait(PAUSE);
      }
    })();
    return () => {
      stopped = true;
    };
  }, [delay, progress, shown]);

  return (
    <div className="absolute inset-0 pointer-events-none" aria-hidden="true">
      {/* Revealed layer: video dimmed to "x-ray" blue, head and brain on top */}
      <motion.div className="absolute inset-0" style={{ clipPath: clip, opacity: shown }}>
        <div className="absolute inset-0 bg-gradient-to-b from-slate-950/80 via-indigo-950/70 to-slate-950/85" />
        <div
          className="absolute inset-0 opacity-30"
          style={{
            backgroundImage:
              'linear-gradient(rgba(125,211,252,0.18) 1px, transparent 1px), linear-gradient(90deg, rgba(125,211,252,0.18) 1px, transparent 1px)',
            backgroundSize: '22px 22px',
          }}
        />
        <motion.img
          src="/head-brain-scan.png"
          alt=""
          className="absolute left-1/2 top-1/2 -translate-x-1/2 -translate-y-1/2 h-[82%] w-auto"
          style={{ filter: 'drop-shadow(0 0 10px rgba(56,189,248,0.6)) drop-shadow(0 0 22px rgba(251,146,60,0.35))' }}
          animate={{ scale: [1, 1.025, 1] }}
          transition={{ duration: 3, repeat: Infinity, ease: 'easeInOut' }}
        />
      </motion.div>

      {/* The scanning line with a soft trail */}
      <motion.div className="absolute inset-y-0 w-24 -ml-24" style={{ left, opacity: lineOpacity }}>
        <div className="absolute inset-0 bg-gradient-to-r from-transparent via-sky-300/10 to-sky-300/30" />
        <div className="absolute right-0 inset-y-0 w-[2px] bg-sky-100 shadow-[0_0_18px_5px_rgba(56,189,248,0.85)]" />
      </motion.div>
    </div>
  );
};

export default BrainScan;
