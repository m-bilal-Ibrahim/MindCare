// ============================================================
// MindCare — Animated film on the For Therapists page: five short scenes, one for
// each point in the list beside it. Drawn in SVG and moved by CSS (.fx-* in
// index.css), so it stays sharp and adds no video file to download.
// ============================================================

import React, { useEffect, useRef, useState } from 'react';
import { useInView } from 'framer-motion';
import { Bell, BookOpen, Check, Dumbbell, HandHeart, Headphones, Heart, Moon, Pause, Play, Sparkles, Star } from 'lucide-react';
import type { TherapistFeature } from '../../types';
import { usePreference } from '../../utils/preferences';

const SCENE_MS = 7000;
type Vars = React.CSSProperties & Record<'--x' | '--y', string>;
const at = (s: number): React.CSSProperties => ({ animationDelay: `${s}s` });
const from = (x: number, y: number, s = 0): React.CSSProperties => ({ '--x': `${x}px`, '--y': `${y}px`, animationDelay: `${s}s` }) as Vars;
/** Rotation around a point of the drawing instead of the element's own middle. */
const pivot = (x: number, y: number): React.CSSProperties => ({ transformOrigin: `${x}px ${y}px` });

// ——— Cast ———

interface PersonProps {
  x: number;
  y: number;
  s?: number;
  skin?: string;
  hair?: string;
  top: string;
  scarf?: string;
  beard?: boolean;
  glasses?: boolean;
  /** Class that switches the speaking mouth on and off. */
  talk?: string;
  delay?: number;
}

/** Head and shoulders: breathes, nods and blinks. */
const Person: React.FC<PersonProps> = ({ x, y, s = 1, skin = '#E8AE85', hair = '#2B1A12', top, scarf, beard, glasses, talk, delay = 0 }) => (
  <g transform={`translate(${x} ${y}) scale(${s})`}>
    <g className="fx fx-breathe" style={at(-delay)}>
      <path d="M-52 92 C-52 46 -30 38 0 38 C30 38 52 46 52 92 Z" fill={top} />
      <path d="M-52 92 C-52 60 -42 48 -28 42 C-36 58 -36 74 -34 92 Z" fill="#000" opacity="0.12" />
      <rect x="-10" y="20" width="20" height="26" rx="9" fill={skin} />
      <path d="M-10 32 q10 9 20 0 v6 q-10 9 -20 0z" fill="#000" opacity="0.12" />
      <g className="fx fx-nod" style={at(-delay * 1.3)}>
        {scarf && <path d="M-32 2 C-34 -44 34 -44 32 2 C32 34 22 50 0 50 C-22 50 -32 34 -32 2 Z" fill={scarf} />}
        {!scarf && <path d="M-28 4 C-32 -38 32 -38 28 4 Z" fill={hair} />}
        <ellipse cx="0" cy="2" rx="23" ry="27" fill={skin} />
        {!scarf && <path d="M-24 -4 C-20 -30 20 -32 24 -4 C14 -14 -4 -18 -24 -4 Z" fill={hair} />}
        {scarf && <path d="M-23 -8 C-18 -30 18 -30 23 -8 C12 -17 -12 -17 -23 -8 Z" fill={scarf} />}
        {beard && <path d="M-22 6 C-20 34 20 34 22 6 C14 16 -14 16 -22 6 Z" fill={hair} />}
        <g className="fx fx-blink" style={at(-delay * 2)}>
          <ellipse cx="-9" cy="0" rx="2.8" ry="3.6" fill="#1F2937" />
          <ellipse cx="9" cy="0" rx="2.8" ry="3.6" fill="#1F2937" />
        </g>
        <path d="M-14 -8 q5 -3.4 10 -0.6 M4 -8.6 q5 -2.8 10 0.6" stroke="#1F2937" strokeWidth="1.8" fill="none" strokeLinecap="round" />
        {glasses && (
          <g fill="none" stroke="#111827" strokeWidth="1.7">
            <circle cx="-9" cy="0" r="7.5" />
            <circle cx="9" cy="0" r="7.5" />
            <path d="M-1.5 0 h3" />
          </g>
        )}
        <circle cx="-14" cy="9" r="4" fill="#F43F5E" opacity="0.22" />
        <circle cx="14" cy="9" r="4" fill="#F43F5E" opacity="0.22" />
        <path d="M-6 13 q6 6 12 0" stroke="#7F1D1D" strokeWidth="2.2" fill="none" strokeLinecap="round" />
        {talk && (
          <g className={talk}>
            <ellipse className="fx fx-talk" cx="0" cy="15" rx="6" ry="5" fill="#7F1D1D" />
          </g>
        )}
      </g>
    </g>
  </g>
);

