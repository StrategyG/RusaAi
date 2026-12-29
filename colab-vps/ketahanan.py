#!/usr/bin/env python3
"""Ketahanan RusaAi: checkpoint atomik bermanifest + heartbeat + watchdog generik.

Dipakai di host sah mana pun (Oracle Always Free / GCP e2-micro / Colab untuk
pekerjaan interaktif). Tidak ada akal-akalan anti-idle/deteksi: runtime yang
mati memang mati; yang diselamatkan adalah state-nya, bukan sesinya.
"""
import hashlib, json, os, pathlib, shutil, subprocess, tarfile, time

SKIP = {".venv", "venv", "node_modules", "__pycache__", ".cache", ".git"}

def sha256(p: pathlib.Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()

def _filter(ti: tarfile.TarInfo):
    parts = set(pathlib.PurePosixPath(ti.name).parts)
    if parts & SKIP or ti.name.endswith(".pyc"):
        return None
    if ti.issym() and ti.linkname.startswith("/"):
        return None
    return ti

def checkpoint(src: pathlib.Path, ckdir: pathlib.Path, keep: int = 3,
               epoch: int = 0) -> pathlib.Path:
    """Buat checkpoint-N.tar.gz + .sha256 + manifest di dalam arsip.

    Tulis ke file sementara di folder tujuan lalu os.replace (atomik di
    filesystem yang sama), rotasi generasi sesudah file baru utuh+terverifikasi.
    """
    src, ckdir = pathlib.Path(src), pathlib.Path(ckdir)
    ckdir.mkdir(parents=True, exist_ok=True)
    files = [p for p in src.rglob("*") if p.is_file()
             and not (set(p.relative_to(src).parts) & SKIP)]
    manifest = {"created": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "epoch": epoch,
                "files": len(files),
                "bytes": sum(p.stat().st_size for p in files)}
    tmp = ckdir / ".checkpoint.tmp.tar.gz"
    with tarfile.open(tmp, "w:gz") as t:
        t.add(src, arcname="workspace", filter=_filter)
        info = tarfile.TarInfo("manifest.json")
        data = json.dumps(manifest).encode()
        info.size = len(data)
        import io
        t.addfile(info, io.BytesIO(data))
    with tarfile.open(tmp) as t:            # verifikasi bisa dibaca + manifest ada
        names = t.getnames()
        assert "manifest.json" in names, "manifest hilang"
    digest = sha256(tmp)
    # rotasi: geser lama dulu, baru pasang yang baru sebagai generasi 1
    for gen in range(keep, 1, -1):
        for suf in (".tar.gz", ".sha256"):
            s = ckdir / f"checkpoint-{gen-1}{suf}"
            if s.exists():
                os.replace(s, ckdir / f"checkpoint-{gen}{suf}")
    os.replace(tmp, ckdir / "checkpoint-1.tar.gz")
    (ckdir / ".sha.tmp").write_text(digest + "  checkpoint-1.tar.gz\n")
    os.replace(ckdir / ".sha.tmp", ckdir / "checkpoint-1.sha256")
    return ckdir / "checkpoint-1.tar.gz"

def restore(ckdir: pathlib.Path, dest: pathlib.Path, keep: int = 3) -> dict | None:
    """Pulihkan generasi valid pertama (sha cocok) ke dest via staging."""
    ckdir, dest = pathlib.Path(ckdir), pathlib.Path(dest)
    for gen in range(1, keep + 1):
        ck = ckdir / f"checkpoint-{gen}.tar.gz"
        shaf = ckdir / f"checkpoint-{gen}.sha256"
        if not ck.exists():
            continue
        if shaf.exists() and sha256(ck) != shaf.read_text().split()[0]:
            continue
        staging = dest.parent / ".restore-staging"
        shutil.rmtree(staging, ignore_errors=True)
        staging.mkdir(parents=True)
        try:
            with tarfile.open(ck) as t:
                t.extractall(staging, filter="data")
            manifest = json.loads((staging / "manifest.json").read_text())
        except Exception:
            shutil.rmtree(staging, ignore_errors=True)
            continue
        ws = staging / "workspace"
        if ws.exists():
            shutil.rmtree(dest, ignore_errors=True)
            shutil.move(str(ws), str(dest))
        shutil.rmtree(staging, ignore_errors=True)
        manifest["generation"] = gen
        return manifest
    return None

def heartbeat(path: pathlib.Path, data: dict) -> None:
    """Status atomik: pembaca luar bisa menilai basi dari 'ts'."""
    path = pathlib.Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = dict(data, ts=int(time.time()),
                   updated=time.strftime("%Y-%m-%dT%H:%M:%S%z"))
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload, indent=2))
    os.replace(tmp, path)

def is_stale(path: pathlib.Path, max_age_s: int = 900) -> bool:
    try:
        return int(time.time()) - int(json.loads(
            pathlib.Path(path).read_text())["ts"]) > max_age_s
    except Exception:
        return True

def supervise(cmd: list[str], max_restarts: int = 5, base_delay: float = 2.0,
              sleep=time.sleep, runner=subprocess.run) -> int:
    """Jalankan layanan; restart dengan backoff eksponensial, berhenti di batas."""
    delay = base_delay
    for attempt in range(max_restarts + 1):
        rc = runner(cmd).returncode
        if rc == 0 or attempt == max_restarts:
            return rc
        sleep(delay)
        delay = min(delay * 2, 300)
    return rc
