import React from 'react';
import {Plug, RefreshCw} from 'lucide-react';
import type {McpPlugin} from '../types/rusa';
import {formatJakartaTime, HONEST_LABELS} from '../lib/engine';
import {StatusChip} from './StatusChip';

interface McpViewProps {
  plugins: McpPlugin[];
  onTogglePlugin: (id: string) => void;
  onProbePlugin: (id: string) => void;
}

export const McpView: React.FC<McpViewProps> = ({
  plugins,
  onTogglePlugin,
  onProbePlugin,
}) => {
  return (
    <div className="h-full overflow-y-auto bg-rusa-bg px-4 md:px-6 py-6">
      <div className="mx-auto max-w-[960px] space-y-6">
        <header className="space-y-2">
          <h1 className="text-[20px] font-semibold leading-[1.3] text-white">
            Plugin MCP
          </h1>
          <p className="max-w-[68ch] text-[15px] leading-[1.6] text-rusa-text-2">
            {HONEST_LABELS.mcpExplain}.
          </p>
        </header>

        <section className="grid grid-cols-1 gap-3 md:grid-cols-2 items-stretch">
          {plugins.map((plugin) => (
            <article
              key={plugin.id}
              className="flex h-full flex-col justify-between gap-4 rounded-[16px] border border-rusa-line bg-rusa-surface p-5"
            >
              <div className="space-y-3">
                <div className="flex items-start justify-between gap-2">
                  <div className="flex min-w-0 items-center gap-3">
                    <span
                      aria-hidden="true"
                      className="flex h-9 w-9 shrink-0 items-center justify-center rounded-[12px] bg-rusa-surface-2 text-rusa-accent"
                    >
                      <Plug className="h-5 w-5" strokeWidth={1.75} />
                    </span>
                    <h2 className="truncate text-[15px] font-semibold text-white">
                      {plugin.name}
                    </h2>
                  </div>
                  <StatusChip label={plugin.verificationStatus} />
                </div>

                <div className="text-[20px] font-semibold leading-[1.3] text-white">
                  {plugin.enabled ? 'Aktif lokal' : 'Nonaktif'}
                </div>

                <p className="line-clamp-2 text-[13.5px] leading-[1.55] text-rusa-text-2">
                  {plugin.description}
                </p>

                <div className="border-t border-rusa-line pt-3 space-y-1 text-[12px] text-rusa-text-2">
                  <div className="leading-[1.5]">{plugin.lastProbeNote}</div>
                  {plugin.lastProbeAt && (
                    <div className="tabular-nums">
                      Uji terakhir: {formatJakartaTime(plugin.lastProbeAt)}
                    </div>
                  )}
                </div>
              </div>

              <div className="flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  role="switch"
                  aria-checked={plugin.enabled}
                  onClick={() => onTogglePlugin(plugin.id)}
                  className={`h-11 flex-1 rounded-[12px] border px-4 text-[13.5px] font-medium rusa-press rusa-transition ${
                    plugin.enabled
                      ? 'border-rusa-accent bg-rusa-surface-2 text-white'
                      : 'border-rusa-line bg-rusa-bg text-rusa-text-2 hover:bg-rusa-surface-2 hover:text-white'
                  }`}
                >
                  {plugin.enabled ? 'Nonaktifkan lokal' : 'Aktifkan lokal'}
                </button>
                <button
                  type="button"
                  onClick={() => onProbePlugin(plugin.id)}
                  className="inline-flex h-11 items-center justify-center gap-2 rounded-[12px] bg-white px-4 text-[13.5px] font-semibold text-black hover:opacity-90 rusa-press rusa-transition"
                >
                  <RefreshCw className="h-4 w-4" strokeWidth={1.75} />
                  Uji probe
                </button>
              </div>
            </article>
          ))}
        </section>

        <footer className="border-t border-rusa-line pt-4 text-[13.5px] leading-[1.6] text-rusa-text-2">
          Sakelar disimpan lokal di browser ini. Backend pratinjau maupun browser belum terhubung ke server MCP VPS mana pun, sehingga status tetap{' '}
          <span className="text-white">NOT VERIFIED</span> sampai koneksi eksternal terverifikasi.
        </footer>
      </div>
    </div>
  );
};
