// ============================================================
// MindCare — "Add AI recommendations to this patient's plan".
// Creates the patient's AI draft from the same answers (Age comes from the
// patient's own date of birth) and opens it, filled in and editable.
// Nothing reaches the patient until the psychologist sends it.
// ============================================================

import React, { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { ClipboardPlus } from 'lucide-react';
import { SkeletonLines } from '../common/Skeleton';
import { buildAiDraftRoute, buildCarePlanRoute } from '../../constants/therapistConsole';
import { createDraft } from '../../services/aiDraft.service';
import { flattenFieldErrors } from '../../services/api.service';
import { getPatients, type AnxietyPredictionInput, type AssignedPatient } from '../../services/psychologist.service';

const AddToPlan: React.FC<{ input: AnxietyPredictionInput }> = ({ input }) => {
  const navigate = useNavigate();
  const [patients, setPatients] = useState<AssignedPatient[] | null>(null);
  const [rel, setRel] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setError(null);
    const res = await getPatients();
    if (res.data) setPatients(res.data);
    else setError(res.error ?? 'Couldn’t load your patients.');
  }, []);
  useEffect(() => {
    load();
  }, [load]);

  const add = async () => {
    const { Age: _age, ...answers } = input;
    setBusy(true);
    setError(null);
    const res = await createDraft(Number(rel), answers);
    setBusy(false);
    if (res.data) return navigate(buildAiDraftRoute(Number(rel)));
    setError(res.status === 400 && res.errorBody ? Object.values(flattenFieldErrors(res.errorBody)).join(' ') : res.error ?? 'Couldn’t add the recommendations.');
  };

  return (
    <div className="rounded-2xl border border-gray-200 bg-white p-4">
      {!patients && !error ? (
        <SkeletonLines lines={1} />
      ) : patients?.length === 0 ? (
        <p className="text-sm text-gray-500">You have no current patients to add these recommendations to.</p>
      ) : (
        patients && (
          <div className="flex flex-col sm:flex-row sm:items-end gap-3">
            <label className="block flex-1 min-w-0">
              <span className="block text-xs font-bold text-gray-700 uppercase tracking-wide mb-1.5">Patient</span>
              <select
                value={rel}
                onChange={(e) => {
                  setRel(e.target.value);
                  setError(null);
                }}
                className="w-full rounded-xl border border-gray-200 bg-white px-3 py-2.5 text-base sm:text-sm text-gray-900 focus:outline-none focus:ring-2 focus:ring-gray-900"
              >
                <option value="">Choose the patient</option>
                {patients.map((p) => (
                  <option key={p.relationship_id} value={p.relationship_id}>
                    {p.full_name}
                  </option>
                ))}
              </select>
            </label>
            <button
              type="button"
              onClick={add}
              disabled={!rel || busy}
              title={!rel ? 'Choose the patient first' : busy ? 'Please wait…' : undefined}
              className="inline-flex items-center justify-center gap-2 bg-gray-900 text-white text-sm font-semibold px-4 py-2.5 rounded-xl hover:bg-gray-800 disabled:opacity-50"
            >
              <ClipboardPlus size={16} aria-hidden="true" /> {busy ? 'Adding…' : 'Add AI recommendations to this patient’s plan'}
            </button>
          </div>
        )
      )}
      {patients && patients.length > 0 && (
        <p className="text-xs text-gray-500 mt-2">
          You can change everything before you send it. The age comes from the patient’s profile, so the result can differ slightly.
        </p>
      )}
      {error && (
        <p role="alert" className="text-sm text-red-700 mt-2">
          {error}{' '}
          {rel ? (
            /open AI draft/i.test(error) ? (
              <Link to={buildAiDraftRoute(Number(rel))} className="font-semibold underline">
                Open that draft
              </Link>
            ) : (
              <Link to={buildCarePlanRoute(rel)} className="font-semibold underline">
                Open the care-plan editor
              </Link>
            )
          ) : (
            <button type="button" onClick={load} className="font-semibold underline">
              Try again
            </button>
          )}
        </p>
      )}
    </div>
  );
};

export default AddToPlan;
