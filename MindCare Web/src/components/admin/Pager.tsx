// ============================================================
// MindCare — Previous / Next row for the admin lists
// ============================================================

import React from 'react';
import { ChevronLeft, ChevronRight } from 'lucide-react';

const btn =
  'inline-flex items-center gap-1 border border-gray-200 bg-white text-gray-700 font-semibold px-3 py-2 rounded-xl hover:border-gray-400 disabled:opacity-40 disabled:cursor-not-allowed';

const Pager: React.FC<{
  count: number;
  page: number;
  hasPrevious: boolean;
  hasNext: boolean;
  onPage: (page: number) => void;
}> = ({ count, page, hasPrevious, hasNext, onPage }) => (
  <div className="flex items-center justify-between gap-3 px-6 py-4 border-t border-gray-100 text-sm text-gray-500">
    <span>
      {count.toLocaleString()} total · page {page}
    </span>
    <div className="flex gap-2">
      <button type="button" className={btn} disabled={!hasPrevious} title={!hasPrevious ? 'This is the first page' : undefined} onClick={() => onPage(page - 1)}>
        <ChevronLeft size={14} aria-hidden="true" /> Previous
      </button>
      <button type="button" className={btn} disabled={!hasNext} title={!hasNext ? 'This is the last page' : undefined} onClick={() => onPage(page + 1)}>
        Next <ChevronRight size={14} aria-hidden="true" />
      </button>
    </div>
  </div>
);

export default Pager;
