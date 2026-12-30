#!/usr/bin/env python3
"""Check the built APK payload, not merely source assets."""
import hashlib, sys, zipfile
from pathlib import Path
apk=Path(sys.argv[1])
with zipfile.ZipFile(apk) as z:
    names=[i.filename for i in z.infolist() if i.filename.startswith("assets/") and not i.is_dir()]
    expected="assets/qwen25-05b-q8.task"
    assert names==[expected],f"BLOCKED: unexpected Core APK assets: {names}"
    assert z.getinfo(expected).file_size==546660344,"BLOCKED: model size"
    with z.open(expected) as f:assert hashlib.file_digest(f,"sha256").hexdigest()=="e608953f169aeb1bd7b9155fec2559825e08453fc209b84eda3a781ed0452fd2","BLOCKED: model SHA"
print("CORE APK ASSET PASS: exact approved model only; no RAG asset")