const Plant: React.FC<{ x: number; y: number }> = ({ x, y }) => (
  <g transform={`translate(${x} ${y})`}>
    <g className="fx fx-sway">
      <path d="M0 0 C-4 -30 -30 -34 -34 -56 C-10 -54 2 -34 0 0Z" fill="#34D399" />
      <path d="M0 0 C4 -36 30 -40 32 -66 C8 -62 -4 -36 0 0Z" fill="#10B981" />
      <path d="M0 0 C-3 -40 4 -62 2 -82 C-12 -62 -10 -30 0 0Z" fill="#6EE7B7" />
    </g>
    <path d="M-16 0 h32 l-5 28 h-22z" fill="#F97316" />
    <rect x="-18" y="-3" width="36" height="7" rx="3" fill="#FDBA74" />
  </g>
);

const Phone: React.FC<{ x: number; y: number; r?: number; children?: React.ReactNode }> = ({ x, y, r = 0, children }) => (
  <g transform={`translate(${x} ${y}) rotate(${r})`}>
    <rect x="-26" y="-48" width="52" height="96" rx="10" fill="#0F172A" />
    <rect x="-22" y="-42" width="44" height="84" rx="6" fill="#F8FAFC" />
    <rect x="-8" y="-46" width="16" height="3" rx="1.5" fill="#334155" />
    {children}
  </g>
);

const Confetti: React.FC<{ x: number; y: number; delay: number }> = ({ x, y, delay }) => (
  <g>
    {Array.from({ length: 22 }, (_, i) => {
      const angle = (i / 22) * Math.PI * 2;
      const reach = 70 + (i % 5) * 26;
      return (
        <rect
          key={i}
          x={x}
          y={y}
          width={i % 3 ? 7 : 5}
          height={i % 3 ? 4 : 9}
          rx="1.5"
          fill={['#FDE047', '#FB7185', '#38BDF8', '#A78BFA', '#FFFFFF', '#FB923C'][i % 6]}
          className="fx fx-confetti"
          style={from(Math.cos(angle) * reach, Math.sin(angle) * reach + 46, delay)}
        />
      );
    })}
  </g>
);

/** Colour, drifting lights and a faint pattern behind every scene. */
const Backdrop: React.FC<{ id: string; a: string; b: string; light: string }> = ({ id, a, b, light }) => (
  <>
    <defs>
      <linearGradient id={`${id}-bg`} x1="0" y1="0" x2="1" y2="1">
        <stop offset="0" stopColor={a} />
        <stop offset="1" stopColor={b} />
      </linearGradient>
      <radialGradient id={`${id}-light`}>
        <stop offset="0" stopColor={light} stopOpacity="0.75" />
        <stop offset="1" stopColor={light} stopOpacity="0" />
      </radialGradient>
      <pattern id={`${id}-dots`} width="26" height="26" patternUnits="userSpaceOnUse">
        <circle cx="3" cy="3" r="1.4" fill="#fff" opacity="0.16" />
      </pattern>
    </defs>
    <rect x="-60" y="-40" width="760" height="440" fill={`url(#${id}-bg)`} />
    <rect x="-60" y="-40" width="760" height="440" fill={`url(#${id}-dots)`} />
    <circle className="fx fx-float" cx="110" cy="60" r="190" fill={`url(#${id}-light)`} />
    <circle className="fx fx-float" style={at(-2.4)} cx="560" cy="300" r="210" fill={`url(#${id}-light)`} opacity="0.7" />
    {[[70, 250, 5], [180, 40, 4], [330, 30, 6], [470, 60, 4], [600, 130, 6], [420, 320, 5], [250, 330, 4], [30, 120, 4]].map(([x, y, r], i) => (
      <circle key={i} className="fx fx-float" style={at(-i * 0.7)} cx={x} cy={y} r={r} fill="#fff" opacity="0.4" />
    ))}
  </>
);

