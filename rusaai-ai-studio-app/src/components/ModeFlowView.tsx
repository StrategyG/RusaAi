import React from 'react';
import {AlertCircle, Check, Workflow} from 'lucide-react';
import type {FlowMode} from '../types/rusa';
import {HONEST_LABELS} from '../lib/engine';
import {StatusChip} from './StatusChip';

interface ModeFlowViewProps {
  flowMode: FlowMode;
  onChangeFlowMode: (mode: FlowMode) => void;
}

export const ModeFlowView: React.FC<ModeFlowViewProps> = ({
  flowMode,
  onChangeFlowMode,
}) => {
  return (
    <div className="h-full overflow-y-auto bg-rusa-bg px-4 md:px-6 py-6">
      <div className="mx-auto max-w-[960px] space-y-6">
        <header className="space-y-2">
          <h1 className="text-[20px] font-semibold leading-[1.3] text-white">
            Mode Flow
          </h1>
          <p className="max-w-[68ch] text-[15px] leading-[1.6] text-rusa-text-2">
            Pilih preferensi mode eksekusi antara berjalan sepenuhnya lokal di browser atau referensi VPS Mode Flow.
          </p>
        </header>

        <div className="grid grid-cols-1 gap-3 md:grid-cols-2 items-stretch">
          <article
            className={`flex h-full flex-col justify-between gap-4 rounded-[16px] border p-5 bg-rusa-surface ${
              flowMode === 'lokal' ? 'border-rusa-accent' : 'border-rusa-line'
            }`}
          >
            <div className="space-y-3">
              <div className="flex items-start justify-between gap-2">
                <h2 className="text-[15px] font-semibold text-white">Lokal</h2>
                <StatusChip
                  label={flowMode === 'lokal' ? 'Aktif' : 'Tersedia'}
                  tone={flowMode === 'lokal' ? 'accent' : 'default'}
                />
              </div>
              <div className="text-[20px] font-semibold leading-[1.3] text-white tabular-nums">
                Rp0
              </div>
              <p className="text-[13.5px] leading-[1.55] text-rusa-text-2">
                Data tetap lokal di browser (localStorage). Jadwal hanya jalan selama aplikasi terbuka.
              </p>
              <ul className="space-y-1 border-t border-rusa-line pt-3 text-[13.5px] text-rusa-text-2">
                <li>• Routing & policy deterministik aktif</li>
                <li>• Tanpa API key dan tanpa kirim data keluar</li>
              </ul>
            </div>

            <button
              type="button"
              onClick={() => onChangeFlowMode('lokal')}
              className={`inline-flex h-11 w-full items-center justify-center gap-2 rounded-[12px] px-4 text-[13.5px] font-semibold rusa-press rusa-transition ${
                flowMode === 'lokal'
                  ? 'bg-white text-black'
                  : 'border border-rusa-line bg-rusa-bg text-white hover:bg-rusa-surface-2'
              }`}
            >
              {flowMode === 'lokal' && <Check className="h-4 w-4" strokeWidth={2} />}
              {flowMode === 'lokal' ? 'Mode aktif' : 'Pilih Lokal'}
            </button>
          </article>

          <article
            className={`flex h-full flex-col justify-between gap-4 rounded-[16px] border p-5 bg-rusa-surface ${
              flowMode === 'mode-flow' ? 'border-rusa-accent' : 'border-rusa-line'
            }`}
          >
            <div className="space-y-3">
              <div className="flex items-start justify-between gap-2">
                <div className="flex items-center gap-2">
                  <Workflow className="h-5 w-5 text-rusa-accent" strokeWidth={1.75} />
                  <h2 className="text-[15px] font-semibold text-white">Mode Flow</h2>
                </div>
                <StatusChip label="NOT VERIFIED" />
              </div>
              <div className="text-[20px] font-semibold leading-[1.3] text-white">
                Premium · VPS
              </div>
              <p className="text-[13.5px] leading-[1.55] text-rusa-text-2">
                Layanan terpisah di VPS sendiri. Belum terhubung ke antarmuka lokal ini.
              </p>
              <ul className="space-y-1 border-t border-rusa-line pt-3 text-[13.5px] text-rusa-text-2">
                <li>• Memerlukan VPS Mode Flow sendiri</li>
                <li>• Preferensi disimpan lokal di browser</li>
              </ul>
            </div>

            <button
              type="button"
              onClick={() => onChangeFlowMode('mode-flow')}
              className={`inline-flex h-11 w-full items-center justify-center gap-2 rounded-[12px] px-4 text-[13.5px] font-semibold rusa-press rusa-transition ${
                flowMode === 'mode-flow'
                  ? 'bg-white text-black'
                  : 'border border-rusa-line bg-rusa-bg text-white hover:bg-rusa-surface-2'
              }`}
            >
              {flowMode === 'mode-flow' ? 'Dipilih (NOT VERIFIED)' : 'Pilih Mode Flow'}
            </button>
          </article>
        </div>

        {flowMode === 'mode-flow' && (
          <div
            role="status"
            className="flex items-start gap-3 border-t border-rusa-line pt-4 text-[13.5px] leading-[1.6] text-rusa-text-2"
          >
            <AlertCircle
              className="mt-1 h-5 w-5 shrink-0 text-rusa-accent"
              strokeWidth={1.75}
            />
            <p>
              <span className="font-semibold text-white">
                Mode Flow — {HONEST_LABELS.modeFlow}.
              </span>{' '}
              Tidak ada koneksi VPS aktif; eksekusi aktual tetap memakai mode Lokal (Rp0).
            </p>
          </div>
        )}
      </div>
    </div>
  );
};
