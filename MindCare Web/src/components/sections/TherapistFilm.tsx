// ============================================================
// MindCare — Short film on the For Therapists page: one quiet scene for each point in
// the list beside it, shown as MindCare's own cards on the site's warm background.
// Movement is CSS only (.film-* in index.css). Everything is sized in em and the stage
// is always 64em wide, so the film scales like a video.
// ============================================================

import React, { useEffect, useRef, useState } from 'react';
import { AnimatePresence, motion, useInView } from 'framer-motion';
import { Bell, Check, HeartHandshake, Mic, Pause, Phone, Play, Sparkles, type LucideIcon } from 'lucide-react';
import type { TherapistFeature } from '../../types';
import { cn } from '../../utils/cn';
import { usePreference } from '../../utils/preferences';

const SCENE_MS = 6500;
const at = (s: number): React.CSSProperties => ({ animationDelay: `${s}s` });

const Card: React.FC<{ className?: string; children: React.ReactNode }> = ({ className, children }) => (
  <div className={cn('film-rise rounded-[1.6em] bg-white border border-gray-900/5 shadow-[0_2.2em_4.5em_-2em_rgb(124_45_18/0.35)] p-[2.2em]', className)}>{children}</div>
);

const Label: React.FC<{ children: React.ReactNode; className?: string }> = ({ children, className }) => (
  <p className={cn('text-[1.05em] font-semibold tracking-[0.16em] uppercase text-gray-500', className)}>{children}</p>
);

const Tick: React.FC<{ delay: number }> = ({ delay }) => (
  <span className="film-fade w-[2em] h-[2em] rounded-full bg-emerald-600 text-white flex items-center justify-center shrink-0" style={at(delay)}>
    <Check size="1.2em" strokeWidth={3} />
  </span>
);

/** One state gives way to the next in the same place. */
const Swap: React.FC<{ first: React.ReactNode; then: React.ReactNode; delay: number; className?: string }> = ({ first, then, delay, className }) => (
  <span className={cn('grid', className)}>
    <span className="film-leave [grid-area:1/1]" style={at(delay)}>
      {first}
    </span>
    <span className="film-fade [grid-area:1/1]" style={at(delay)}>
      {then}
    </span>
  </span>
);

const Aida = () => (
  <Card className="w-[38em]">
    <div className="flex items-center gap-[1em] mb-[1.6em]">
      <span className="w-[3em] h-[3em] rounded-full bg-orange-100 text-orange-600 flex items-center justify-center">
        <Sparkles size="1.5em" />
      </span>
      <Label>Aida suggests</Label>
    </div>
    <p className="film-reveal font-serif italic text-[2.5em] leading-[1.3] text-gray-900" style={at(0.7)}>
      A ten-minute walk before your next session.
    </p>
    <div className="film-rise flex items-center gap-[1em] mt-[2em]" style={at(1.7)}>
      <Swap
        delay={3.2}
        first={<span className="block text-center rounded-full bg-gray-900 text-white text-[1.3em] font-semibold px-[1.6em] py-[0.7em]">Approve</span>}
        then={
          <span className="flex items-center gap-[0.5em] rounded-full bg-emerald-600 text-white text-[1.3em] font-semibold px-[1.4em] py-[0.7em]">
            <Check size="1em" strokeWidth={3} /> Approved
          </span>
        }
      />
      <span className="film-fade text-[1.3em] text-gray-500" style={at(3.9)}>
        Now your patient can see it.
      </span>
    </div>
  </Card>
);

const HOURS = ['9:00', '10:00', '11:00', '12:00'];
const Booking = () => (
  <Card className="w-[46em]">
    <div className="flex items-end justify-between mb-[1.6em]">
      <p className="text-[2em] font-black text-gray-900">
        Your <span className="font-serif italic font-normal">week</span>
      </p>
      <Swap
        delay={3.2}
        className="text-[1.2em] font-semibold text-right"
        first={<span className="text-orange-700">1 request waiting for you</span>}
        then={<span className="text-emerald-700">Confirmed by you</span>}
      />
    </div>
    <div className="grid grid-cols-5 gap-[0.7em]">
      {['Mon', 'Tue', 'Wed', 'Thu', 'Fri'].map((day, d) => (
        <div key={day} className="space-y-[0.6em]">
          <Label className="text-[0.95em] text-center">{day}</Label>
          {HOURS.map((hour, h) => (
            <div key={hour} className="film-fade relative h-[3em] rounded-[0.7em] bg-[#F7F3EC] text-gray-400" style={at(0.3 + (d + h) * 0.07)}>
              <span className="absolute inset-0 flex items-center justify-center text-[1.05em]">{hour}</span>
              {d === 2 && h === 1 && (
                <>
                  <span className="film-fade absolute inset-0 rounded-[0.7em] border-[0.15em] border-orange-500 bg-orange-50" style={at(1.4)} />
                  <span className="film-fade absolute inset-0 rounded-[0.7em] bg-gray-900" style={at(3.2)} />
                  <Swap
                    delay={3.2}
                    className="absolute inset-0 place-items-center text-[1.05em] font-semibold"
                    first={
                      <span className="film-fade text-orange-700" style={at(1.4)}>
                        {hour}
                      </span>
                    }
                    then={<span className="text-white">{hour}</span>}
                  />
                </>
              )}
            </div>
          ))}
        </div>
      ))}
    </div>
  </Card>
);

