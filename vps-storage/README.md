# vps-storage — snapshot workspace ke Google Drive

Modul kecil untuk menyimpan workspace sebagai arsip `tar.zst` di folder Drive
Project, dengan checksum SHA-256 dan rotasi snapshot lama.

## Pakai

```bash
# snapshot (default sumber /content/workspace, simpan 3 terakhir)
python vps_drive_storage.py snapshot
python vps_drive_storage.py snapshot /content/workspace 5

# restore snapshot terbaru (dari manifest.json) ke /content
python vps_drive_storage.py restore
python vps_drive_storage.py restore /content
```

Perintah selain `snapshot`/`restore` ditolak (exit 2) — dulu typo apa pun
memicu restore.

## Konfigurasi (environment variable)

| Variabel | Default |
| --- | --- |
| `RUSAAI_DRIVE_DIR` | `/content/drive/MyDrive/Project/vps-storage` |
| `RUSAAI_WORKSPACE_SRC` | `/content/workspace` |
| `RUSAAI_DRIVE_FOLDER_ID` | kosong (hanya dokumentasi, tidak dipakai kode) |

ID folder Drive lama yang ter-hardcode sudah dihapus dari kode; isi lewat
environment variable di notebook/secret bila perlu.

## Struktur di Drive

```text
vps-storage/
  workspace-YYYYMMDD-HHMMSS.tar.zst
  manifest.json        # snapshot terbaru: file, sha256, bytes, ts
```

## Keamanan & keandalan

- Checksum diverifikasi dengan `RuntimeError` (bukan `assert`, yang bisa
  nonaktif dengan `python -O`).
- `keep` harus >= 1. Versi awal memakai `snaps[:-keep]`; untuk `keep=0`
  hasilnya list kosong sehingga rotasi tidak pernah berjalan.
- Arsip ditulis ke file `.tmp` lalu di-rename; manifest juga atomik
  (tmp + replace). Kegagalan di tengah tidak meninggalkan arsip valid palsu.
- Sumber, manifest, dan file arsip divalidasi sebelum dipakai.
- Rotasi hanya menyisakan `keep` snapshot terbaru berdasarkan nama file.

## Batasan yang masih ada

- `restore` hanya memulihkan snapshot terbaru dari `manifest.json`. Bila
  manifest hilang, snapshot lama di folder tidak otomatis ditemukan.
- Butuh biner `tar` dengan dukungan `--zstd` di PATH.
- Belum ada enkripsi dan belum ada unggah otomatis ke Drive selain menulis
  ke folder yang sudah ter-mount.

## Test

```bash
python -m unittest test_vps_drive_storage -v
# atau
python -m pytest vps-storage/test_vps_drive_storage.py -q
```

Test mencakup rotasi, penolakan `keep=0`, checksum cocok/mismatch, CLI,
validasi sumber/manifest hilang, dan penulisan manifest atomik — tanpa
membutuhkan Drive atau `tar` asli.
