// "+ From library": pick published wellness items to add to a patient's plan.
import React, { useCallback, useEffect, useState } from 'react';
import { Plus, Search } from 'lucide-react';
import Sheet from '../common/Sheet';
import { SkeletonRows } from '../common/Skeleton';
import { ErrorPanel } from './ApiStates';
import { listWellnessItems, type WellnessItem } from '../../services/carePlan.service';

const LibraryPicker: React.FC<{ open: boolean; onClose: () => void; onPick: (item: WellnessItem) => void }> = ({ open, onClose, onPick }) => {
  const [items, setItems] = useState<WellnessItem[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState('');

  const load = useCallback(async () => {
    setError(null);
    const res = await listWellnessItems();
    if (res.data) setItems(res.data);
    else setError(res.error ?? 'Couldn’t load the wellness library.');
  }, []);
  useEffect(() => {
    if (open && !items) load();
  }, [open, items, load]);

  const query = search.trim().toLowerCase();
  const shown = items?.filter((i) => `${i.title} ${i.category.replace(/_/g, ' ')}`.toLowerCase().includes(query)) ?? [];

  return (
    <Sheet open={open} onClose={onClose} labelledBy="library-title">
      <div className="p-6 sm:p-8">
        <h2 id="library-title" className="text-2xl font-black text-gray-900 mb-4 pr-8">
          Wellness library
        </h2>
        {error ? (
          <ErrorPanel message={error} onRetry={load} />
        ) : !items ? (
          <SkeletonRows bare rows={5} />
        ) : items.length === 0 ? (
          <p className="text-sm text-gray-500">Nothing is published in the library yet. An admin publishes items in Content.</p>
        ) : (
          <>
            <div className="relative mb-3">
              <Search size={16} className="absolute left-3.5 top-1/2 -translate-y-1/2 text-gray-500" aria-hidden="true" />
              <input
                type="search"
                value={search}
                onChange={(e) => setSearch(e.target.value.slice(0, 100))}
                placeholder="Search the library"
                aria-label="Search the library"
                className="w-full pl-10 pr-4 py-2.5 text-base sm:text-sm rounded-xl border border-gray-200 focus:outline-none focus:ring-2 focus:ring-gray-900"
              />
            </div>
            {shown.length === 0 && <p className="text-sm text-gray-500 py-4">No match.</p>}
            <ul className="divide-y divide-gray-100 max-h-[50dvh] overflow-y-auto">
              {shown.map((i) => (
                <li key={i.id}>
                  <button type="button" onClick={() => onPick(i)} className="w-full text-left flex items-center justify-between gap-3 py-3 px-2 rounded-lg hover:bg-gray-50">
                    <span className="min-w-0">
                      <span className="block font-semibold text-gray-900 break-words">{i.title}</span>
                      <span className="block text-xs text-gray-500 capitalize">
                        {i.category.replace(/_/g, ' ')}
                        {i.duration_minutes ? ` · ${i.duration_minutes} min` : ''}
                      </span>
                    </span>
                    <Plus size={18} className="shrink-0 text-gray-500" aria-hidden="true" />
                  </button>
                </li>
              ))}
            </ul>
          </>
        )}
      </div>
    </Sheet>
  );
};

export default LibraryPicker;
