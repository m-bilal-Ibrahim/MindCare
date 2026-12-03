// ============================================================
// MindCare — Patient report (psychologist, current patients only). Module 6.14,
// MindCare Backend/docs/handoff/reports.md. Dates are the patient's local days.
// ============================================================

import { apiFetch } from './api.service';
import type { RiskLevel } from './notes.service';

export type ReportPeriod = 'week' | 'month' | 'custom';
/** One bucket; value null = no data (draw a gap, not a zero). */
export interface Point<V = number> {
  date: string;
  value: V | null;
}
export interface Change {
  current: number | null;
  previous: number | null;
  change: number | null;
}

export interface PatientReport {
  generated_at: string;
  relationship_id: number;
  patient: { display_name: string };
  period: {
    type: ReportPeriod;
    start: string;
    end: string;
    data_start: string;
    data_end: string;
    days: number;
    is_partial: boolean;
    clipped_to_care_start: boolean;
    care_started_on: string;
    timezone: string;
    granularity: 'day' | 'week';
  };
  previous_period: { start: string; end: string } | null;
  sessions: {
    completed: number;
    no_show: number;
    cancelled_by_patient: { on_time: number; late: number };
    cancelled_by_psychologist: number;
    cancelled_by_system: number;
    expired: number;
    attendance_rate: number | null;
    minutes_attended: number;
    next_confirmed_at: string | null;
    series: { completed: Point[]; no_show: Point[] };
  };
  therapy_notes: {
    count: number;
    progress: { rated_notes: number; first: number | null; last: number | null; average: number | null; change: number | null };
    risk: { counts: Record<RiskLevel, number>; first: RiskLevel | null; latest: RiskLevel | null };
    series: { progress_rating: Point[]; risk_level: Point<RiskLevel>[] };
  };
  mood: {
    check_ins: number;
    days_with_check_in_percent: number | null;
    average_mood: number | null;
    distribution: Record<'1' | '2' | '3' | '4' | '5', number>;
    top_tags: { tag: string; count: number }[];
    longest_streak: number;
    series: { average_mood: Point[] };
  };
  care_plan: {
    has_plan: boolean;
    adherence: number | null;
    completions: number;
    average_difficulty: number | null;
    completion_notes: number;
    goals_achieved: number;
    goals_dropped: number;
    legacy_items_excluded: number;
    goals: {
      id: number;
      title: string;
      category: string;
      status: string;
      adherence: number | null;
      tasks: {
        id: number;
        title: string;
        frequency: string;
        times_per_week: number | null;
        status: string;
        completions: number;
        adherence: number | null;
        done_in_period: boolean | null;
      }[];
    }[];
    series: { adherence: Point[] };
  };
  sos: { count: number; alerts: { date: string; status: string }[] };
  sensors: { available: boolean };
  comparison: Record<'attendance_rate' | 'average_mood' | 'adherence' | 'average_progress_rating', Change>;
  indicators: { code: string; message: string }[];
}

export function getReport(rel: number, period: ReportPeriod, start?: string, end?: string) {
  const q = new URLSearchParams({ period });
  if (start) q.set('start', start);
  if (period === 'custom' && end) q.set('end', end);
  return apiFetch<PatientReport>(`/reports/psychologist/patients/${rel}/report/?${q}`);
}
