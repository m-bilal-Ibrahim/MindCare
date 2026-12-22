// ============================================================
// MindCare — Opening intro (homepage, once per browser tab)
// "MindCare" rises letter by letter, the orange dot drops in and bounces,
// then a circle opens from the dot and reveals the page underneath.
// ============================================================

import React, { useEffect, useRef, useState } from 'react';
import { motion, useAnimate } from 'framer-motion';

const SEEN_KEY = 'mc_intro_seen';
const WORD = 'MindCare';

/** Play only on the first homepage visit in this tab, and never for people who ask for less motion. */
export function shouldPlayIntro(): boolean {
  try {
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return false;
    return !window.sessionStorage.getItem(SEEN_KEY);
  } catch {
    return false;
  }
}

interface IntroLoaderProps {
  /** Called when the circle starts opening: mount the hero now so its own entrance plays. */
  onReveal: () => void;
}

const IntroLoader: React.FC<IntroLoaderProps> = ({ onReveal }) => {
  const [scope, animate] = useAnimate();
  const dotRef = useRef<HTMLSpanElement>(null);
  const [done, setDone] = useState(false);

  useEffect(() => {
    try {
      window.sessionStorage.setItem(SEEN_KEY, '1');
    } catch {
      /* storage blocked: the intro just plays again next time */
    }
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    let cancelled = false;

    (async () => {
      await animate('.mc-letter', { y: ['110%', '0%'], rotate: [8, 0] }, { duration: 0.7, delay: (i: number) => 0.15 + i * 0.06, ease: [0.22, 1, 0.36, 1] });
      // The dot falls in and bounces, squashing as it lands.
      await animate(
        '.mc-dot',
        { y: [-140, 0, -34, 0, -12, 0], scaleX: [0.8, 1.35, 0.9, 1.15, 0.95, 1], scaleY: [1.25, 0.7, 1.1, 0.85, 1.05, 1], opacity: [0, 1, 1, 1, 1, 1] },
        { duration: 1.05, ease: 'easeOut', times: [0, 0.38, 0.58, 0.74, 0.88, 1] }
      );
      await animate('.mc-dot', { scale: [1, 1.8] }, { duration: 0.25, ease: 'easeOut' });
      if (cancelled) return;

      // Open a circle from the dot's centre: a growing transparent hole in the overlay.
      const r = dotRef.current?.getBoundingClientRect();
      const x = r ? r.left + r.width / 2 : window.innerWidth / 2;
      const y = r ? r.top + r.height / 2 : window.innerHeight / 2;
      scope.current.style.setProperty('--x', `${x}px`);
      scope.current.style.setProperty('--y', `${y}px`);
      onReveal();
      animate('.mc-word', { opacity: 0, scale: 0.92 }, { duration: 0.35 });
      await animate(scope.current, { '--r': ['0px', `${Math.hypot(window.innerWidth, window.innerHeight)}px`] }, { duration: 0.95, ease: [0.65, 0, 0.35, 1] });
      if (!cancelled) setDone(true);
    })();

    return () => {
      cancelled = true;
      document.body.style.overflow = prevOverflow;
    };
    // Runs once, on mount.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (done) document.body.style.overflow = '';
  }, [done]);

  if (done) return null;

  const hole = 'radial-gradient(circle at var(--x) var(--y), transparent var(--r), #000 calc(var(--r) + 1px))';
  return (
    <div
      ref={scope}
      aria-hidden="true"
      className="fixed inset-0 z-[100] flex items-center justify-center bg-gray-900"
      style={{ '--r': '0px', '--x': '50%', '--y': '50%', maskImage: hole, WebkitMaskImage: hole } as React.CSSProperties}
    >
      {/* Soft warm glow behind the word, same colours as the hero */}
      <div className="absolute w-[36rem] h-[36rem] rounded-full bg-gradient-to-br from-orange-500/25 via-rose-500/20 to-purple-500/10 blur-3xl animate-breathe" />
      <div className="mc-word relative flex items-end gap-3 sm:gap-4">
        <motion.img
          src="/mindcare-mark.png"
          alt=""
          className="w-12 h-12 sm:w-16 sm:h-16 rounded-full bg-[#F5F0E8] p-1 object-contain self-center"
          initial={{ scale: 0, rotate: -90 }}
          animate={{ scale: 1, rotate: 0 }}
          transition={{ type: 'spring', stiffness: 260, damping: 16 }}
        />
        <span className="flex text-5xl sm:text-7xl font-black tracking-tight text-[#F5F0E8] leading-none">
          {WORD.split('').map((ch, i) => (
            <span key={i} className="inline-block overflow-hidden pb-[0.12em] -mb-[0.12em]">
              <span className="mc-letter inline-block origin-bottom-left" style={{ transform: 'translateY(110%)' }}>
                {ch}
              </span>
            </span>
          ))}
          <span
            ref={dotRef}
            className="mc-dot inline-block self-end mb-[0.08em] ml-1 w-[0.22em] h-[0.22em] rounded-full bg-orange-500 opacity-0 origin-bottom"
          />
        </span>
      </div>
    </div>
  );
};

export default IntroLoader;