// ——— Scenes (640 × 360) ———

/** Aida makes a suggestion, the psychologist approves it, only then it reaches the patient. */
const Aida = () => (
  <>
    <Backdrop id="aida" a="#2E1065" b="#7C3AED" light="#C084FC" />
    <rect x="-60" y="272" width="760" height="130" fill="#1E0A46" opacity="0.75" />
    <Plant x={40} y={246} />
    <path d="M150 226 C260 120 400 120 520 220" fill="none" stroke="#fff" strokeOpacity="0.4" strokeWidth="2.5" strokeDasharray="6 10" className="fx-dash" />
    <Person x={140} y={186} s={1.05} top="#F8FAFC" scarf="#0F766E" delay={0.6} />
    <g className="fx fx-in" style={from(0, 60, 0.1)}>
      <rect x="92" y="236" width="98" height="58" rx="7" fill="#CBD5E1" />
      <circle cx="141" cy="265" r="7" fill="#fff" />
      <rect x="78" y="292" width="126" height="8" rx="4" fill="#94A3B8" />
    </g>
    <Person x={500} y={188} s={1.05} top="#FB923C" skin="#D99A6C" beard delay={1.7} />
    <Phone x={566} y={252} r={10} />
    <g>
      <circle className="fx fx-ring" cx="320" cy="98" r="36" fill="none" stroke="#E9D5FF" strokeWidth="3" />
      <circle className="fx fx-ring" style={at(1)} cx="320" cy="98" r="36" fill="none" stroke="#E9D5FF" strokeWidth="3" />
      <g className="fx fx-beat">
        <circle cx="320" cy="98" r="36" fill="#A855F7" />
        <circle cx="310" cy="86" r="22" fill="#D8B4FE" opacity="0.7" />
      </g>
      <Sparkles x={302} y={80} width={36} height={36} color="#fff" />
      <g className="fx-spin" style={pivot(320, 98)}>
        <circle cx="320" cy="42" r="6" fill="#FDE047" />
        <circle cx="272" cy="126" r="5" fill="#67E8F9" />
        <circle cx="368" cy="126" r="5" fill="#FDA4AF" />
      </g>
    </g>
    <g className="fx-journey">
      <rect x="0" y="94" width="156" height="66" rx="14" fill="#000" opacity="0.18" transform="translate(4 6)" />
      <rect x="0" y="94" width="156" height="66" rx="14" fill="#fff" />
      <rect x="12" y="108" width="38" height="38" rx="11" fill="#EDE9FE" />
      <Dumbbell x={20} y={116} width={22} height={22} color="#7C3AED" />
      <text x="60" y="123" fontSize="13" fontWeight="800" fill="#111827">Short walk</text>
      <text x="60" y="140" fontSize="11" fill="#6B7280">10 minutes today</text>
      <g className="fx fx-stamp" style={at(3.4)}>
        <circle cx="150" cy="98" r="17" fill="#10B981" stroke="#fff" strokeWidth="3" />
        <Check x={140} y={88} width={20} height={20} color="#fff" strokeWidth={4} />
      </g>
    </g>
    {[0, 1, 2, 3].map((i) => (
      <Heart key={i} x={474 + i * 24} y={134 - (i % 2) * 14} width={20} height={20} color="#FB7185" fill="#FB7185" className="fx fx-rise" style={at(5.3 + i * 0.3)} />
    ))}
  </>
);

