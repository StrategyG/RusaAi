import asyncio, sys
from .config import PROJECT_ROOT
from .verity_client import VerityClient
from .audit import AuditLog
from .policy import PolicyEngine
from .soul import load_context
from .redact import redact
class RusaBrain:
    def __init__(self, client=None, tool_timeout_sec=15.0):
        self.client = client or VerityClient(); self.policy = PolicyEngine(); self.audit = AuditLog()
        # Batas per operasi Verity di run()/finish(): server mati/menggantung
        # menghasilkan partial_or_blocked terukur, bukan hang tanpa batas.
        self.tool_timeout_sec = min(60.0, max(0.1, float(tool_timeout_sec)))
    def context(self):
        return load_context()
    def plan(self, task):
        return ["verity_health: pastikan Verity lokal hidup", "workspace_scan rusa-ai: petakan struktur proyek", "verify_file README.md dan ARCHITECTURE.md: hash dan ukuran", "search_text Verity: pastikan rujukan silang ada", "project_structure: bukti struktur akhir"]
    def _install_guard(self):
        orig = self.client.call
        seen = {}  # replay/idempotency: panggilan identik tidak dieksekusi ulang
        async def guarded(name, args=None, _orig=orig):
            if args is None: args = {}
            dec = self.policy.evaluate(name, args)
            self.audit.record("tool_call", tool=name if isinstance(name, str) else None,
                              decision=dec["decision"], rule_id=dec["rule_id"], args=args)
            # G4: hanya ALLOW yang boleh jalan; DENY dan REQUIRE_APPROVAL berhenti.
            if dec["decision"] != "ALLOW":
                raise PermissionError(f"Policy {dec['decision']} {dec['rule_id']}")
            import hashlib, json as _json
            key = hashlib.sha256(_json.dumps([name, args], sort_keys=True, default=str).encode()).hexdigest()
            if key in seen:
                return seen[key]
            res = await _orig(name, args)
            seen[key] = res
            self.audit.record("tool_result", tool=name, decision=dec["decision"], rule_id=dec["rule_id"], result=res)
            return res
        self.client.call = guarded
    async def finish(self, task, model, max_steps=6):
        """Run bounded local-model decomposition through the existing MCP policy/audit path."""
        from .finisher import TaskFinisher
        try:
            if hasattr(model, "preflight"):
                model.preflight()
            await asyncio.wait_for(self.client.connect(), timeout=self.tool_timeout_sec)
            return await TaskFinisher(self.client, model, self.policy, self.audit, max_steps=max_steps).run(task)
        finally:
            try:
                await self.client.close()
            finally:
                if hasattr(model, 'close'):
                    model.close()

    def hybrid_finish(self, task, local_draft="", evidence=None, big_model=None, allow_external=False):
        """Orchestrator lokal + reasoning model besar hanya di finishing."""
        from .hybrid import HybridOrchestrator
        return HybridOrchestrator(big_model=big_model, audit=self.audit,
                                  allow_external=allow_external).finish(
            task, local_draft=local_draft, evidence=evidence, context=self.context())
    async def run(self, task):
        """Jalankan rencana verifikasi; kegagalan/timeout Verity di tengah
        panggilan menghasilkan status partial_or_blocked (bukan hang/raise),
        dengan hasil langkah yang sudah selesai tetap dilaporkan."""
        steps = self.plan(task)
        tools, health, scan = [], {}, {}
        v_readme, v_arch, h_readme, hits, struct = {}, {}, {}, {}, {}
        failures = []
        stage = "connect"

        async def bounded(coro):
            return await asyncio.wait_for(coro, timeout=self.tool_timeout_sec)

        try:
            await bounded(self.client.connect())
            self._install_guard()
            stage = "list_tools"; tools = await bounded(self.client.list_tools())
            stage = "verity_health"; health = await bounded(self.client.call("verity_health", {}))
            stage = "workspace_scan"; scan = await bounded(self.client.call("workspace_scan", {"rel_path": "rusa-ai", "max_depth": 3}))
            stage = "verify_file README"; v_readme = await bounded(self.client.call("verify_file", {"rel_path": "rusa-ai/README.md"}))
            stage = "verify_file ARCHITECTURE"; v_arch = await bounded(self.client.call("verify_file", {"rel_path": "rusa-ai/ARCHITECTURE.md"}))
            stage = "verity_hash"; h_readme = await bounded(self.client.call("verity_hash", {"rel_path": "rusa-ai/README.md"}))
            stage = "search_text"; hits = await bounded(self.client.call("search_text", {"query": "Verity", "rel_path": "rusa-ai"}))
            stage = "project_structure"; struct = await bounded(self.client.call("project_structure", {}))
        except Exception as exc:  # timeout/koneksi putus/policy: berhenti rapi
            failures.append({
                "stage": stage,
                "error": f"{type(exc).__name__}: {str(exc)[:200]}",
                "timeout_sec": self.tool_timeout_sec
                if isinstance(exc, (asyncio.TimeoutError, TimeoutError)) else None,
            })
            self.audit.record("tool_error", tool=stage, decision="DENY",
                              rule_id="HARDENING-TIMEOUT-OR-ERROR",
                              result={"error": type(exc).__name__})
        finally:
            try:
                await asyncio.wait_for(self.client.close(), timeout=5.0)
            except Exception:
                pass
        ok = bool(not failures and health.get("status") == "ok" and v_readme.get("exists")
                  and v_arch.get("exists") and h_readme.get("sha256"))
        return {"policy": self.policy.summary(), "audit": self.audit.summary(), "task": task,
                "project": PROJECT_ROOT, "plan": steps, "tools": tools, "health": health,
                "scan_total": scan.get("total_shown") if isinstance(scan, dict) else None,
                "readme": v_readme, "architecture": v_arch,
                "search_hits": len(hits.get("hits", [])) if isinstance(hits, dict) else 0,
                "structure_entries": len(struct.get("entries", [])) if isinstance(struct, dict) else 0,
                "verified": ok,
                "status": "completed" if ok else "partial_or_blocked",
                "failures": failures}


async def _main():
    task = " ".join(sys.argv[1:]) or "Buka workspace RusaAi dan kerjakan arsitekturnya"
    brain = RusaBrain()
    result = await brain.run(task)
    print("RUSA_BRAIN_RESULT:", result)
    print("RUSA_BRAIN_VERIFIED:", result["verified"])


if __name__ == "__main__":
    asyncio.run(_main())
