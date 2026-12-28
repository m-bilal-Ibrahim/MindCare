// ============================================================
// MindCare — Small moving cartoons for the three AI suggestions: someone doing
// jumping jacks, someone asleep, someone eating well. Movement is CSS only
// (.mc-toon-* in index.css) and stops in calm mode.
// ============================================================

import React from 'react';

const SKIN = '#F2B98F';
const HAIR = '#3B2418';
const INK = '#1F2937';

const Frame: React.FC<{ from: string; to: string; id: string; children: React.ReactNode }> = ({ from, to, id, children }) => (
  <svg viewBox="0 0 200 150" className="w-full rounded-2xl" aria-hidden="true">
    <defs>
      <linearGradient id={id} x1="0" y1="0" x2="1" y2="1">
        <stop offset="0" stopColor={from} />
        <stop offset="1" stopColor={to} />
      </linearGradient>
    </defs>
    <rect width="200" height="150" fill={`url(#${id})`} />
    {children}
  </svg>
);

export const ExerciseCartoon: React.FC = () => (
  <Frame id="toon-ex" from="#FFEDD5" to="#FDBA74">
    <circle cx="168" cy="28" r="13" fill="#FDE047" />
    <g stroke="#FDE047" strokeWidth="3" strokeLinecap="round" className="mc-toon-rays" style={{ transformOrigin: '168px 28px' }}>
      {[0, 45, 90, 135, 180, 225, 270, 315].map((a) => (
        <line key={a} x1="168" y1="9" x2="168" y2="4" transform={`rotate(${a} 168 28)`} />
      ))}
    </g>
    <rect y="124" width="200" height="26" fill="#FB923C" opacity="0.55" />
    <ellipse cx="100" cy="127" rx="26" ry="4" fill={INK} opacity="0.25" className="mc-toon-shadow" style={{ transformOrigin: '100px 127px' }} />
    <g className="mc-toon-jump">
      <g strokeLinecap="round" fill="none">
        <g className="mc-toon-leg-l" style={{ transformOrigin: '95px 88px' }}>
          <path d="M95 88 L95 118" stroke="#1D4ED8" strokeWidth="10" />
          <path d="M95 121 L88 121" stroke={INK} strokeWidth="7" />
        </g>
        <g className="mc-toon-leg-r" style={{ transformOrigin: '105px 88px' }}>
          <path d="M105 88 L105 118" stroke="#1D4ED8" strokeWidth="10" />
          <path d="M105 121 L112 121" stroke={INK} strokeWidth="7" />
        </g>
        <path className="mc-toon-arm-l" d="M89 60 L74 84" stroke={SKIN} strokeWidth="8" style={{ transformOrigin: '89px 60px' }} />
        <path className="mc-toon-arm-r" d="M111 60 L126 84" stroke={SKIN} strokeWidth="8" style={{ transformOrigin: '111px 60px' }} />
      </g>
      <rect x="86" y="52" width="28" height="40" rx="11" fill="#E11D48" />
      <circle cx="100" cy="36" r="15" fill={SKIN} />
      <path d="M85 34 a15 15 0 0 1 30 0 q-15 -8 -30 0z" fill={HAIR} />
      <rect x="85" y="30" width="30" height="4" rx="2" fill="#fff" />
      <circle cx="95" cy="38" r="1.7" fill={INK} />
      <circle cx="105" cy="38" r="1.7" fill={INK} />
      <path d="M95 43 q5 5 10 0" stroke={INK} strokeWidth="1.8" fill="none" strokeLinecap="round" />
    </g>
  </Frame>
);

