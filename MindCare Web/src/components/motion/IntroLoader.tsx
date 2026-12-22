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
      // Letters glide up and come into focus, one after another.
      await animate(
        '.mc-letter',
        { y: ['100%', '0%'], opacity: [0, 1], filter: ['blur(6px)', 'blur(0px)'] },
        { duration: 0.9, delay: (i: number) => 0.2 + i * 0.05, ease: [0.16, 1, 0.3, 1] }
      );
      // The dot drops in with one soft bounce.
      await animate(
        '.mc-dot',
        { y: [-60, 0, -10, 0], scaleX: [0.9, 1.12, 0.97, 1], scaleY: [1.1, 0.88, 1.03, 1], opacity: [0, 1, 1, 1] },
        { duration: 0.8, ease: 'easeOut', times: [0, 0.5, 0.75, 1] }
      );
      await animate('.mc-dot', { scale: [1, 1.35] }, { duration: 0.35, delay: 0.25, ease: [0.16, 1, 0.3, 1] });
      if (cancelled) return;

      // Open a circle from the dot's centre: a growing transparent hole in the overlay.
      const r = dotRef.current?.getBoundingClientRect();
      const x = r ? r.left + r.width / 2 : window.innerWidth / 2;
      const y = r ? r.top + r.height / 2 : window.innerHeight / 2;
      scope.current.style.setProperty('--x', `${x}px`);
      scope.current.style.setProperty('--y', `${y}px`);
      onReveal();
      // The name fades; the dot stays and the opening grows out of it, edged by a glowing ring.
      animate('.mc-letter, .mc-logo', { opacity: 0, filter: 'blur(4px)' }, { duration: 0.45, ease: 'easeOut' });
      animate('.mc-dot', { opacity: 0 }, { duration: 0.25, delay: 0.15 });
      animate('.mc-ring', { opacity: [0, 1, 1, 0] }, { duration: 1.2, times: [0, 0.08, 0.7, 1] });
      await animate(scope.current, { '--r': ['0px', `${Math.hypot(window.innerWidth, window.innerHeight)}px`] }, { duration: 1.2, ease: [0.76, 0, 0.24, 1] });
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
      className="fixed inset-0 z-[100] pointer-events-none"
      style={{ '--r': '0px', '--x': '50%', '--y': '50%' } as React.CSSProperties}
    >
    <div
      className="absolute inset-0 flex items-center justify-center bg-gray-900 pointer-events-auto"
      style={{ maskImage: hole, WebkitMaskImage: hole }}
    >
      {/* Soft warm glow behind the word, same colours as the hero */}
      <div className="absolute w-[36rem] h-[36rem] rounded-full bg-gradient-to-br from-orange-500/25 via-rose-500/20 to-purple-500/10 blur-3xl animate-breathe" />
      <div className="mc-word relative flex items-end gap-3 sm:gap-4">
        <motion.img
          src="/mindcare-mark.png"
          alt=""
          className="mc-logo w-12 h-12 sm:w-16 sm:h-16 rounded-full bg-[#F5F0E8] p-1 object-contain self-center"
          initial={{ opacity: 0, scale: 0.8 }}
          animate={{ opacity: 1, scale: 1 }}
          transition={{ duration: 0.9, ease: [0.16, 1, 0.3, 1] }}
        />
        <span className="flex text-5xl sm:text-7xl font-black tracking-tight text-[#F5F0E8] leading-none">
          {WORD.split('').map((ch, i) => (
            <span key={i} className="inline-block overflow-hidden pb-[0.12em] -mb-[0.12em]">
              <span className="mc-letter inline-block origin-bottom-left" style={{ transform: 'translateY(100%)', opacity: 0 }}>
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
    {/* Ring on the edge of the opening, centred on the dot */}
    <div
      className="mc-ring absolute rounded-full border-[3px] border-orange-400 opacity-0 shadow-[0_0_30px_6px_rgba(251,146,60,0.65),inset_0_0_24px_2px_rgba(251,146,60,0.45)]"
      style={{
        left: 'var(--x)',
        top: 'var(--y)',
        width: 'calc(var(--r) * 2 + 14px)',
        height: 'calc(var(--r) * 2 + 14px)',
        transform: 'translate(-50%, -50%)',
      }}
    />
    </div>
  );
};

export default IntroLoader;
