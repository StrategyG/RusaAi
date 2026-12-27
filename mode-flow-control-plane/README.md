# RusaAi Mode Flow — pairing token perangkat, Colab di latar belakang, real-time di device

> Koreksi 28 Des 2026: versi README lama menyebut login Authenticator/TOTP
> dan `/chat` kerangka gema. Keduanya sudah tidak berlaku: login dihapus
> (keputusan user 27 Des, token perangkat dari pairing) dan `/chat` bukan
> gema lagi (lihat Kontrak chat). Control plane versi **1.10**.

## Alur yang dibangun

```
SEKALI SAJA (pemilik):
  Login Google di Colab → Run 1 cell (RusaAi_Mode_Flow.ipynb)
    → backend RusaAi hidup di Colab + tunnel
    → cell mendaftar ke control plane + heartbeat tiap 15 detik

SETIAP PAKAI (device):
  Buka halaman/APK RusaAi → pairing pertama menerbitkan token perangkat
    (satu device terikat; hash-nya disimpan control plane)
    → tombol "Kode pairing" memberi kode 6 digit sekali pakai untuk cell
    → status Mode Flow tampil REAL-TIME (SSE): ONLINE / tidur
    → chat diteruskan control plane → cell → backend lokal RusaAi
  Proses Colab tidak pernah ditampilkan ke device.
```

## Kontrak chat (C3)

```
Device → POST /api/flow/chat   {message}        (Authorization: Bearer)
Cell   → POST /chat            {message}        (X-RusaAi-Worker)
Backend lokal (RUSAAI_WORKER_URL) menerima {message}, membalas {reply}
Sukses: 200 {reply, epoch} · Gagal: error terstruktur {error, error_code}
```

- `RUSAAI_WORKER_URL` menunjuk backend lokal RusaAi yang sudah berjalan di
  runtime yang sama (mis. `http://127.0.0.1:PORT/chat`). Hanya https atau
  http loopback persis yang diterima.
- Tanpa `RUSAAI_WORKER_URL`, `/chat` membalas **503
  `backend_belum_terkonfigurasi`** — jujur belum terhubung, tidak ada gema
  pesan yang disamarkan jawaban. Status/pairing tetap jalan.
- Error backend diteruskan apa adanya (status + `error_code`), respons tak
  sesuai kontrak `{reply}` menjadi 502. Timeout backend
  `RUSAAI_WORKER_TIMEOUT` (default 60 dtk), proxy control plane 120 dtk.

## SSE dan token (C7)

Jalur utama: header `Authorization` (klien non-browser) atau **tiket
sekali pakai 60 detik** dari `POST /api/flow/events-ticket`
(`GET /api/flow/events?ticket=...`, dipakai `device.html` — EventSource
tidak bisa header). Query `?token=<token perangkat>` hanya fallback
kompatibilitas klien lama/APK: hanya diterima di path events, pemakaiannya
dihitung di `/health` (`sse_query_token_fallback_terpakai`, jumlah saja).
**NOT VERIFIED**: apakah APK yang terpasang sudah memakai tiket/header —
perlu cek APK; selama fallback terhitung >0 di health live, APK lama masih
mengirim token penuh di URL dan sebaiknya diperbarui ke tiket.

## Batas jujur (tidak bisa dilanggar)

1. **Pairing RusaAi tidak menggantikan login Google Colab.** Colab hanya
   menerima akun Google pemiliknya; login Google sekali oleh Anda, sesudah
   itu device tidak menyentuh Google sama sekali.
2. **Colab gratis tidak punya API resmi menyalakan runtime diam-diam.**
   Runtime mati → heartbeat berhenti → "Mode Flow tidur" + tombol
   **Bangunkan** membuka notebook; satu ketuk Run menghidupkannya lagi.
   Otomasi login Google / menyamarkan bot tidak dipakai.
3. Control plane ditaruh di tempat selalu-hidup (SnapDeploy Free saat ini:
   tidur idle ±15 menit, secrets file container hilang saat redeploy).

## Isi paket

| File | Peran |
|---|---|
| `control_plane.py` | Server selalu-hidup: pairing, tiket SSE, status real-time, proxy chat, wake, reset ikatan |
| `colab_cell.py` | Isi cell Colab: backend `/chat` berkontrak, tunnel, register + heartbeat |
| `RusaAi_Mode_Flow.ipynb` | Notebook satu cell, output terlipat |
| `device.html` | Tampilan device: pairing → status real-time (tiket SSE) → chat |
| `test_flow.py` | E2E lokal: pairing, SSE tiket/header/fallback, chat backend nyata, error jujur |
| `test_flow_v2.py` | Pairing/reset/persistensi hash env/proxy |
| `test_flow_hardening.py` | Batas payload, validasi fail-closed, health C6, fail-closed secret |
| `smoke_control_plane.py` | Smoke localhost tanpa jaringan eksternal/token nyata |

