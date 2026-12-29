// ============================================================
// MindCare — Journal entries the patient chose to share (read only).
// GET /journals/psychologist/patients/{rel}/entries/. Every read is audited, so
// this loads only when its tab is opened. The patient can stop sharing at any time.
// ============================================================

import React, { useCallback, useEffect, useState } from 'react';
import { SkeletonRows } from '../common/Skeleton';
import { ErrorPanel, LoadingPanel, formatDate } from './ApiStates';
import { getSharedEntries, type SharedEntry } from '../../services/patientFile.service';

const SharedJournal: React.FC<{ rel: number }> = ({ rel }) => {
  const [entries, setEntries] = useState<SharedEntry[] | null>(null);
  const [next, setNext] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(
    async (page: number) => {
      setError(null);
      setBusy(true);
      const res = await getSharedEntries(rel, page);
      setBusy(false);
      if (!res.data) return setError(res.error ?? 'Couldn’t load the shared entries.');
      const { results, next: more } = res.data;
      setEntries((prev) => (page === 1 ? results : [...new Map([...(prev ?? []), ...results].map((e) => [e.id, e])).values()]));
      setNext(more ? page + 1 : null);
    },
    [rel]
  );
  useEffect(() => {
    load(1);
  }, [load]);

  if (!entries)
    return error ? (
      <ErrorPanel message={error} onRetry={() => load(1)} />
    ) : (
      <LoadingPanel label="Loading shared entries…">
        <SkeletonRows bare rows={4} />
      </LoadingPanel>
    );

  if (entries.length === 0)
    return (
      <p className="text-sm text-gray-500 py-8 text-center">
        No shared entries. The patient chooses in the app which journal entries you can read.
      </p>
    );

  return (
    <>
      <p className="text-sm text-gray-500 mb-4">Read only. You see only the entries this patient chose to share, and they can stop sharing at any time.</p>
      <ul className="space-y-4">
        {entries.map((e) => (
          <li key={e.id} className="rounded-xl border border-gray-200 p-4 sm:p-5">
            <div className="flex flex-wrap items-baseline justify-between gap-x-4">
              <h3 className="font-bold text-gray-900 break-words">{e.title || 'Untitled entry'}</h3>
              <p className="text-xs text-gray-500">{formatDate(e.local_date)}</p>
            </div>
            <p className="text-sm text-gray-700 leading-relaxed whitespace-pre-line break-words mt-2">{e.body}</p>
            <div className="flex flex-wrap items-center gap-2 mt-3 text-xs">
              {e.mood != null && <span className="font-semibold px-2.5 py-1 rounded-full bg-emerald-100 text-emerald-800">Mood {e.mood} of 5</span>}
              {e.tags.map((t) => (
                <span key={t} className="px-2.5 py-1 rounded-full bg-gray-100 text-gray-700 capitalize">
                  {t.replace(/_/g, ' ')}
                </span>
              ))}
              {e.shared_at && <span className="text-gray-500">Shared {formatDate(e.shared_at)}</span>}
            </div>
          </li>
        ))}
      </ul>
      {error && (
        <p role="alert" className="text-sm text-red-700 mt-4">
          {error}
        </p>
      )}
      {next && (
        <button
          type="button"
          onClick={() => load(next)}
          disabled={busy}
          title={busy ? 'Please wait…' : undefined}
          className="mt-4 text-sm font-semibold text-gray-700 border border-gray-200 bg-white px-4 py-2.5 rounded-xl hover:border-gray-400 disabled:opacity-50"
        >
          {busy ? 'Loading…' : 'Show older entries'}
        </button>
      )}
    </>
  );
};

export default SharedJournal;
