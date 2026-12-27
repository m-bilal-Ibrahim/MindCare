// ============================================================
// MindCare — usePlatformStats
// Live public counts (people in care, verified therapists, cities).
// One request per page load, shared by every component that asks.
// ============================================================

import { useEffect, useState } from 'react';
import { getPlatformStats } from '../services/api.service';
import type { PlatformStats } from '../types';

let cached: Promise<PlatformStats> | null = null;

/** null until the server has answered: show a skeleton, not a made-up 0. */
export function usePlatformStats(): PlatformStats | null {
  const [stats, setStats] = useState<PlatformStats | null>(null);

  useEffect(() => {
    let active = true;
    cached ??= getPlatformStats();
    cached.then((s) => active && setStats(s));
    return () => {
      active = false;
    };
  }, []);

  return stats;
}
