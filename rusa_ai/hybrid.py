"""Hybrid reasoning RusaAi: orchestrator lokal + model besar hanya finishing.

Prinsip (keputusan user 23 Des 2026):
- RusaAi bekerja di lokal: routing, policy, audit, memori/SOUL, tool deterministik.
- Reasoning berat dikerjakan model AI besar di tahap finishing saja,
  berdasarkan kebutuhan pengguna — bukan untuk semua tugas.
- Model besar TIDAK mengeksekusi tool, TIDAK mengubah policy, TIDAK menerima
  rahasia: paket finishing ter-redaksi dan berukuran terbatas.
- Tanpa model besar terkonfigurasi: status jujur BLOCKED_NEEDS_BIG_MODEL
  dengan paket siap serah manual, bukan klaim selesai.
- Panggilan eksternal hanya bila allow_external=True eksplisit dan endpoint
  dikonfigurasi lewat environment; kredensial dibaca sesaat dari env,
  tidak pernah disimpan/dicatat.
"""
from __future__ import annotations

import json
import os
import urllib.request
from dataclasses import dataclass, asdict

from .audit import AuditLog
from .redact import redact, contains_secret
from .routing import AutonomousRouter

MAX_TASK_CHARS = 4000
MAX_DRAFT_CHARS = 4000
MAX_EVIDENCE_CHARS = 4000
MAX_PACKET_CHARS = 12000
COMPLEX_HINTS = (
    "arsitektur", "strategi", "analisis mendalam", "reasoning", "penalaran",
    "trade-off", "tradeoff", "keputusan", "evaluasi", "audit", "rencana besar",
    "multi-langkah", "kompleks", "finishing", "sempurnakan", "kritik",
)


@dataclass
class HybridDecision:
    route: str            # local | hybrid_finishing | approval_gate | deny
    tier: str
    needs_big_model: bool
    reason: str
    rule_id: str

    def to_dict(self):
        return asdict(self)


class BigModelHTTP:
    """Adapter OpenAI-compatible chat completions; opt-in eksplisit.

    Konfigurasi hanya dari environment saat runtime:
      RUSA_BIG_MODEL_URL   endpoint https .../v1/chat/completions
      RUSA_BIG_MODEL       nama model besar
      RUSA_BIG_MODEL_API_KEY  dibaca sesaat, tidak disimpan/dilog
    """

    def __init__(self, timeout_sec=120):
        self.url = os.environ.get("RUSA_BIG_MODEL_URL", "")
        self.model = os.environ.get("RUSA_BIG_MODEL", "")
        self.timeout_sec = max(5, min(int(timeout_sec), 600))

    @property
    def configured(self):
        return self.url.startswith("https://") and bool(self.model)

    def generate(self, prompt, max_tokens=1024, temperature=0.0):
        if not self.configured:
            raise RuntimeError("Model besar belum dikonfigurasi (RUSA_BIG_MODEL_URL/RUSA_BIG_MODEL).")
        body = json.dumps({
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": max_tokens,
            "temperature": temperature,
        }).encode()
        req = urllib.request.Request(self.url, data=body, method="POST",
                                     headers={"Content-Type": "application/json"})
        key = os.environ.get("RUSA_BIG_MODEL_API_KEY", "")
        if key:
            req.add_header("Authorization", "Bearer " + key)
        with urllib.request.urlopen(req, timeout=self.timeout_sec) as resp:
            data = json.loads(resp.read().decode())
        return data["choices"][0]["message"]["content"]


