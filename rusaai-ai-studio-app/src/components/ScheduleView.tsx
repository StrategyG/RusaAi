import React, {useEffect, useState} from 'react';
import {CalendarClock, Pause, Play, Plus, Trash2} from 'lucide-react';
import type {
  PendingPrefill,
  ScheduleItem,
  ScheduleRecurrence,
  Worker,
} from '../types/rusa';
import {
  computeNextRun,
  formatJakartaTime,
  getNextHourJakartaTimeInput,
  getTodayJakartaDateInput,
  HONEST_LABELS,
} from '../lib/engine';
import {StatusChip} from './StatusChip';

interface ScheduleViewProps {
  schedules: ScheduleItem[];
  workers: Worker[];
  onCreateSchedule: (
    data: Omit<ScheduleItem, 'id' | 'status' | 'createdAt'>,
  ) => void;
  onToggleSchedule: (id: string) => void;
  onDeleteSchedule: (id: string) => void;
  onRunScheduleNow: (id: string) => void;
  prefill: PendingPrefill | null;
  onConsumePrefill: () => void;
}

export const ScheduleView: React.FC<ScheduleViewProps> = ({
  schedules,
  workers,
  onCreateSchedule,
  onToggleSchedule,
  onDeleteSchedule,
  onRunScheduleNow,
  prefill,
  onConsumePrefill,
}) => {
  const [name, setName] = useState('');
  const [command, setCommand] = useState('');
  const [target, setTarget] = useState('Orchestrator');
  const [startDate, setStartDate] = useState(getTodayJakartaDateInput());
  const [startTime, setStartTime] = useState(getNextHourJakartaTimeInput());
  const [recurrence, setRecurrence] = useState<ScheduleRecurrence>('sekali');
  const [active, setActive] = useState(true);
  const [feedback, setFeedback] = useState<string | null>(null);

  useEffect(() => {
    if (prefill && prefill.target === 'terjadwal') {
      if (prefill.text) {
        setName(`Jadwal: ${prefill.text.slice(0, 32)}`);
        setCommand(prefill.text);
      }
      if (prefill.scheduleTarget) setTarget(prefill.scheduleTarget);
      if (prefill.recurrence) setRecurrence(prefill.recurrence);
      setFeedback('Form jadwal diisi dari template. Tekan Simpan jadwal untuk menyimpan.');
      onConsumePrefill();
    }
  }, [prefill, onConsumePrefill]);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!command.trim() || !startDate || !startTime) {
      setFeedback('Perintah, tanggal mulai, dan jam mulai wajib diisi.');
      return;
    }
    onCreateSchedule({
      name: name.trim() || command.trim().slice(0, 40),
      command: command.trim(),
      target,
      startDate,
      startTime,
      recurrence,
      active,
    });
    setName('');
    setCommand('');
    setFeedback(
      'Jadwal disimpan lokal (Asia/Jakarta). Hanya jalan selama aplikasi terbuka.',
    );
  };

  return (
    <div className="h-full overflow-y-auto bg-rusa-bg px-4 md:px-6 py-6">
      <div className="mx-auto max-w-[960px] space-y-6">
        <header className="space-y-2">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h1 className="text-[20px] font-semibold leading-[1.3] text-white">
              Terjadwal
            </h1>
            <StatusChip label="Asia/Jakarta (WIB)" />
          </div>
          <p className="max-w-[68ch] text-[15px] leading-[1.6] text-rusa-text-2">
            {HONEST_LABELS.scheduleNote}. Aplikasi tidak menjalankan proses latar belakang saat tab ditutup.
          </p>
        </header>

        {feedback && (
          <div
            role="status"
            className="rounded-[12px] border border-rusa-line bg-rusa-surface-2 px-4 py-3 text-[13.5px] text-white"
          >
            {feedback}
          </div>
        )}

        <form
          onSubmit={handleSubmit}
          className="rounded-[16px] border border-rusa-line bg-rusa-surface p-5 space-y-4"
        >
          <h2 className="text-[15px] font-semibold text-white">
            Buat jadwal baru
          </h2>
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            <div className="space-y-2">
              <label
                htmlFor="sched-name"
                className="block text-[13.5px] font-semibold text-white"
              >
                Nama jadwal
              </label>
              <input
                id="sched-name"
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="Mis. Cek health pagi"
                className="h-11 w-full rounded-[12px] border border-rusa-line bg-rusa-bg px-3 text-[15px] text-white placeholder:text-rusa-text-2"
              />
            </div>
            <div className="space-y-2">
              <label
                htmlFor="sched-target"
                className="block text-[13.5px] font-semibold text-white"
              >
                Target
              </label>
              <select
                id="sched-target"
                value={target}
                onChange={(e) => setTarget(e.target.value)}
                className="h-11 w-full rounded-[12px] border border-rusa-line bg-rusa-bg px-3 text-[13.5px] text-white"
              >
                <option value="Orchestrator">Orchestrator</option>
                {workers.map((w) => (
                  <option key={w.id} value={w.name}>
                    Worker: {w.name}
                  </option>
                ))}
              </select>
            </div>
            <div className="space-y-2 md:col-span-2">
              <label
                htmlFor="sched-cmd"
                className="block text-[13.5px] font-semibold text-white"
              >
                Perintah
              </label>
              <input
                id="sched-cmd"
                value={command}
                onChange={(e) => setCommand(e.target.value)}
                placeholder="Mis. cek health komponen"
                className="h-11 w-full rounded-[12px] border border-rusa-line bg-rusa-bg px-3 text-[15px] text-white placeholder:text-rusa-text-2"
              />
            </div>
            <div className="space-y-2">
              <label
                htmlFor="sched-date"
                className="block text-[13.5px] font-semibold text-white"
              >
                Tanggal mulai (WIB)
              </label>
              <input
                id="sched-date"
                type="date"
                value={startDate}
                onChange={(e) => setStartDate(e.target.value)}
                className="h-11 w-full rounded-[12px] border border-rusa-line bg-rusa-bg px-3 text-[13.5px] text-white"
              />
            </div>
            <div className="space-y-2">
              <label
                htmlFor="sched-time"
                className="block text-[13.5px] font-semibold text-white"
              >
                Jam mulai (Asia/Jakarta)
              </label>
              <input
                id="sched-time"
                type="time"
                value={startTime}
                onChange={(e) => setStartTime(e.target.value)}
                className="h-11 w-full rounded-[12px] border border-rusa-line bg-rusa-bg px-3 text-[13.5px] text-white"
              />
            </div>
            <div className="space-y-2">
              <label
                htmlFor="sched-rec"
                className="block text-[13.5px] font-semibold text-white"
              >
                Frekuensi
              </label>
              <select
                id="sched-rec"
                value={recurrence}
                onChange={(e) =>
                  setRecurrence(e.target.value as ScheduleRecurrence)
                }
                className="h-11 w-full rounded-[12px] border border-rusa-line bg-rusa-bg px-3 text-[13.5px] text-white"
              >
                <option value="sekali">Sekali</option>
                <option value="harian">Harian</option>
                <option value="mingguan">Mingguan</option>
              </select>
            </div>
            <label className="flex min-h-[44px] cursor-pointer items-center gap-3 self-end text-[13.5px] text-rusa-text-2">
              <input
                type="checkbox"
                checked={active}
                onChange={(e) => setActive(e.target.checked)}
                className="h-4 w-4 accent-[#7db4ff]"
              />
              <span>Aktif selama app terbuka</span>
            </label>
          </div>
          <button
            type="submit"
            className="inline-flex h-11 items-center justify-center gap-2 rounded-[12px] bg-white px-4 text-[13.5px] font-semibold text-black hover:opacity-90 rusa-press rusa-transition"
          >
            <Plus className="h-5 w-5" strokeWidth={1.75} />
            Simpan jadwal
          </button>
        </form>

        <section className="space-y-3">
          <h2 className="text-[15px] font-semibold text-white">
            Daftar jadwal ({schedules.length})
          </h2>
          {schedules.length === 0 ? (
            <div className="space-y-3 border-t border-rusa-line pt-4">
              <p className="text-[13.5px] text-rusa-text-2">
                Belum ada jadwal lokal tersimpan untuk zona waktu Asia/Jakarta.
              </p>
              <button
                type="button"
                onClick={() => document.getElementById('sched-cmd')?.focus()}
                className="min-h-[48px] md:min-h-[44px] rounded-[12px] bg-white px-4 text-[13.5px] font-semibold text-black hover:opacity-90 rusa-press"
              >
                Buat jadwal pertama
              </button>
            </div>
          ) : (
            <div className="divide-y divide-rusa-line border-t border-b border-rusa-line">
              {schedules.map((sched) => {
                const next = computeNextRun(sched);
                return (
                  <div key={sched.id} className="py-3 space-y-3">
                    <div className="flex min-h-[56px] items-center gap-3">
                      <span
                        aria-hidden="true"
                        className="flex h-9 w-9 shrink-0 items-center justify-center rounded-[12px] bg-rusa-surface text-rusa-accent"
                      >
                        <CalendarClock className="h-5 w-5" strokeWidth={1.75} />
                      </span>
                      <div className="min-w-0 flex-1">
                        <div className="truncate text-[15px] font-semibold text-white">
                          {sched.name}
                        </div>
                        <div className="truncate text-[13.5px] text-rusa-text-2 tabular-nums">
                          {sched.target} · {sched.recurrence} ·{' '}
                          {next ? `${formatJakartaTime(next)} WIB` : 'Tidak valid'}
                        </div>
                      </div>
                      <StatusChip
                        label={sched.status}
                        tone={sched.active ? 'accent' : 'default'}
                        dot
                      />
                    </div>

                    <div className="flex flex-wrap items-center justify-between gap-2 pl-0 sm:pl-12">
                      <p className="truncate max-w-full text-[12px] text-rusa-text-2">
                        Perintah: {sched.command}
                        {sched.lastRunNote ? ` · ${sched.lastRunNote}` : ''}
                      </p>
                      <div className="flex flex-wrap gap-2">
                        <button
                          type="button"
                          onClick={() => onToggleSchedule(sched.id)}
                          className="inline-flex h-11 items-center gap-2 rounded-[12px] border border-rusa-line bg-rusa-bg px-3 text-[13.5px] text-white hover:bg-rusa-surface-2 rusa-press rusa-transition"
                        >
                          {sched.active ? (
                            <>
                              <Pause className="h-4 w-4" strokeWidth={1.75} />
                              Jeda
                            </>
                          ) : (
                            <>
                              <Play className="h-4 w-4" strokeWidth={1.75} />
                              Lanjut
                            </>
                          )}
                        </button>
                        <button
                          type="button"
                          onClick={() => {
                            onRunScheduleNow(sched.id);
                            setFeedback(
                              `Jadwal "${sched.name}" dijalankan melalui orchestrator lokal.`,
                            );
                          }}
                          className="h-11 rounded-[12px] border border-rusa-line bg-rusa-surface-2 px-3 text-[13.5px] font-medium text-white hover:opacity-90 rusa-press rusa-transition"
                        >
                          Jalankan
                        </button>
                        <button
                          type="button"
                          onClick={() => onDeleteSchedule(sched.id)}
                          aria-label={`Hapus jadwal ${sched.name}`}
                          className="flex h-11 w-11 items-center justify-center rounded-[12px] border border-rusa-line bg-rusa-bg text-rusa-text-2 hover:bg-rusa-surface hover:text-white rusa-press rusa-transition"
                        >
                          <Trash2 className="h-5 w-5" strokeWidth={1.75} />
                        </button>
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </section>
      </div>
    </div>
  );
};
