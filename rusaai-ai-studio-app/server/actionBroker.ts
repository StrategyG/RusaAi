// Action Broker: satu-satunya jalur aksi eksternal RusaAi.
// Default OFF (kill switch). Hanya API resmi dalam allowlist yang boleh jalan.
import crypto from 'node:crypto';

export const RUSAAI_USER_AGENT =
  'RusaAi/1.0 (+https://rusaai-dd7c4.containers.snapdeploy.app/bot-info)';

export interface ExternalActionRequest {
  url: string;
  method: string;
  payload?: unknown;
  approvalHash?: string;
  idempotencyKey?: string;
}

export function approvalHashFor(req: ExternalActionRequest): string {
  return crypto
    .createHash('sha256')
    .update(`${req.method.toUpperCase()} ${req.url} ${JSON.stringify(req.payload ?? null)}`)
    .digest('hex');
}

export function evaluateExternalAction(
  req: ExternalActionRequest,
  env: NodeJS.ProcessEnv = process.env,
): {allowed: boolean; status: number; code: string; message: string} {
  if (env.EXTERNAL_ACTIONS_ENABLED !== 'true') {
    return {allowed: false, status: 403, code: 'EXTERNAL_ACTIONS_DISABLED',
      message: 'Aksi eksternal nonaktif (kill switch). Hasil hanya berupa draf untuk salin manual.'};
  }
  let host = '';
  try { host = new URL(req.url).hostname; } catch {
    return {allowed: false, status: 400, code: 'INVALID_URL', message: 'URL tujuan tidak valid.'};
  }
  const allowlist = (env.EXTERNAL_API_ALLOWLIST || '')
    .split(',').map((s) => s.trim()).filter(Boolean);
  if (!allowlist.includes(host)) {
    return {allowed: false, status: 403, code: 'NOT_ALLOWLISTED',
      message: `Domain ${host} tidak ada di allowlist API resmi.`};
  }
  if (!req.idempotencyKey) {
    return {allowed: false, status: 403, code: 'IDEMPOTENCY_REQUIRED',
      message: 'Idempotency-Key wajib untuk aksi eksternal.'};
  }
  if (!req.approvalHash || req.approvalHash !== approvalHashFor(req)) {
    return {allowed: false, status: 403, code: 'APPROVAL_MISMATCH',
      message: 'Approval tidak cocok dengan payload (hash mismatch) atau tidak ada.'};
  }
  return {allowed: true, status: 200, code: 'ALLOWED',
    message: 'Lolos gerbang broker; eksekusi konektor belum diaktifkan.'};
}