/** A request arrives; nothing is booked until the psychologist stamps it. */
const Booking = () => (
  <>
    <Backdrop id="book" a="#064E3B" b="#0D9488" light="#6EE7B7" />
    <rect x="-60" y="290" width="760" height="110" fill="#022C22" opacity="0.6" />
    <g className="fx fx-shake" style={at(3.6)}>
      <g className="fx fx-in" style={from(0, -120)}>
        <rect x="206" y="58" width="236" height="216" rx="18" fill="#000" opacity="0.2" transform="translate(6 9)" />
        <rect x="206" y="58" width="236" height="216" rx="18" fill="#fff" />
        <path d="M206 76 a18 18 0 0 1 18 -18 h200 a18 18 0 0 1 18 18 v26 h-236z" fill="#F97316" />
        {[250, 398].map((x) => (
          <rect key={x} x={x} y="44" width="9" height="28" rx="4.5" fill="#1F2937" />
        ))}
        <text x="324" y="89" fontSize="17" fontWeight="800" fill="#fff" textAnchor="middle">Your week</text>
      </g>
      {Array.from({ length: 20 }, (_, i) => (
        <rect
          key={i}
          className="fx fx-pop"
          style={at(0.4 + i * 0.03)}
          x={222 + (i % 5) * 42}
          y={114 + Math.floor(i / 5) * 38}
          width="35"
          height="31"
          rx="7"
          fill={[3, 9, 15].includes(i) ? '#A7F3D0' : '#F1F5F9'}
        />
      ))}
      <rect className="fx fx-pop" style={at(2.3)} x="306" y="152" width="35" height="31" rx="7" fill="#FBBF24" />
      <g className="fx fx-pop" style={at(3.7)}>
        <rect x="306" y="152" width="35" height="31" rx="7" fill="#10B981" />
        <Check x={313} y={157} width={21} height={21} color="#fff" strokeWidth={4} />
      </g>
      <g transform="rotate(-11 324 226)">
        <g className="fx fx-stamp" style={at(3.4)}>
          <rect x="236" y="204" width="176" height="46" rx="10" fill="#fff" stroke="#E11D48" strokeWidth="5" />
          <text x="324" y="236" fontSize="25" fontWeight="900" fill="#E11D48" textAnchor="middle" letterSpacing="2">CONFIRMED</text>
        </g>
      </g>
    </g>
    <Person x={92} y={196} top="#38BDF8" skin="#C98A60" delay={1.1} />
    <Phone x={150} y={256} r={-10}>
      <rect x="-15" y="-14" width="30" height="12" rx="6" fill="#F97316" />
      <rect x="-15" y="-32" width="30" height="6" rx="3" fill="#CBD5E1" />
    </Phone>
    <g className="fx fx-post">
      <rect x="292" y="146" width="66" height="44" rx="8" fill="#FEF3C7" stroke="#F59E0B" strokeWidth="2.5" />
      <path d="M292 152 l33 22 l33 -22" fill="none" stroke="#F59E0B" strokeWidth="2.5" />
    </g>
    <Person x={540} y={196} top="#F8FAFC" scarf="#BE123C" glasses delay={0.2} />
    <g>
      <circle cx="548" cy="66" r="33" fill="#fff" stroke="#0F172A" strokeWidth="5" />
      <g stroke="#0F172A" strokeWidth="4.5" strokeLinecap="round">
        <line x1="548" y1="66" x2="548" y2="48" className="fx-spin" style={pivot(548, 66)} />
        <line x1="548" y1="66" x2="548" y2="42" stroke="#F97316" className="fx-spin" style={{ ...pivot(548, 66), animationDuration: '1.4s' }} />
      </g>
    </g>
    <g className="fx fx-float">
      <Moon x={76} y={38} width={48} height={48} color="#FDE68A" fill="#FDE68A" />
    </g>
    <Confetti x={324} y={210} delay={3.6} />
  </>
);

