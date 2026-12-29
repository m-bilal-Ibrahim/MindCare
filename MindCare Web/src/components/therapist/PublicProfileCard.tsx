// ============================================================
// MindCare — "Public profile" switch.
// PATCH /psychologists/me/ {is_profile_public}. Off by default. Turning it on
// shows the profile to anyone, so it is confirmed first.
// ============================================================

import React, { useCallback, useEffect, useState } from 'react';
import Switch from '../common/Switch';
import { SkeletonLines } from '../common/Skeleton';
import ConfirmSheet from './ConfirmSheet';
import { ErrorPanel } from './ApiStates';
import { getMyProfile, updateMyProfile } from '../../services/psychologist.service';

const PublicProfileCard: React.FC = () => {
  const [on, setOn] = useState<boolean | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [asking, setAsking] = useState(false);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    setError(null);
    const res = await getMyProfile();
    if (res.data) setOn(res.data.is_profile_public ?? false);
    else setError(res.error ?? 'Couldn’t load this setting.');
  }, []);
  useEffect(() => {
    load();
  }, [load]);

  const save = async (next: boolean) => {
    setBusy(true);
    setError(null);
    const res = await updateMyProfile({ is_profile_public: next });
    setBusy(false);
    if (!res.data) return setError(res.error ?? 'Couldn’t save.');
    setOn(res.data.is_profile_public ?? next);
    setAsking(false);
  };

  if (on === null)
    return error ? (
      <ErrorPanel message={error} onRetry={load} />
    ) : (
      <div className="bg-white rounded-2xl shadow-sm border border-gray-100 p-6">
        <SkeletonLines lines={2} />
      </div>
    );

  return (
    <section className="bg-white rounded-2xl shadow-sm border border-gray-100 px-6 py-2">
      <Switch
        title="Public profile"
        note={
          on
            ? 'Anyone can open your profile, and patients can send you an enquiry before they request care.'
            : 'Your profile is private. Turn this on to let people read it and send you an enquiry.'
        }
        on={on}
        disabled={busy}
        onChange={(next) => (next ? setAsking(true) : save(false))}
      />
      {error && !asking && (
        <p role="alert" className="text-sm text-red-700 pb-3">
          {error}
        </p>
      )}
      {asking && (
        <ConfirmSheet
          open
          title="Make your profile public?"
          body="Anyone, even without an account, will see your name, photo, bio, specialisations, languages and session fee. You can turn this off at any time."
          confirmLabel="Make it public"
          busy={busy}
          error={error}
          onConfirm={() => save(true)}
          onClose={() => {
            if (busy) return;
            setError(null);
            setAsking(false);
          }}
        />
      )}
    </section>
  );
};

export default PublicProfileCard;
