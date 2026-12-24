import React, {useMemo, useState} from 'react';
import {ArrowUpRight, BookOpen, Search} from 'lucide-react';
import type {TemplateCategory, TemplateItem} from '../types/rusa';
import {TEMPLATES_LIBRARY} from '../lib/seed';
import {StatusChip} from './StatusChip';

interface TemplateViewProps {
  onUseTemplate: (tpl: TemplateItem) => void;
}

const CATEGORIES: ('Semua' | TemplateCategory)[] = [
  'Semua',
  'Tugas',
  'Worker',
  'Jadwal',
  'Proyek',
  'Prompt',
];

export const TemplateView: React.FC<TemplateViewProps> = ({onUseTemplate}) => {
  const [category, setCategory] = useState<'Semua' | TemplateCategory>('Semua');
  const [query, setQuery] = useState('');

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return TEMPLATES_LIBRARY.filter((tpl) => {
      if (category !== 'Semua' && tpl.category !== category) return false;
      if (!q) return true;
      return (
        tpl.title.toLowerCase().includes(q) ||
        tpl.description.toLowerCase().includes(q) ||
        tpl.payload.toLowerCase().includes(q) ||
        tpl.category.toLowerCase().includes(q)
      );
    });
  }, [category, query]);

  return (
    <div className="h-full overflow-y-auto bg-rusa-bg px-4 md:px-6 py-6">
      <div className="mx-auto max-w-[960px] space-y-6">
        <header className="space-y-2">
          <h1 className="text-[20px] font-semibold leading-[1.3] text-white">
            Template
          </h1>
          <p className="max-w-[68ch] text-[15px] leading-[1.6] text-rusa-text-2">
            Memilih template hanya mengisi composer atau form terkait — tidak menjalankan perintah dan tidak melewati gerbang persetujuan.
          </p>
        </header>

        <div className="space-y-3">
          <div className="relative">
            <Search
              className="pointer-events-none absolute left-3 top-1/2 h-5 w-5 -translate-y-1/2 text-rusa-text-2"
              strokeWidth={1.75}
            />
            <input
              type="search"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Cari template..."
              aria-label="Cari template"
              className="h-11 w-full rounded-[12px] border border-rusa-line bg-rusa-surface pl-10 pr-3 text-[15px] text-white placeholder:text-rusa-text-2"
            />
          </div>

          <div
            role="tablist"
            aria-label="Filter kategori template"
            className="flex flex-wrap gap-2"
          >
            {CATEGORIES.map((cat) => {
              const active = category === cat;
              return (
                <button
                  key={cat}
                  type="button"
                  role="tab"
                  aria-selected={active}
                  onClick={() => setCategory(cat)}
                  className={`h-11 rounded-[999px] border px-4 text-[13.5px] font-medium whitespace-nowrap rusa-press rusa-transition ${
                    active
                      ? 'border-rusa-accent bg-rusa-surface-2 text-white'
                      : 'border-rusa-line bg-rusa-surface text-rusa-text-2 hover:bg-rusa-surface-2 hover:text-white'
                  }`}
                >
                  {cat}
                </button>
              );
            })}
          </div>
        </div>

        {filtered.length === 0 ? (
          <div className="space-y-3 border-t border-rusa-line pt-4">
            <p className="text-[13.5px] text-rusa-text-2">
              Tidak ada template yang cocok dengan pencarian atau kategori saat ini.
            </p>
            <button
              type="button"
              onClick={() => {
                setCategory('Semua');
                setQuery('');
              }}
              className="min-h-[48px] md:min-h-[44px] rounded-[12px] bg-white px-4 text-[13.5px] font-semibold text-black hover:opacity-90 rusa-press"
            >
              Tampilkan semua template
            </button>
          </div>
        ) : (
          <div className="divide-y divide-rusa-line border-t border-b border-rusa-line">
            {filtered.map((tpl) => (
              <div
                key={tpl.id}
                className="flex min-h-[56px] items-center gap-3 py-3"
              >
                <span
                  aria-hidden="true"
                  className="flex h-9 w-9 shrink-0 items-center justify-center rounded-[12px] bg-rusa-surface text-rusa-accent"
                >
                  <BookOpen className="h-5 w-5" strokeWidth={1.75} />
                </span>

                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-2">
                    <h2 className="truncate text-[15px] font-semibold text-white">
                      {tpl.title}
                    </h2>
                    <StatusChip label={tpl.category} className="hidden sm:inline-flex" />
                  </div>
                  <p className="truncate text-[13.5px] text-rusa-text-2">
                    {tpl.description}
                  </p>
                </div>

                <button
                  type="button"
                  onClick={() => onUseTemplate(tpl)}
                  aria-label={`Isi template ${tpl.title}`}
                  className="inline-flex h-11 shrink-0 items-center gap-1 rounded-[12px] bg-white px-3 text-[13.5px] font-semibold text-black hover:opacity-90 rusa-press rusa-transition"
                >
                  <span className="hidden sm:inline">Isi</span>
                  <ArrowUpRight className="h-5 w-5" strokeWidth={1.75} />
                </button>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};
