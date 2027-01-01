#!/usr/bin/env python3
"""Check the built APK payload, not merely source assets."""
import hashlib, sys, zipfile
from pathlib import Path
apk=Path(sys.argv[1])
with zipfile.ZipFile(apk) as z:
    names=[i.filename for i in z.infolist() if i.filename.startswith("assets/") and not i.is_dir()]
    expected="assets/qwen25-05b-q8.task"
    if not __debug__: raise RuntimeError("Do not run -O")
    assert len(names)==113 and len(set(names))==113 and expected in names
    # All 112 font and extraction resources pinned to PDFBox Android 2.0.27.0.
    resources=sorted(n for n in names if n!=expected)
    digest=hashlib.sha256(''.join(n+':'+hashlib.sha256(z.read(n)).hexdigest()+'\n' for n in resources).encode()).hexdigest()
    assert digest=="a6119ebc9aa8fb67c7a65bf53347fe6b4b244b045da90420e1f9b75ac1cecc73", "BLOCKED: PDF resources mismatch"
    assert z.getinfo(expected).file_size==546660344,"BLOCKED: model size"
    with z.open(expected) as f:assert hashlib.file_digest(f,"sha256").hexdigest()=="e608953f169aeb1bd7b9155fec2559825e08453fc209b84eda3a781ed0452fd2","BLOCKED: model SHA"
print("CORE APK ASSET PASS: approved model and 112 pinned PDF resources; no RAG asset")