/** A session on the left; the notes take shape on the right while they talk. */
const Notes = () => (
  <>
    <Backdrop id="notes" a="#9A3412" b="#F59E0B" light="#FDE68A" />
    <rect x="-60" y="282" width="760" height="120" fill="#7C2D12" opacity="0.55" />
    <g>
      <rect x="126" y="36" width="96" height="82" rx="10" fill="#FEF3C7" />
      <rect x="133" y="43" width="82" height="68" rx="6" fill="#7DD3FC" />
      <circle cx="196" cy="60" r="9" fill="#FDE047" />
      <g className="fx fx-float">
        <ellipse cx="162" cy="78" rx="17" ry="7" fill="#fff" />
        <ellipse cx="174" cy="73" rx="11" ry="7" fill="#fff" />
      </g>
      <path d="M174 43 v68 M133 77 h82" stroke="#FEF3C7" strokeWidth="4" />
    </g>
    <rect x="24" y="190" width="122" height="116" rx="30" fill="#0F766E" />
    <rect x="206" y="190" width="122" height="116" rx="30" fill="#0F766E" />
    <Person x={86} y={186} top="#F8FAFC" glasses hair="#4B2E1E" talk="fx-turn-a" delay={0.4} />
    <Person x={266} y={186} top="#A78BFA" scarf="#4338CA" skin="#D99A6C" talk="fx-turn-b" delay={1.4} />
    <g className="fx-turn-a">
      <path d="M104 116 h54 a12 12 0 0 1 12 12 v14 a12 12 0 0 1 -12 12 h-38 l-14 12 v-12 a12 12 0 0 1 -12 -12 v-14 a12 12 0 0 1 10 -12z" fill="#fff" />
      {[116, 133, 150].map((x) => (
        <circle key={x} cx={x} cy="135" r="4.4" fill="#F97316" />
      ))}
    </g>
    <g className="fx-turn-b">
      <path d="M190 116 h54 a12 12 0 0 1 12 12 v14 a12 12 0 0 1 -12 12 v12 l-14 -12 h-40 a12 12 0 0 1 -12 -12 v-14 a12 12 0 0 1 12 -12z" fill="#fff" />
      <path d="M192 130 h50 M192 141 h34" stroke="#A78BFA" strokeWidth="5" strokeLinecap="round" />
    </g>
    {Array.from({ length: 11 }, (_, i) => (
      <rect key={i} className="fx fx-bar" style={at(-i * 0.13)} x={338 + i * 9} y={196 - (12 + (i % 4) * 8)} width="5" height={24 + (i % 4) * 16} rx="2.5" fill="#fff" />
    ))}
    <g className="fx fx-in" style={from(140, 0, 0.1)}>
      <g transform="rotate(3 530 178)">
        <rect x="452" y="54" width="160" height="236" rx="14" fill="#000" opacity="0.2" transform="translate(6 9)" />
        <rect x="452" y="54" width="160" height="236" rx="14" fill="#FFFBEB" />
        {[470, 494, 518, 542, 566, 590].map((x) => (
          <rect key={x} x={x} y="45" width="6" height="20" rx="3" fill="#7C2D12" />
        ))}
        <text x="470" y="90" fontSize="14" fontWeight="900" fill="#7C2D12">Session note</text>
        {['S', 'O', 'A', 'P'].map((letter, i) => (
          <g key={letter}>
            <rect className="fx fx-pop" style={at(0.8 + i * 1.1)} x="468" y={106 + i * 38} width="22" height="22" rx="6" fill={['#F97316', '#8B5CF6', '#10B981', '#F43F5E'][i]} />
            <text x="479" y={122 + i * 38} fontSize="13" fontWeight="900" fill="#fff" textAnchor="middle">{letter}</text>
            <rect className="fx fx-write" style={at(0.9 + i * 1.1)} x="498" y={110 + i * 38} width={[98, 78, 90, 62][i]} height="5" rx="2.5" fill="#78716C" />
            <rect className="fx fx-write" style={at(1.3 + i * 1.1)} x="498" y={120 + i * 38} width={[70, 90, 56, 40][i]} height="5" rx="2.5" fill="#D6D3D1" />
          </g>
        ))}
      </g>
    </g>
    <g className="fx-pen">
      <g transform="translate(502 114) rotate(32)">
        <path d="M0 0 l-6 -14 h12z" fill="#FDE68A" />
        <rect x="-6" y="-66" width="12" height="52" rx="2" fill="#2563EB" />
        <rect x="-6" y="-72" width="12" height="9" rx="3" fill="#F472B6" />
      </g>
    </g>
    {[[446, 60], [616, 96], [438, 262]].map(([x, y], i) => (
      <Star key={x} x={x - 12} y={y - 12} width={24} height={24} color="#FDE047" fill="#FDE047" className="fx fx-pop" style={at(5.2 + i * 0.2)} />
    ))}
  </>
);

