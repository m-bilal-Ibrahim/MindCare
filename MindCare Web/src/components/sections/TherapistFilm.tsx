// ============================================================
// MindCare — Short animated film on the For Therapists page. One scene for each
// point in the list beside it, drawn in HTML/SVG and moved by CSS (.mc-film-* in
// index.css), so it stays sharp and adds no video file to download.
// ============================================================

import React, { useEffect, useRef, useState } from 'react';
import { useInView } from 'framer-motion';
import { Activity, Bell, BookHeart, Check, Dumbbell, HeartHandshake, Mic, MousePointer2, Pause, Phone, Play, Sparkles } from 'lucide-react';
import type { TherapistFeature } from '../../types';
import { usePreference } from '../../utils/preferences';

const SCENE_MS = 5000;
const at = (s: number): React.CSSProperties => ({ animationDelay: `${s}s` });

const Press: React.FC<{ label: string; done: string }> = ({ label, done }) => (
  <span className="relative inline-grid text-sm font-bold text-white">
    <span className="mc-film-press [grid-area:1/1] rounded-full bg-orange-600 px-5 py-2.5 text-center">{label}</span>
    <span className="mc-film-pop [grid-area:1/1] rounded-full bg-emerald-600 px-5 py-2.5 inline-flex items-center justify-center gap-1.5" style={at(2.6)}>
      <Check size={14} strokeWidth={3} /> {done}
    </span>
    <MousePointer2 size={22} className="mc-film-cursor absolute left-2/3 top-1/2 fill-white text-gray-900" />
  </span>
);

const Aida = () => (
  <div className="w-full max-w-sm space-y-4">
    <div className="mc-film-pop flex items-end gap-3" style={at(0.2)}>
      <span className="w-10 h-10 rounded-full bg-violet-500 flex items-center justify-center shrink-0">
        <Sparkles size={18} />
      </span>
      <p className="rounded-2xl rounded-bl-sm bg-white text-gray-900 px-4 py-3 text-sm font-medium">
        Suggest a 10-minute walk before the next session?
      </p>
    </div>
    <div className="mc-film-pop flex justify-end" style={at(1)}>
      <Press label="Approve" done="Approved by you" />
    </div>
  </div>
);

const Booking = () => (
  <div className="flex items-center gap-6">
    <div className="grid grid-cols-5 gap-1.5">
      {Array.from({ length: 20 }, (_, i) => (
        <span key={i} className="mc-film-pop relative w-8 h-8 rounded-lg bg-white/10" style={at(0.02 * i)}>
          {i === 12 && (
            <>
              <span className="mc-film-pop absolute inset-0 rounded-lg bg-amber-400" style={at(1)} />
              <span className="mc-film-pop absolute inset-0 rounded-lg bg-emerald-500 flex items-center justify-center" style={at(2.7)}>
                <Check size={16} strokeWidth={3} />
              </span>
            </>
          )}
        </span>
      ))}
    </div>
    <div className="mc-film-pop space-y-3" style={at(1)}>
      <p className="text-sm font-semibold">New request</p>
      <Press label="Confirm" done="Confirmed" />
    </div>
  </div>
);

const Notes = () => (
  <div className="flex items-center gap-6 w-full max-w-md">
    <div className="flex flex-col items-center gap-3 shrink-0">
      <span className="w-12 h-12 rounded-full bg-orange-500 flex items-center justify-center">
        <Mic size={20} />
      </span>
      <span className="flex items-center gap-1 h-10">
        {[0, 1, 2, 3, 4, 5, 6].map((i) => (
          <span key={i} className="mc-film-wave w-1.5 h-9 rounded-full bg-orange-300" style={at(i * 0.13)} />
        ))}
      </span>
    </div>
    <div className="flex-1 rounded-2xl bg-white p-4 space-y-3">
      {['S', 'O', 'A', 'P'].map((letter, i) => (
        <div key={letter} className="flex items-center gap-3">
          <span className="w-6 h-6 rounded-md bg-orange-100 text-orange-700 text-xs font-black flex items-center justify-center">{letter}</span>
          <span className="mc-film-write h-2 rounded-full bg-gray-300" style={{ ...at(0.6 + i * 0.7), width: `${[78, 60, 72, 48][i]}%` }} />
        </div>
      ))}
    </div>
  </div>
);