class HybridOrchestrator:
    """Orchestrator lokal yang memutuskan kapan reasoning model besar dipakai."""

    def __init__(self, big_model=None, audit=None, router=None, allow_external=False):
        self.big_model = big_model
        self.audit = audit or AuditLog()
        self.router = router or AutonomousRouter()
        self.allow_external = bool(allow_external)

    def decide(self, task, local_confidence=None):
        if not isinstance(task, str) or not task.strip():
            return HybridDecision("deny", "T4", False, "Tugas kosong/bukan teks", "HYB-DENY-TYPE")
        d = self.router.decide(task)
        if d.tier == "T4" or not d.allowed and not d.requires_approval:
            return HybridDecision("deny", "T4", False, d.reason, d.rule_id)
        if d.requires_approval or d.tier == "T3":
            return HybridDecision("approval_gate", "T3", False,
                                  "Tulis/aksi berisiko tetap gerbang persetujuan manusia", d.rule_id)
        low = task.casefold()
        complex_task = any(h in low for h in COMPLEX_HINTS) or len(task) > 600
        low_conf = isinstance(local_confidence, (int, float)) and local_confidence < 0.6
        if complex_task or low_conf or d.tier == "T2":
            why = "tugas kompleks" if complex_task else ("keyakinan lokal rendah" if low_conf else "tier T2")
            return HybridDecision("hybrid_finishing", d.tier, True,
                                  f"Reasoning finishing model besar: {why}", "HYB-FINISHING")
        return HybridDecision("local", d.tier, False,
                              "Cukup dikerjakan lokal deterministik/model kecil", "HYB-LOCAL")

    def build_packet(self, task, local_draft="", evidence=None, context=""):
        """Paket finishing ter-redaksi & terbatas; rahasia tidak pernah ikut."""
        packet = {
            "task": redact(str(task)[:MAX_TASK_CHARS]),
            "local_draft": redact(str(local_draft or "")[:MAX_DRAFT_CHARS]),
            "evidence": redact(evidence) if evidence is not None else {},
            "context": redact(str(context or "")[:2000]),
            "instruction": (
                "Anda model reasoning finishing. Sempurnakan draf lokal berdasarkan bukti. "
                "Jangan mengarang fakta di luar bukti, jangan meminta rahasia/kredensial, "
                "jangan memerintahkan eksekusi tool. Kembalikan JSON ketat: "
                '{"answer":"...","reasoning_summary":"...","risks":["..."],"next_steps":["..."]}'
            ),
        }
        text = json.dumps(packet, ensure_ascii=False, default=str)
        if len(text) > MAX_PACKET_CHARS:
            packet["evidence"] = {"truncated": True}
            packet["local_draft"] = packet["local_draft"][:1000]
            text = json.dumps(packet, ensure_ascii=False, default=str)
        assert not contains_secret(text) or "[REDACTED]" in text
        return packet

    @staticmethod
    def _validate_finishing(raw):
        if not isinstance(raw, str) or not raw.strip():
            raise ValueError("Respons model besar kosong.")
        try:
            data = json.loads(raw.strip())
        except json.JSONDecodeError as exc:
            raise ValueError(f"Respons finishing bukan JSON valid: {exc}") from exc
        if not isinstance(data, dict) or not isinstance(data.get("answer"), str) or not data["answer"].strip():
            raise ValueError("Respons finishing wajib berisi answer teks.")
        out = {
            "answer": redact(data["answer"][:8000]),
            "reasoning_summary": redact(str(data.get("reasoning_summary", ""))[:2000]),
            "risks": [redact(str(x)[:300]) for x in data.get("risks", [])[:10]] if isinstance(data.get("risks"), list) else [],
            "next_steps": [redact(str(x)[:300]) for x in data.get("next_steps", [])[:10]] if isinstance(data.get("next_steps"), list) else [],
        }
        return out

    def finish(self, task, local_draft="", evidence=None, context="", local_confidence=None):
        """Jalankan hybrid: lokal memutuskan, model besar hanya finishing."""
        decision = self.decide(task, local_confidence=local_confidence)
        self.audit.record("hybrid_decision", decision=decision.route,
                          rule_id=decision.rule_id, args={"task": str(task)[:500]})
        base = {"decision": decision.to_dict(), "cost_local_idr": 0}
        if decision.route == "deny":
            return {**base, "status": "denied", "answer": None}
        if decision.route == "approval_gate":
            return {**base, "status": "needs_approval", "answer": None}
        if not decision.needs_big_model:
            return {**base, "status": "completed_local", "answer": redact(str(local_draft or ""))}
        packet = self.build_packet(task, local_draft, evidence, context)
        model = self.big_model
        if model is None and self.allow_external:
            http = BigModelHTTP()
            model = http if http.configured else None
        if model is None:
            # Jujur: paket siap, reasoning besar belum terhubung.
            return {**base, "status": "BLOCKED_NEEDS_BIG_MODEL", "answer": None, "packet": packet}
        prompt = packet["instruction"] + "\nPACKET_JSON=" + json.dumps(packet, ensure_ascii=False)
        try:
            raw = model.generate(prompt, max_tokens=1024, temperature=0.0) \
                if hasattr(model, "generate") else model(prompt)
            result = self._validate_finishing(raw)
        except Exception as exc:
            self.audit.record("hybrid_finishing_error", decision="error",
                              rule_id="HYB-ERROR", result={"error": type(exc).__name__})
            return {**base, "status": "finishing_failed", "answer": redact(str(local_draft or "")),
                    "error": f"{type(exc).__name__}: {str(exc)[:200]}", "packet": packet}
        self.audit.record("hybrid_finishing", decision="completed",
                          rule_id="HYB-FINISHING", result=result)
        return {**base, "status": "completed_hybrid", **result}
