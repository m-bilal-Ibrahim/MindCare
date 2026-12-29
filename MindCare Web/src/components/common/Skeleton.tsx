// ============================================================
// MindCare — Skeleton placeholders (shimmer) shown while data loads
// ============================================================

import React from 'react';
import { cn } from '../../utils/cn';

/** Spread on an <img>: its parent (className "mc-skeleton") shimmers until the picture is there. */
const stopShimmer = (e: React.SyntheticEvent<HTMLImageElement>) => e.currentTarget.parentElement?.classList.remove('mc-skeleton');
export const imgSkeleton = { onLoad: stopShimmer, onError: stopShimmer };

export const Skeleton: React.FC<{ className?: string }> = ({ className }) => (
  <span aria-hidden="true" className={cn('mc-skeleton block rounded-lg', className)} />
);

/** A few lines of text, for small areas inside a card. */
export const SkeletonLines: React.FC<{ lines?: number; label?: string; className?: string }> = ({
  lines = 3,
  label = 'Loading…',
  className,
}) => (
  <span role="status" className={cn('block space-y-2.5', className)}>
    <span className="sr-only">{label}</span>
    {Array.from({ length: lines }, (_, i) => (
      <Skeleton key={i} className={cn('h-3.5', i === lines - 1 ? 'w-3/5' : 'w-full')} />
    ))}
  </span>
);

// ——— Page shapes. Put them inside <LoadingPanel> in the layout the loaded page will have. ———

const card = 'bg-white rounded-2xl shadow-sm border border-gray-100';
const times = (n: number) => Array.from({ length: n }, (_, i) => i);
const NAME_WIDTHS = ['w-40', 'w-32', 'w-44', 'w-28', 'w-36'];

/** Lines of text; the last one is shorter. */
export const SkeletonText: React.FC<{ lines?: number; className?: string }> = ({ lines = 3, className }) => (
  <div className={cn('space-y-2.5', className)}>
    {times(lines).map((i) => (
      <Skeleton key={i} className={cn('h-3.5', i === lines - 1 ? 'w-3/5' : 'w-full')} />
    ))}
  </div>
);

const Person: React.FC<{ i?: number; avatar?: boolean }> = ({ i = 0, avatar }) => (
  <div className="flex items-center gap-3 min-w-0">
    {avatar && <Skeleton className="w-9 h-9 rounded-full shrink-0" />}
    <div className="space-y-2 min-w-0">
      <Skeleton className={cn('h-3.5 max-w-full', NAME_WIDTHS[i % 5])} />
      <Skeleton className="h-3 w-24 max-w-full" />
    </div>
  </div>
);

/** A white card with a title, then whatever the real one holds. */
export const SkeletonBox: React.FC<{ title?: boolean; className?: string; children?: React.ReactNode }> = ({ title = true, className, children }) => (
  <div className={cn(card, 'p-6', className)}>
    {title && <Skeleton className="h-5 w-44 max-w-full mb-5" />}
    {children}
  </div>
);

/** Number tiles: each with a label and a figure. `inner` = grey tiles inside a card. */
export const SkeletonStats: React.FC<{ n?: number; className?: string; inner?: boolean }> = ({
  n = 4,
  className = 'grid gap-4 grid-cols-2 lg:grid-cols-4',
  inner,
}) => (
  <div className={className}>
    {times(n).map((i) => (
      <div key={i} className={inner ? 'rounded-xl bg-gray-50 p-4' : cn(card, 'p-5')}>
        <Skeleton className="h-3 w-2/3 mb-3" />
        <Skeleton className="h-7 w-14" />
      </div>
    ))}
  </div>
);

/** `bare` = already inside a card. */
export const SkeletonTable: React.FC<{ cols: number; rows?: number; avatar?: boolean; bare?: boolean }> = ({ cols, rows = 7, avatar, bare }) => {
  const columns = { gridTemplateColumns: `minmax(13rem, 2fr) repeat(${cols - 1}, minmax(5rem, 1fr))` };
  const x = bare ? '' : 'px-6';
  return (
    <div className={cn('overflow-hidden', !bare && card)}>
      <div className={cn('grid gap-6 py-4 border-b border-gray-100', x)} style={columns}>
        {times(cols).map((c) => (
          <Skeleton key={c} className="h-3 w-14" />
        ))}
      </div>
      {times(rows).map((r) => (
        <div key={r} className={cn('grid gap-6 items-center py-4 border-b border-gray-50 last:border-0', x)} style={columns}>
          <Person i={r} avatar={avatar} />
          {times(cols - 1).map((c) => (
            <Skeleton key={c} className={c === cols - 3 ? 'h-6 w-16 rounded-full' : c === cols - 2 ? 'h-8 w-16' : 'h-3.5 w-4/5'} />
          ))}
        </div>
      ))}
    </div>
  );
};

