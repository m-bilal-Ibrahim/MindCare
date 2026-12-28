// ============================================================
// MindCare — Profile header (GET /psychologists/me/) with photo
// upload and removal (PUT / DELETE /psychologists/me/photo/).
// ============================================================

import React, { useRef, useState } from 'react';
import Avatar from '../common/Avatar';
import { flattenFieldErrors } from '../../services/api.service';
import { removeMyPhoto, setMyPhoto, type MyPsychologistProfile } from '../../services/psychologist.service';

const TAG_COLORS = ['bg-rose-100 text-rose-700', 'bg-violet-100 text-violet-700', 'bg-emerald-100 text-emerald-700', 'bg-sky-100 text-sky-700'];
const PHOTO_TYPES = ['image/jpeg', 'image/png', 'image/webp'];
const PHOTO_MAX_BYTES = 5 * 1024 * 1024;

interface Props {
  profile: MyPsychologistProfile;
  onChange: (profile: MyPsychologistProfile) => void;
}

const ProfileHeader: React.FC<Props> = ({ profile, onChange }) => {
  const inputRef = useRef<HTMLInputElement>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const apply = async (request: () => ReturnType<typeof removeMyPhoto>) => {
    setBusy(true);
    setError(null);
    const res = await request();
    setBusy(false);
    if (res.data) onChange(res.data);
    else setError(flattenFieldErrors(res.errorBody).photo ?? res.error ?? 'Couldn’t update your photo.');
  };

  const upload = (file: File | undefined) => {
    if (!file) return;
    if (!PHOTO_TYPES.includes(file.type)) return setError('Photo must be one of: JPG, PNG, WEBP.');
    if (file.size > PHOTO_MAX_BYTES) return setError('Photo must be 5 MB or smaller.');
    apply(() => setMyPhoto(file));
  };

  const initials =
    profile.full_name
      .replace(/^dr\.?\s+/i, '')
      .split(/\s+/)
      .filter(Boolean)
      .slice(0, 2)
      .map((w) => w[0].toUpperCase())
      .join('') || '?';
  const place = [profile.city?.name, profile.country?.name].filter(Boolean).join(', ');
  const facts = [
    profile.years_of_experience != null ? `${profile.years_of_experience} years` : null,
    profile.license_number ? `License ${profile.license_number}` : null,
    place || null,
    profile.timezone || null,
    profile.languages.length ? profile.languages.map((l) => l.name).join(' · ') : null,
  ].filter(Boolean);

  return (
    <div className="flex items-start gap-5">
      <div className="shrink-0 flex flex-col items-center gap-2">
        {profile.photo_url ? (
          <img src={profile.photo_url} alt="Your profile photo" className="w-14 h-14 rounded-full object-cover" />
        ) : (
          <Avatar initials={initials} color="bg-blue-950" size="lg" />
        )}
        <input
          ref={inputRef}
          type="file"
          accept={PHOTO_TYPES.join(',')}
          className="sr-only"
          aria-label="Profile photo"
          onChange={(e) => {
            upload(e.target.files?.[0]);
            e.target.value = '';
          }}
        />
        <button
          type="button"
          disabled={busy} title={busy ? 'Please wait…' : undefined}
          onClick={() => inputRef.current?.click()}
          className="text-xs font-semibold text-gray-600 underline underline-offset-2 disabled:opacity-50"
        >
          {busy ? 'Saving…' : profile.photo_url ? 'Change photo' : 'Add photo'}
        </button>
        {profile.photo_url && (
          <button
            type="button"
            disabled={busy} title={busy ? 'Please wait…' : undefined}
            onClick={() => apply(removeMyPhoto)}
            className="text-xs text-gray-500 hover:text-gray-900 disabled:opacity-50"
          >
            Remove
          </button>
        )}
      </div>
      <div className="min-w-0">
        <p className="text-xs font-semibold tracking-widest text-gray-500 uppercase mb-1">
          {profile.qualifications || 'Psychologist'}
        </p>
        <h1 className="text-4xl font-black text-gray-900 mb-2">{profile.full_name}</h1>
        <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-gray-500 mb-3">
          {facts.map((f) => (
            <span key={f}>{f}</span>
          ))}
        </div>
        {profile.specializations.length > 0 && (
          <div className="flex flex-wrap gap-2">
            {profile.specializations.map((s, i) => (
              <span key={s.slug} className={`text-xs font-semibold px-3 py-1 rounded-full ${TAG_COLORS[i % TAG_COLORS.length]}`}>
                {s.name}
              </span>
            ))}
          </div>
        )}
        {profile.bio && <p className="text-sm text-gray-600 mt-4 max-w-2xl">{profile.bio}</p>}
        {error && (
          <p role="alert" className="mt-3 text-sm text-red-700">
            {error}
          </p>
        )}
      </div>
    </div>
  );
};

export default ProfileHeader;
