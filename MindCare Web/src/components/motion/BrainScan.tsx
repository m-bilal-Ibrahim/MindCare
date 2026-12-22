// ============================================================
// MindCare — Hero "brain scan": a light sweeps across the card and a glowing
// brain draws itself, with neurons pulsing. Decorative only.
// Brain outline: Lucide "brain" icon paths (ISC licence).
// ============================================================

import React from 'react';
import { motion } from 'framer-motion';

const BRAIN_PATHS = [
  'M12 18V5',
  'M15 13a4.17 4.17 0 0 1-3-4 4.17 4.17 0 0 1-3 4',
  'M17.598 6.5A3 3 0 1 0 12 5a3 3 0 1 0-5.598 1.5',
  'M17.997 5.125a4 4 0 0 1 2.526 5.77',
  'M18 18a4 4 0 0 0 2-7.464',
  'M19.967 17.483A4 4 0 1 1 12 18a4 4 0 1 1-7.967-.517',
  'M6 18a4 4 0 0 1-2-7.464',
  'M6.003 5.125a4 4 0 0 0-2.526 5.77',
];

const NEURONS: [number, number][] = [[6.4, 6.5], [17.6, 6.5], [3.5, 11], [20.5, 11], [9, 13], [15, 13], [6, 18], [18, 18], [12, 9]];

const SCAN_SECONDS = 2.2;
const SCAN_EVERY = 7;

const BrainScan: React.FC<{ delay?: number }> = ({ delay = 0.6 }) => (
  <div className="absolute inset-0 pointer-events-none" aria-hidden="true">
    {/* Brain + neurons */}
    <motion.svg
      viewBox="0 0 24 24"
      className="absolute left-[24%] top-[46%] -translate-x-1/2 -translate-y-1/2 w-32 h-32 sm:w-44 sm:h-44"
      style={{ filter: 'drop-shadow(0 0 6px rgba(251,146,60,0.9)) drop-shadow(0 0 18px rgba(244,63,94,0.55))' }}
      animate={{ scale: [1, 1.04, 1] }}
      transition={{ duration: 5, repeat: Infinity, ease: 'easeInOut', delay: delay + SCAN_SECONDS }}
    >
      <defs>
        <linearGradient id="mc-brain" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stopColor="#FDBA74" />
          <stop offset="55%" stopColor="#FB7185" />
          <stop offset="100%" stopColor="#C084FC" />
        </linearGradient>
      </defs>
      {BRAIN_PATHS.map((d, i) => (
        <motion.path
          key={d}
          d={d}
          fill="none"
          stroke="url(#mc-brain)"
          strokeWidth={0.9}
          strokeLinecap="round"
          strokeLinejoin="round"
          initial={{ pathLength: 0, opacity: 0 }}
          animate={{ pathLength: 1, opacity: 1 }}
          transition={{ duration: 1.4, delay: delay + 0.15 + i * 0.12, ease: [0.65, 0, 0.35, 1] }}
        />
      ))}
      {NEURONS.map(([cx, cy], i) => (
        <motion.circle
          key={i}
          cx={cx}
          cy={cy}
          r={0.55}
          fill="#FFF7ED"
          initial={{ opacity: 0, scale: 0 }}
          animate={{ opacity: [0, 1, 0.35, 1], scale: [0, 1.6, 1, 1.25] }}
          transition={{ duration: 2.4, delay: delay + 1.2 + i * 0.11, repeat: Infinity, repeatType: 'reverse', ease: 'easeInOut' }}
          style={{ transformOrigin: `${cx}px ${cy}px` }}
        />
      ))}
    </motion.svg>

    {/* The scanning light: a bright line with a soft trail, sweeping left to right */}
    <motion.div
      className="absolute inset-y-0 w-24 -ml-24"
      initial={{ left: '0%', opacity: 0 }}
      animate={{ left: ['0%', '100%'], opacity: [0, 1, 1, 0] }}
      transition={{ duration: SCAN_SECONDS, delay, ease: 'easeInOut', times: [0, 0.1, 0.9, 1], repeat: Infinity, repeatDelay: SCAN_EVERY }}
    >
      <div className="absolute inset-0 bg-gradient-to-r from-transparent via-orange-300/10 to-orange-300/30" />
      <div className="absolute right-0 inset-y-0 w-[2px] bg-orange-200 shadow-[0_0_18px_4px_rgba(251,146,60,0.8)]" />
    </motion.div>
  </div>
);

export default BrainScan;
