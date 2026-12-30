# RusaAi VPS A2A Mandiri 1.0 — kompatibel APK 3.56
**Kandidat pilot self-hosted.** Tidak membeli, membuat, atau menyalakan VPS provider. APK 3.56 tidak perlu diubah/diinstal ulang: klien A2A yang sudah ada memakai kontrak yang diuji di sini. Sistem ini bisa ditempatkan di Linux milik sendiri (laptop/VM/VPS) dan bukan VPS Google Colab. Colab gratis tetap hanya interaktif.

## Arsitektur pekerjaan
```
RusaAi APK — Agent lain → pratinjau persis → persetujuan sekali pakai
  HTTPS + Bearer (VPN privat pemilik)
    Caddy → gateway A2A 127.0.0.1:8791
          → planner   127.0.0.1:8792 (validasi dan rencana)
          → worker    127.0.0.1:8793 (jadwal, biaya, durasi)
          → verifier  127.0.0.1:8794 (hitung/cek secara independen)
          → SQLite (status dan artefak terverifikasi)
    APK: GetTask → hasil rencana/QC | CancelTask jika diperlukan
```
Tiga role endpoint melakukan HTTP JSON-RPC `SendMessage` nyata dengan token internal yang berbeda. Role berjalan dalam satu service Linux, bukan tiga model AI/proses VM yang terpisah. Gateway menyediakan subset A2A 1.0 Agent Card, SendMessage, GetTask, CancelTask, ListTasks sesuai [kontrak A2A](https://a2a-protocol.org/latest/specification/agent-card/); belum merupakan sertifikasi/conformance seluruh protokol. Planner/worker/verifier di pilot adalah kode deterministik, bukan LLM otonom. Qwen lokal/Flow yang sudah ada tetap lapisan berpikir terpisah. Tidak ada akses shell, browser, akun, publikasi, file arbitrer, MCP, atau model-directed actions. Tidak ada egress internet dari role/service; tidak ada API berbayar.

### Alur penggunaan di HP
1. Setelah pemilik memasang server dan verifikasi HTTPS/VPN, buka panel **Agent lain / Sambungkan agent**, isi nama “RusaAi VPS A2A”, origin HTTPS milik sendiri dan token perangkat yang dibuat sendiri. Simpan agent, lalu **Cek agent**. Token tidak ditempel ke chat atau URL.
2. Pilih **Kirim tugas** pada agent tersebut. Contoh sintetis:
```text
@proyek {"nama":"Demo toko","tujuan":"Siapkan rancangan proyek","batas":100000,"langkah":[{"nama":"Desain","menit":60,"biaya":50000},{"nama":"Uji","menit":30,"biaya":20000}]}
```
3. Tinjau isi dan tujuan persis pada gerbang APK. Setujui bila benar. Gateway memvalidasi isi, membuat task ID, lalu meneruskan data terstruktur ke planner, worker dan verifier. APK memantau GetTask sampai selesai; hasil berisi rencana urutan, biaya Rp70.000, sisa Rp30.000, estimasi 90 menit, dan QC 2/2, **bukan pekerjaan dunia nyata sudah selesai**. Angka berdasarkan input pengguna, bukan fakta eksternal. Batas 1–12 langkah, rupiah bulat 0–100 miliar per langkah, menit 1–10.080, batas anggaran 0–1 triliun. Overage dilaporkan, tidak mengubah input.
4. Waktu putus: tugas yang selesai tetap ada di SQLite VPS, dengan ID yang sama. GetTask dapat membaca kembali, ListTasks menampilkan maksimal 20 status terbaru; *APK 3.56 belum punya UI pemulihan ID setelah restart*, dan tidak mengirim ulang otomatis. Gunakan klien A2A owner yang memiliki task ID atau daftar status. Jika service restart saat tugas berjalan, state gagal; pemilik meninjau sebelum mengirim tugas baru. Tidak ada klaim checkpoint Drive. Jika butuh melanjutkan pekerjaan eksternal nyata, fitur tersebut masih belum tersedia.

### Keamanan
- Satu tenant/pemilik; autentikasi bearer wajib juga untuk card; role punya token ephemeral masing-masing, tidak bisa dipanggil oleh token HP. Sertifikat TLS valid wajib. Jaringan private authenticated VPN **dan** alamat peer tepat; IP sendiri bukan autentikasi. Jangan expose 8791–8794, database, atau role token.
- Semua input di-allowlist struktur JSON. Konten tidak dieksekusi, konteks tambahan yang ditempel APK diabaikan, unsupported request ditahan (input-required), bukan diperbolehkan menjalankan program. Artefak dibaca sebagai data.
- Satu tugas aktif, 1.000 task ID maksimum; batas tercapai fail-closed, tidak menghapus data diam-diam. MessageId+SHA idempotent, payload berbeda ditolak. Role gagal/timeout atau hasil berbeda → FAILED, tanpa replay. Cancel bersifat kooperatif; terminal tidak diubah. Server pause lewat file PAUSE dan gerbang lokal APK tetap berlaku. Putus koneksi HP/kill switch APK tidak berarti kerja VPS pasti berhenti (perlu respons CancelTask atau pause server).
- SQLite mode 0600 di direktori 0700, state lock satu instance, persistensi hasil dan hash input, **bukan penyimpanan isi percakapan mentah**; nama/tujuan/langkah yang user minta diproses memang muncul dalam artefak dan harus dianggap sensitif. Batas retensi jumlah, bukan waktu. Cadangkan secara aman di disk terenkripsi, tinjau penghapusan dengan persetujuan pemilik. Token tidak dicatat. Jangan membuka DB pada internet. No cloud IAM credential.

## Instalasi pemilik (belum diuji pada VPS provider)
Gunakan Linux dengan Python 3.10+, systemd dan Caddy, domain yang Anda kuasai dan VPN privat. Tidak ada otomatisasi provisioning atau billing; gunakan host yang sudah tersedia. Sebelum install, periksa port 8791–8794 bebas dan source commit direview. Tidak ada dependensi pip. Jalankan sebagai pemilik/admin server, **bukan** sebagai root service.

1. Salin source commit ke `/opt/rusaai` root-owned read-only bagi service. Buat dedicated unprivileged account `rusaai-a2a` (system user tanpa shell). Buat `/etc/rusaai` dimiliki root 0700.
2. Buat token unik di konsol privat server: `python3 -c 'import secrets; print(secrets.token_urlsafe(32))'`. Simpan dalam copy `a2a.env.example` → `/etc/rusaai/a2a.env` mode 0600. Jangan gunakan placeholder. Isi origin HTTPS. Systemd membuat /var/lib/rusaai-a2a 0700. Token yang sama dimasukkan ke kolom kunci agent di HP. Jangan kirim token melalui chat.
3. Install `rusaai-a2a.service` ke /etc/systemd/system, periksa user/path/data/network restrictions dan aktifkan melalui `systemctl daemon-reload`, `systemctl enable --now rusaai-a2a`. Verifikasi `systemctl status rusaai-a2a`, loopback-only listening, dan IPAddressDeny berlaku. Jangan mengaktifkan jika gagal.
4. Gunakan example Caddyfile hanya jika **server standalone**. Jika server sudah memakai Mode Flow 1.11 Caddy, tambahkan blok matcher/reverse_proxy A2A di dalam route lama **sebelum** fallback respond 404; jangan overwrite Flow atau mengubah gate enrollment. Definisikan RUSAAI_DOMAIN dan RUSAAI_A2A_VPN_IP dalam root-owned Caddy env, systemd EnvironmentFile. Jalankan `caddy validate` pada host, cek TLS resmi/domain sendiri, VPN peer dan ACL firewall. Jangan menghapus proteksi HTTPS/peer demi testing. [Caddy HTTPS docs](https://caddyserver.com/docs/automatic-https).
5. Uji bahwa client non-owner 404, peer owner dengan token salah 401, benar 200 untuk discovery. Kemudian kirim tugas sintetis lewat APK, cek hasil dan log. Uji restart, cancel, pause, ACL, storage, 2-jam soak, physical HP. Hanya setelah itu boleh menyebut live.
6. Pause: admin membuat file /var/lib/rusaai-a2a/PAUSE (jangan hapus DB); tahap berikutnya ditahan. Resume hanya setelah review dengan menghapus file PAUSE. Untuk penghentian total `systemctl stop rusaai-a2a`; menghentikan service tidak menghentikan billing VM. Rotasi token melalui file env dan restart, perbarui kunci HP. Jangan menghapus state tanpa persetujuan.

## QC
```bash
python3 vps-a2a/test_vps_a2a.py
JAVA_HOME=/path/to/jdk17 python3 vps-a2a/test_client.py
```
Tes 41/41 PASS loopback, termasuk HTTP tiga role, verifier anti-tamper, idempotensi lintas restart, terputus, pause/cancel, batas, dan auth. Tes Java 10/10 PASS menggunakan **Logic asli APK 3.56** terhadap gateway nyata (bukan fake server); tambahan pemeriksaan memastikan tidak ada task ekstra dari replay/invalid/kill/cross-origin. Ini bukan tes UI APK terpasang, TLS Caddy live, VPN, ataupun real remote VPS. Produksi masih blocked sampai target host dan uji lapangan ada.
