import React from 'react';

interface StatusChipProps {
  label: string;
  tone?: 'default' | 'accent' | 'strong';
  dot?: boolean;
  className?: string;
}

export const StatusChip: React.FC<StatusChipProps> = ({
  label,
  tone = 'default',
  dot = false,
  className = '',
}) => {
  const toneClass =
    tone === 'accent'
      ? 'border-rusa-accent bg-rusa-surface-3 text-rusa-accent'
      : tone === 'strong'
        ? 'border-rusa-line bg-rusa-surface-2 text-white'
        : 'border-rusa-line bg-rusa-surface-3 text-rusa-text-2';

  const dotClass =
    tone === 'accent'
      ? 'bg-[#7db4ff]'
      : tone === 'strong'
        ? 'bg-white'
        : 'bg-[#c9c9c9]';

  return (
    <span
      className={`inline-flex shrink-0 items-center gap-2 rounded-[999px] border px-3 py-1 text-[12px] leading-none whitespace-nowrap tabular-nums ${toneClass} ${className}`}
    >
      {dot && (
        <span
          aria-hidden="true"
          className={`h-2 w-2 shrink-0 rounded-[999px] ${dotClass}`}
        />
      )}
      <span>{label}</span>
    </span>
  );
};
