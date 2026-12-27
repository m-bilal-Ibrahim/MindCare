// Honest empty state for a panel whose data has no backend endpoint yet.
import React from 'react';

const NotAvailable: React.FC<{ note?: string; className?: string }> = ({ note, className = '' }) => (
  <div className={`py-6 text-center ${className}`}>
    <p className="text-sm font-semibold text-gray-500">Not available yet</p>
    {note && <p className="text-xs text-gray-400 mt-1">{note}</p>}
  </div>
);

export default NotAvailable;
