// ============================================================
// MindCare — Realistic 3D-style icons for "What you get with MindCare".
// Drawn in SVG (metal, leather, glass) with gradients only: no filters, no images.
// Decorative: the card's title says what each one is.
// ============================================================

import React from 'react';
import type { FeatureIcon } from '../../types';

/** Colour stops as [offset, colour, opacity?]. */
type Stops = [number, string, number?][];
const stopsOf = (stops: Stops) => stops.map(([o, c, a = 1]) => <stop key={o} offset={o} stopColor={c} stopOpacity={a} />);

/** Light falls from the top left, so linear gradients run that way unless told otherwise. */
const Lin: React.FC<{ id: string; stops: Stops; dir?: 'diag' | 'down' | 'across' }> = ({ id, stops, dir = 'diag' }) => (
  <linearGradient id={id} x1="0" y1="0" x2={dir === 'down' ? 0 : 1} y2={dir === 'across' ? 0 : 1}>
    {stopsOf(stops)}
  </linearGradient>
);
const Rad: React.FC<{ id: string; stops: Stops; at?: [number, number]; r?: number }> = ({ id, stops, at = [0.35, 0.28], r = 0.8 }) => (
  <radialGradient id={id} cx={at[0]} cy={at[1]} r={r}>
    {stopsOf(stops)}
  </radialGradient>
);

const Frame: React.FC<{ id: string; shadow?: [number, number]; children: React.ReactNode }> = ({ id, shadow = [30, 5], children }) => (
  <svg viewBox="0 0 96 96" className="w-full h-full" aria-hidden="true">
    <defs>
      <Rad id={`${id}-shadow`} at={[0.5, 0.5]} r={0.5} stops={[[0, '#111827', 0.38], [1, '#111827', 0]]} />
    </defs>
    <ellipse cx="48" cy="87" rx={shadow[0]} ry={shadow[1]} fill={`url(#${id}-shadow)`} />
    {children}
  </svg>
);

const STEEL: Stops = [[0, '#FFFFFF'], [0.3, '#CBD5E1'], [0.55, '#F1F5F9'], [0.8, '#94A3B8'], [1, '#64748B']];

const Stethoscope: React.FC = () => {
  const tube = 'M27 24 C24 46 33 55 42 55 C51 55 60 46 57 24 M42 55 C42 78 70 82 70 60';
  return (
    <Frame id="fi-st" shadow={[28, 4.5]}>
      <defs>
        <Lin id="fi-st-metal" stops={STEEL} />
        <Rad id="fi-st-disc" stops={[[0, '#FFFFFF'], [0.55, '#E2E8F0'], [1, '#94A3B8']]} />
      </defs>
      {/* Tube: edge, body, shine */}
      <g fill="none" strokeLinecap="round">
        <path d={tube} stroke="#064E3B" strokeWidth="7" />
        <path d={tube} stroke="#059669" strokeWidth="5" />
        <path d={tube} stroke="#A7F3D0" strokeWidth="1.2" strokeOpacity="0.85" transform="translate(-1.2 -0.8)" />
      </g>
      {/* Ear pieces */}
      <g fill="none" strokeLinecap="round">
        <path d="M27 26 C26 16 29 12 34 10" stroke="#64748B" strokeWidth="4.4" />
        <path d="M57 26 C58 16 55 12 50 10" stroke="#64748B" strokeWidth="4.4" />
        <path d="M27 26 C26 16 29 12 34 10" stroke="#E2E8F0" strokeWidth="2.2" />
        <path d="M57 26 C58 16 55 12 50 10" stroke="#E2E8F0" strokeWidth="2.2" />
      </g>
      <ellipse cx="35.5" cy="9.5" rx="4" ry="3.2" fill="#1F2937" />
      <ellipse cx="48.5" cy="9.5" rx="4" ry="3.2" fill="#1F2937" />
      <circle cx="34.6" cy="8.6" r="1" fill="#9CA3AF" />
      <circle cx="47.6" cy="8.6" r="1" fill="#9CA3AF" />
      {/* Chest piece */}
      <rect x="66" y="50" width="8" height="8" rx="2" fill="url(#fi-st-metal)" stroke="#64748B" strokeWidth="0.6" />
      <circle cx="70" cy="44" r="14" fill="url(#fi-st-metal)" stroke="#64748B" strokeWidth="0.8" />
      <circle cx="70" cy="44" r="10.6" fill="#334155" />
      <circle cx="70" cy="44" r="9.4" fill="url(#fi-st-disc)" />
      <path d="M63.5 41 A7.4 7.4 0 0 1 70 36.8" fill="none" stroke="#FFFFFF" strokeWidth="2" strokeLinecap="round" />
    </Frame>
  );
};

