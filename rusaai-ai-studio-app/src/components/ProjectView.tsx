import React, {useEffect, useState} from 'react';
import {Bot, FileText, FolderKanban, Plus, Search, ShieldCheck, Trash2} from 'lucide-react';
import type {PendingPrefill, ProjectItem, Worker} from '../types/rusa';
import {formatJakartaTime} from '../lib/engine';
import {StatusChip} from './StatusChip';

interface ProjectViewProps {
  projects: ProjectItem[];
  activeProjectId: string | null;
  workers: Worker[];
  onSelectProject: (id: string) => void;
  onCreateProject: (data: {name: string; instructions: string}) => void;
  onAddSource: (projectId: string, data: {title: string; content: string}) => void;
  onDeleteSource: (projectId: string, sourceId: string) => void;
  onQueryProject: (projectId: string, question: string) => void;
  onCreateProjectAgent: (data: {
    projectId: string;
    name: string;
    charter: string;
    permission: 'Baca saja' | 'Tulis lokal';
  }) => {ok: boolean; message: string};
  prefill: PendingPrefill | null;
  onConsumePrefill: () => void;
}

export const ProjectView: React.FC<ProjectViewProps> = ({
  projects,
  activeProjectId,
  workers,
  onSelectProject,
  onCreateProject,
  onAddSource,
  onDeleteSource,
  onQueryProject,
  onCreateProjectAgent,
  prefill,
  onConsumePrefill,
}) => {
  const [projName, setProjName] = useState('');
  const [projInstructions, setProjInstructions] = useState('');

  const [srcTitle, setSrcTitle] = useState('');
  const [srcContent, setSrcContent] = useState('');

  const [question, setQuestion] = useState('');

  const [agentName, setAgentName] = useState('');
  const [agentCharter, setAgentCharter] = useState('');
  const [agentPermission, setAgentPermission] = useState<'Baca saja' | 'Tulis lokal'>(
    'Baca saja',
  );
  const [feedback, setFeedback] = useState<string | null>(null);

  useEffect(() => {
    if (prefill && prefill.target === 'proyek') {
      if (prefill.projectName) setProjName(prefill.projectName);
      if (prefill.text) setProjInstructions(prefill.text);
      setFeedback('Form proyek diisi dari template. Tekan Buat proyek untuk menyimpan.');
      onConsumePrefill();
    }
  }, [prefill, onConsumePrefill]);

  const activeProject =
    projects.find((p) => p.id === activeProjectId) || projects[0] || null;

  const projectAgents = activeProject
    ? workers.filter((w) => w.isProjectAgent && w.projectId === activeProject.id)
    : [];

  const handleCreateProject = (e: React.FormEvent) => {
    e.preventDefault();
    if (!projName.trim()) {
      setFeedback('Nama proyek wajib diisi.');
      return;
    }
    onCreateProject({
      name: projName.trim(),
      instructions:
        projInstructions.trim() ||
        'Jawab hanya berdasarkan sumber lokal milik proyek ini.',
    });
    setProjName('');
    setProjInstructions('');
    setFeedback('Proyek lokal baru dibuat dan dibuka.');
  };

  const handleAddSource = (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeProject || !srcTitle.trim() || !srcContent.trim()) {
      setFeedback('Judul dan isi teks sumber proyek wajib diisi.');
      return;
    }
    onAddSource(activeProject.id, {
      title: srcTitle.trim(),
      content: srcContent.trim(),
    });
    setSrcTitle('');
    setSrcContent('');
    setFeedback('Sumber teks lokal ditambahkan ke proyek aktif.');
  };

  const handleAsk = (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeProject || !question.trim()) return;
    onQueryProject(activeProject.id, question.trim());
    setQuestion('');
  };

  const handleCreateAgent = (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeProject) return;
    const res = onCreateProjectAgent({
      projectId: activeProject.id,
      name: agentName,
      charter: agentCharter,
      permission: agentPermission,
    });
    setFeedback(res.message);
    if (res.ok) {
      setAgentName('');
      setAgentCharter('');
      setAgentPermission('Baca saja');
    }
  };

  return (
    <div className="h-full overflow-y-auto bg-rusa-bg px-4 md:px-6 py-6">
      <div className="mx-auto max-w-[960px] space-y-6">
        <header className="space-y-2">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h1 className="text-[20px] font-semibold leading-[1.3] text-white">
              Proyek (Chat Project)
            </h1>
            <StatusChip label="Isolasi aktif" tone="accent" dot />
          </div>
          <p className="max-w-[68ch] text-[15px] leading-[1.6] text-rusa-text-2">
            Simpan sumber teks lokal dan buat Agent AI proyek. Pencarian hanya membaca sumber proyek yang sedang dibuka.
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

        <div className="grid grid-cols-1 gap-6 lg:grid-cols-[280px_1fr]">
          {/* Left column: Create + Project list */}
          <div className="space-y-6">
            <form
              onSubmit={handleCreateProject}
              className="rounded-[16px] border border-rusa-line bg-rusa-surface p-5 space-y-4"
            >
              <h2 className="text-[15px] font-semibold text-white">
                Buat proyek baru
              </h2>
              <div className="space-y-2">
                <label
                  htmlFor="proj-name"
                  className="block text-[13.5px] font-semibold text-white"
                >
                  Nama proyek
                </label>
                <input
                  id="proj-name"
                  value={projName}
                  onChange={(e) => setProjName(e.target.value)}
                  placeholder="Mis. Audit Lokal Q1"
                  className="h-11 w-full rounded-[12px] border border-rusa-line bg-rusa-bg px-3 text-[15px] text-white placeholder:text-rusa-text-2"
                />
              </div>
              <div className="space-y-2">
                <label
                  htmlFor="proj-inst"
                  className="block text-[13.5px] font-semibold text-white"
                >
                  Instruksi
                </label>
                <textarea
                  id="proj-inst"
                  value={projInstructions}
                  onChange={(e) => setProjInstructions(e.target.value)}
                  rows={2}
                  placeholder="Batasan cara menjawab..."
                  className="w-full rounded-[12px] border border-rusa-line bg-rusa-bg p-3 text-[15px] leading-[1.55] text-white placeholder:text-rusa-text-2"
                />
              </div>
              <button
                type="submit"
                className="inline-flex h-11 w-full items-center justify-center gap-2 rounded-[12px] bg-white px-4 text-[13.5px] font-semibold text-black hover:opacity-90 rusa-press rusa-transition"
              >
                <Plus className="h-5 w-5" strokeWidth={1.75} />
                Buat proyek
              </button>
            </form>

            <section className="space-y-2">
              <h2 className="text-[15px] font-semibold text-white">
                Daftar proyek ({projects.length})
              </h2>
              <div className="divide-y divide-rusa-line border-t border-b border-rusa-line">
                {projects.map((proj) => {
                  const active = activeProject?.id === proj.id;
                  return (
                    <button
                      key={proj.id}
                      type="button"
                      onClick={() => onSelectProject(proj.id)}
                      className={`flex min-h-[56px] w-full items-center gap-3 px-2 py-3 text-left rusa-press rusa-transition ${
                        active ? 'bg-rusa-surface-2' : 'hover:bg-rusa-surface'
                      }`}
                    >
                      <span
                        aria-hidden="true"
                        className="flex h-9 w-9 shrink-0 items-center justify-center rounded-[12px] bg-rusa-surface text-rusa-accent"
                      >
                        <FolderKanban className="h-5 w-5" strokeWidth={1.75} />
                      </span>
                      <div className="min-w-0 flex-1">
                        <div className="truncate text-[15px] font-semibold text-white">
                          {proj.name}
                        </div>
                        <div className="truncate text-[12px] text-rusa-text-2 tabular-nums">
                          {proj.sources.length} sumber · {proj.queries.length} tanya
                        </div>
                      </div>
                    </button>
                  );
                })}
              </div>
            </section>
          </div>

          {/* Right column: Active project details */}
          {!activeProject ? (
            <div className="flex flex-col items-start gap-3 border-t border-rusa-line pt-4">
              <p className="text-[13.5px] leading-[1.6] text-rusa-text-2">
                Belum ada proyek lokal yang dipilih untuk menampilkan sumber dan Agent AI proyek.
              </p>
              <button
                type="button"
                onClick={() => document.getElementById('proj-name')?.focus()}
                className="h-12 md:h-11 rounded-[12px] bg-white px-4 text-[13.5px] font-semibold text-black hover:opacity-90 rusa-press rusa-transition"
              >
                Buat proyek pertama
              </button>
            </div>
          ) : (
            <div className="space-y-6">
              <section className="border-b border-rusa-line pb-4 space-y-2">
                <div className="flex items-start gap-2">
                  <ShieldCheck
                    className="mt-1 h-5 w-5 shrink-0 text-rusa-accent"
                    strokeWidth={1.75}
                  />
                  <div className="space-y-1">
                    <h2 className="text-[15px] font-semibold text-white">
                      {activeProject.name}
                    </h2>
                    <p className="text-[13.5px] leading-[1.6] text-rusa-text-2">
                      {activeProject.instructions}
                    </p>
                    <div className="text-[12px] text-rusa-text-2 tabular-nums">
                      Dibuat {formatJakartaTime(activeProject.createdAt)} · terisolasi dari proyek lain
                    </div>
                  </div>
                </div>
              </section>

              {/* Query project sources */}
              <section className="space-y-4">
                <h3 className="text-[15px] font-semibold text-white">
                  Tanya sumber proyek ini
                </h3>
                <form onSubmit={handleAsk} className="flex flex-col sm:flex-row gap-2">
                  <div className="relative flex-1">
                    <Search
                      className="pointer-events-none absolute left-3 top-1/2 h-5 w-5 -translate-y-1/2 text-rusa-text-2"
                      strokeWidth={1.75}
                    />
                    <input
                      value={question}
                      onChange={(e) => setQuestion(e.target.value)}
                      placeholder="Mis. apa aturan untuk tier T0 atau .env?"
                      className="h-11 w-full rounded-[12px] border border-rusa-line bg-rusa-surface pl-10 pr-3 text-[15px] text-white placeholder:text-rusa-text-2"
                    />
                  </div>
                  <button
                    type="submit"
                    className="h-11 shrink-0 rounded-[12px] bg-white px-5 text-[13.5px] font-semibold text-black hover:opacity-90 rusa-press rusa-transition"
                  >
                    Cari jawaban
                  </button>
                </form>

                {activeProject.queries.length > 0 && (
                  <div className="divide-y divide-rusa-line border-t border-b border-rusa-line">
                    {activeProject.queries.map((q) => (
                      <div key={q.id} className="py-3 space-y-2">
                        <div className="text-[13.5px] font-semibold text-white">
                          {q.question}
                        </div>
                        <p className="whitespace-pre-wrap text-[13.5px] leading-[1.6] text-rusa-text-2">
                          {q.answer}
                        </p>
                        <div className="text-[12px] text-rusa-accent">
                          Sumber:{' '}
                          {q.citedSources.length > 0
                            ? q.citedSources.join(', ')
                            : 'tidak ditemukan di sumber proyek ini'}
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </section>

              {/* Sources list + form */}
              <section className="space-y-4">
                <h3 className="text-[15px] font-semibold text-white">
                  Sumber teks lokal ({activeProject.sources.length})
                </h3>
                <form
                  onSubmit={handleAddSource}
                  className="rounded-[16px] border border-rusa-line bg-rusa-surface p-5 space-y-4"
                >
                  <div className="space-y-2">
                    <label
                      htmlFor="src-title"
                      className="block text-[13.5px] font-semibold text-white"
                    >
                      Judul sumber
                    </label>
                    <input
                      id="src-title"
                      value={srcTitle}
                      onChange={(e) => setSrcTitle(e.target.value)}
                      placeholder="Mis. Catatan Rapat"
                      className="h-11 w-full rounded-[12px] border border-rusa-line bg-rusa-bg px-3 text-[15px] text-white placeholder:text-rusa-text-2"
                    />
                  </div>
                  <div className="space-y-2">
                    <label
                      htmlFor="src-content"
                      className="block text-[13.5px] font-semibold text-white"
                    >
                      Isi teks lokal
                    </label>
                    <textarea
                      id="src-content"
                      value={srcContent}
                      onChange={(e) => setSrcContent(e.target.value)}
                      rows={3}
                      placeholder="Tempel teks lokal di sini..."
                      className="w-full rounded-[12px] border border-rusa-line bg-rusa-bg p-3 text-[15px] leading-[1.55] text-white placeholder:text-rusa-text-2"
                    />
                  </div>
                  <button
                    type="submit"
                    className="h-11 rounded-[12px] border border-rusa-line bg-rusa-surface-2 px-4 text-[13.5px] font-medium text-white hover:opacity-90 rusa-press rusa-transition"
                  >
                    Tambah sumber teks
                  </button>
                </form>

                {activeProject.sources.length === 0 ? (
                  <div className="flex flex-col items-start gap-3 border-t border-rusa-line pt-4">
                    <p className="text-[13.5px] leading-[1.6] text-rusa-text-2">
                      Proyek ini belum memiliki sumber teks lokal untuk dicari jawabannya.
                    </p>
                    <button
                      type="button"
                      onClick={() => document.getElementById('src-title')?.focus()}
                      className="h-12 md:h-11 rounded-[12px] bg-white px-4 text-[13.5px] font-semibold text-black hover:opacity-90 rusa-press rusa-transition"
                    >
                      Tambah sumber pertama
                    </button>
                  </div>
                ) : (
                  <div className="divide-y divide-rusa-line border-t border-b border-rusa-line">
                    {activeProject.sources.map((src) => (
                      <div
                        key={src.id}
                        className="flex min-h-[56px] items-center gap-3 py-3"
                      >
                        <span
                          aria-hidden="true"
                          className="flex h-9 w-9 shrink-0 items-center justify-center rounded-[12px] bg-rusa-surface text-rusa-accent"
                        >
                          <FileText className="h-5 w-5" strokeWidth={1.75} />
                        </span>
                        <div className="min-w-0 flex-1">
                          <div className="truncate text-[15px] font-semibold text-white">
                            {src.title}
                          </div>
                          <p className="truncate text-[13.5px] text-rusa-text-2">
                            {src.content}
                          </p>
                        </div>
                        <button
                          type="button"
                          onClick={() => onDeleteSource(activeProject.id, src.id)}
                          aria-label={`Hapus sumber ${src.title}`}
                          className="flex h-12 w-12 md:h-11 md:w-11 shrink-0 items-center justify-center rounded-[12px] text-rusa-text-2 hover:bg-rusa-surface hover:text-white rusa-press rusa-transition"
                        >
                          <Trash2 className="h-5 w-5" strokeWidth={1.75} />
                        </button>
                      </div>
                    ))}
                  </div>
                )}
              </section>

              {/* Project AI Agent form */}
              <section className="space-y-4">
                <h3 className="text-[15px] font-semibold text-white">
                  Agent AI proyek
                </h3>
                <form
                  onSubmit={handleCreateAgent}
                  className="rounded-[16px] border border-rusa-line bg-rusa-surface p-5 space-y-4"
                >
                  <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                    <div className="space-y-2">
                      <label
                        htmlFor="agent-name"
                        className="block text-[13.5px] font-semibold text-white"
                      >
                        Nama agent
                      </label>
                      <input
                        id="agent-name"
                        value={agentName}
                        onChange={(e) => setAgentName(e.target.value)}
                        placeholder="Mis. Analis Pilot"
                        className="h-11 w-full rounded-[12px] border border-rusa-line bg-rusa-bg px-3 text-[15px] text-white placeholder:text-rusa-text-2"
                      />
                    </div>
                    <div className="space-y-2">
                      <label
                        htmlFor="agent-perm"
                        className="block text-[13.5px] font-semibold text-white"
                      >
                        Batas izin
                      </label>
                      <select
                        id="agent-perm"
                        value={agentPermission}
                        onChange={(e) =>
                          setAgentPermission(
                            e.target.value as 'Baca saja' | 'Tulis lokal',
                          )
                        }
                        className="h-11 w-full rounded-[12px] border border-rusa-line bg-rusa-bg px-3 text-[13.5px] text-white"
                      >
                        <option value="Baca saja">Baca saja</option>
                        <option value="Tulis lokal">Tulis lokal</option>
                      </select>
                    </div>
                  </div>
                  <div className="space-y-2">
                    <label
                      htmlFor="agent-charter"
                      className="block text-[13.5px] font-semibold text-white"
                    >
                      Charter singkat
                    </label>
                    <input
                      id="agent-charter"
                      value={agentCharter}
                      onChange={(e) => setAgentCharter(e.target.value)}
                      placeholder="Mis. Memeriksa sumber proyek ini saja."
                      className="h-11 w-full rounded-[12px] border border-rusa-line bg-rusa-bg px-3 text-[15px] text-white placeholder:text-rusa-text-2"
                    />
                  </div>
                  <button
                    type="submit"
                    className="h-11 rounded-[12px] bg-white px-4 text-[13.5px] font-semibold text-black hover:opacity-90 rusa-press rusa-transition"
                  >
                    Tambahkan sebagai worker proyek
                  </button>
                </form>

                {projectAgents.length > 0 && (
                  <div className="divide-y divide-rusa-line border-t border-b border-rusa-line">
                    {projectAgents.map((ag) => (
                      <div
                        key={ag.id}
                        className="flex min-h-[56px] items-center gap-3 py-3"
                      >
                        <span
                          aria-hidden="true"
                          className="flex h-9 w-9 shrink-0 items-center justify-center rounded-[12px] bg-rusa-surface text-rusa-accent"
                        >
                          <Bot className="h-5 w-5" strokeWidth={1.75} />
                        </span>
                        <div className="min-w-0 flex-1">
                          <div className="truncate text-[15px] font-semibold text-white">
                            {ag.name}
                          </div>
                          <p className="truncate text-[13.5px] text-rusa-text-2">
                            {ag.charter}
                          </p>
                        </div>
                        <StatusChip label={ag.permission || 'Baca saja'} tone="accent" />
                      </div>
                    ))}
                  </div>
                )}
              </section>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