/** The patient walks through the week; every day adds a point to the chart. */
const DAYS = [
  { x: 96, y: 120, icon: Heart, color: '#F43F5E' },
  { x: 172, y: 110, icon: BookOpen, color: '#8B5CF6' },
  { x: 248, y: 118, icon: Dumbbell, color: '#F97316' },
  { x: 324, y: 98, icon: Moon, color: '#4F46E5' },
  { x: 400, y: 92, icon: Heart, color: '#F43F5E' },
  { x: 476, y: 76, icon: BookOpen, color: '#8B5CF6' },
  { x: 552, y: 50, icon: Star, color: '#F59E0B' },
];
const Trees = ({ shift }: { shift: number }) => (
  <g transform={`translate(${shift} 0)`}>
    {[40, 190, 330, 520].map((x, i) => (
      <g key={x} transform={`translate(${x} ${262 - (i % 2) * 6}) scale(${i % 2 ? 0.85 : 1.1})`}>
        <rect x="-4" y="0" width="8" height="30" fill="#7C2D12" />
        <circle cx="0" cy="-14" r="23" fill="#15803D" />
        <circle cx="-13" cy="0" r="16" fill="#16A34A" />
        <circle cx="13" cy="0" r="16" fill="#22C55E" />
      </g>
    ))}
  </g>
);
const Care = () => (
  <>
    <Backdrop id="care" a="#BE123C" b="#FB923C" light="#FECDD3" />
    <circle cx="546" cy="196" r="46" fill="#FDE68A" opacity="0.8" />
    <g className="fx-hills">
      {[0, 640].map((shift) => (
        <path key={shift} transform={`translate(${shift} 0)`} d="M0 300 V244 C70 196 130 206 200 240 C270 272 330 184 420 214 C500 240 560 262 640 244 V300 Z" fill="#9F1239" opacity="0.5" />
      ))}
    </g>
    <rect x="-60" y="288" width="760" height="112" fill="#166534" />
    <g className="fx-ground">
      <Trees shift={0} />
      <Trees shift={640} />
      {Array.from({ length: 24 }, (_, i) => (
        <rect key={i} x={i * 56} y="318" width="30" height="5" rx="2.5" fill="#fff" opacity="0.45" />
      ))}
    </g>
    <g className="fx fx-in" style={from(0, -90)}>
      <rect x="54" y="24" width="540" height="140" rx="18" fill="#fff" fillOpacity="0.16" stroke="#fff" strokeOpacity="0.35" />
      {[60, 95, 130].map((y) => (
        <line key={y} x1="70" x2="578" y1={y} y2={y} stroke="#fff" strokeOpacity="0.2" />
      ))}
    </g>
    <polyline
      points={DAYS.map((d) => `${d.x},${d.y}`).join(' ')}
      pathLength={1}
      className="fx-draw"
      style={{ animationDuration: '5s', animationDelay: '0.6s', animationTimingFunction: 'linear' }}
      fill="none"
      stroke="#fff"
      strokeWidth="5"
      strokeLinecap="round"
      strokeLinejoin="round"
    />
    {DAYS.map(({ x, y, icon: Icon, color }, i) => (
      <g key={x} className="fx fx-pop" style={at(0.7 + i * 0.8)}>
        <circle cx={x} cy={y} r="17" fill="#fff" />
        <Icon x={x - 9} y={y - 9} width={18} height={18} color={color} fill={Icon === Heart || Icon === Star ? color : 'none'} />
        <text x={x} y="157" fontSize="11" fontWeight="700" fill="#fff" textAnchor="middle">{'MTWTFSS'[i]}</text>
      </g>
    ))}
    <ellipse cx="300" cy="318" rx="30" ry="5" fill="#000" opacity="0.25" />
    <g className="fx fx-step">
      <g stroke="#1E3A8A" strokeWidth="13" strokeLinecap="round">
        <path className="fx-leg-a" style={pivot(300, 268)} d="M300 268 V310" />
        <path className="fx-leg-b" style={pivot(300, 268)} d="M300 268 V310" stroke="#1D4ED8" />
      </g>
      <path className="fx-leg-b" style={pivot(300, 226)} d="M300 226 L292 260" stroke="#0E7490" strokeWidth="11" strokeLinecap="round" />
      <rect x="282" y="212" width="36" height="62" rx="16" fill="#06B6D4" />
      <path className="fx-leg-a" style={pivot(300, 226)} d="M300 226 L308 260" stroke="#0891B2" strokeWidth="11" strokeLinecap="round" />
      <circle cx="302" cy="192" r="19" fill="#D99A6C" />
      <path d="M283 192 C280 164 322 164 321 184 C310 180 300 182 296 194 Z" fill="#2B1A12" />
      <circle cx="312" cy="191" r="2.3" fill="#1F2937" />
      <path d="M308 200 q5 3 8 -1" stroke="#7F1D1D" strokeWidth="2" fill="none" strokeLinecap="round" />
    </g>
    <Confetti x={552} y={50} delay={5.6} />
  </>
);

