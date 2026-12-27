// ============================================================
// MindCare — "The band" film (homepage)
// A dark, nearly full-width band. The film grows as it scrolls in, its edges
// melt into the background, it plays (silent) while on screen and pauses when it
// leaves. The bars under it are its scenes: they show progress and jump to a scene.
// ============================================================

import React, { useEffect, useRef, useState } from 'react';
import { motion, useInView, useReducedMotion, useScroll, useTransform } from 'framer-motion';
import { Maximize2, Pause, Play, Volume2, VolumeX } from 'lucide-react';
import Reveal from '../motion/Reveal';
import RiseText from '../motion/RiseText';
import { cn } from '../../utils/cn';

/** Scenes of /mindcare-band.mp4 and the second each one starts. */
const SCENES = [
  { label: 'Meet it', at: 0 },
  { label: 'Design', at: 1.46 },
  { label: 'Fit', at: 2.96 },
  { label: 'Light sensing', at: 4.46 },
  { label: 'Architecture', at: 6 },
  { label: 'Live readings', at: 8 },
  { label: 'Phone app', at: 10 },
  { label: 'MindCare', at: 12 },
];
const LENGTH = 15.02;

const sceneAt = (t: number) => SCENES.filter((s) => t >= s.at).length - 1;

const controlClass =
  'flex items-center justify-center w-10 h-10 sm:w-11 sm:h-11 rounded-full bg-gray-900/80 text-white ring-1 ring-white/15 hover:bg-gray-800';

