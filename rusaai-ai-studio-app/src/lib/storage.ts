import type {RusaAppState} from '../types/rusa';
import {createInitialState} from './seed';

const STORAGE_KEY = 'rusaai_local_state_v1';

export function loadAppState(): RusaAppState {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) return createInitialState();
    const parsed = JSON.parse(raw) as Partial<RusaAppState>;
    const fallback = createInitialState();

    if (!parsed || typeof parsed !== 'object') return fallback;

    return {
      version: 1,
      sessions:
        Array.isArray(parsed.sessions) && parsed.sessions.length > 0
          ? parsed.sessions
          : fallback.sessions,
      activeSessionId:
        typeof parsed.activeSessionId === 'string' &&
        Array.isArray(parsed.sessions) &&
        parsed.sessions.some((s) => s.id === parsed.activeSessionId)
          ? parsed.activeSessionId
          : Array.isArray(parsed.sessions) && parsed.sessions.length > 0
            ? parsed.sessions[0].id
            : fallback.activeSessionId,
      drafts:
        parsed.drafts && typeof parsed.drafts === 'object'
          ? (parsed.drafts as Record<string, string>)
          : {},
      workers: Array.isArray(parsed.workers) ? parsed.workers : fallback.workers,
      tasks: Array.isArray(parsed.tasks) ? parsed.tasks : fallback.tasks,
      plugins: Array.isArray(parsed.plugins) ? parsed.plugins : fallback.plugins,
      skills: Array.isArray(parsed.skills) ? parsed.skills : fallback.skills,
      projects: Array.isArray(parsed.projects) ? parsed.projects : fallback.projects,
      activeProjectId:
        parsed.activeProjectId === null || typeof parsed.activeProjectId === 'string'
          ? parsed.activeProjectId
          : fallback.activeProjectId,
      schedules: Array.isArray(parsed.schedules) ? parsed.schedules : fallback.schedules,
      settings: {
        density:
          parsed.settings?.density === 'compact' ? 'compact' : 'comfortable',
        motion: parsed.settings?.motion === 'reduce' ? 'reduce' : 'smooth',
        textSize:
          parsed.settings?.textSize === 'small' ||
          parsed.settings?.textSize === 'large'
            ? parsed.settings.textSize
            : 'medium',
        panelDefaultOpen:
          parsed.settings?.panelDefaultOpen === 'open' ? 'open' : 'closed',
        reasoningMode:
          parsed.settings?.reasoningMode === 'standard' ||
          parsed.settings?.reasoningMode === 'large'
            ? parsed.settings.reasoningMode
            : 'local',
        flowMode:
          parsed.settings?.flowMode === 'mode-flow' ? 'mode-flow' : 'lokal',
      },
    };
  } catch {
    return createInitialState();
  }
}

export function saveAppState(state: RusaAppState): void {
  try {
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
  } catch {
    // Storage quota full or unavailable in restricted contexts; keep in-memory state working.
  }
}

export function makeId(prefix: string): string {
  return `${prefix}-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 7)}`;
}