/** One card with a line per item: text on the left, a pill and buttons on the right. */
export const SkeletonRows: React.FC<{ rows?: number; avatar?: boolean; pill?: boolean; buttons?: number; bare?: boolean }> = ({
  rows = 6,
  avatar,
  pill,
  buttons = 0,
  bare,
}) => (
  <div className={cn('divide-y divide-gray-100', !bare && card)}>
    {times(rows).map((r) => (
      <div key={r} className={cn('flex items-center justify-between gap-4 py-4', !bare && 'px-6')}>
        <Person i={r} avatar={avatar} />
        <RowEnd pill={pill} buttons={buttons} />
      </div>
    ))}
  </div>
);

const RowEnd: React.FC<{ pill?: boolean; buttons?: number }> = ({ pill, buttons = 0 }) => (
  <div className="flex items-center gap-2 shrink-0">
    {pill && <Skeleton className="h-6 w-16 rounded-full" />}
    {times(buttons).map((b) => (
      <Skeleton key={b} className={cn('h-8 w-16', b > 0 && 'max-sm:hidden')} />
    ))}
  </div>
);

/** Separate cards under each other. */
export const SkeletonList: React.FC<{ rows?: number; pill?: boolean; buttons?: number; className?: string }> = ({
  rows = 5,
  pill,
  buttons,
  className = 'space-y-2',
}) => (
  <div className={className}>
    {times(rows).map((r) => (
      <div key={r} className={cn(card, 'p-4 flex items-center justify-between gap-4')}>
        <Person i={r} />
        <RowEnd pill={pill} buttons={buttons} />
      </div>
    ))}
  </div>
);

/** A grid of person cards: avatar and name, a few lines, buttons. */
export const SkeletonCards: React.FC<{ n?: number; avatar?: boolean; buttons?: number; className?: string }> = ({
  n = 3,
  avatar = true,
  buttons = 2,
  className = 'grid gap-4 [grid-template-columns:repeat(auto-fit,minmax(min(100%,22rem),1fr))]',
}) => (
  <div className={className}>
    {times(n).map((i) => (
      <div key={i} className={cn(card, 'p-6')}>
        <Person i={i} avatar={avatar} />
        <SkeletonText lines={3} className="my-5" />
        <div className="flex gap-2">
          {times(buttons).map((b) => (
            <Skeleton key={b} className="h-9 w-24 rounded-xl" />
          ))}
        </div>
      </div>
    ))}
  </div>
);

/** Form fields: a label over each box. */
export const SkeletonFields: React.FC<{ n?: number; tall?: boolean; className?: string }> = ({ n = 4, tall, className = 'grid gap-4 sm:grid-cols-2' }) => (
  <div className={className}>
    {times(n).map((i) => (
      <div key={i}>
        <Skeleton className="h-3 w-24 mb-2" />
        <Skeleton className={cn('w-full rounded-xl', tall ? 'h-20' : 'h-11')} />
      </div>
    ))}
  </div>
);

/** The open item next to a list: name, details, then its buttons. */
export const SkeletonDetail: React.FC<{ rows?: number; avatar?: boolean }> = ({ rows = 5, avatar }) => (
  <div className={cn(card, 'p-6')}>
    <div className="flex items-center gap-4 mb-6">
      {avatar && <Skeleton className="w-14 h-14 rounded-full shrink-0" />}
      <div className="space-y-2.5">
        <Skeleton className="h-6 w-48 max-w-full" />
        <Skeleton className="h-3.5 w-32" />
      </div>
    </div>
    <div className="divide-y divide-gray-100">
      {times(rows).map((i) => (
        <div key={i} className="grid grid-cols-[7rem_1fr] sm:grid-cols-[180px_1fr] gap-4 py-3.5">
          <Skeleton className="h-3 w-20" />
          <Skeleton className={cn('h-3.5 max-w-full', NAME_WIDTHS[i % 5])} />
        </div>
      ))}
    </div>
    <div className="flex gap-2 mt-5">
      <Skeleton className="h-9 w-28 rounded-xl" />
      <Skeleton className="h-9 w-28 rounded-xl" />
    </div>
  </div>
);

/** Seven days, each with its bookings. */
export const SkeletonWeek: React.FC = () => (
  <>
    <div className="flex gap-2 mb-4">
      {['w-10', 'w-20', 'w-10', 'w-40'].map((w, i) => (
        <Skeleton key={i} className={cn('h-9 rounded-xl', w)} />
      ))}
    </div>
    <div className="grid gap-3 grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 2xl:grid-cols-7">
      {times(7).map((d) => (
        <div key={d} className="bg-white rounded-2xl border border-gray-100 p-3 space-y-2">
          <Skeleton className="h-4 w-20" />
          <Skeleton className="h-3 w-24 mb-3" />
          {times(1 + (d % 2)).map((i) => (
            <Skeleton key={i} className="h-12 w-full rounded-xl" />
          ))}
        </div>
      ))}
    </div>
  </>
);

/** Chat bubbles from both sides. */
export const SkeletonChat: React.FC = () => (
  <div className="space-y-3">
    {['w-48', 'w-64 ml-auto', 'w-56', 'w-40 ml-auto', 'w-60', 'w-52 ml-auto'].map((w, i) => (
      <Skeleton key={i} className={cn('h-11 rounded-2xl max-w-[75%]', w)} />
    ))}
  </div>
);