const Assistant: React.FC = () => (
  <Frame id="fi-ai">
    <defs>
      <Rad id="fi-ai-shell" stops={[[0, '#FFFFFF'], [0.5, '#EDE9FE'], [1, '#A78BFA']]} />
      <Rad id="fi-ai-visor" stops={[[0, '#4C1D95'], [0.6, '#1E1B4B'], [1, '#0B0A24']]} />
      <Rad id="fi-ai-eye" at={[0.5, 0.45]} r={0.55} stops={[[0, '#FFFFFF'], [0.45, '#67E8F9'], [1, '#22D3EE']]} />
      <Lin id="fi-ai-ear" stops={[[0, '#C4B5FD'], [1, '#6D28D9']]} dir="down" />
      <Rad id="fi-ai-tip" stops={[[0, '#FFEDD5'], [0.5, '#FB923C'], [1, '#C2410C']]} />
    </defs>
    <path d="M48 24 V14" stroke="#8B5CF6" strokeWidth="3.4" strokeLinecap="round" />
    <circle cx="48" cy="11" r="5" fill="url(#fi-ai-tip)" />
    <rect x="8" y="42" width="10" height="21" rx="5" fill="url(#fi-ai-ear)" />
    <rect x="78" y="42" width="10" height="21" rx="5" fill="url(#fi-ai-ear)" />
    <rect x="13" y="22" width="70" height="60" rx="26" fill="url(#fi-ai-shell)" stroke="#A78BFA" strokeWidth="0.8" />
    <rect x="21" y="35" width="54" height="34" rx="16" fill="url(#fi-ai-visor)" />
    <ellipse cx="37" cy="50" rx="4.6" ry="6" fill="url(#fi-ai-eye)" />
    <ellipse cx="59" cy="50" rx="4.6" ry="6" fill="url(#fi-ai-eye)" />
    <path d="M42.5 60 Q48 64 53.5 60" fill="none" stroke="#67E8F9" strokeWidth="2.2" strokeLinecap="round" />
    <path d="M27 45 C28 39 33 37.5 39 37.5" fill="none" stroke="#FFFFFF" strokeOpacity="0.45" strokeWidth="2.2" strokeLinecap="round" />
    <path d="M22 37 C25 29 32 26.5 40 26" fill="none" stroke="#FFFFFF" strokeWidth="3" strokeLinecap="round" />
  </Frame>
);

