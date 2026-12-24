export type NavView =
  | 'chat'
  | 'worker'
  | 'dashboard'
  | 'mcp'
  | 'skill'
  | 'mode-flow'
  | 'template'
  | 'proyek'
  | 'terjadwal'
  | 'menu';

export type RightPanelTab = 'tugas' | 'sumber' | 'status';

export type RouteTier = 'T0' | 'T1' | 'T2' | 'T3' | 'T4';

export type PolicyDecision = 'ALLOW' | 'DENY';

export type ReasoningModeId = 'local' | 'standard' | 'large';

export type WorkerStatus =
  | 'siap'
  | 'berjalan'
  | 'menunggu'
  | 'selesai'
  | 'terblokir';

export type TaskStatus =
  | 'queued'
  | 'running'
  | 'waiting'
  | 'completed'
  | 'failed'
  | 'cancelled';

export type SyncItemState =
  | 'saved'
  | 'syncing'
  | 'pending'
  | 'failed'
  | 'local';

export type FlowMode = 'lokal' | 'mode-flow';

export type DensitySetting = 'comfortable' | 'compact';

export type MotionSetting = 'smooth' | 'reduce';

export type TextSizeSetting = 'small' | 'medium' | 'large';

export type PanelDefaultSetting = 'closed' | 'open';

export type TemplateCategory =
  | 'Tugas'
  | 'Worker'
  | 'Jadwal'
  | 'Proyek'
  | 'Prompt';

export type ScheduleRecurrence = 'sekali' | 'harian' | 'mingguan';

export type MentionGroup = 'Agent AI' | 'Plugin MCP' | 'Skill';

export interface MentionItem {
  id: string;
  label: string;
  group: MentionGroup;
  status: string;
  detail: string;
}

export interface AttachmentMeta {
  id: string;
  kind: 'kamera' | 'foto' | 'file';
  name: string;
  sizeBytes: number;
  note: string;
  analysis?: {
    lines: number;
    words: number;
    chars: number;
    sensitiveMatches: string[];
    preview: string;
  };
}

export interface RoutingResult {
  tier: RouteTier;
  decision: PolicyDecision;
  reasonCode: string;
  reason: string;
  target: string;
  ruleMatched: string;
}

export interface PolicyResult {
  decision: PolicyDecision;
  reasonCode: string;
  reason: string;
  gate: string;
}

export interface HealthStatusItem {
  name: string;
  status: 'SIAP' | 'NOT VERIFIED' | 'BLOCKED';
  detail: string;
}

export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  summary?: string;
  healthItems?: HealthStatusItem[];
  timestamp: string;
  mentions?: MentionItem[];
  attachments?: AttachmentMeta[];
  routing?: RoutingResult;
  taskCreatedId?: string;
  sourceNote?: string;
  syncState?: SyncItemState;
  syncError?: string;
}

export interface ChatSession {
  id: string;
  title: string;
  createdAt: string;
  updatedAt: string;
  messages: ChatMessage[];
}

export interface Worker {
  id: string;
  name: string;
  role: string;
  charter: string;
  status: WorkerStatus;
  statusReason: string;
  isProjectAgent?: boolean;
  projectId?: string;
  permission?: 'Baca saja' | 'Tulis lokal';
  createdAt: string;
}

export interface TaskTransition {
  at: string;
  from: TaskStatus | 'baru';
  to: TaskStatus;
  reason: string;
}

export interface WorkerTask {
  id: string;
  title: string;
  workerId: string;
  workerName: string;
  status: TaskStatus;
  reason: string;
  result?: string;
  tier: RouteTier;
  decision: PolicyDecision;
  isProductionHandoff: boolean;
  qcStatus: 'belum-perlu' | 'menunggu-qc' | 'lolos' | 'ditolak';
  qcWorkerId?: string;
  qcWorkerName?: string;
  qcEvidence?: string;
  qcNote?: string;
  ownerUid?: string;
  idempotencyKey?: string;
  deletedAt?: string;
  syncState?: SyncItemState;
  syncError?: string;
  createdAt: string;
  updatedAt: string;
  transitions: TaskTransition[];
}

export interface McpPlugin {
  id: string;
  name: string;
  description: string;
  endpointNote: string;
  enabled: boolean;
  verificationStatus: 'NOT VERIFIED';
  lastProbeNote: string;
  lastProbeAt?: string;
}

export interface SkillItem {
  id: string;
  name: string;
  description: string;
  category: string;
  enabled: boolean;
}

export interface TemplateItem {
  id: string;
  category: TemplateCategory;
  title: string;
  description: string;
  payload: string;
  meta?: {
    workerName?: string;
    workerRole?: string;
    scheduleTarget?: string;
    recurrence?: ScheduleRecurrence;
    projectName?: string;
  };
}

export interface ProjectSource {
  id: string;
  title: string;
  content: string;
  addedAt: string;
}

export interface ProjectQueryLog {
  id: string;
  question: string;
  answer: string;
  citedSources: string[];
  timestamp: string;
}

export interface ProjectItem {
  id: string;
  name: string;
  instructions: string;
  createdAt: string;
  sources: ProjectSource[];
  queries: ProjectQueryLog[];
}

export interface ScheduleItem {
  id: string;
  name: string;
  command: string;
  target: string;
  startDate: string; // YYYY-MM-DD
  startTime: string; // HH:mm
  recurrence: ScheduleRecurrence;
  active: boolean;
  status: 'aktif' | 'jeda' | 'dijalankan' | 'lewat';
  lastRunAt?: string;
  lastRunNote?: string;
  createdAt: string;
}

export interface LocalSettings {
  density: DensitySetting;
  motion: MotionSetting;
  textSize: TextSizeSetting;
  panelDefaultOpen: PanelDefaultSetting;
  reasoningMode: ReasoningModeId;
  flowMode: FlowMode;
}

export interface RusaAppState {
  version: number;
  sessions: ChatSession[];
  activeSessionId: string;
  drafts: Record<string, string>;
  workers: Worker[];
  tasks: WorkerTask[];
  plugins: McpPlugin[];
  skills: SkillItem[];
  projects: ProjectItem[];
  activeProjectId: string | null;
  schedules: ScheduleItem[];
  settings: LocalSettings;
}

export interface PendingPrefill {
  target: 'chat' | 'worker' | 'terjadwal' | 'proyek';
  text?: string;
  workerName?: string;
  workerRole?: string;
  scheduleTarget?: string;
  recurrence?: ScheduleRecurrence;
  projectName?: string;
  nonce: number;
}
