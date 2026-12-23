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

/** One card in the shape used across the consoles: avatar, name, lines, actions. */
export const SkeletonCard: React.FC = () => (
  <div className="bg-white rounded-2xl shadow-sm border border-gray-100 p-6">
    <div className="flex items-center gap-4 mb-5">
      <Skeleton className="w-11 h-11 rounded-full shrink-0" />
      <div className="flex-1 space-y-2">
        <Skeleton className="h-4 w-2/5" />
        <Skeleton className="h-3 w-3/5" />
      </div>
    </div>
    <div className="space-y-2.5">
      <Skeleton className="h-3.5 w-full" />
      <Skeleton className="h-3.5 w-4/5" />
    </div>
    <div className="flex gap-2 mt-6">
      <Skeleton className="h-9 w-24 rounded-xl" />
      <Skeleton className="h-9 w-24 rounded-xl" />
    </div>
  </div>
);

/** Whole-page placeholder while a page's code loads. */
export const PageSkeleton: React.FC = () => (
  <div role="status" className="min-h-screen bg-[#F5F0E8] px-4 sm:px-8 py-8">
    <span className="sr-only">Loading page…</span>
    <div className="max-w-7xl mx-auto">
      <Skeleton className="h-8 w-40 mb-14" />
      <Skeleton className="h-12 w-3/5 mb-4" />
      <Skeleton className="h-4 w-2/5 mb-10" />
      <div className="grid gap-6 md:grid-cols-2">
        <SkeletonCard />
        <SkeletonCard />
      </div>
    </div>
  </div>
);