/** SOS goes to trained people at once; a shield closes around the patient. */
const HELPERS = [
  { y: 74, label: 'Trained listener', icon: Headphones, color: '#10B981' },
  { y: 172, label: 'NGO partner', icon: HandHeart, color: '#0EA5E9' },
  { y: 270, label: 'You get a notice', icon: Bell, color: '#F59E0B' },
];
const Crisis = () => (
  <>
    <Backdrop id="sos" a="#450A0A" b="#B45309" light="#F87171" />
    <rect x="-60" y="296" width="760" height="104" fill="#290606" opacity="0.6" />
    {[0, 0.7, 1.4].map((d) => (
      <circle key={d} className="fx fx-ring" style={at(d)} cx="150" cy="190" r="74" fill="none" stroke="#FCA5A5" strokeWidth="4" />
    ))}
    <Person x={150} y={176} s={1.15} top="#64748B" skin="#D99A6C" delay={0.9} />
    <Phone x={218} y={246} r={12}>
      <g className="fx fx-beat">
        <circle cx="0" cy="0" r="19" fill="#DC2626" />
        <text x="0" y="5" fontSize="13" fontWeight="900" fill="#fff" textAnchor="middle">SOS</text>
      </g>
    </Phone>
    {HELPERS.map(({ y, label, icon: Icon, color }, i) => (
      <g key={label}>
        <path d={`M250 230 C320 230 330 ${y} 404 ${y}`} fill="none" stroke="#fff" strokeOpacity="0.25" strokeWidth="4" />
        <path
          d={`M250 230 C320 230 330 ${y} 404 ${y}`}
          pathLength={1}
          className="fx-draw"
          style={{ animationDuration: '0.9s', animationDelay: `${1 + i * 0.8}s` }}
          fill="none"
          stroke={color}
          strokeWidth="5"
          strokeLinecap="round"
        />
        <g className="fx fx-in" style={from(70, 0, 0.2 + i * 0.15)}>
          <rect x="404" y={y - 35} width="206" height="70" rx="35" fill="#fff" fillOpacity="0.16" />
        </g>
        <g className="fx fx-pop" style={at(1.8 + i * 0.8)}>
          <rect x="404" y={y - 35} width="206" height="70" rx="35" fill="#fff" />
          <circle cx="439" cy={y} r="26" fill={color} />
          <g className={Icon === Bell ? 'fx fx-swing' : 'fx fx-beat'}>
            <Icon x={425} y={y - 14} width={28} height={28} color="#fff" />
          </g>
          <text x="474" y={y + 5} fontSize="14" fontWeight="800" fill="#111827">{label}</text>
        </g>
        <g className="fx fx-stamp" style={at(2.4 + i * 0.8)}>
          <circle cx="602" cy={y - 26} r="13" fill="#10B981" stroke="#fff" strokeWidth="2.5" />
          <Check x={594} y={y - 34} width={16} height={16} color="#fff" strokeWidth={4} />
        </g>
      </g>
    ))}
    <path
      d="M150 66 L262 104 V188 C262 252 214 296 150 318 C86 296 38 252 38 188 V104 Z"
      pathLength={1}
      className="fx-draw"
      style={{ animationDuration: '1.6s', animationDelay: '4.6s' }}
      fill="none"
      stroke="#6EE7B7"
      strokeWidth="6"
      strokeLinejoin="round"
    />
  </>
);

