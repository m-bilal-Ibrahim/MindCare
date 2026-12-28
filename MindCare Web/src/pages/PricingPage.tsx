// ============================================================
// MindCare — Pricing Page ("One price. No surprises.")
// Tall rounded cards on a soft grid, the paid plan in dark, a promise pill below.
// ============================================================

import React from 'react';
import { Link } from 'react-router-dom';
import { BadgeCheck, Check } from 'lucide-react';
import Navbar from '../components/layout/Navbar';
import Footer from '../components/layout/Footer';
import { RevealGroup, RevealItem } from '../components/motion/Reveal';
import { ROUTES, PRICING_PLAN } from '../constants';
import { cn } from '../utils/cn';

// Same plan twice: free for the first 7 days, then the monthly price.
const CARDS = [
  { pill: 'Free trial', price: 'Rs 0', period: 'for 7 days', tagline: 'Everything in Premium', cta: 'Start free trial', dark: false },
  { pill: PRICING_PLAN.name, price: PRICING_PLAN.price, period: PRICING_PLAN.period, tagline: PRICING_PLAN.trial, cta: 'Get started', dark: true },
];

/** Glossy balls and a ring at the page edges. Still pictures: they cost nothing while scrolling. */
const BALL = 'radial-gradient(circle at 30% 28%, #FFEDD5 0%, #FB923C 32%, #E11D48 72%, #4C0519 100%)';
const RING = 'radial-gradient(closest-side, transparent 47%, #9F1239 49%, #F97316 60%, #FFEDD5 73%, #FB923C 84%, #9F1239 98%, transparent 100%)';

const PricingPage: React.FC = () => (
  <div className="min-h-screen mc-page-glow flex flex-col">
    <Navbar />

    <main className="relative flex-1 overflow-hidden">
      <div
        className="absolute inset-0 pointer-events-none"
        aria-hidden="true"
        style={{
          backgroundImage:
            'radial-gradient(circle at center, rgb(17 24 39 / 0.22) 1.5px, transparent 2px), linear-gradient(rgb(17 24 39 / 0.06) 1px, transparent 1px), linear-gradient(90deg, rgb(17 24 39 / 0.06) 1px, transparent 1px)',
          backgroundSize: '56px 56px',
          backgroundPosition: '28px 28px, 0 0, 0 0',
        }}
      />
      <div className="hidden sm:block pointer-events-none" aria-hidden="true">
        <span className="absolute top-20 -right-28 w-56 h-56 rounded-full rotate-12" style={{ background: RING }} />
        <span className="absolute top-[46%] -left-12 w-28 h-28 rounded-full shadow-2xl" style={{ background: BALL }} />
        <span className="absolute bottom-10 -right-8 w-24 h-24 rounded-full shadow-2xl" style={{ background: BALL }} />
      </div>

      <div className="relative max-w-5xl mx-auto px-4 sm:px-6 pt-24 pb-12">
        <RevealGroup stagger={0.12}>
          <RevealItem>
            <h1 className="text-4xl sm:text-5xl font-black leading-[1.1] mb-8 sm:mb-10">
              <span className="block text-gray-900">One price.</span>
              <span className="block italic font-serif font-normal text-gray-500">No surprises.</span>
            </h1>
          </RevealItem>

          <div className="grid gap-6 md:grid-cols-2">
            {CARDS.map(({ pill, price, period, tagline, cta, dark }) => (
              <RevealItem key={pill} className="h-full">
                <section
                  aria-label={pill}
                  className={cn(
                    'h-full flex flex-col rounded-[2rem] overflow-hidden shadow-xl shadow-gray-900/15 transition-[translate,box-shadow] duration-300 hover:-translate-y-1.5 hover:shadow-2xl',
                    dark ? 'bg-gray-900 text-white' : 'bg-white text-gray-900'
                  )}
                >
                  {/* Tinted top with its own rounded lower edge */}
                  <div className={cn('rounded-[2rem] px-7 sm:px-8 pt-7 pb-6', dark ? 'bg-gray-800' : 'bg-[#F5F0E8]')}>
                    <h2
                      className={cn(
                        'inline-block rounded-full px-5 py-2 text-sm font-bold text-white mb-5',
                        dark ? 'bg-gradient-to-r from-orange-600 to-rose-600' : 'bg-gray-900'
                      )}
                    >
                      {pill}
                    </h2>
                    <p className="mb-4">
                      <span className="text-5xl font-black">{price}</span>{' '}
                      <span className={dark ? 'text-gray-300' : 'text-gray-600'}>{period}</span>
                    </p>
                    <p className={cn('border-l-2 pl-3 font-semibold', dark ? 'border-gray-500' : 'border-gray-400')}>{tagline}</p>
                  </div>

                  <ul className="px-7 sm:px-8 py-7 space-y-4 flex-1">
                    {PRICING_PLAN.features.map((feature) => (
                      <li key={feature} className="flex items-center gap-3 font-medium">
                        <Check size={18} strokeWidth={3} className={cn('shrink-0', dark ? 'text-orange-400' : 'text-gray-900')} aria-hidden="true" />
                        {feature}
                      </li>
                    ))}
                  </ul>

                  <div className="px-7 sm:px-8 pb-8">
                    <Link
                      to={ROUTES.CLIENT_APP}
                      className={cn(
                        'block rounded-full py-4 text-center font-bold text-white shadow-[inset_0_1px_1px_rgb(255_255_255/0.45),inset_0_-3px_6px_rgb(0_0_0/0.25),0_10px_20px_-8px_rgb(0_0_0/0.5)]',
                        dark ? 'bg-gradient-to-b from-orange-600 to-rose-700' : 'bg-gradient-to-b from-gray-700 to-gray-950'
                      )}
                    >
                      {cta}
                    </Link>
                  </div>
                </section>
              </RevealItem>
            ))}
          </div>

          <RevealItem>
            <p className="mt-8 mx-auto w-fit flex items-center gap-2.5 rounded-full bg-white/70 border border-white px-6 py-3.5 text-sm text-gray-700 shadow-sm">
              <BadgeCheck size={18} className="text-orange-600 shrink-0" aria-hidden="true" />
              <span>
                <strong className="text-gray-900">Honest pricing</strong> – Cancel any time
              </span>
            </p>
          </RevealItem>
        </RevealGroup>
      </div>
    </main>

    <Footer />
  </div>
);

export default PricingPage;
