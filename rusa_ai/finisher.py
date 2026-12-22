"""Small-model task finishing: plan, execute bounded tools, verify, summarize."""
from __future__ import annotations

import json
import re
from typing import Any

from .policy import ALLOW

MAX_STEPS = 6
TOOL_ALLOWLIST = {'verity_health', 'workspace_scan', 'verify_file', 'search_text', 'project_structure'}


class TaskFinisher:
    def __init__(self, client, model, policy, audit, max_steps: int = MAX_STEPS):
        self.client, self.model, self.policy, self.audit = client, model, policy, audit
        self.max_steps = max(1, min(int(max_steps), MAX_STEPS))

    @staticmethod
    def _json_object(text: str) -> dict[str, Any]:
        text = text.strip()
        try:
            value = json.loads(text)
        except json.JSONDecodeError:
            match = re.search(r'\{.*\}', text, re.S)
            if not match:
                raise ValueError('Planner tidak menghasilkan JSON object yang valid.')
            value = json.loads(match.group(0))
        if not isinstance(value, dict):
            raise ValueError('Rencana harus berupa JSON object.')
        return value

    def _make_plan(self, task: str) -> list[dict[str, Any]]:
        prompt = (
            'Anda planner RusaAi. Pecah permintaan menjadi langkah kecil yang dapat '
            'dikerjakan HANYA dengan tool read-only berikut: verity_health, workspace_scan, '
            'verify_file, search_text, project_structure. Dilarang shell, menulis file, '
            'network eksternal, atau mengarang hasil. Maksimum 6 langkah. Setiap langkah '
            'wajib punya id, tool, args (object), dan verify (string kriteria). '
            'Kembalikan JSON saja: {"steps":[...]}. Jika tugas tidak bisa dikerjakan '
            'dengan tool tersebut, buat satu langkah project_structure dan jelaskan batasan '
            'di field limitation.\nTUGAS:\n' + task[:4000]
        )
        data = self._json_object(self.model.generate(prompt, max_tokens=384))
        self.plan_limitation = str(data.get('limitation', ''))[:500]
        steps = data.get('steps')
        if not isinstance(steps, list) or not steps:
            raise ValueError('Rencana kosong atau format steps tidak valid.')
        if len(steps) > self.max_steps:
            raise ValueError(f'Rencana melebihi batas {self.max_steps} langkah.')
        normalized = []
        for i, step in enumerate(steps, 1):
            if not isinstance(step, dict):
                raise ValueError(f'Langkah {i} bukan object.')
            tool, args = step.get('tool'), step.get('args', {})
            if tool not in TOOL_ALLOWLIST:
                raise PermissionError(f'Tool tidak diizinkan oleh finisher: {tool!r}')
            if not isinstance(args, dict):
                raise ValueError(f'args langkah {i} harus object.')
            normalized.append({'id': str(step.get('id', i))[:40], 'tool': tool,
                               'args': args, 'verify': str(step.get('verify', 'hasil tool valid'))[:240]})
        return normalized

    @staticmethod
    def _verify(tool: str, result: Any) -> tuple[bool, str]:
        if not isinstance(result, dict):
            return False, 'Hasil tool bukan object.'
        if result.get('error') or result.get('isError'):
            return False, str(result.get('error') or 'Tool melaporkan error.')[:240]
        if tool == 'verity_health' and result.get('status') != 'ok':
            return False, 'Health check tidak berstatus ok.'
        if tool == 'verify_file' and result.get('exists') is not True:
            return False, 'File tidak ditemukan atau tidak dapat diverifikasi.'
        expected_key = {'workspace_scan': 'entries', 'search_text': 'hits', 'project_structure': 'entries'}.get(tool)
        if expected_key and not isinstance(result.get(expected_key), list):
            return False, f'Respons tidak memiliki daftar {expected_key}.'
        return True, 'Bentuk respons dan kondisi dasar valid.'

    def _model_verify(self, step: dict[str, Any], result: Any) -> tuple[bool, str]:
        prompt = (
            'Verifikasi satu hasil tool secara konservatif. Gunakan hanya kriteria dan data di bawah; jangan mengarang. '
            'Jawab JSON saja: {\"passed\":true|false,\"reason\":\"...\"}. '
            'Jika bukti tidak cukup, passed=false.\nKRITERIA: ' + step['verify'] +
            '\nTOOL: ' + step['tool'] + '\nHASIL: ' + json.dumps(result, ensure_ascii=False, default=str)[:3500]
        )
        try:
            review = self._json_object(self.model.generate(prompt, max_tokens=128))
        except Exception as exc:
            return False, f'Verifikasi model tidak dapat diparse: {exc}'
        if review.get('passed') is not True:
            return False, str(review.get('reason', 'Model tidak dapat memverifikasi kriteria.'))[:240]
        return True, str(review.get('reason', 'Kriteria dinilai terpenuhi oleh model.'))[:240]

    async def run(self, task: str) -> dict[str, Any]:
        if not task or not task.strip():
            raise ValueError('Tugas tidak boleh kosong.')
        plan = self._make_plan(task)
        results, failures = [], []
        for step in plan:
            decision = self.policy.evaluate(step['tool'], step['args'])
            self.audit.record('tool_call', tool=step['tool'], decision=decision['decision'],
                              rule_id=decision['rule_id'], args=step['args'])
            if decision['decision'] != ALLOW:
                failures.append({'step': step['id'], 'error': decision['reason']})
                break
            try:
                result = await self.client.call(step['tool'], step['args'])
                self.audit.record('tool_result', tool=step['tool'], decision=decision['decision'],
                                  rule_id=decision['rule_id'], result=result)
                deterministic_ok, deterministic_evidence = self._verify(step['tool'], result)
                if deterministic_ok:
                    model_ok, model_evidence = self._model_verify(step, result)
                else:
                    model_ok, model_evidence = False, 'Tidak dijalankan karena pemeriksaan deterministik gagal.'
                verified = deterministic_ok and model_ok
                evidence = {'deterministic': deterministic_evidence, 'model': model_evidence}
                item = {'step': step['id'], 'tool': step['tool'], 'verified': verified,
                        'verification': evidence, 'result': result}
                results.append(item)
                if not verified:
                    failures.append({'step': step['id'], 'error': evidence})
                    break  # fail closed: later steps may depend on this result
            except Exception as exc:
                self.audit.record('tool_error', tool=step['tool'], decision=decision['decision'],
                                  rule_id=decision['rule_id'], result={'error': str(exc)})
                failures.append({'step': step['id'], 'error': str(exc)[:300]})
                break

        evidence = {'task': task[:1000], 'plan': plan, 'limitation': getattr(self, 'plan_limitation', ''), 'results': results,
                    'failures': failures, 'audit': self.audit.summary()}
        summary_prompt = (
            'Rangkum hasil eksekusi RusaAi dalam Bahasa Indonesia. Bedakan fakta terverifikasi '
            'dari yang belum selesai. Jangan klaim keberhasilan jika ada langkah gagal. '
            'Sebutkan batasan tool read-only. DATA:\n' + json.dumps(evidence, ensure_ascii=False, default=str)[:5000]
        )
        try:
            summary = self.model.generate(summary_prompt, max_tokens=256)
        except Exception as exc:
            summary = 'Ringkasan otomatis tidak tersedia: ' + str(exc)
        return {'task': task, 'status': 'completed' if not failures and len(results) == len(plan) else 'partial_or_blocked',
                'plan': plan, 'limitation': getattr(self, 'plan_limitation', ''), 'steps': results, 'failures': failures,
                'summary': summary, 'audit': self.audit.summary()}