const NOTE = [
  ['Subjective', 92],
  ['Objective', 74],
  ['Assessment', 84],
  ['Plan', 58],
] as const;
const Notes = () => (
  <div className="flex items-center gap-[3em]">
    <div className="film-rise w-[15em]">
      <div className="flex items-center gap-[0.8em] mb-[1.6em]">
        <span className="w-[3em] h-[3em] rounded-full bg-gray-900 text-white flex items-center justify-center">
          <Mic size="1.4em" />
        </span>
        <Label>In session</Label>
      </div>
      <div className="flex items-center gap-[0.45em] h-[6em]">
        {Array.from({ length: 19 }, (_, i) => (
          <span
            key={i}
            className="film-wave w-[0.35em] rounded-full bg-orange-500"
            style={{ height: `${2 + 4 * Math.abs(Math.sin(i * 0.9))}em`, animationDelay: `${-i * 0.21}s` }}
          />
        ))}
      </div>
    </div>
    <Card className="w-[32em]">
      <p className="text-[2em] font-black text-gray-900 mb-[0.9em]">
        Session <span className="font-serif italic font-normal">note</span>
      </p>
      <div className="space-y-[1.5em]">
        {NOTE.map(([title, width], i) => (
          <div key={title}>
            <p className="film-fade text-[1.1em] font-semibold text-gray-900 mb-[0.6em]" style={at(0.8 + i * 0.9)}>
              {title}
            </p>
            <span className="film-write block h-[0.5em] rounded-full bg-gray-900/15" style={{ ...at(1 + i * 0.9), width: `${width}%` }} />
          </div>
        ))}
      </div>
    </Card>
  </div>
);

const Care = () => (
  <Card className="w-[46em]">
    <div className="flex items-end justify-between mb-[1em]">
      <p className="text-[2em] font-black text-gray-900">
        This <span className="font-serif italic font-normal">week</span>
      </p>
      <div className="flex gap-[1.6em] text-[1.15em] font-semibold text-gray-600">
        {(
          [
            ['Body', 'bg-orange-500'],
            ['Journal', 'bg-rose-400'],
            ['Exercises', 'bg-emerald-600'],
          ] as const
        ).map(([name, color], i) => (
          <span key={name} className="film-fade flex items-center gap-[0.5em]" style={at(0.6 + i * 0.7)}>
            <span className={`w-[0.7em] h-[0.7em] rounded-full ${color}`} /> {name}
          </span>
        ))}
      </div>
    </div>
    <svg viewBox="0 0 420 150" className="w-full block" fill="none" strokeLinecap="round">
      <defs>
        <linearGradient id="film-area" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#F97316" stopOpacity="0.22" />
          <stop offset="1" stopColor="#F97316" stopOpacity="0" />
        </linearGradient>
      </defs>
      {[20, 60, 100, 140].map((y) => (
        <line key={y} x1="0" x2="420" y1={y} y2={y} stroke="#111827" strokeOpacity="0.07" />
      ))}
      <path className="film-fade" style={at(2.6)} fill="url(#film-area)" d="M4 112 C50 104 74 88 112 92 S186 76 222 66 S300 62 336 42 S392 28 416 22 V140 H4Z" />
      <path className="film-draw" style={at(2)} pathLength={1} d="M4 132 C60 126 90 120 140 118 S240 104 290 92 S380 78 416 70" stroke="#059669" strokeWidth="2.5" />
      <path className="film-draw" style={at(1.3)} pathLength={1} d="M4 124 C46 122 86 102 130 108 S210 90 260 84 S360 60 416 48" stroke="#FB7185" strokeWidth="2.5" />
      <path className="film-draw" style={at(0.6)} pathLength={1} d="M4 112 C50 104 74 88 112 92 S186 76 222 66 S300 62 336 42 S392 28 416 22" stroke="#F97316" strokeWidth="3.5" />
    </svg>
    <div className="flex justify-between mt-[0.8em]">
      {['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'].map((day) => (
        <Label key={day} className="text-[0.95em]">
          {day}
        </Label>
      ))}
    </div>
  </Card>
);

