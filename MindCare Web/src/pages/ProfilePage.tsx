// ============================================================
// MindCare — Therapist Console: Profile & Availability
// Profile (view / edit / photo), "accepting new patients",
// earnings and the uploaded credential documents. Weekly hours
// live on the Schedule page.
// ============================================================

import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight } from 'lucide-react';
import TherapistLayout from '../components/therapist/TherapistLayout';
import EarningsPanel from '../components/therapist/EarningsPanel';
import ProfileHeader from '../components/therapist/ProfileHeader';
import ProfileEditForm from '../components/therapist/ProfileEditForm';
import AvailabilityCard from '../components/therapist/AvailabilityCard';
import { ErrorPanel, LoadingPanel, formatDate } from '../components/therapist/ApiStates';
import { getMyProfile, type MyPsychologistProfile } from '../services/psychologist.service';
import { CONSOLE_ROUTES } from '../constants/therapistConsole';

const TABS = ['Profile', 'Earnings', 'Credentials'] as const;
type ProfileTab = (typeof TABS)[number];

const DOC_KINDS = { license: 'License document', degree: 'Degree certificate', other: 'Other document' } as const;

const ProfilePage: React.FC = () => {
  const [activeTab, setActiveTab] = useState<ProfileTab>('Profile');
  const [profile, setProfile] = useState<MyPsychologistProfile | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setError(null);
    const res = await getMyProfile();
    if (res.data) setProfile(res.data);
    else setError(res.error ?? 'Couldn’t load your profile.');
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  return (
    <TherapistLayout breadcrumb={['Account', 'Profile & availability']}>
      <div className="mb-8">
        {error ? (
          <ErrorPanel message={error} onRetry={load} />
        ) : profile ? (
          <ProfileHeader profile={profile} onChange={setProfile} />
        ) : (
          <LoadingPanel label="Loading your profile…" />
        )}
      </div>

      <div className="mb-10 max-w-2xl space-y-4">
        <AvailabilityCard />
        <Link
          to={CONSOLE_ROUTES.SCHEDULE}
          className="inline-flex items-center gap-1.5 text-sm font-semibold text-gray-700 hover:text-gray-900"
        >
          Set your weekly hours on the Schedule page <ArrowRight size={14} aria-hidden="true" />
        </Link>
      </div>

      {/* Tabs */}
      <div className="flex gap-6 border-b border-gray-200 mb-8 overflow-x-auto">
        {TABS.map((tab) => (
          <button
            key={tab}
            type="button"
            onClick={() => setActiveTab(tab)}
            className={`pb-3 text-sm font-semibold whitespace-nowrap border-b-2 transition-colors ${
              activeTab === tab ? 'text-gray-900 border-gray-900' : 'text-gray-400 border-transparent hover:text-gray-600'
            }`}
          >
            {tab}
          </button>
        ))}
      </div>

      <div className="max-w-4xl">
        {activeTab === 'Earnings' && <EarningsPanel />}

        {activeTab === 'Profile' && profile && <ProfileEditForm profile={profile} onSaved={setProfile} />}

        {activeTab === 'Credentials' && profile && (
          <section className="bg-white rounded-2xl shadow-sm border border-gray-100 p-6">
            <h2 className="font-bold text-gray-900 mb-1">Your licence</h2>
            <p className="text-xs text-gray-500 mb-4">
              These can’t be changed after registration. Contact support to correct them.
            </p>
            <dl className="grid grid-cols-1 sm:grid-cols-[160px_1fr] gap-x-4 gap-y-2 text-sm mb-6">
              {[
                ['License number', profile.license_number],
                ['Issuing country', profile.license_issuing_country?.name],
                ['Issuing authority', profile.license_issuing_authority],
                ['Qualifications', profile.qualifications],
              ].map(([label, value]) => (
                <React.Fragment key={label}>
                  <dt className="text-gray-500">{label}</dt>
                  <dd className="text-gray-900 break-words">{value || '—'}</dd>
                </React.Fragment>
              ))}
            </dl>
            <h2 className="font-bold text-gray-900 mb-2">Uploaded documents</h2>
            {profile.documents.length === 0 ? (
              <p className="text-sm text-gray-500">No documents uploaded.</p>
            ) : (
              <ul className="divide-y divide-gray-100">
                {profile.documents.map((d) => (
                  <li key={d.id} className="py-3 flex flex-wrap justify-between gap-2 text-sm">
                    <span className="font-semibold text-gray-900">{DOC_KINDS[d.kind] ?? d.kind}</span>
                    <span className="text-gray-500">
                      {d.file_type.toUpperCase()} · uploaded {formatDate(d.uploaded_at)}
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </section>
        )}
      </div>
    </TherapistLayout>
  );
};

export default ProfilePage;
