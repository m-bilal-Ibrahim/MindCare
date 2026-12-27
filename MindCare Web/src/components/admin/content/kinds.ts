// ============================================================
// MindCare — Admin content: the fields of each content kind
// Limits mirror docs/validation-rules.md; the backend checks again.
// ============================================================

import type { ContentBase, ContentItem, MediaKind } from '../../../services/content.service';

export interface Field {
  name: string;
  label: string;
  type?: 'text' | 'textarea' | 'number' | 'select' | 'steps';
  options?: { value: string; label: string }[];
  required?: boolean;
  rtl?: boolean;
  max?: number;
  hint?: string;
  /** an empty number is sent as null (otherwise it is left out) */
  nullable?: boolean;
}

export interface ContentKind {
  key: string;
  label: string;
  singular: string;
  base: ContentBase;
  /** the publish switch: is_active or is_published */
  liveField: 'is_active' | 'is_published';
  fields: Field[];
  media: MediaKind[];
  title: (item: ContentItem) => string;
  subtitle: (item: ContentItem) => string;
}

const words = (value: string) => {
  const s = value.replace(/_/g, ' ');
  return s.charAt(0).toUpperCase() + s.slice(1);
};
const options = (...values: string[]) => values.map((value) => ({ value, label: words(value) }));
const breath = (name: string, label: string): Field => ({ name, label, type: 'number', nullable: true });
const arabicFields = (max: number): Field[] => [
  { name: 'arabic', label: 'Arabic text', type: 'textarea', rtl: true, required: true, max },
  { name: 'transliteration', label: 'Transliteration', type: 'textarea', max: 20000 },
  { name: 'translation', label: 'Translation', type: 'textarea', required: true, max },
];

export const CONTENT_KINDS: ContentKind[] = [
  {
    key: 'quotes',
    label: 'Quotes',
    singular: 'quote',
    base: 'motivation/admin/quotes',
    liveField: 'is_active',
    media: [],
    fields: [
      { name: 'text', label: 'Quote', type: 'textarea', required: true, max: 500 },
      { name: 'author', label: 'Author', max: 100 },
      { name: 'category', label: 'Category', type: 'select', options: [{ value: '', label: 'None' }, ...options('hope', 'resilience', 'calm', 'self_care')] },
    ],
    title: (q) => String(q.text),
    subtitle: (q) => [q.author, q.category && words(String(q.category))].filter(Boolean).join(' · '),
  },
  {
    key: 'duas',
    label: 'Duas',
    singular: 'dua',
    base: 'motivation/admin/duas',
    liveField: 'is_active',
    media: ['audio'],
    fields: [
      { name: 'title', label: 'Title', required: true, max: 120 },
      { name: 'reference', label: 'Reference', required: true, max: 60, hint: 'e.g. Quran 21:87' },
      ...arabicFields(5000),
      { name: 'sort_order', label: 'Sort order', type: 'number' },
    ],
    title: (d) => String(d.title),
    subtitle: (d) => [d.reference, d.has_audio ? 'Has audio' : 'No audio'].join(' · '),
  },
  {
    key: 'surahs',
    label: 'Surahs',
    singular: 'surah',
    base: 'motivation/admin/surahs',
    liveField: 'is_active',
    media: ['audio'],
    fields: [
      { name: 'number', label: 'Surah number', type: 'number', required: true },
      { name: 'name_arabic', label: 'Arabic name', rtl: true, required: true, max: 100 },
      { name: 'name_english', label: 'English name', required: true, max: 100 },
      { name: 'name_meaning', label: 'Meaning', required: true, max: 100 },
      { name: 'ayah_count', label: 'Ayah count', type: 'number', required: true },
      ...arabicFields(50000).map((f) => ({ ...f, hint: 'One verse per line' })),
    ],
    title: (s) => `${s.number}. ${s.name_english}`,
    subtitle: (s) => [s.name_meaning, `${s.ayah_count} ayahs`, s.has_audio ? 'Has audio' : 'No audio'].join(' · '),
  },
  {
    key: 'wellness',
    label: 'Wellness',
    singular: 'wellness item',
    base: 'wellness/admin/items',
    liveField: 'is_published',
    media: ['image', 'audio'],
    fields: [
      { name: 'kind', label: 'Kind', type: 'select', required: true, options: options('article', 'practice', 'routine') },
      {
        name: 'category',
        label: 'Category',
        type: 'select',
        required: true,
        options: options('nutrition', 'exercise', 'yoga', 'stress_reduction', 'mindfulness', 'relaxation', 'sleep'),
      },
      { name: 'title', label: 'Title', required: true, max: 120 },
      { name: 'summary', label: 'Summary', type: 'textarea', required: true, max: 300 },
      { name: 'body', label: 'Body', type: 'textarea', max: 20000, hint: 'Required for articles' },
      { name: 'steps', label: 'Steps', type: 'steps', hint: 'One per line, at most 20. Practices and routines need at least one.' },
      { name: 'duration_minutes', label: 'Duration (minutes)', type: 'number', required: true },
      { name: 'difficulty', label: 'Difficulty', type: 'select', options: options('gentle', 'moderate', 'demanding') },
      { name: 'safety_note', label: 'Safety note', type: 'textarea', max: 500 },
      { name: 'source', label: 'Source', max: 200 },
      { name: 'video_url', label: 'Video link', max: 500, hint: 'YouTube or Vimeo, https' },
      breath('breath_in_seconds', 'Breath in (seconds)'),
      breath('breath_hold_seconds', 'Hold (seconds)'),
      breath('breath_out_seconds', 'Breath out (seconds)'),
      breath('breath_hold_after_out_seconds', 'Hold after out (seconds)'),
      { name: 'sort_order', label: 'Sort order', type: 'number' },
    ],
    title: (w) => String(w.title),
    subtitle: (w) =>
      [words(String(w.kind)), words(String(w.category)), `${w.duration_minutes} min`, w.ever_linked ? 'Used in a care plan' : ''].filter(Boolean).join(' · '),
  },
];