const Band: React.FC = () => (
  <Frame id="fi-bd" shadow={[24, 4.5]}>
    <defs>
      <Lin id="fi-bd-strap" dir="across" stops={[[0, '#7C2D12'], [0.25, '#FB923C'], [0.6, '#EA580C'], [1, '#7C2D12']]} />
      <Lin id="fi-bd-case" stops={STEEL} />
      <Rad id="fi-bd-glass" stops={[[0, '#334155'], [0.6, '#0F172A'], [1, '#020617']]} />
    </defs>
    <path d="M33 32 L36 7 Q36.5 4 40 4 H56 Q59.5 4 60 7 L63 32 Z" fill="url(#fi-bd-strap)" />
    <path d="M33 60 L36 84 Q36.5 87 40 87 H56 Q59.5 87 60 84 L63 60 Z" fill="url(#fi-bd-strap)" />
    <g fill="#431407" fillOpacity="0.75">
      <ellipse cx="48" cy="69" rx="2.4" ry="1.7" />
      <ellipse cx="48" cy="75" rx="2.4" ry="1.7" />
      <ellipse cx="48" cy="81" rx="2.4" ry="1.7" />
    </g>
    <rect x="72" y="42" width="4.5" height="10" rx="2" fill="#94A3B8" />
    <rect x="22" y="22" width="52" height="48" rx="15" fill="url(#fi-bd-case)" stroke="#64748B" strokeWidth="0.8" />
    <rect x="26" y="26" width="44" height="40" rx="11.5" fill="url(#fi-bd-glass)" />
    <path d="M31 49 H39 L42.5 40 L47.5 57 L51.5 45 L54 49 H65" fill="none" stroke="#F43F5E" strokeOpacity="0.35" strokeWidth="5" strokeLinecap="round" strokeLinejoin="round" />
    <path d="M31 49 H39 L42.5 40 L47.5 57 L51.5 45 L54 49 H65" fill="none" stroke="#FDA4AF" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" />
    <path d="M26 41 V37.5 A11.5 11.5 0 0 1 37.5 26 H57 Z" fill="#FFFFFF" fillOpacity="0.13" />
  </Frame>
);

const Journal: React.FC = () => (
  <Frame id="fi-jr">
    <defs>
      <Lin id="fi-jr-leather" stops={[[0, '#D97706'], [0.45, '#B45309'], [1, '#6B2A08']]} />
      <Lin id="fi-jr-spine" dir="across" stops={[[0, '#451A03'], [0.5, '#92400E'], [1, '#5A2106']]} />
      <Lin id="fi-jr-pen" dir="across" stops={[[0, '#0F172A'], [0.4, '#64748B'], [0.6, '#1E293B'], [1, '#020617']]} />
      <Lin id="fi-jr-gold" dir="across" stops={[[0, '#A16207'], [0.4, '#FEF3C7'], [1, '#CA8A04']]} />
    </defs>
    {/* Back cover, pages, front cover */}
    <rect x="21" y="15" width="54" height="70" rx="6" fill="#4A1D06" />
    <rect x="23" y="13" width="50" height="69" rx="4" fill="#FDF6E3" />
    <path d="M70.5 17 V79 M72 17 V79" stroke="#D6C7A1" strokeWidth="0.7" />
    <path d="M25 80.6 H70" stroke="#D6C7A1" strokeWidth="0.8" />
    <rect x="18" y="10" width="51" height="69" rx="6" fill="url(#fi-jr-leather)" />
    <path d="M24 10 H28 V79 H24 A6 6 0 0 1 18 73 V16 A6 6 0 0 1 24 10 Z" fill="url(#fi-jr-spine)" />
    <rect x="31" y="14" width="34.5" height="61" rx="3.5" fill="none" stroke="#FCD34D" strokeOpacity="0.55" strokeWidth="0.9" strokeDasharray="2.6 1.8" />
    <path d="M48 41 C44.5 35.5 37.5 38 38.5 43.8 C39.2 48 44 51 48 54 C52 51 56.8 48 57.5 43.8 C58.5 38 51.5 35.5 48 41 Z" fill="#FCD34D" fillOpacity="0.92" />
    <path d="M32 13 H60" stroke="#FFFFFF" strokeOpacity="0.4" strokeWidth="1.6" strokeLinecap="round" />
    {/* Ribbon */}
    <path d="M60 78 V90 L63 87 L66 90 V78 Z" fill="#E11D48" />
    {/* Pen */}
    <g transform="rotate(28 76 52)">
      <rect x="72" y="22" width="8.5" height="46" rx="3.5" fill="url(#fi-jr-pen)" />
      <rect x="72" y="44" width="8.5" height="3.6" fill="url(#fi-jr-gold)" />
      <path d="M72.4 68 H80.1 L77 78 H75.5 Z" fill="url(#fi-jr-gold)" />
      <path d="M80.3 25 V40" stroke="#FDE68A" strokeWidth="1.8" strokeLinecap="round" />
    </g>
  </Frame>
);

