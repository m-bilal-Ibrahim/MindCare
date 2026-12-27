// ============================================================
// MindCare — Opening intro (homepage, once per browser tab)
// "MindCare" rises letter by letter, the orange dot drops in and bounces,
// then the dot itself grows into a circle that opens onto the page underneath.
// The page is already mounted and settled behind the dark screen. The opening is a
// square picture of a hole that is scaled up, with four dark panels sliding away
// around it: transforms only, so the GPU runs it and nothing is redrawn per frame.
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

const OPEN_MS = 1100;
const DARK = '#111827';
const TEXTURE = 1024;
/** Hole radius as a share of half the square; the rest is a dark margin the panels overlap. */
const HOLE = 0.94;

/** Draw the square once: dark corners, a see-through circle and a glowing ring on its edge. */
function drawHole(canvas: HTMLCanvasElement) {
  const ctx = canvas.getContext('2d');
  if (!ctx) return;
  const c = TEXTURE / 2;
  const circle = () => {
    ctx.beginPath();
    ctx.arc(c, c, c * HOLE, 0, Math.PI * 2);
  };
  ctx.fillStyle = DARK;
  ctx.fillRect(0, 0, TEXTURE, TEXTURE);
  ctx.globalCompositeOperation = 'destination-out';
  circle();
  ctx.fill();
  ctx.globalCompositeOperation = 'source-over';
  for (const [width, alpha] of [[26, 0.12], [14, 0.25], [5, 0.95]]) {
    ctx.lineWidth = width;
    ctx.strokeStyle = `rgba(251, 146, 60, ${alpha})`;
    circle();
    ctx.stroke();
  }
}

interface IntroLoaderProps {
  /** Called once the page is fully uncovered. */
  onReveal: () => void;
}

const IntroLoader: React.FC<IntroLoaderProps> = ({ onReveal }) => {
  const [scope, animate] = useAnimate();
  const coverRef = useRef<HTMLDivElement>(null);
  const openingRef = useRef<HTMLDivElement>(null);
  const holeRef = useRef<HTMLCanvasElement>(null);
  const dotRef = useRef<HTMLSpanElement>(null);
  const [done, setDone] = useState(false);

  useEffect(() => {
    try {
      window.sessionStorage.setItem(SEEN_KEY, '1');
    } catch {
      /* storage blocked: the intro just plays again next time */
    }
    document.documentElement.classList.remove('mc-intro'); // the cover is on screen now (see index.html)
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    let cancelled = false;
    drawHole(holeRef.current!);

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
      if (cancelled) return;

      // Give the scrollbar back now, so the page doesn't shift once the circle has opened.
      document.body.style.overflow = prevOverflow;
      const dot = dotRef.current!.getBoundingClientRect();
      const x = dot.left + dot.width / 2;
      const y = dot.top + dot.height / 2;
      // The panels' own size: window.innerWidth would include the scrollbar and leave a gap.
      const { clientWidth: w, clientHeight: h } = openingRef.current!;
      // Half the square's side when the hole is the dot, and when it has left the screen.
      const from = dot.width / 2 / HOLE;
      const to = (Math.hypot(Math.max(x, w - x), Math.max(y, h - y)) + 30) / HOLE;

      // Speeds up gently and never slows down before it has left the screen.
      const timing: KeyframeAnimationOptions = { duration: OPEN_MS, easing: 'cubic-bezier(0.12, 0, 0.39, 0)', fill: 'both' };
      const [square, fill, top, bottom, left, right] = Array.from(openingRef.current!.querySelectorAll<HTMLElement>('[data-piece]'));
      const scaled = (half: number) => `translate(${x - TEXTURE / 2}px, ${y - TEXTURE / 2}px) scale(${(half * 2) / TEXTURE})`;
      const slide = (el: HTMLElement, at: (half: number) => string) =>
        el.animate([{ transform: at(from) }, { transform: at(to) }], timing);
      const opening = slide(square, scaled);
      // Panels overlap the square's dark margin a little, so no hairline shows between them.
      const lap = (half: number) => half * 0.98;
      slide(top, (r) => `translate(0px, ${y - h - lap(r)}px)`);
      slide(bottom, (r) => `translate(0px, ${y + lap(r)}px)`);
      slide(left, (r) => `translate(${x - w - lap(r)}px, 0px)`);
      slide(right, (r) => `translate(${x + lap(r)}px, 0px)`);
      // The orange dot thins out into the page as it grows.
      fill.animate([{ opacity: 1 }, { opacity: 0 }], { duration: OPEN_MS * 0.5, easing: 'ease-in', fill: 'both' });

      openingRef.current!.style.visibility = 'visible';
      coverRef.current!.style.visibility = 'hidden';
      dotRef.current!.style.visibility = 'hidden';
      animate('.mc-letter, .mc-logo', { opacity: 0 }, { duration: 0.35, ease: 'easeOut' });

      await opening.finished.catch(() => {});
      if (cancelled) return;
      setDone(true);
      onReveal();
    })();

    return () => {
      cancelled = true;
      document.body.style.overflow = prevOverflow;
    };
    // Runs once, on mount.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  if (done) return null;

  return (
    <div ref={scope} aria-hidden="true" className="fixed inset-0 z-[100] flex items-center justify-center">
      <div ref={coverRef} className="absolute inset-0" style={{ backgroundColor: DARK }}>
        {/* Soft warm glow behind the word, same colours as the hero */}
        <div
          className="absolute inset-0"
          style={{ background: 'radial-gradient(circle 420px at center, rgb(190 50 70 / 0.3), rgb(150 45 90 / 0.16) 50%, transparent)' }}
        />
      </div>
      <div ref={openingRef} className="absolute inset-0 overflow-hidden invisible">
        <div data-piece className="absolute top-0 left-0 will-change-transform" style={{ width: TEXTURE, height: TEXTURE }}>
          <canvas ref={holeRef} width={TEXTURE} height={TEXTURE} className="absolute inset-0" />
          <span data-piece className="absolute rounded-full bg-orange-500 will-change-[opacity]" style={{ inset: `${(1 - HOLE) * 50}%` }} />
        </div>
        {['top', 'bottom', 'left', 'right'].map((side) => (
          <div key={side} data-piece className="absolute inset-0 will-change-transform" style={{ backgroundColor: DARK }} />
        ))}
      </div>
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
  );
};

export default IntroLoader;
