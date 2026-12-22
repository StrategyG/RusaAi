# RusaAi Brain: planner-executor-verifier berbasis MCP Verity lokal.
import asyncio, sys
from .config import PROJECT_ROOT
from .verity_client import VerityClient
from .audit import AuditLog
from .policy import PolicyEngine


class RusaBrain:
    # Otak intelligent: rencana -> eksekusi via Verity -> verifikasi.
    def __init__(self, client=None):
        self.client = client or VerityClient()
        self.policy = PolicyEngine()
        self.audit = AuditLog()

    def plan(self, task):
        # Pecah tugas menjadi langkah verifikasi yang konkret.
        return [
            "verity_health: pastikan Verity lokal hidup",
            "workspace_scan rusa-ai: petakan struktur proyek",
            "verify_file README.md dan ARCHITECTURE.md: hash dan ukuran",
            "search_text Verity: pastikan rujukan silang ada",
            "project_structure: bukti struktur akhir",
        ]

    def _install_guard(self):
        orig = self.client.call

        async def guarded(name, args=None, _orig=orig):
            args = args or {}
            dec = self.policy.evaluate(name, args)
            self.audit.record("tool_call", tool=name, decision=dec["decision"], rule_id=dec["rule_id"], args=args)
            if dec["decision"] == "DENY":
                raise PermissionError(f"Policy DENY {dec[chr(39)+chr(34)+chr(39)]}: {dec[chr(39)+chr(34)+chr(39)]}")
            res = await _orig(name, args)
            self.audit.record("tool_result", tool=name, decision=dec["decision"], rule_id=dec["rule_id"], result=res)
            return res

        self.client.call = guarded

    async def run(self, task):
        steps = self.plan(task)
        await self.client.connect()
        self._install_guard()
        try:
            tools = await self.client.list_tools()
            health = await self.client.call("verity_health", {})
            scan = await self.client.call("workspace_scan", {"rel_path": "rusa-ai", "max_depth": 3})
            v_readme = await self.client.call("verify_file", {"rel_path": "rusa-ai/README.md"})
            v_arch = await self.client.call("verify_file", {"rel_path": "rusa-ai/ARCHITECTURE.md"})
            hits = await self.client.call("search_text", {"query": "Verity", "rel_path": "rusa-ai"})
            struct = await self.client.call("project_structure", {})
        finally:
            await self.client.close()
        ok = bool(health.get("status") == "ok" and v_readme.get("exists") and v_arch.get("exists"))
        return {"policy": self.policy.summary(), "audit": self.audit.summary(), "task": task, "project": PROJECT_ROOT, "plan": steps, "tools": tools, "health": health, "scan_total": scan.get("total_shown"), "readme": v_readme, "architecture": v_arch, "search_hits": len(hits.get("hits", [])), "structure_entries": len(struct.get("entries", [])), "verified": ok}


async def _main():
    task = " ".join(sys.argv[1:]) or "Buka workspace RusaAi dan kerjakan arsitekturnya"
    brain = RusaBrain()
    result = await brain.run(task)
    print("RUSA_BRAIN_RESULT:", result)
    print("RUSA_BRAIN_VERIFIED:", result["verified"])


if __name__ == "__main__":
    asyncio.run(_main())