const Person: React.FC<{ x: number; y: number; s: number; fill: string }> = ({ x, y, s, fill }) => (
  <g transform={`translate(${x} ${y}) scale(${s})`}>
    <path d="M-19 36 C-19 17 -11 11 0 11 C11 11 19 17 19 36 C19 41 -19 41 -19 36 Z" fill={`url(#${fill})`} />
    <circle cy="-3" r="12" fill={`url(#${fill})`} />
    <ellipse cx="-4" cy="-8.5" rx="4" ry="2.6" fill="#FFFFFF" fillOpacity="0.6" transform="rotate(-28 -4 -8.5)" />
    <path d="M-13.5 25 C-12.5 19 -9.5 16.5 -6 15.5" fill="none" stroke="#FFFFFF" strokeOpacity="0.5" strokeWidth="2.4" strokeLinecap="round" />
  </g>
);

const Circle: React.FC = () => (
  <Frame id="fi-ci" shadow={[40, 5]}>
    <defs>
      <Rad id="fi-ci-a" stops={[[0, '#FFEDD5'], [0.45, '#FB923C'], [1, '#C2410C']]} />
      <Rad id="fi-ci-b" stops={[[0, '#CCFBF1'], [0.45, '#2DD4BF'], [1, '#0F766E']]} />
      <Rad id="fi-ci-c" stops={[[0, '#FFE4E6'], [0.45, '#FB7185'], [1, '#BE123C']]} />
    </defs>
    <Person x={24} y={41} s={0.92} fill="fi-ci-a" />
    <Person x={72} y={41} s={0.92} fill="fi-ci-b" />
    <Person x={48} y={41} s={1.15} fill="fi-ci-c" />
  </Frame>
);

const Sos: React.FC = () => (
  <Frame id="fi-so" shadow={[40, 5.5]}>
    <defs>
      <Lin id="fi-so-base" dir="across" stops={[[0, '#64748B'], [0.25, '#F8FAFC'], [0.55, '#CBD5E1'], [1, '#475569']]} />
      <Lin id="fi-so-top" stops={[[0, '#FFFFFF'], [0.6, '#CBD5E1'], [1, '#94A3B8']]} />
      <Lin id="fi-so-side" dir="across" stops={[[0, '#7F1D1D'], [0.3, '#EF4444'], [0.65, '#B91C1C'], [1, '#5F1212']]} />
      <Rad id="fi-so-cap" at={[0.4, 0.25]} stops={[[0, '#FECACA'], [0.35, '#F87171'], [0.7, '#DC2626'], [1, '#991B1B']]} />
    </defs>
    <path d="M8 60 V70 A40 17 0 0 0 88 70 V60 Z" fill="url(#fi-so-base)" />
    <ellipse cx="48" cy="60" rx="40" ry="17" fill="url(#fi-so-top)" />
    <ellipse cx="48" cy="59" rx="31.5" ry="13" fill="#1E293B" />
    <path d="M19 40 V56 A29 12 0 0 0 77 56 V40 Z" fill="url(#fi-so-side)" />
    <ellipse cx="48" cy="40" rx="29" ry="16" fill="url(#fi-so-cap)" />
    <text x="48" y="54" textAnchor="middle" transform="translate(0 13) scale(1 0.68)" fontSize="19" fontWeight="900" fontFamily="Inter, sans-serif" fill="#FFFFFF">
      SOS
    </text>
    <path d="M26 34 C31 28.5 39 26.5 48 26.5" fill="none" stroke="#FFFFFF" strokeOpacity="0.8" strokeWidth="2.6" strokeLinecap="round" />
  </Frame>
);

const FEATURE_ICONS: Record<FeatureIcon, React.FC> = {
  therapist: Stethoscope,
  aida: Assistant,
  mindband: Band,
  journal: Journal,
  circles: Circle,
  sos: Sos,
};

export default FEATURE_ICONS;
