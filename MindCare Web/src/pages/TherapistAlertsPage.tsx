// ============================================================
// MindCare — Therapist Console: SOS alerts from current patients
// (last 30 days). MindCare Backend/docs/handoff/sos.md, "Psychologist".
// ============================================================

import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import TherapistLayout from '../components/therapist/TherapistLayout';
import { ErrorPanel, LoadingPanel, relativeTime } from '../components/therapist/ApiStates';
import { SkeletonList } from '../components/common/Skeleton';
import { buildPatientDetailRoute } from '../constants/therapistConsole';
import { usePolling } from '../hooks/usePolling';
import { listPatientSosAlerts, SOS_STATUS_LABELS, type PatientSosAlert, type SosStatus } from '../services/sos.service';

const STYLES: Record<SosStatus, string> = {
  open: 'bg-red-100 text-red-800',
  cancelled: 'bg-gray-100 text-gray-700',
  followed_up: 'bg-amber-100 text-amber-800',
  closed: 'bg-emerald-100 text-emerald-800',
};

const TherapistAlertsPage: React.FC = () => {
  const [alerts, setAlerts] = useState<PatientSosAlert[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = usePolling(async () => {
    const res = await listPatientSosAlerts();
    if (res.data) {
      setAlerts(res.data);
      setError(null);
    } else setError(res.error ?? 'Couldn’t load SOS alerts.');
    return res.status;
  }, 30_000);

  return (
    <TherapistLayout breadcrumb={['Care', 'SOS alerts']}>
      <h1 className="text-5xl font-black text-gray-900 mb-2">
        SOS <span className="italic font-serif font-normal">alerts.</span>
      </h1>
      <p className="text-gray-500 mb-6 max-w-2xl">
        Times your current patients pressed SOS in the last 30 days. This list refreshes every 30 seconds.
      </p>

      {error && alerts && (
        <p role="alert" className="text-sm text-red-700 bg-red-50 border border-red-200 rounded-xl px-4 py-3 mb-4">
          Couldn’t refresh: {error}
        </p>
      )}

      {!alerts ? (
        error ? (
          <ErrorPanel
            message={error}
            onRetry={() => {
              setError(null);
              load();
            }}
          />
        ) : (
          <LoadingPanel label="Loading SOS alerts…">
            <SkeletonList pill buttons={1} className="space-y-3" />
          </LoadingPanel>
        )
      ) : alerts.length === 0 ? (
        <div className="bg-white rounded-2xl shadow-sm border border-gray-100 p-12 text-center text-gray-500">
          No SOS alerts from your patients in the last 30 days.
        </div>
      ) : (
        <ul className="space-y-3">
          {alerts.map((a) => (
            <li key={a.id} className="bg-white rounded-2xl shadow-sm border border-gray-100 p-5 flex flex-wrap items-center gap-3">
              <div className="flex-1 min-w-0">
                <p className="font-bold text-gray-900">{a.patient_name}</p>
                <p className="text-sm text-gray-500">
                  {new Date(a.created_at).toLocaleString('en-GB', { dateStyle: 'medium', timeStyle: 'short' })} · {relativeTime(a.created_at)}
                </p>
              </div>
              <span className={`text-xs font-semibold px-2.5 py-1 rounded-full ${STYLES[a.status]}`}>{SOS_STATUS_LABELS[a.status]}</span>
              <Link
                to={buildPatientDetailRoute(String(a.relationship_id))}
                className="text-sm font-semibold text-gray-700 border border-gray-200 bg-white px-4 py-2 rounded-xl hover:border-gray-400"
              >
                Open patient
              </Link>
            </li>
          ))}
        </ul>
      )}
    </TherapistLayout>
  );
};

export default TherapistAlertsPage;
