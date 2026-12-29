# Colab VPS "Permanen" — struktur recovery-first RusaAi

> **Batas jujur, baca dulu:** Colab gratis **tidak bisa** menjadi VPS permanen
> secara sah. Sesi maks ±12 jam, mati saat idle/tab ditutup, dan FAQ resmi
> Colab melarang SSH shell, remote desktop, dan bypass UI notebook (web UI /
> tunnel publik) di runtime gratis tanpa saldo compute unit — runtime bisa
> dihentikan dan akun dibatasi. Folder ini **tidak menjanjikan permanen atau
> uptime**. Yang dibuat permanen adalah **state-nya**: checkpoint 3 generasi
> + restore terverifikasi + heartbeat + supervise, sehingga sesi baru pulih
> cepat ke keadaan terakhir. Permanen sungguhan = VPS x86 / Oracle Always
> Free (lihat Migrasi).

## Arsitektur 3 lapis

| Lapis | Peran | Sifat |
|---|---|---|
| **Rumah** | Backend/control plane RusaAi yang selalu ada (host gratis sah: Oracle Always Free A1, atau layanan tidur-bangun) | Rp0, alamat tetap via tunnel bernama/Tailscale |
| **Meja kerja** | Sesi Colab interaktif untuk pekerjaan GPU/berat | Sementara, bisa mati kapan saja |
| **Loker** | Google Drive: checkpoint 3 generasi + manifest + SHA256 | State permanen, restore terverifikasi |

Prinsip: **recovery-first**. Runtime mati itu normal; yang diuji adalah
seberapa cepat dan utuh state pulih, bukan mencegah kematian sesi. Tidak ada
anti-idle, rotasi akun, atau akal-akalan deteksi di struktur ini.

## Isi folder

- `notebook/Colab_VPS_Permanen_v8.5.ipynb` — notebook meja kerja: mount Drive,
  restore checkpoint terverifikasi, watchdog + snapshot 5 menit, health check
  HTTP nyata, checkpoint manual berpagar. **Default repo: desktop, VS Code,
  SSH, dan tunnel MATI** (risiko kebijakan di atas). Menyalakannya adalah
  pilihan sadar risiko pemilik akun.
- `ketahanan.py` — checkpoint atomik bermanifest (tulis-temp → verifikasi →
  rotasi 3 generasi), restore jatuh ke generasi berikutnya bila SHA rusak,
  heartbeat + deteksi basi, supervise dengan backoff. Stdlib saja.
- `test_ketahanan.py` — uji lokal ketahanan.
- `deploy-host-gratis.sh` — pasang RusaAi sebagai layanan systemd di host
  gratis yang sah (Oracle Always Free / GCP e2-micro), checkpoint saat
  SIGTERM. Jalankan di VM, **bukan** di Colab.
- `config.example.env` — nama variabel saja, tanpa nilai.
- `docs/KEPUTUSAN-RECOVERY-FIRST.md` — keputusan dan alasan ringkas.

## Cara pakai

1. Buka notebook di Colab, **Runtime → Run all**. Drive ter-mount, checkpoint
   terbaru terverifikasi dipulihkan ke workspace lokal.
2. Kerja seperti notebook interaktif biasa. Snapshot otomatis tiap 5 menit;
   kehilangan maks ±5 menit kerja bila runtime mati.
3. Sebelum berhenti, jalankan Cell 7 (checkpoint manual berpagar) untuk
   snapshot terakhir.
4. Runtime mati/terputus = normal. Run All lagi → restore.
5. Kode penting tetap di git (push), bukan hanya di checkpoint.

## Gerbang keamanan

- Password hanya dari **Colab Secret** (`VPS_PASSWORD`) atau generate per
  sesi; tidak disimpan di Drive/script/repo. Secret opsional lain:
  `TAILSCALE_AUTHKEY`. Lihat `config.example.env`.
- Tunnel publik **bukan keamanan**: URL yang bocor = halaman login terbuka,
  kompromi password = akses root + seluruh Drive ter-mount. Jangan ekspos
  layanan tanpa auth; utamakan Tailscale (tunnel publik mati otomatis bila
  Tailscale aktif, fail-closed).
- Jangan commit token, URL tunnel aktif, ID Drive, atau email pribadi ke
  repo ini. `.gitignore` lokal menahan pola umumnya, tetapi pindai sebelum
  push tetap wajib.

## Status bukti per komponen

| Komponen | Status | Bukti |
|---|---|---|
| `ketahanan.py` checkpoint/restore/heartbeat/supervise | PASS lokal | `test_ketahanan.py` 6/6 (28 Des 2026, diulang dari pohon repo) |
| Notebook v8.5 restore checkpoint | PASS runtime nyata | Uji runtime 24–25 Des 2026 (restore terverifikasi, watchdog, health) |
| Notebook versi repo (default layanan MATI, snapshot 5 mnt) | NOT VERIFIED | Belum Run All di runtime segar untuk konfigurasi repo ini |
| `deploy-host-gratis.sh` | NOT VERIFIED | Belum dijalankan di VM nyata (belum ada akun Oracle) |
| Uptime/permanen sesi Colab | FAIL by design | Colab gratis memang tidak permanen; lihat batas jujur di atas |

## Migrasi ke permanen sungguhan

1. **Oracle Always Free A1** (2 OCPU ARM / 12 GB, kartu verifikasi saat
   daftar, home region Singapore): rumah tetap backend + control plane,
   dipasang via `deploy-host-gratis.sh`, alamat tetap Cloudflare Tunnel
   bernama atau Tailscale. Kapasitas A1 sering penuh; coba berkala.
2. **VPS x86 berbayar** bila beban/keandalan menuntut.
3. Colab tetap meja kerja GPU lepas-pasang dengan checkpoint ke Loker —
   bukan fondasi.

Struktur ini masuk repo 29 Des 2026 atas perintah pemilik; merge menunggu
persetujuan eksplisit per PR.
