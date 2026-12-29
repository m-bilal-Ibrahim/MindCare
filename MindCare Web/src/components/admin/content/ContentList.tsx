// ============================================================
// MindCare — Admin content: one tab's list (publish, edit, delete)
// ============================================================

import React, { useCallback, useEffect, useState } from 'react';
import { Plus } from 'lucide-react';
import Pager from '../Pager';
import Sheet from '../../common/Sheet';
import ConfirmSheet from '../../therapist/ConfirmSheet';
import { ErrorPanel, LoadingPanel } from '../../therapist/ApiStates';
import { SkeletonRows } from '../../common/Skeleton';
import type { Page } from '../../../services/admin.service';
import { deleteContent, listContent, saveContent, type ContentItem } from '../../../services/content.service';
import ContentEditor from './ContentEditor';
import type { ContentKind } from './kinds';

const btn = 'border border-gray-200 bg-white text-gray-700 text-xs font-semibold px-3 py-2 rounded-lg hover:border-gray-400 disabled:opacity-40';

const ContentList: React.FC<{ kind: ContentKind }> = ({ kind }) => {
  const [visibility, setVisibility] = useState<'' | 'true' | 'false'>('');
  const [page, setPage] = useState(1);
  const [data, setData] = useState<Page<ContentItem> | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [busy, setBusy] = useState<number | null>(null);
  const [editing, setEditing] = useState<{ id: number | null } | null>(null);
  const [deleting, setDeleting] = useState<ContentItem | null>(null);

  const load = useCallback(
    async (silent = false) => {
      setError(null);
      if (!silent) setData(null);
      const params: Record<string, string> = { page: String(page) };
      if (visibility) params[kind.liveField] = visibility;
      const res = await listContent(kind.base, params);
      if (res.data) setData(res.data);
      else if (res.status === 404 && page > 1) setPage(page - 1);
      else setError(res.error ?? 'Couldn’t load this list.');
    },
    [kind, page, visibility]
  );

  useEffect(() => {
    load();
  }, [load]);

  const toggle = async (item: ContentItem) => {
    // Moves at once; goes back if the backend refuses.
    const show = (live: unknown) =>
      setData((prev) => prev && { ...prev, results: prev.results.map((x) => (x.id === item.id ? { ...x, [kind.liveField]: live } : x)) });
    const was = item[kind.liveField];
    setBusy(item.id);
    setActionError(null);
    show(!was);
    const res = await saveContent(kind.base, item.id, { [kind.liveField]: !was });
    setBusy(null);
    if (!res.data) {
      show(was);
      setActionError(res.error);
    } else if (visibility) load(true); // it may no longer belong in this filtered list
  };

  const remove = async () => {
    if (!deleting) return;
    setBusy(deleting.id);
    setActionError(null);
    const res = await deleteContent(kind.base, deleting.id);
    setBusy(null);
    if (res.error) {
      setActionError(res.error);
      return;
    }
    setDeleting(null);
    setNotice(`The ${kind.singular} was deleted.`);
    load(true);
  };

  return (
    <>
      <div className="flex flex-wrap items-center gap-2 mb-4">
        <label htmlFor="content-visibility" className="sr-only">
          Visibility
        </label>
        <select
          id="content-visibility"
          value={visibility}
          onChange={(e) => {
            setVisibility(e.target.value as '' | 'true' | 'false');
            setPage(1);
          }}
          className="text-sm border border-gray-200 rounded-xl bg-white px-3 py-2"
        >
          <option value="">All</option>
          <option value="true">Published</option>
          <option value="false">Hidden</option>
        </select>
        <button
          type="button"
          onClick={() => setEditing({ id: null })}
          className="ml-auto inline-flex items-center gap-2 bg-gray-900 text-white text-sm font-semibold px-4 py-2.5 rounded-xl"
        >
          <Plus size={15} aria-hidden="true" /> New {kind.singular}
        </button>
      </div>

      {notice && (
        <p role="status" className="text-sm text-emerald-800 bg-emerald-50 border border-emerald-200 rounded-xl px-4 py-3 mb-4">
          {notice}
        </p>
      )}
      {actionError && !deleting && (
        <p role="alert" className="text-sm text-red-700 bg-red-50 border border-red-200 rounded-xl px-4 py-3 mb-4">
          {actionError}
        </p>
      )}

      {error ? (
        <ErrorPanel message={error} onRetry={() => load()} />
      ) : !data ? (
        <LoadingPanel label="Loading content…">
          <SkeletonRows pill buttons={2} />
        </LoadingPanel>
      ) : data.results.length === 0 ? (
        <div className="bg-white rounded-2xl shadow-sm border border-gray-100 p-12 text-center">
          <p className="text-gray-900 font-semibold">Nothing here yet.</p>
        </div>
      ) : (
        <div className="bg-white rounded-2xl shadow-sm border border-gray-100">
          <ul>
            {data.results.map((item) => {
              const live = !!item[kind.liveField];
              return (
                <li key={item.id} className="flex flex-wrap items-center gap-3 px-6 py-4 border-b border-gray-50">
                  <div className="flex-1 min-w-[12rem]">
                    <p className="font-semibold text-gray-900 text-sm line-clamp-2">{kind.title(item)}</p>
                    <p className="text-xs text-gray-500">{kind.subtitle(item)}</p>
                  </div>
                  <button
                    type="button"
                    role="switch"
                    aria-checked={live}
                    aria-label={`Published: ${kind.title(item)}`}
                    disabled={busy === item.id} title={(busy === item.id) ? 'Please wait…' : undefined}
                    onClick={() => toggle(item)}
                    className={`text-xs font-semibold px-2.5 py-1 rounded-full ${live ? 'bg-emerald-100 text-emerald-700' : 'bg-gray-200 text-gray-600'}`}
                  >
                    {live ? 'Published' : 'Hidden'}
                  </button>
                  <button type="button" className={btn} onClick={() => setEditing({ id: item.id })}>
                    Edit
                  </button>
                  <button
                    type="button"
                    className={`${btn} text-red-700`}
                    disabled={busy !== null} title={(busy !== null) ? 'Please wait…' : undefined}
                    onClick={() => {
                      setActionError(null);
                      setDeleting(item);
                    }}
                  >
                    Delete
                  </button>
                </li>
              );
            })}
          </ul>
          <Pager count={data.count} page={page} hasPrevious={!!data.previous} hasNext={!!data.next} onPage={setPage} />
        </div>
      )}

      <Sheet open={!!editing} onClose={() => setEditing(null)} labelledBy="content-editor-title">
        {editing && (
          <ContentEditor
            kind={kind}
            id={editing.id}
            onSaved={(message) => {
              // An empty message means: refresh the list but keep the editor open.
              if (message) {
                setEditing(null);
                setNotice(message);
              }
              load(true);
            }}
          />
        )}
      </Sheet>

      <ConfirmSheet
        open={!!deleting}
        title={`Delete this ${kind.singular}?`}
        body="This is permanent. To take it out of the app without deleting it, hide it instead."
        confirmLabel="Delete"
        tone="danger"
        busy={busy !== null}
        error={actionError}
        onConfirm={remove}
        onClose={() => {
          setDeleting(null);
          setActionError(null);
        }}
      />
    </>
  );
};

export default ContentList;
