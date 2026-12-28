// On/off switch row: title, one line of explanation, and the switch.
import React, { useId } from 'react';

const Switch: React.FC<{ title: string; note: string; on: boolean; onChange: (on: boolean) => void; disabled?: boolean }> = ({
  title,
  note,
  on,
  onChange,
  disabled,
}) => {
  const id = useId();
  return (
    <div className="flex items-start justify-between gap-4 py-4">
      <div>
        <p id={id} className="font-semibold text-gray-900">
          {title}
        </p>
        <p id={`${id}-note`} className="text-sm text-gray-500 mt-0.5">
          {note}
        </p>
      </div>
      <button
        type="button"
        role="switch"
        aria-checked={on}
        aria-labelledby={id}
        aria-describedby={`${id}-note`}
        disabled={disabled}
        onClick={() => onChange(!on)}
        className={`relative w-14 h-8 rounded-full shrink-0 disabled:opacity-50 ${on ? 'bg-emerald-600' : 'bg-gray-300'}`}
      >
        <span className={`absolute top-1 left-1 w-6 h-6 rounded-full bg-white shadow transition-transform ${on ? 'translate-x-6' : ''}`} />
      </button>
    </div>
  );
};

export default Switch;
