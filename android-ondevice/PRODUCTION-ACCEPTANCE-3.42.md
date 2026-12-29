# RusaAi 3.42 — gerbang pilot dan rilis

**Belum production-ready; status berdasarkan bukti, bukan skor kosmetik.**

## Tahap yang harus lulus pada APK bertanda tangan untuk pemilik
- [ ] APK/AAB release benar-benar terbangun dengan gerbang asset dan tanda tangan.
- [ ] Sertifikat cocok dengan APK 3.41; upgrade tidak menghapus data lama.
- [ ] Fresh install arm64 Android API 26, 30, 33, 35; cold/warm launch tanpa crash.
- [ ] Layar 320/360/412dp dan landscape, font 1.0–1.5x, IME tidak menutupi composer atau nav; TalkBack + target sentuh.
- [ ] Tema Sistem/Terang/Gelap, profil 6 kebutuhan, badge dan akses Sesuaikan; judul dan status tidak mengklaim kesiapan palsu.
- [ ] Mode pesawat: Qwen bundel bisa dimuat, 10 jawaban berurutan, stop dan timeout, reload setelah background; ukur RAM, suhu, durasi, battery.
- [ ] Chat sementara: ketik draf, putar layar/jeda/restart/masuk-keluar, coba URL/@/perintah CRUD/model JSON; pastikan tidak ada isi atau metadata chat tertinggal, tidak ada tool/network, tidak memakai memori lama; chat normal semula tetap utuh.
- [ ] Cold load: Stop, ganti riwayat, lalu tunggu load; jawaban tidak masuk chat lain. Ulang hanya jawaban terbaru, bukan perintah berdampak.
- [ ] Statistik: log generasi lokal nyata, tidak mencatat sementara, ekspor tanpa isi chat, hapus dan restart.
- [ ] Heartbeat/jadwal: persetujuan, izin notifikasi, Doze, jam tenang, tidak duplikat; label jujur bila sistem membatasi.
- [ ] Koneksi opsional: tidak ada egress tanpa tindakan user, MCP alat nonaktif bawaan, validasi pin, persetujuan untuk tindakan berdampak; uji server sah terpisah.
- [ ] RAG v6: hash manifest independen + shard + loader; benchmark retrieval/abstain aktual; asset model dan RAG bukan dummy.
- [ ] Audit izin/keystore, backup/restore, rollback, laporan crash lokal yang tidak memuat isi chat.
- [ ] Uji ketahanan dan kompatibilitas APK pada prod device 16 KB page size; Play policy dan peninjauan lisensi model.
- [ ] Pengguna menyetujui hasil visual/fungsional dan operator menandatangani rilis.

## Bukti dari Dot saat ini
- Branch dasar: `feat/rusaai-ondevice-3.41-20261229` (2b0fbe8412c3d75f9d0c05175471fb0f71049b9a).
- Baseline: 1641 PASS, 0 FAIL dan 45/45 statistik.
- Kandidat: 1656 PASS, 0 FAIL dan 45/45 statistik.
- JDK 17 SDK Android 35, AAPT2 dan javac sumber Android sukses. Gradle gagal resolve AGP 8.7.3.
- APK pilot manual arm64: 579429384 byte, SHA-256 `6a2b2435c8ba5cc1aa4acf73b7014087d0270dc25377c3e2c988148498703f3a`; zipalign, signature v2/v3, model bundel lulus. Kunci uji; bukan upgrade 3.41.
- CI #1: JVM lulus, SDK runner tidak tersedia; workflow SDK diperbaiki.
- Gate aset: model terverifikasi, manifest RAG resmi tidak ada (exit 1 sesuai harapan).
- Tidak ada perangkat ARM64 terhubung atau keystore rilis pemilik. Tidak ada publikasi production.

Runtime HP, screenshot asli, performa, izin dan alarm **NOT VERIFIED**. Jangan menyebarkan APK bertanda tangan uji sebagai upgrade rilis.