## Test + smoke (lokal Rp0, tanpa jaringan eksternal)

```bash
cd rusaai-mode-flow-realtime-20261227
python3 test_flow.py            # 13/13 PASS (28 Des 2026)
python3 test_flow_v2.py         # 25/25 PASS
python3 test_flow_hardening.py  # 19/19 PASS
python3 smoke_control_plane.py  # SMOKE PASS, exit non-zero bila gagal
```

Semua SIMULATION lokal (worker/backend server localhost) — bukan bukti
Colab/HP live.

## Pasang

1. **Control plane** (SnapDeploy/Serv00/VPS), env dashboard:
   `RUSAAI_WORKER_SECRET` (acak panjang), `RUSAAI_NOTEBOOK_URL`,
   `RUSAAI_DEVICE_TOKEN_SHA256` (hash token perangkat, agar ikatan bertahan
   redeploy), `RUSAAI_RESET_SECRET` (opsional, reset ikatan), `PORT`.
   Jalankan: `python3 control_plane.py` (Dockerfile tersedia).
2. **Colab**: Run `RusaAi_Mode_Flow.ipynb`, masukkan kode pairing 6 digit
   dari device. Opsional Colab Secrets: `RUSAAI_CONTROL_PLANE`,
   `RUSAAI_WORKER_URL` (backend lokal), `RUSAAI_PUBLIC_ENDPOINT` (tunnel
   manual; tanpa itu cloudflared quick tunnel, unduhan binary tidak
   terverifikasi checksum kecuali `RUSAAI_CLOUDFLARED_SHA256` diisi).

## Runbook singkat

- **Restart**: restart proses/container control plane; state online pulih
  dari heartbeat Colab berikutnya (≤15 dtk) tanpa pairing ulang selama env
  dashboard utuh.
- **Secrets hilang saat redeploy (C6)**: file secrets container hilang,
  env dashboard bertahan. Cek `GET /health`: `setup_required`,
  `worker_secret_terpasang`, `device_hash_env_terpasang`,
  `notebook_url_terpasang` (boolean saja, tanpa nilai). Pemulihan persis:
  1. Login dashboard SnapDeploy (langkah user) → env proyek.
  2. Pastikan `RUSAAI_WORKER_SECRET` + `RUSAAI_NOTEBOOK_URL` terpasang;
     bila kosong, isi dari catatan pemilik (jangan lewat chat).
  3. Pasang `RUSAAI_DEVICE_TOKEN_SHA256` = hash SHA-256 token perangkat
     yang tersimpan di HP (hash saja) agar device lama tetap terikat;
     tanpa ini device harus pairing ulang sesudah reset ikatan.
  4. Redeploy/restart, lalu cek `/health`: `setup_required=false`.
  5. Di Colab Run cell + kode pairing baru dari device; cek status ONLINE.
  Bila env dashboard tidak bisa diisi, endpoint `/setup/env` satu-kali
  (token setup pemilik) menerima `RUSAAI_WORKER_SECRET` +
  `RUSAAI_NOTEBOOK_URL`, lalu mati permanen — tetapi hasilnya di file
  container, hilang lagi pada redeploy berikutnya.
- **Device hilang/ganti**: `POST /api/flow/reset-binding` header
  `X-RusaAi-Reset` (butuh `RUSAAI_RESET_SECRET`), hapus/ubah juga env
  `RUSAAI_DEVICE_TOKEN_SHA256` lalu redeploy, pairing ulang dari HP baru.
- **Rollback**: deploy versi sebelumnya (file `control_plane.py` +
  `device.html` versi lama dari arsip/git pemilik); kontrak pairing/token
  tidak berubah antar 1.9→1.10, tiket SSE aditif, fallback `?token=`
  tetap diterima — rollback tidak memutus device terikat.

## Gerbang jujur (28 Des 2026)

| Gerbang | Status | Bukti / sisa |
|---|---|---|
| C3 chat bukan gema | **PASS lokal** | test_flow 13/13: tanpa backend 503 jujur, jawaban worker diteruskan utuh, error worker jujur. Colab live: **NOT VERIFIED** (butuh user Run Colab + backend lokal nyata + pairing) |
| C6 secrets redeploy | **PASS lokal** (health jujur) / **BLOCKED live** | test_flow_hardening 19/19 termasuk mode setup. Live: redeploy BLOCKED login SnapDeploy user; pemulihan = runbook di atas |
| C7 token SSE query | **PASS lokal** (tiket+header, fallback tercatat) / **NOT VERIFIED APK** | test_flow 13/13. Sisa: buktikan APK memakai tiket/header; pantau `sse_query_token_fallback_terpakai` di health live |
| Mode Flow ONLINE nyata | **BLOCKED** | Butuh user: login SnapDeploy bila redeploy, Run cell Colab, masukkan kode pairing, cek ONLINE di HP |