const ROUTE: [LucideIcon, string, string][] = [
  [Phone, 'Trained listener', 'Answers first'],
  [HeartHandshake, 'NGO partner', 'Steps in when needed'],
  [Bell, 'You', 'Notified, not on the hook'],
];
const Crisis = () => (
  <div className="flex items-center gap-[4.5em]">
    <span className="film-rise relative w-[11em] h-[11em] flex items-center justify-center">
      <span className="film-ring absolute inset-0 rounded-full border-[0.12em] border-orange-600" />
      <span className="film-ring absolute inset-0 rounded-full border-[0.12em] border-orange-600" style={at(-1.75)} />
      <span className="w-[8em] h-[8em] rounded-full bg-gray-900 text-white flex items-center justify-center">
        <span className="text-[2em] font-black tracking-wide">SOS</span>
      </span>
    </span>
    <Card className="relative w-[31em] space-y-[1.9em]">
      <span className="film-down absolute left-[3.85em] top-[4em] bottom-[4em] w-[0.12em] bg-gray-900/15" style={at(0.8)} />
      {ROUTE.map(([Icon, who, what], i) => (
        <div key={who} className="film-rise relative flex items-center gap-[1.3em]" style={at(0.9 + i * 1.1)}>
          <span className="w-[3.4em] h-[3.4em] rounded-full bg-orange-100 text-orange-700 flex items-center justify-center shrink-0">
            <Icon size="1.5em" />
          </span>
          <span className="flex-1">
            <span className="block text-[1.5em] font-bold text-gray-900 leading-tight">{who}</span>
            <span className="block text-[1.2em] text-gray-500">{what}</span>
          </span>
          <Tick delay={1.6 + i * 1.1} />
        </div>
      ))}
    </Card>
  </div>
);

const SCENES: Record<string, React.FC> = { 'aida-voice': Aida, booking: Booking, notes: Notes, care: Care, crisis: Crisis };

const TherapistFilm: React.FC<{ features: TherapistFeature[]; index: number; onIndex: (i: number) => void }> = ({ features, index, onIndex }) => {
  const box = useRef<HTMLDivElement>(null);
  const visible = useInView(box, { amount: 0.3 });
  const calm = usePreference('calm');
  const [playing, setPlaying] = useState(() => !window.matchMedia('(prefers-reduced-motion: reduce)').matches);
  const running = playing && visible && !calm;

  useEffect(() => {
    if (!running) return;
    const timer = window.setTimeout(() => onIndex((index + 1) % features.length), SCENE_MS);
    return () => window.clearTimeout(timer);
  }, [running, index, features.length, onIndex]);

  const feature = features[index];
  const Scene = SCENES[feature.id];

  return (
    <div ref={box} className="rounded-3xl overflow-hidden bg-white border border-gray-900/5 shadow-xl shadow-gray-900/10">
      <div className={`film-stage aspect-video ${running ? '' : 'film-hold'}`} aria-hidden="true">
        <AnimatePresence initial={false}>
          <motion.div
            key={index}
            className="film-frame absolute inset-0 flex items-center justify-center"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.7, ease: 'easeInOut' }}
          >
            <Scene />
          </motion.div>
        </AnimatePresence>
      </div>

      <div className="flex items-center gap-4 px-5 py-4">
        <button
          type="button"
          onClick={() => setPlaying((p) => !p)}
          aria-label={playing ? 'Pause the film' : 'Play the film'}
          className="w-10 h-10 rounded-full bg-gray-900 text-white flex items-center justify-center shrink-0"
        >
          {playing ? <Pause size={15} fill="currentColor" /> : <Play size={15} fill="currentColor" />}
        </button>
        <div className="flex-1 min-w-0">
          <p className="text-sm font-bold text-gray-900 truncate mb-1.5">{feature.title}</p>
          <div className="flex gap-1.5">
            {features.map((f, i) => (
              <button key={f.id} type="button" onClick={() => onIndex(i)} aria-label={`Show: ${f.title}`} aria-current={i === index} className="flex-1 py-1.5">
                <span className="block h-0.5 rounded-full bg-gray-200 overflow-hidden">
                  <span
                    key={`${i}-${index}`}
                    className={`block h-full bg-orange-500 origin-left ${i < index ? '' : i > index ? 'scale-x-0' : 'film-progress'}`}
                    style={{ animationDuration: `${SCENE_MS}ms`, animationPlayState: running ? 'running' : 'paused' }}
                  />
                </span>
              </button>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
};

export default TherapistFilm;
