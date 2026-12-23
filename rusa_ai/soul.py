"""SOUL.md configurable + memori/instruksi khusus yang dapat diedit operator.
File runtime (MEMORY.md/INSTRUCTIONS.md/accounts) gitignored; template *.example.md ter-track.
Isi yang mengandung rahasia ditolak saat ditulis lewat API ini."""
import os
from .redact import contains_secret, redact
ROOT=os.path.abspath(os.path.join(os.path.dirname(__file__),".."))
DEFAULTS={"name":"RusaAi","role":"AI orchestrator lokal","tone":"ringkas, jujur, berbasis bukti","language":"id"}
def _read(name):
    p=os.path.join(ROOT,name)
    return open(p,encoding="utf-8").read() if os.path.exists(p) else ""
def load_soul():
    txt=_read("SOUL.md"); cfg=dict(DEFAULTS)
    for line in txt.splitlines():
        if ":" in line and line.strip().startswith("-"):
            k,v=line.strip("- ").split(":",1)
            if k.strip() in cfg: cfg[k.strip()]=v.strip()
    return {**cfg,"text":redact(txt)}
def load_context():
    """Konteks orchestrator: SOUL + instruksi khusus + memori (semua ter-redaksi)."""
    return {"soul":load_soul(),"instructions":redact(_read("INSTRUCTIONS.md")),"memory":redact(_read("MEMORY.md"))}
def append_memory(note):
    if contains_secret(note): raise ValueError("catatan mengandung rahasia, ditolak")
    with open(os.path.join(ROOT,"MEMORY.md"),"a",encoding="utf-8") as f: f.write("- "+str(note).strip()+"\n")
    return {"ok":True}
def search_memory(query):
    return [l.strip() for l in _read("MEMORY.md").splitlines() if query.casefold() in l.casefold()]