const VideoSection: React.FC = () => {
  const reduce = useReducedMotion();
  const stageRef = useRef<HTMLDivElement>(null);
  const videoRef = useRef<HTMLVideoElement>(null);
  const barsRef = useRef<(HTMLSpanElement | null)[]>([]);
  const [wantsPlay, setWantsPlay] = useState(!reduce);
  const [muted, setMuted] = useState(true);
  const [scene, setScene] = useState(0);
  const onScreen = useInView(stageRef, { amount: 0.25 });

  const { scrollYProgress } = useScroll({ target: stageRef, offset: ['start end', 'start 0.2'] });
  const scale = useTransform(scrollYProgress, [0, 1], [0.86, 1]);

  // Play only while visible; coming back is always silent.
  useEffect(() => {
    const v = videoRef.current;
    if (!v) return;
    if (onScreen && wantsPlay) v.play().catch(() => {});
    else v.pause();
    if (!onScreen) setMuted(true);
  }, [onScreen, wantsPlay]);

  // Fill the scene bars every frame without re-rendering.
  useEffect(() => {
    if (!onScreen) return;
    let frame = 0;
    const tick = () => {
      const t = videoRef.current?.currentTime ?? 0;
      SCENES.forEach((s, i) => {
        const end = SCENES[i + 1]?.at ?? LENGTH;
        const done = Math.min(1, Math.max(0, (t - s.at) / (end - s.at)));
        barsRef.current[i]?.style.setProperty('transform', `scaleX(${done})`);
      });
      setScene(sceneAt(t));
      frame = requestAnimationFrame(tick);
    };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [onScreen]);

  const jumpTo = (i: number) => {
    if (videoRef.current) videoRef.current.currentTime = SCENES[i].at + 0.01;
    setWantsPlay(true);
  };

  const fullScreen = () => {
    const v = videoRef.current as (HTMLVideoElement & { webkitEnterFullscreen?: () => void }) | null;
    if (!v) return;
    if (v.requestFullscreen) v.requestFullscreen().catch(() => {});
    else v.webkitEnterFullscreen?.(); // iPhone
  };

  return (
    <section id="watch" className="py-12 px-2 sm:px-4 scroll-mt-16" aria-labelledby="watch-heading">
      <div className="rounded-[2rem] sm:rounded-[2.5rem] bg-[#0B0807] text-white overflow-hidden px-4 sm:px-8 lg:px-12 pt-12 sm:pt-16 pb-10 sm:pb-14">
        <div className="max-w-[90rem] mx-auto">
          <div className="grid lg:grid-cols-2 gap-6 lg:gap-16 items-end mb-6 sm:mb-10">
            <div>
              <p className="inline-flex items-center gap-2 rounded-full bg-white/10 px-3 py-1.5 text-xs font-semibold mb-5">
                <span className="w-1.5 h-1.5 rounded-full bg-orange-500" aria-hidden="true" />
                The MindCare Band
              </p>
              <h2 id="watch-heading" className="text-4xl sm:text-5xl font-black leading-tight">
                <RiseText>
                  Worn on your wrist,
                  <br />
                  <em className="text-orange-400" style={{ fontFamily: "'Playfair Display', serif" }}>
                    in step with your mind.
                  </em>
                </RiseText>
              </h2>
            </div>
            <Reveal>
              <p className="text-gray-300 leading-relaxed max-w-xl lg:ml-auto">
                The band we are building follows your heart rate, breathing and movement. The readings go to the MindCare app
                on your phone, so your psychologist can see the trends between sessions.
              </p>
            </Reveal>
          </div>

          <div ref={stageRef}>
            <motion.div className="relative aspect-video" style={reduce ? undefined : { scale }}>
              <video
                ref={videoRef}
                src="/mindcare-band.mp4"
                poster="/mindcare-band-poster.jpg"
                muted={muted}
                loop
                playsInline
                preload="none"
                aria-label="Concept film of the MindCare Band: the design, the light sensors, the parts inside, the readings on its screen and the phone app"
                className="absolute inset-0 w-full h-full object-cover"
              />
              {/* Edges melt into the section: one still shadow, so nothing is redrawn while the film plays */}
              <div
                className="absolute -inset-px pointer-events-none shadow-[inset_0_0_16px_6px_#0B0807] sm:shadow-[inset_0_0_60px_22px_#0B0807]"
                aria-hidden="true"
              />

              <div className="absolute inset-x-3 bottom-3 sm:inset-x-8 sm:bottom-8 flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => setWantsPlay((p) => !p)}
                  aria-label={wantsPlay ? 'Pause the film' : 'Play the film'}
                  className={controlClass}
                >
                  {wantsPlay ? <Pause size={16} fill="currentColor" /> : <Play size={16} fill="currentColor" className="ml-0.5" />}
                </button>
                <span className="hidden sm:flex items-center gap-2 h-11 rounded-full bg-gray-900/80 ring-1 ring-white/15 pl-1.5 pr-4 text-xs font-semibold">
                  <span className="flex items-center justify-center h-8 min-w-8 rounded-full bg-orange-500 text-gray-950 font-bold">
                    {scene + 1}
                  </span>
                  {SCENES[scene].label}
                </span>
                <button
                  type="button"
                  onClick={() => setMuted((m) => !m)}
                  aria-label={muted ? 'Turn the sound on' : 'Turn the sound off'}
                  className={cn(controlClass, 'ml-auto')}
                >
                  {muted ? <VolumeX size={16} /> : <Volume2 size={16} />}
                </button>
                <button type="button" onClick={fullScreen} aria-label="Watch the film full screen" className={controlClass}>
                  <Maximize2 size={16} />
                </button>
              </div>
            </motion.div>
          </div>

          <ol className="grid grid-cols-8 gap-1.5 sm:gap-3 mt-4 sm:mt-6">
            {SCENES.map((s, i) => (
              <li key={s.label}>
                <button
                  type="button"
                  onClick={() => jumpTo(i)}
                  aria-label={`Go to scene ${i + 1}: ${s.label}`}
                  aria-current={i === scene || undefined}
                  className="block w-full py-2 text-left"
                >
                  <span className="block h-1 rounded-full bg-white/15 overflow-hidden">
                    <span
                      ref={(el) => {
                        barsRef.current[i] = el;
                      }}
                      className="block h-full rounded-full bg-orange-500 origin-left"
                      style={{ transform: 'scaleX(0)' }}
                    />
                  </span>
                  <span className={cn('block mt-2 text-[11px] font-semibold', i === scene ? 'text-white' : 'text-gray-400')}>
                    {i + 1}
                    <span className="hidden lg:inline"> · {s.label}</span>
                  </span>
                </button>
              </li>
            ))}
          </ol>

          <p className="text-xs text-gray-400 leading-relaxed max-w-3xl mt-6">
            A concept film. The band is still in development and is not a medical device. The readings on its screens are
            simulated, and it also shows some, like temperature, that are not part of our current plan.
          </p>
        </div>
      </div>
    </section>
  );
};

export default VideoSection;
