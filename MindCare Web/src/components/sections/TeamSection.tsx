// ============================================================
// MindCare — "Built by" Team Section
// Round photos with a slowly turning gradient ring. On scroll each photo opens
// out of a circle and comes into focus; on hover it lifts and zooms.
// Falls back to an icon avatar when a member has no photo.
// ============================================================

import React from 'react';
import { motion } from 'framer-motion';
import { User } from 'lucide-react';
import { TEAM_MEMBERS } from '../../constants';
import type { TeamMember } from '../../types';
import RiseText from '../motion/RiseText';
import LinkedInLink from '../common/LinkedInLink';

const RINGS = [
  'conic-gradient(from 0deg, #FB923C, #F43F5E, #A855F7, #FB923C)',
  'conic-gradient(from 120deg, #34D399, #14B8A6, #FB923C, #34D399)',
  'conic-gradient(from 240deg, #A855F7, #EC4899, #FB923C, #A855F7)',
];

const TeamCard: React.FC<{ member: TeamMember; index: number }> = ({ member, index }) => (
  <motion.div
    className="group flex flex-col items-center"
    initial="hidden"
    whileInView="visible"
    whileHover="hover"
    viewport={{ once: true, amount: 0.4 }}
    variants={{
      hidden: { opacity: 0, y: 50 },
      visible: { opacity: 1, y: 0, transition: { duration: 0.9, delay: index * 0.18, ease: [0.16, 1, 0.3, 1] } },
      hover: { y: -10, transition: { type: 'spring', stiffness: 300, damping: 18 } },
    }}
  >
    <div className="floating-card relative w-40 h-40 sm:w-44 sm:h-44" style={{ animationDelay: `${index * 0.6}s` }}>
      {/* Soft glow, brighter on hover */}
      <motion.div
        aria-hidden="true"
        className="absolute -inset-4 rounded-full blur-2xl"
        style={{ background: RINGS[index % RINGS.length] }}
        variants={{ hidden: { opacity: 0 }, visible: { opacity: 0.35 }, hover: { opacity: 0.7, scale: 1.08 } }}
      />
      {/* Turning gradient ring */}
      <motion.div
        aria-hidden="true"
        className="absolute -inset-1.5 rounded-full"
        style={{ background: RINGS[index % RINGS.length] }}
        animate={{ rotate: 360 }}
        transition={{ duration: 8 + index * 2, repeat: Infinity, ease: 'linear' }}
      />
      {/* Photo: opens out of a circle and comes into focus */}
      <motion.div
        className="relative w-full h-full rounded-full overflow-hidden bg-[#F5F0E8] p-1"
        variants={{
          hidden: { clipPath: 'circle(0% at 50% 50%)', scale: 0.7, rotate: -12 },
          visible: {
            clipPath: 'circle(75% at 50% 50%)',
            scale: 1,
            rotate: 0,
            transition: { duration: 1.1, delay: index * 0.18 + 0.1, ease: [0.16, 1, 0.3, 1] },
          },
        }}
      >
        <div className="w-full h-full rounded-full overflow-hidden">
          {member.photoUrl ? (
            <motion.img
              src={member.photoUrl}
              alt={member.name}
              loading="lazy"
              className="w-full h-full object-cover"
              variants={{
                hidden: { scale: 1.3, filter: 'blur(10px)' },
                visible: { scale: 1, filter: 'blur(0px)', transition: { duration: 1.2, delay: index * 0.18 + 0.2 } },
                hover: { scale: 1.12, transition: { duration: 0.6, ease: [0.16, 1, 0.3, 1] } },
              }}
            />
          ) : (
            <div className="w-full h-full bg-gradient-to-br from-orange-400 to-rose-400 flex items-center justify-center" aria-hidden="true">
              <User size={48} className="text-white/90" strokeWidth={1.75} />
            </div>
          )}
        </div>
      </motion.div>
      {member.linkedin && <LinkedInLink href={member.linkedin} name={member.name} />}
    </div>

    <p className="mt-6 text-lg font-bold text-gray-900">{member.name}</p>
    <motion.span
      aria-hidden="true"
      className="mt-1 h-0.5 w-10 rounded-full bg-gradient-to-r from-orange-500 to-rose-500"
      variants={{ hidden: { scaleX: 0 }, visible: { scaleX: 1, transition: { delay: index * 0.18 + 0.6 } }, hover: { scaleX: 2 } }}
    />
    <p className="mt-2 text-sm text-gray-500">{member.role}</p>
  </motion.div>
);

const TeamSection: React.FC = () => (
  <section className="py-24" aria-labelledby="team-heading">
    <div className="max-w-5xl mx-auto px-4 sm:px-6 lg:px-8 text-center">
      <p className="text-xs font-semibold tracking-[0.2em] text-gray-500 uppercase mb-4">
        Built by
      </p>
      <h2 id="team-heading" className="text-4xl sm:text-5xl font-black text-gray-900 leading-tight mb-16"><RiseText>
        The people <em style={{ fontFamily: "'Playfair Display', serif" }}>behind it.</em>
      </RiseText></h2>

      <div className="grid sm:grid-cols-3 gap-12 sm:gap-8 max-w-4xl mx-auto">
        {TEAM_MEMBERS.map((member, i) => (
          <TeamCard key={member.id} member={member} index={i} />
        ))}
      </div>
    </div>
  </section>
);

export default TeamSection;
