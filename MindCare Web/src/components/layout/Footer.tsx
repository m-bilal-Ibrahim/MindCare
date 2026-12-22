// ============================================================
// MindCare — Footer Component
// ============================================================

import React from 'react';
import { Link } from 'react-router-dom';
import { motion } from 'framer-motion';
import Logo from '../common/Logo';
import { ROUTES } from '../../constants';

interface FooterLink {
  label: string;
  to: string;
}

const PLATFORM_LINKS: FooterLink[] = [
  { label: 'How it works', to: '/#how-it-works' },
  { label: 'For therapists', to: ROUTES.FOR_THERAPISTS },
  { label: 'For NGOs', to: ROUTES.FOR_NGOS },
  { label: 'Pricing', to: ROUTES.PRICING },
  { label: 'Stories', to: ROUTES.STORIES },
];

const COMPANY_LINKS: FooterLink[] = [
  { label: 'About us', to: ROUTES.ABOUT_US },
  { label: 'Help', to: ROUTES.HELP },
];

const LEGAL_LINKS: FooterLink[] = [
  { label: 'Privacy Policy', to: ROUTES.PRIVACY },
  { label: 'Terms of Service', to: ROUTES.TERMS },
  { label: 'HIPAA Alignment', to: ROUTES.HIPAA },
  { label: 'Cookie Policy', to: ROUTES.COOKIES },
];

const Footer: React.FC = () => (
  <footer className="bg-gray-900 text-gray-400 pt-16 pb-10" role="contentinfo">
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
      <div className="grid grid-cols-1 md:grid-cols-4 gap-10 mb-12">
        {/* Brand */}
        <div className="md:col-span-1">
          <Logo className="text-white" onDark />
          <p className="mt-4 text-sm leading-relaxed">
            Weekly therapy, AI co-pilot, and the days between — all in one place.
          </p>
          <p className="mt-4 text-xs text-gray-600">© {new Date().getFullYear()} MindCare. All rights reserved.</p>
        </div>

        {/* Platform */}
        <div>
          <h3 className="text-white text-sm font-semibold mb-4 uppercase tracking-widest">Platform</h3>
          <ul className="space-y-2 text-sm">
            {PLATFORM_LINKS.map((l) => (
              <li key={l.label}>
                <Link to={l.to} className="hover:text-white transition-colors">{l.label}</Link>
              </li>
            ))}
          </ul>
        </div>

        {/* Company */}
        <div>
          <h3 className="text-white text-sm font-semibold mb-4 uppercase tracking-widest">Company</h3>
          <ul className="space-y-2 text-sm">
            {COMPANY_LINKS.map((l) => (
              <li key={l.label}>
                <Link to={l.to} className="hover:text-white transition-colors">{l.label}</Link>
              </li>
            ))}
          </ul>
        </div>

        {/* Legal */}
        <div>
          <h3 className="text-white text-sm font-semibold mb-4 uppercase tracking-widest">Legal</h3>
          <ul className="space-y-2 text-sm">
            {LEGAL_LINKS.map((l) => (
              <li key={l.label}>
                <Link to={l.to} className="hover:text-white transition-colors">{l.label}</Link>
              </li>
            ))}
          </ul>
        </div>
      </div>

      {/* Big wordmark: letters rise in one after another; each lifts on hover */}
      <motion.p
        aria-hidden="true"
        className="flex justify-between select-none font-black tracking-tighter leading-[0.8] text-[#F5F0E8] text-[clamp(3.5rem,18.2vw,14.5rem)] pt-[0.1em] pb-[0.06em] mb-8 overflow-hidden"
        initial="hidden"
        whileInView="visible"
        viewport={{ once: true, amount: 0.4 }}
        variants={{ hidden: {}, visible: { transition: { staggerChildren: 0.05 } } }}
      >
        {[...'MindCare'].map((ch, i) => (
          <motion.span
            key={i}
            className="inline-block cursor-default"
            variants={{ hidden: { y: '100%', opacity: 0 }, visible: { y: '0%', opacity: 1, transition: { duration: 0.9, ease: [0.16, 1, 0.3, 1] } } }}
            whileHover={{ y: '-8%', color: '#FB923C', transition: { type: 'spring', stiffness: 400, damping: 14 } }}
          >
            {ch}
          </motion.span>
        ))}
        <motion.span
          className="inline-block text-orange-500"
          variants={{ hidden: { scale: 0, opacity: 0 }, visible: { scale: 1, opacity: 1, transition: { type: 'spring', stiffness: 300, damping: 12, delay: 0.5 } } }}
        >
          .
        </motion.span>
      </motion.p>

      {/* Bottom bar */}
      <div className="border-t border-gray-800 pt-6 flex flex-col sm:flex-row items-center justify-between gap-4 text-xs text-gray-600">
        <p>PMDC-verified therapists · HIPAA-aligned</p>
        <div className="flex gap-4">
          <Link to={ROUTES.CLIENT_APP} className="hover:text-gray-400 transition-colors">Get started</Link>
        </div>
      </div>
    </div>
  </footer>
);

export default Footer;
