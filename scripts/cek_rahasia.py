#!/usr/bin/env python3
"""Pindai rahasia pohon repo (stdlib, tanpa jaringan/kredensial).

Keluar 1 bila ada temuan: private key, token GitHub/OpenAI/AWS/Google,
bearer token panjang, atau assignment secret/password/api_key bernilai
nyata. Pola kredensial tidak dikecualikan hanya karena disebut di test/comment.
Assignment nilai placeholder eksplisit dapat dikecualikan secara sempit. Dipakai lokal + CI dengan perintah yang sama persis.
"""
import re
import sys
from pathlib import Path

PATTERNS = [
    ("private-key", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
    ("github-token", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{30,}\b|\bgithub_pat_[A-Za-z0-9_]{40,}\b")),
    ("openai-key", re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9_-]{24,}\b")),
    ("aws-key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("google-key", re.compile(r"\bAIza[0-9A-Za-z_-]{30,}\b")),
    ("bearer", re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._-]{24,}\b")),
    ("secret-assign", re.compile(
        r"(?i)\b(?:api[_-]?key|secret|password|passwd|access[_-]?token)\b"
        r"\s*[:=]\s*[\"']([^\"'\s]{12,})[\"']")),
]
# Whitelist only an entire placeholder value for generic assignments.
# Never whitelist credential-format matches, and never inspect nearby comments
# or file names for exemptions.
PLACEHOLDER = re.compile(r"(?i)^(?:example|contoh|placeholder|invalid|redacted|dummy|fake|your)[_-][a-z0-9_-]{1,64}$")
SKIP_DIRS = {".git", ".venv", "venv", "__pycache__", "node_modules"}
SKIP_FILES = {"MANIFEST.sha256"}
TEXT_EXT = {".py", ".js", ".css", ".html", ".md", ".txt", ".toml", ".yml",
            ".yaml", ".json", ".sh", ".bat", ".example", ".java", ".kt", ".kts", ".xml", ".ipynb", ".properties", ""}


def scan(root):
    root = Path(root)
    findings = []
    for path in sorted(root.rglob("*")):
        if not path.is_file() or path.name in SKIP_FILES:
            continue
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        if path.suffix.lower() not in TEXT_EXT and path.name not in (
                ".gitignore", "VERSION"):
            continue
        if path.resolve() == Path(__file__).resolve():
            continue  # pola deteksi di file ini bukan rahasia
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for lineno, line in enumerate(text.splitlines(), 1):
            for name, pattern in PATTERNS:
                m = pattern.search(line)
                if not m:
                    continue
                value = (m.group(1) if m.groups() and m.group(1)
                         else m.group(0)).casefold()
                if name == "secret-assign" and PLACEHOLDER.fullmatch(value):
                    continue
                findings.append("%s:%d %s" % (
                    path.relative_to(root), lineno, name))
    return findings


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    root = Path(argv[0]) if argv else Path(__file__).resolve().parent.parent
    findings = scan(root)
    if findings:
        print("PINDAI RAHASIA: %d temuan" % len(findings))
        for f in findings:
            print(" -", f)
        return 1
    print("PINDAI RAHASIA: 0 temuan di %s" % root)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