const SCENES: Record<string, { Scene: React.FC; wipe: string }> = {
  'aida-voice': { Scene: Aida, wipe: '#A855F7' },
  booking: { Scene: Booking, wipe: '#10B981' },
  notes: { Scene: Notes, wipe: '#F97316' },
  care: { Scene: Care, wipe: '#FB7185' },
  crisis: { Scene: Crisis, wipe: '#F59E0B' },
};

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
  const { Scene, wipe } = SCENES[feature.id];

  return (
    <div ref={box} className="relative rounded-3xl overflow-hidden bg-gray-950 text-white shadow-2xl shadow-gray-900/30">
      <div key={index} className={`relative ${running ? '' : 'fx-hold'}`} aria-hidden="true">
        <svg viewBox="0 0 640 360" className="block w-full">
          <g className="fx-camera">
            <Scene />
          </g>
        </svg>
        <span className="fx-wipe absolute inset-y-0 -left-[10%] w-[60%]" style={{ background: wipe }} />
        <span className="fx-wipe absolute inset-y-0 -left-[10%] w-[60%] bg-white" style={at(0.1)} />
      </div>

      <div className="flex items-center gap-4 px-5 py-4">
        <button
          type="button"
          onClick={() => setPlaying((p) => !p)}
          aria-label={playing ? 'Pause the film' : 'Play the film'}
          className="w-11 h-11 rounded-full bg-white text-gray-900 flex items-center justify-center shrink-0"
        >
          {playing ? <Pause size={17} fill="currentColor" /> : <Play size={17} fill="currentColor" />}
        </button>
        <div className="flex-1 min-w-0">
          <p key={index} className="text-lg font-black leading-snug mb-2 overflow-hidden">
            {feature.title.split(' ').map((word, i) => (
              <React.Fragment key={i}>
                <span className="fx-word" style={at(0.35 + i * 0.08)}>
                  {word}
                </span>{' '}
              </React.Fragment>
            ))}
          </p>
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