const Care = () => (
  <div className="w-full max-w-md">
    <svg viewBox="0 0 400 120" className="w-full" aria-hidden="true">
      {[30, 60, 90].map((y) => (
        <line key={y} x1="0" x2="400" y1={y} y2={y} stroke="#fff" strokeOpacity="0.12" />
      ))}
      <path
        className="mc-film-draw"
        pathLength={1}
        d="M8 96 C50 88 60 74 96 80 S150 66 184 60 S240 70 276 44 S340 36 392 16"
        fill="none"
        stroke="#FB7185"
        strokeWidth="6"
        strokeLinecap="round"
      />
      <circle cx="392" cy="16" r="7" fill="#fff" className="mc-film-pop" style={{ ...at(2.4), transformOrigin: '392px 16px' }} />
    </svg>
    <div className="flex flex-wrap justify-center gap-2.5 mt-4">
      {([['Body', Activity], ['Journal', BookHeart], ['Exercises', Dumbbell]] as const).map(([label, Icon], i) => (
        <span key={label} className="mc-film-pop inline-flex items-center gap-2 rounded-full bg-white/15 px-4 py-2 text-sm font-semibold" style={at(0.6 + i * 0.6)}>
          <Icon size={15} /> {label}
        </span>
      ))}
    </div>
  </div>
);

const Crisis = () => (
  <div className="flex items-center gap-8 sm:gap-12">
    <span className="relative w-20 h-20 flex items-center justify-center shrink-0">
      <span className="mc-film-ring absolute inset-0 rounded-full bg-red-500" />
      <span className="mc-film-ring absolute inset-0 rounded-full bg-red-500" style={at(0.8)} />
      <span className="relative w-16 h-16 rounded-full bg-red-600 flex items-center justify-center font-black">SOS</span>
    </span>
    <div className="space-y-3">
      {([['Trained listener', Phone, 'bg-emerald-600'], ['NGO partner', HeartHandshake, 'bg-sky-600'], ['You are notified', Bell, 'bg-amber-600']] as const).map(
        ([label, Icon, color], i) => (
          <span key={label} className="mc-film-slide flex items-center gap-3 rounded-full bg-white/10 pr-5 text-sm font-semibold" style={at(0.7 + i * 0.7)}>
            <span className={`w-9 h-9 rounded-full flex items-center justify-center ${color}`}>
              <Icon size={16} />
            </span>
            {label}
          </span>
        )
      )}
    </div>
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
    <div ref={box} className="relative rounded-3xl overflow-hidden bg-gray-950 text-white shadow-xl">
      <div className={`relative h-64 sm:h-72 flex items-center justify-center px-6 ${running ? '' : 'mc-film-hold'}`} aria-hidden="true">
        <span className="mc-film-glow absolute -top-24 -left-16 w-80 h-80 rounded-full" />
        <div key={index} className="relative w-full flex justify-center">
          {Scene && <Scene />}
        </div>
      </div>
      <div className="flex items-center gap-4 px-5 pb-5">
        <button
          type="button"
          onClick={() => setPlaying((p) => !p)}
          aria-label={playing ? 'Pause the film' : 'Play the film'}
          className="w-10 h-10 rounded-full bg-white text-gray-900 flex items-center justify-center shrink-0"
        >
          {playing ? <Pause size={16} /> : <Play size={16} />}
        </button>
        <div className="flex-1 min-w-0">
          <p className="text-sm font-bold truncate mb-2">{feature.title}</p>
          <div className="flex gap-1.5">
            {features.map((f, i) => (
              <button key={f.id} type="button" onClick={() => onIndex(i)} aria-label={`Show: ${f.title}`} aria-current={i === index} className="flex-1 py-1.5">
                <span className="block h-1 rounded-full bg-white/20 overflow-hidden">
                  <span
                    key={`${i}-${index}`}
                    className={`block h-full bg-orange-400 origin-left ${i < index ? '' : i > index ? 'scale-x-0' : 'mc-film-progress'}`}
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
