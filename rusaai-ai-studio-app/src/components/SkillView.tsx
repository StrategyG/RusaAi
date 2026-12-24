import React, {useMemo, useState} from 'react';
import {Search, Sparkles} from 'lucide-react';
import type {SkillItem} from '../types/rusa';
import {HONEST_LABELS} from '../lib/engine';
import {StatusChip} from './StatusChip';

interface SkillViewProps {
  skills: SkillItem[];
  onToggleSkill: (id: string) => void;
}

export const SkillView: React.FC<SkillViewProps> = ({skills, onToggleSkill}) => {
  const [query, setQuery] = useState('');

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return skills;
    return skills.filter(
      (s) =>
        s.name.toLowerCase().includes(q) ||
        s.description.toLowerCase().includes(q) ||
        s.category.toLowerCase().includes(q),
    );
  }, [skills, query]);

  return (
    <div className="h-full overflow-y-auto bg-rusa-bg px-4 md:px-6 py-6">
      <div className="mx-auto max-w-[960px] space-y-6">
        <header className="space-y-2">
          <h1 className="text-[20px] font-semibold leading-[1.3] text-white">
            Skill
          </h1>
          <p className="max-w-[68ch] text-[15px] leading-[1.6] text-rusa-text-2">
            Daftar skill lokal untuk preferensi orchestrator. {HONEST_LABELS.skillNote}.
          </p>
        </header>

        <div className="relative">
          <Search
            className="pointer-events-none absolute left-3 top-1/2 h-5 w-5 -translate-y-1/2 text-rusa-text-2"
            strokeWidth={1.75}
          />
          <input
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Cari skill lokal..."
            aria-label="Cari skill lokal"
            className="h-11 w-full rounded-[12px] border border-rusa-line bg-rusa-surface pl-10 pr-3 text-[15px] text-white placeholder:text-rusa-text-2"
          />
        </div>

        {filtered.length === 0 ? (
          <div className="space-y-3 border-t border-rusa-line pt-4">
            <p className="text-[13.5px] text-rusa-text-2">
              Tidak ada skill lokal yang cocok dengan kata kunci &ldquo;{query}&rdquo;.
            </p>
            <button
              type="button"
              onClick={() => setQuery('')}
              className="min-h-[48px] md:min-h-[44px] rounded-[12px] bg-white px-4 text-[13.5px] font-semibold text-black hover:opacity-90 rusa-press"
            >
              Reset pencarian
            </button>
          </div>
        ) : (
          <div className="divide-y divide-rusa-line border-t border-b border-rusa-line">
            {filtered.map((skill) => (
              <div
                key={skill.id}
                className="flex min-h-[56px] items-center gap-3 py-3"
              >
                <span
                  aria-hidden="true"
                  className="flex h-9 w-9 shrink-0 items-center justify-center rounded-[12px] bg-rusa-surface text-rusa-accent"
                >
                  <Sparkles className="h-5 w-5" strokeWidth={1.75} />
                </span>

                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-2">
                    <h2 className="truncate text-[15px] font-semibold text-white">
                      {skill.name}
                    </h2>
                    <StatusChip label={skill.category} className="hidden sm:inline-flex" />
                  </div>
                  <p className="truncate text-[13.5px] text-rusa-text-2">
                    {skill.description}
                  </p>
                </div>

                <button
                  type="button"
                  role="switch"
                  aria-checked={skill.enabled}
                  onClick={() => onToggleSkill(skill.id)}
                  className={`h-11 min-w-[88px] shrink-0 rounded-[12px] border px-3 text-[13.5px] font-medium rusa-press rusa-transition ${
                    skill.enabled
                      ? 'border-rusa-accent bg-rusa-surface-2 text-white'
                      : 'border-rusa-line bg-rusa-bg text-rusa-text-2 hover:bg-rusa-surface hover:text-white'
                  }`}
                >
                  {skill.enabled ? 'Aktif' : 'Nonaktif'}
                </button>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};
