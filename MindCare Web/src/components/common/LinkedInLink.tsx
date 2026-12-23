// ============================================================
// MindCare — LinkedIn link laid over a round team photo
// The whole photo is clickable; the badge sits at its bottom right.
// The parent must be `relative`.
// ============================================================

import React from 'react';
import { cn } from '../../utils/cn';

const LinkedInLink: React.FC<{ href: string; name: string; small?: boolean }> = ({ href, name, small }) => (
  <a
    href={href}
    target="_blank"
    rel="noopener noreferrer"
    aria-label={`${name} on LinkedIn (opens in a new tab)`}
    className="group/li absolute inset-0 rounded-full focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-gray-900"
  >
    <span
      className={cn(
        'absolute flex items-center justify-center rounded-full bg-[#0A66C2] text-white ring-white shadow-md transition-transform duration-300 group-hover/li:scale-115',
        small ? 'w-6 h-6 -bottom-1 -right-1 ring-2' : 'w-10 h-10 bottom-1 right-1 ring-4'
      )}
    >
      <svg viewBox="0 0 24 24" fill="currentColor" className={small ? 'w-3 h-3' : 'w-5 h-5'} aria-hidden="true">
        <path d="M2.5 8.5h4.2V21H2.5zM4.6 2.5a2.4 2.4 0 1 1 0 4.8 2.4 2.4 0 0 1 0-4.8zM9.4 8.5h4v1.7c.6-1.1 2-2 4-2 3.6 0 4.6 2.2 4.6 5.6V21h-4.2v-6.4c0-1.6-.3-2.9-2-2.9s-2.2 1.3-2.2 2.8V21H9.4z" />
      </svg>
    </span>
  </a>
);

export default LinkedInLink;