export const SleepCartoon: React.FC = () => (
  <Frame id="toon-sl" from="#1E1B4B" to="#4338CA">
    <path d="M160 18 a17 17 0 1 0 14 27 a14 14 0 0 1 -14 -27z" fill="#FDE68A" className="mc-toon-moon" style={{ transformOrigin: '165px 34px' }} />
    {[[24, 22], [62, 14], [104, 28], [134, 14], [30, 52]].map(([x, y], i) => (
      <circle key={x} cx={x} cy={y} r="1.8" fill="#fff" className="mc-toon-star" style={{ animationDelay: `${i * 0.5}s` }} />
    ))}
    <rect x="20" y="66" width="8" height="66" rx="3" fill="#92400E" />
    <rect x="174" y="88" width="8" height="44" rx="3" fill="#92400E" />
    <rect x="24" y="106" width="154" height="16" rx="4" fill="#B45309" />
    <rect x="30" y="88" width="46" height="20" rx="9" fill="#fff" />
    <circle cx="60" cy="84" r="15" fill={SKIN} />
    <path d="M46 80 q6 -20 27 -9 q-14 0 -27 9z" fill={HAIR} />
    <path d="M52 85 q3 3 6 0 M63 85 q3 3 6 0" stroke={INK} strokeWidth="1.8" fill="none" strokeLinecap="round" />
    <ellipse cx="61" cy="93" rx="2.4" ry="2" fill="#9F1239" className="mc-toon-breath-mouth" style={{ transformOrigin: '61px 93px' }} />
    <path d="M72 108 q2 -24 36 -24 q50 0 68 24z" fill="#F472B6" className="mc-toon-breath" style={{ transformOrigin: '120px 108px' }} />
    <path d="M72 108 q1 -9 8 -15 q6 8 6 15z" fill="#FBCFE8" />
    {[0, 1, 2].map((i) => (
      <text key={i} x={80 + i * 5} y="66" fontSize={13 + i * 4} fontWeight="800" fill="#C7D2FE" className="mc-toon-z" style={{ animationDelay: `${i}s` }}>
        z
      </text>
    ))}
  </Frame>
);

export const NutritionCartoon: React.FC = () => (
  <Frame id="toon-nu" from="#DCFCE7" to="#86EFAC">
    <rect y="116" width="200" height="34" fill="#B45309" opacity="0.8" />
    <path d="M66 118 q0 -36 34 -36 q34 0 34 36z" fill="#7C3AED" />
    <circle cx="100" cy="54" r="24" fill={SKIN} />
    <path d="M76 52 a24 24 0 0 1 48 0 q-10 -14 -24 -12 q-14 -2 -24 12z" fill={HAIR} />
    <circle cx="91" cy="54" r="2.3" fill={INK} />
    <circle cx="109" cy="54" r="2.3" fill={INK} />
    <circle cx="84" cy="62" r="4" fill="#FB7185" opacity="0.5" />
    <circle cx="116" cy="62" r="4" fill="#FB7185" opacity="0.5" />
    <ellipse cx="100" cy="66" rx="6" ry="4" fill="#9F1239" className="mc-toon-chew" style={{ transformOrigin: '100px 66px' }} />
    <path d="M62 108 h48 a24 18 0 0 1 -48 0z" fill="#fff" transform="translate(-34 0)" />
    <g transform="translate(-34 0)">
      <circle cx="76" cy="104" r="7" fill="#EF4444" className="mc-toon-hop" />
      <circle cx="88" cy="103" r="7" fill="#22C55E" className="mc-toon-hop" style={{ animationDelay: '0.3s' }} />
      <circle cx="99" cy="104" r="6" fill="#F59E0B" className="mc-toon-hop" style={{ animationDelay: '0.6s' }} />
    </g>
    <g className="mc-toon-eat">
      <path d="M134 106 L152 112" stroke={SKIN} strokeWidth="9" strokeLinecap="round" />
      <circle cx="130" cy="99" r="10" fill="#EF4444" />
      <path d="M130 90 q1 -6 5 -7" stroke="#78350F" strokeWidth="2.4" fill="none" strokeLinecap="round" />
      <path d="M132 87 q8 -6 10 0 q-6 4 -10 0z" fill="#16A34A" />
    </g>
  </Frame>
);
