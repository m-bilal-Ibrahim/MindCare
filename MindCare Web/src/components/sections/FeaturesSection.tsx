// ============================================================
// MindCare — "What You Get" Features Section
// ============================================================

import React from 'react';
import { motion } from 'framer-motion';
import { FEATURES } from '../../constants';
import Reveal, { RevealGroup, RevealItem } from '../motion/Reveal';
import RiseText from '../motion/RiseText';
import TiltCard, { hoverPop } from '../motion/TiltCard';
import { imgSkeleton } from '../common/Skeleton';

const FeaturesSection: React.FC = () => (
  <section
    id="features"
    className="py-12"
    aria-labelledby="features-heading"
  >
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
      {/* Header */}
      <div className="grid lg:grid-cols-2 gap-6 mb-8 items-end">
        <div>
          <Reveal>
            <p className="text-xs font-semibold tracking-[0.2em] text-gray-500 uppercase mb-4">
              Everything in one place
            </p>
          </Reveal>
          <Reveal delay={0.08}>
            <h2
              id="features-heading"
              className="text-4xl sm:text-5xl font-black text-gray-900 leading-tight"
            ><RiseText>
              What you get
              <br />
              with MindCare.
            </RiseText></h2>
          </Reveal>
        </div>
        <Reveal delay={0.1}>
          <p className="text-gray-500 text-base leading-relaxed lg:text-right">
            One subscription, one therapist, one running thread.
            <br />
            Everything else is built around that.
          </p>
        </Reveal>
      </div>

      {/* Feature grid */}
      <RevealGroup className="grid sm:grid-cols-2 lg:grid-cols-3 gap-6" stagger={0.08}>
        {FEATURES.map((feature) => (
          <RevealItem key={feature.id}>
            <TiltCard className="bg-white rounded-2xl p-6 border border-gray-100">
              <motion.div variants={hoverPop} className="mc-skeleton w-28 h-28 rounded-3xl overflow-hidden mb-5 shadow-lg shadow-gray-900/15">
                <img
                  src={feature.image}
                  alt=""
                  width={112}
                  height={112}
                  loading="lazy"
                  decoding="async"
                  {...imgSkeleton}
                  className="w-full h-full object-cover"
                />
              </motion.div>
              <h3 className="text-base font-bold text-gray-900 mb-2">{feature.title}</h3>
              <p className="text-sm text-gray-500 leading-relaxed">{feature.description}</p>
            </TiltCard>
          </RevealItem>
        ))}
      </RevealGroup>
    </div>
  </section>
);

export default FeaturesSection;
