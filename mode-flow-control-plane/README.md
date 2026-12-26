# RusaAi Mode Flow — login Authenticator, Colab di latar belakang, real-time di device

## Alur yang dibangun

```
SEKALI SAJA (pemilik):
  Login Google di Colab → Run 1 cell (RusaAi_Mode_Flow.ipynb)
    → backend RusaAi hidup di Colab + tunnel
    → cell mendaftar ke control plane + heartbeat tiap 15 detik

SETIAP PAKAI (device):
  Buka halaman RusaAi → masukkan 6 digit kode Authenticator
    → control plane verifikasi TOTP → token sesi 12 jam
    → status Mode Flow tampil REAL-TIME (SSE): ONLINE / tidur
    → chat diteruskan control plane ke backend Colab
  Proses Colab tidak pernah ditampilkan ke device.
```

## Batas jujur (tidak bisa dilanggar)

1. **Kode Authenticator RusaAi tidak menggantikan login Google Colab.**
   Colab hanya menerima akun Google pemiliknya. Login Google tetap sekali
   oleh Anda; sesudah itu device tidak menyentuh Google sama sekali.
2. **Colab gratis tidak punya API resmi menyalakan runtime diam-diam.**
   Bila runtime mati (idle/batas sesi), heartbeat berhenti → device
   menampilkan "Mode Flow tidur" + tombol **Bangunkan** yang membuka
   notebook; satu ketuk Run dari Anda menghidupkannya lagi. Otomasi login
   Google / menyamarkan bot tidak dipakai (melanggar aturan Google dan
   berisiko akun diblokir).
3. Agar tombol bangunkan makin jarang dibutuhkan, control plane ditaruh di
   tempat yang selalu hidup (Serv00 yang sedang didaftarkan / SnapDeploy /
   VPS Rp0), bukan di Colab.

## Isi paket

| File | Peran |
|---|---|
| `control_plane.py` | Server selalu-hidup: login TOTP, sesi, status SSE real-time, proxy chat, wake |
| `colab_cell.py` | Isi cell Colab: backend + tunnel + register + heartbeat |
| `RusaAi_Mode_Flow.ipynb` | Notebook satu cell, output terlipat (proses tak ditampilkan) |
| `device.html` | Tampilan device: kode Authenticator → status real-time → chat |
| `test_flow.py` | Uji ujung-ke-ujung lokal (worker Colab disimulasikan lokal) |

## Pasang

1. **Control plane** (Serv00/SnapDeploy/VPS), env:
   `RUSAAI_TOTP_SECRET_BASE32` (secret Authenticator RusaAi yang sudah
   terdaftar di aplikasi Authenticator Anda), `RUSAAI_SESSION_SECRET`,
   `RUSAAI_WORKER_SECRET` (buat acak panjang), `RUSAAI_NOTEBOOK_URL`
   (URL notebook ini di Drive Anda), `PORT`.
   Jalankan: `python3 control_plane.py`
2. **Colab Secrets** (ikon kunci di panel kiri Colab):
   `RUSAAI_CONTROL_PLANE` = URL control plane,
   `RUSAAI_WORKER_SECRET` = sama persis dengan di control plane.
   Bila tunnel manual: tambah `RUSAAI_PUBLIC_ENDPOINT`.
   Tanpa tunnel manual, cell memakai `cloudflared` quick tunnel
   (pasang dulu di runtime bila belum ada).
3. Upload `RusaAi_Mode_Flow.ipynb` ke Drive, buka di Colab, Run cell-nya.
4. Di HP buka URL control plane, masukkan kode Authenticator.
   Status berubah ONLINE secara real-time begitu heartbeat pertama masuk.

Backend `/chat` di `colab_cell.py` masih kerangka gema (echo) — sambungkan
ke worker/model RusaAi v11 yang sudah ada di titik bertanda komentar.

## Bukti uji (27 Des 2026, lokal)

`python3 test_flow.py` → **12/12 PASS**: vektor TOTP RFC 6238, kode salah
ditolak, anti-replay, wake saat tidur → open_notebook, register secret
salah ditolak, SSE tidur→online real-time, status+epoch, wake online →
ready, chat terproxy, tanpa token ditolak.

Status: **PASS lokal (SIMULATION worker)**. Belum terbukti: control plane
live di Serv00/SnapDeploy, cell jalan di runtime Colab nyata, tunnel
terbit, login dari HP Anda. Itu langkah pemasangan berikutnya, bukan klaim.
