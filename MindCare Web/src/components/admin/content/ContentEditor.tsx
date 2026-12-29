// ============================================================
// MindCare — Admin content: create / edit form with media upload
// ============================================================

import React, { useEffect, useState } from 'react';
import { sheetInputClass } from '../../common/Sheet';
import { SkeletonLines } from '../../common/Skeleton';
import { WakingHint } from '../../therapist/ApiStates';
import { flattenFieldErrors } from '../../../services/api.service';
import { getContent, removeMedia, saveContent, uploadMedia, type ContentItem, type MediaKind } from '../../../services/content.service';
import type { ContentKind, Field } from './kinds';

const ACCEPT: Record<MediaKind, string> = {
  audio: '.mp3,.m4a,.ogg,audio/mpeg,audio/mp4,audio/ogg',
  image: '.jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp',
};
const MEDIA_HINT: Record<MediaKind, string> = {
  audio: 'MP3, M4A or OGG, up to 15 MB. Only upload audio you hold the rights to.',
  image: 'JPG, PNG or WEBP, up to 5 MB.',
};

type Values = Record<string, string>;

function toValues(kind: ContentKind, item: ContentItem | null): Values {
  return Object.fromEntries(
    kind.fields.map((f) => {
      const v = item?.[f.name];
      if (v == null) return [f.name, !item && f.type === 'select' ? f.options![0].value : ''];
      return [f.name, Array.isArray(v) ? v.join('\n') : String(v)];
    })
  );
}

function toBody(kind: ContentKind, values: Values, live: boolean) {
  const body: Record<string, unknown> = { [kind.liveField]: live };
  for (const f of kind.fields) {
    const v = values[f.name];
    if (f.type === 'steps') body[f.name] = v.split('\n').map((s) => s.trim()).filter(Boolean);
    else if (f.type === 'number') {
      if (v.trim() !== '') body[f.name] = Number(v);
      else if (f.nullable) body[f.name] = null;
    } else body[f.name] = v;
  }
  return body;
}

