// ============================================================
// MindCare — Therapist Console: Circles (community)
// The community API is for patients only (psychologists get 403,
// docs/handoff/community.md), so the screen shows no data yet.
// ============================================================

import React from 'react';
import Panels from '../components/common/Panels';
import { Video, Link2, Check } from 'lucide-react';
import TherapistLayout from '../components/therapist/TherapistLayout';
import Avatar from '../components/common/Avatar';
import NotAvailable from '../components/common/NotAvailable';
import { useTherapistAuth } from '../utils/authGuard';
import { initialsOf } from '../services/patientFile.service';

const FILTERS = ['Recent', 'Questions for therapist', 'Top this week'];
const REACH = ['Answers', 'People helped', 'Helpful rate', 'Trial referrals'];
const NA = 'Not available yet';
const CARD = 'bg-white rounded-2xl shadow-sm border border-gray-100';
const KICKER = 'text-xs font-semibold tracking-widest text-gray-500 uppercase';
const ICON_BUTTON = 'w-9 h-9 rounded-lg bg-white border border-gray-200 flex items-center justify-center text-gray-500 disabled:opacity-40';

const CirclesPage: React.FC = () => {
  const { therapist } = useTherapistAuth();

  return (
    <TherapistLayout
      breadcrumb={['Care', 'Circles']}
      headerAction={
        <div className="flex gap-2 shrink-0">
          <button type="button" disabled title={NA} className="border border-gray-200 bg-white text-gray-700 text-sm font-semibold px-4 py-2.5 rounded-xl disabled:opacity-40">
            Community guidelines
          </button>
          <button type="button" disabled title={NA} className="inline-flex items-center gap-2 bg-gray-900 text-white text-sm font-semibold px-4 py-2.5 rounded-xl disabled:opacity-40">
            + Host a Q&amp;A
          </button>
        </div>
      }
    >
      <h1 className="text-5xl font-black text-gray-900 mb-2">
        Where your <span className="italic font-serif font-normal">people</span> talk.
      </h1>
      <p className="text-gray-500 mb-4 max-w-5xl">
        You show up here as a verified therapist — answers carry a green check. No medical advice in DMs.
      </p>

      <Panels className="grid grid-cols-1 xl:grid-cols-[280px_1fr_320px] gap-6">
        {/* Your circles */}
        <div className={`${CARD} p-5 h-fit`}>
          <p className={`${KICKER} mb-1`}>Your circles</p>
          <NotAvailable />
          <button type="button" disabled title={NA} className="w-full mt-4 border border-gray-200 text-gray-700 text-sm font-semibold py-2.5 rounded-xl disabled:opacity-40">
            Browse more circles
          </button>
        </div>

        {/* Feed */}
        <div>
          {/* Composer */}
          <form onSubmit={(e) => e.preventDefault()} className="bg-[#EFE9DF] rounded-2xl p-5 mb-5">
            <div className="flex gap-3 mb-3">
              <Avatar initials={initialsOf(therapist?.name.replace('Dr. ', '') ?? '')} color="bg-blue-950" />
              <textarea
                disabled
                title={NA}
                rows={2}
                aria-label="Post to a circle"
                placeholder="Share something with a circle... (your therapist badge will show)"
                className="flex-1 px-4 py-3 text-sm border border-gray-200 rounded-xl bg-white resize-none disabled:opacity-60"
              />
            </div>
            <div className="flex items-center justify-between flex-wrap gap-3">
              <div className="flex items-center gap-2">
                <button type="button" disabled title={NA} aria-label="Attach video" className={ICON_BUTTON}>
                  <Video size={14} />
                </button>
                <button type="button" disabled title={NA} aria-label="Attach link" className={ICON_BUTTON}>
                  <Link2 size={14} />
                </button>
                <p className="text-xs text-gray-500 hidden sm:block">Posting is not available yet.</p>
              </div>
              <button type="submit" disabled title={NA} className="bg-gray-900 text-white text-sm font-semibold px-5 py-2.5 rounded-xl disabled:opacity-40 disabled:cursor-not-allowed">
                Post
              </button>
            </div>
          </form>

          {/* Feed filters */}
          <div className="flex gap-2 mb-5">
            {FILTERS.map((f, i) => (
              <button
                key={f}
                type="button"
                disabled
                title={NA}
                className={`text-sm font-semibold px-4 py-2 rounded-full disabled:opacity-60 ${
                  i === 0 ? 'bg-gray-900 text-white' : 'bg-white border border-gray-200 text-gray-600'
                }`}
              >
                {f}
              </button>
            ))}
          </div>

          {/* Posts */}
          <div className="space-y-5">
            <div className={`${CARD} p-6`}>
              <NotAvailable note="Circle posts and questions will appear here." />
              <textarea
                disabled
                title={NA}
                rows={3}
                aria-label="Verified answer"
                placeholder="Write a verified answer…"
                className="w-full px-3 py-2.5 text-sm border border-gray-200 rounded-lg bg-gray-50 resize-none mb-2 disabled:opacity-60"
              />
              <div className="flex justify-end gap-2">
                <button type="button" disabled title={NA} className="border border-gray-200 bg-white text-gray-700 text-xs font-semibold px-3 py-2 rounded-lg disabled:opacity-40">
                  Save draft
                </button>
                <button type="button" disabled title={NA} className="inline-flex items-center gap-1.5 bg-gray-900 text-white text-xs font-semibold px-3 py-2 rounded-lg disabled:opacity-40">
                  <Check size={12} aria-hidden="true" /> Post answer
                </button>
              </div>
            </div>
          </div>
        </div>

        {/* Right sidebar */}
        <aside className="space-y-6">
          <div className={`${CARD} p-6`}>
            <p className={`${KICKER} mb-1`}>Verified voice</p>
            <h3 className="text-lg font-bold text-gray-900 mb-4">Your reach</h3>
            <div className="grid grid-cols-2 gap-4">
              {REACH.map((label) => (
                <div key={label}>
                  <p className="text-3xl font-black text-gray-900">—</p>
                  <p className="text-xs text-gray-500">{label}</p>
                  <p className="text-xs text-gray-400">{NA}</p>
                </div>
              ))}
            </div>
          </div>

          <div className={`${CARD} p-6`}>
            <p className={KICKER}>Questions waiting for a therapist</p>
            <NotAvailable />
          </div>

          <div className="bg-[#EFE9DF] rounded-2xl p-6">
            <p className={`${KICKER} mb-2`}>Private to you</p>
            <p className="text-sm text-gray-600 leading-relaxed">
              Your patients can&apos;t see what you post here unless they&apos;re members of the same circle — and
              your replies never name them.
            </p>
          </div>
        </aside>
      </Panels>
    </TherapistLayout>
  );
};

export default CirclesPage;
