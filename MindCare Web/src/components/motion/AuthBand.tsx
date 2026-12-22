// ============================================================
// MindCare — Dark header of the sign-up and sign-in cards: slow-shifting warm
// gradient, floating spheres and a running heartbeat line. The title fades and
// focuses in whenever `titleKey` changes.
// ============================================================

import React from 'react';
import { AnimatePresence, motion } from 'framer-motion';

interface AuthBandProps {
  eyebrow: string;
  /** Change it to animate in a new title (e.g. the sign-up step). */
  titleKey: string | number;
  /** The page's main heading is h1; inside a page that has one, use h2. */
  as?: 'h1' | 'h2';
  children: React.ReactNode;
}

const SPHERES = ['w-28 h-28 -right-6 top-4', 'w-12 h-12 right-24 top-3', 'w-8 h-8 right-32 bottom-8'];
const BEAT = 'M0 26 H150 l10 -14 l10 26 l9 -20 l7 8 H400';

const AuthBand: React.FC<AuthBandProps> = ({ eyebrow, titleKey, as = 'h2', children }) => {
  const Title = as === 'h1' ? motion.h1 : motion.h2;
  return (
    <div className="relative overflow-hidden rounded-t-3xl text-white px-6 sm:px-8 pt-7 pb-10 min-h-[11rem]">
      <motion.div
        className="absolute inset-0"
        style={{ backgroundImage: 'linear-gradient(120deg, #111827 0%, #431407 35%, #881337 65%, #111827 100%)', backgroundSize: '220% 220%' }}
        animate={{ backgroundPosition: ['0% 50%', '100% 50%', '0% 50%'] }}
        transition={{ duration: 14, repeat: Infinity, ease: 'easeInOut' }}
        aria-hidden="true"
      />
      {SPHERES.map((pos, i) => (
        <motion.span
          key={pos}
          aria-hidden="true"
          className={`absolute rounded-full shadow-2xl ${pos}`}
          style={{ background: 'radial-gradient(circle at 30% 28%, #FFEDD5 0%, #FB923C 32%, #E11D48 72%, #4C0519 100%)' }}
          animate={{ y: [0, i % 2 ? 8 : -10, 0] }}
          transition={{ duration: 5 + i * 1.5, repeat: Infinity, ease: 'easeInOut' }}
        />
      ))}
      <svg className="absolute left-0 bottom-3 w-full h-10" viewBox="0 0 400 40" preserveAspectRatio="none" aria-hidden="true">
        <path d={BEAT} fill="none" stroke="rgba(255,255,255,0.12)" strokeWidth="1.5" />
        <motion.path
          d={BEAT}
          fill="none"
          stroke="#FDBA74"
          strokeWidth="2"
          strokeLinecap="round"
          pathLength={1}
          strokeDasharray="0.18 1"
          animate={{ strokeDashoffset: [0.18, -1] }}
          transition={{ duration: 2.6, repeat: Infinity, ease: 'linear' }}
          style={{ filter: 'drop-shadow(0 0 4px rgba(251,146,60,0.9))' }}
        />
      </svg>

      <div className="relative">
        <span className="inline-block text-[10px] font-bold tracking-[0.2em] uppercase bg-white/10 border border-white/20 rounded-full px-3 py-1 mb-4">
          {eyebrow}
        </span>
        <AnimatePresence mode="wait" initial={false}>
          <Title
            key={titleKey}
            className="text-3xl sm:text-4xl font-black leading-tight"
            initial={{ opacity: 0, y: 14, filter: 'blur(4px)' }}
            animate={{ opacity: 1, y: 0, filter: 'blur(0px)' }}
            exit={{ opacity: 0, y: -10 }}
            transition={{ duration: 0.4, ease: [0.16, 1, 0.3, 1] }}
          >
            {children}
          </Title>
        </AnimatePresence>
      </div>
    </div>
  );
};

/** Accent word in an AuthBand title. */
export const BandAccent: React.FC<{ children: React.ReactNode }> = ({ children }) => (
  <em className="text-orange-300" style={{ fontFamily: "'Playfair Display', serif" }}>
    {children}
  </em>
);

export default AuthBand;