const ContentEditor: React.FC<{
  kind: ContentKind;
  /** null = a new item */
  id: number | null;
  onSaved: (message: string) => void;
}> = ({ kind, id: initialId, onSaved }) => {
  const [id, setId] = useState(initialId);
  const [item, setItem] = useState<ContentItem | null>(null);
  const [values, setValues] = useState<Values>(() => toValues(kind, null));
  const [live, setLive] = useState(false);
  const [loading, setLoading] = useState(initialId !== null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  // Fetched afresh: the signed media links only last a few minutes.
  const load = async (itemId: number) => {
    setLoading(true);
    setLoadError(null);
    const res = await getContent(kind.base, itemId);
    setLoading(false);
    if (!res.data) {
      setLoadError(res.error ?? 'Couldn’t load this item.');
      return;
    }
    setItem(res.data);
    setValues(toValues(kind, res.data));
    setLive(!!res.data[kind.liveField]);
  };

  useEffect(() => {
    if (initialId !== null) load(initialId);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const fail = (res: { status?: number; errorBody?: unknown; error: string | null }) => {
    const fields: Record<string, string> = res.status === 400 && res.errorBody ? flattenFieldErrors(res.errorBody) : {};
    setErrors(fields);
    // Whatever isn't shown under a field goes at the bottom of the form.
    const shown = [...kind.fields.map((f) => f.name), ...kind.media];
    const rest = Object.entries(fields).filter(([k]) => !shown.includes(k.split('.')[0]));
    setFormError(Object.keys(fields).length ? rest.map(([, v]) => v).join(' ') || 'Check the highlighted fields.' : res.error);
  };

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setErrors({});
    setFormError(null);
    setNotice(null);
    const res = await saveContent(kind.base, id, toBody(kind, values, live));
    setBusy(false);
    if (!res.data) return fail(res);
    // A new item with media stays open so files can be added.
    if (id === null && kind.media.length) {
      setId(res.data.id);
      setItem(res.data);
      setValues(toValues(kind, res.data));
      setNotice(`Saved. You can now add ${kind.media.join(' and ')} below.`);
      onSaved('');
    } else onSaved(`The ${kind.singular} was saved.`);
  };

  const media = async (which: MediaKind, file: File | null) => {
    if (id === null) return;
    setBusy(true);
    setErrors({});
    setFormError(null);
    setNotice(null);
    const res = file ? await uploadMedia(kind.base, id, which, file) : await removeMedia(kind.base, id, which);
    setBusy(false);
    if (!res.data) return fail(res);
    // Only the media fields change: keep what's typed in the form.
    setItem(res.data);
    setNotice(file ? `The ${which} was uploaded.` : `The ${which} was removed.`);
    onSaved('');
  };

  const errorFor = (name: string) =>
    Object.entries(errors)
      .filter(([k]) => k === name || k.startsWith(`${name}.`))
      .map(([k, v]) => (k === name ? v : `Line ${Number(k.split('.')[1]) + 1}: ${v}`))
      .join(' ');

  const input = (f: Field) => {
    const common = {
      id: `content-${f.name}`,
      value: values[f.name],
      required: f.required,
      dir: f.rtl ? ('rtl' as const) : undefined,
      className: sheetInputClass,
      onChange: (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>) =>
        setValues((prev) => ({ ...prev, [f.name]: e.target.value })),
    };
    if (f.type === 'select')
      return (
        <select {...common}>
          {f.options!.map((o) => (
            <option key={o.value} value={o.value}>
              {o.label}
            </option>
          ))}
        </select>
      );
    if (f.type === 'textarea' || f.type === 'steps') return <textarea data-multiline {...common} rows={4} maxLength={f.max} />;
    if (f.type === 'number') return <input {...common} type="number" min={0} step={1} />;
    return <input {...common} type="text" maxLength={f.max} />;
  };

  return (
    <div className="p-6 sm:p-8">
      <h2 id="content-editor-title" className="text-2xl font-black text-gray-900 mb-4 pr-8">
        {id === null ? `New ${kind.singular}` : `Edit ${kind.singular}`}
      </h2>

      {loading ? (
        <>
          <SkeletonLines lines={6} />
          <WakingHint active />
        </>
      ) : loadError ? (
        <div role="alert" className="text-sm text-red-700 bg-red-50 border border-red-200 rounded-xl px-4 py-3">
          {loadError}{' '}
          <button type="button" className="font-semibold underline" onClick={() => id !== null && load(id)}>
            Try again
          </button>
        </div>
      ) : (
        <>
          <form onSubmit={submit} className="space-y-4">
            {kind.fields.map((f) => (
              <div key={f.name}>
                <label htmlFor={`content-${f.name}`} className="block text-xs font-semibold tracking-widest text-gray-500 uppercase mb-1.5">
                  {f.label}
                  {f.required ? ' *' : ''}
                </label>
                {input(f)}
                {f.hint && <p className="text-xs text-gray-500 mt-1">{f.hint}</p>}
                {errorFor(f.name) && <p className="text-xs text-red-700 mt-1">{errorFor(f.name)}</p>}
              </div>
            ))}
            <label className="flex items-center gap-3 text-sm text-gray-900">
              <input type="checkbox" checked={live} onChange={(e) => setLive(e.target.checked)} className="accent-gray-900" />
              Published (visible in the app)
            </label>
            {formError && (
              <p role="alert" className="text-sm text-red-700 bg-red-50 border border-red-200 rounded-xl px-4 py-3">
                {formError}
              </p>
            )}
            {notice && (
              <p role="status" className="text-sm text-emerald-800 bg-emerald-50 border border-emerald-200 rounded-xl px-4 py-3">
                {notice}
              </p>
            )}
            <button type="submit" disabled={busy} title={busy ? 'Please wait…' : undefined} className="w-full bg-gray-900 text-white text-sm font-semibold px-5 py-3 rounded-xl disabled:opacity-40">
              {busy ? 'Working…' : 'Save'}
            </button>
          </form>

          {kind.media.map((which) => {
            const url = item?.[`${which}_url`] as string | null | undefined;
            return (
              <fieldset key={which} className="mt-6 border-t border-gray-200 pt-4">
                <legend className="text-xs font-semibold tracking-widest text-gray-500 uppercase">{which === 'audio' ? 'Audio' : 'Cover image'}</legend>
                {id === null ? (
                  <p className="text-sm text-gray-500">Save first, then add the file.</p>
                ) : (
                  <>
                    {url && which === 'audio' && <audio controls src={url} className="w-full my-2" />}
                    {url && which === 'image' && <img src={url} alt="Current cover" loading="lazy" decoding="async" className="max-h-40 rounded-xl my-2" />}
                    {!url && <p className="text-sm text-gray-500 my-1">None yet.</p>}
                    <input
                      type="file"
                      aria-label={`Upload ${which}`}
                      accept={ACCEPT[which]}
                      disabled={busy} title={busy ? 'Please wait…' : undefined}
                      onChange={(e) => {
                        const file = e.target.files?.[0];
                        e.target.value = '';
                        if (file) media(which, file);
                      }}
                      className="block text-sm my-2"
                    />
                    <p className="text-xs text-gray-500">{MEDIA_HINT[which]}</p>
                    {url && (
                      <button type="button" disabled={busy} title={busy ? 'Please wait…' : undefined} onClick={() => media(which, null)} className="mt-2 text-sm font-semibold text-red-700 disabled:opacity-40">
                        Remove {which}
                      </button>
                    )}
                  </>
                )}
                {errors[which] && <p className="text-xs text-red-700 mt-1">{errors[which]}</p>}
              </fieldset>
            );
          })}
        </>
      )}
    </div>
  );
};

export default ContentEditor;
