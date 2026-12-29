# Rancangan Dot — Konfigurasi Berdasarkan Kebutuhan RusaAi (29 Des 2026 17:20–17:22 WIB)

Satu pesan kerja sama dikirim ke Dot di sesi ChatGPT aktif (tanpa login ulang), balasan utuh diterima. Isi berikut ringkasan setia usulan Dot, bukan bukti implementasi/benchmark. Prinsip Dot: pengguna memilih kebutuhan, RusaAi menerjemahkannya menjadi pengaturan teknis; profil tidak mengganti model Qwen2.5-0.5B.

## 1. Enam profil kebutuhan
- **Hemat HP** — RAM/baterai terbatas: Ringan, jawaban Singkat, Ingatan Mati, Ringkas, Emoji Mati, Proaktif/Heartbeat Mati, Noise Nol, saran 0/hari, badge Mati.
- **Teman Sehari-hari** — umum: Seimbang, Sedang, Ingatan Manual, Ramah, Emoji Sedikit, Proaktif Opsional*, Heartbeat Mati*, Noise Rendah, saran 1*/hari, badge Aktif, retensi 30 hari.
- **Teman Belajar** — Mendalam, Rinci, Manual, Sabar, Emoji Sedikit, Proaktif/Heartbeat Mati, Noise Nol, badge Aktif, retensi 90 hari.
- **Asisten Kerja** — Mendalam, Sedang, Manual, Profesional, Emoji Mati, Proaktif Opsional*, Heartbeat Mati*, Noise Rendah, badge Aktif, retensi 30 hari.
- **Fokus Tanpa Gangguan** — Seimbang, Singkat, Manual, Langsung, Emoji Mati, Proaktif/Heartbeat Mati, Noise Nol, badge Mati, retensi 30 hari.
- **Chat Rahasia** — Ringan, Sedang, Ingatan Mati, Netral, Emoji Mati, semua proaktif mati, chat baru Sementara, riwayat tidak disimpan, pencarian nonaktif untuk chat sementara.
Catatan Dot: *proaktif/heartbeat hanya aktif sesudah persetujuan terpisah. Bersama semua profil: Nama RusaAi, avatar rusa lokal, Tema sistem, instruksi khusus kosong, Plugin/MCP nonaktif, Colab tidak tersambung, persetujuan tindakan berdampak selalu wajib. Pindah profil tidak menghapus riwayat/nama/avatar/warna/instruksi.

## 2. Dimensi konfigurasi
Kinerja (Kekuatan, Panjang jawaban, Penyesuaian otomatis, Mode hemat baterai), Personalisasi (Nama maks 32, Avatar, Warna kontras, Emoji Mati/Sedikit/Bebas, Kepribadian, Instruksi khusus maks 1000 dan tidak bisa mengubah keamanan, Tema), Privasi/ingatan (mode chat baru, Ingatan Mati/Manual/Otomatis-setelah-izin, retensi 7/30/90, kapasitas 25–200, pencarian, aksi pesan; chat sementara dilarang masuk riwayat/indeks/ekspor; mematikan ingatan tidak menghapus diam-diam), Proaktif/perhatian (Proaktif, Heartbeat, Noise Nol/Rendah/Sedang, anggaran notifikasi 0–3/hari, jam tenang 22.00–07.00, Badge; proaktif mati = anggaran efektif 0), Status eksternal (Colab/plugin/MCP tidak boleh diaktifkan profil; label dari keadaan nyata). Angka token Dot ditandai sendiri sebagai usulan awal, bukan benchmark — QC Muse: pakai cap nyata 3.39, bukan angka Dot.

## 3. Skema
schemaVersion 1, profileId. Pisahkan UserConfig / EffectiveConfig (sesudah penyesuaian perangkat) / SecurityPolicy (tidak bisa ditimpa). Validasi: enum/tipe/panjang/rentang; tolak JSON rusak, key duplikat, terlalu dalam, file >64 KB, versi lebih baru; migrasi hanya fungsi dikenal; tolak field berbahaya (apiKey, approvalRequired=false, networkEnabled=true, autoToolPermission=all); jangan jalankan teks/URL/script/intent dari konfigurasi; validasi relasi (sementara tidak menulis ingatan); gagal = konfigurasi lama utuh; simpan atomik + satu snapshot terakhir berhasil.

## 4. Wizard (maks 7 pertanyaan awam)
Tujuan, kondisi HP, gaya jawaban, ingin diingat, boleh menawarkan bantuan, gaya bicara, chat baru sementara ya/tidak. Tanpa nama/nomor/lokasi/email. Pemetaan berurutan: sementara Ya → Chat Rahasia; HP lambat/panas → Hemat HP; belajar/menulis → Teman Belajar; pekerjaan → Asisten Kerja; langsung tanpa saran → Fokus Tanpa Gangguan; selain itu Teman Sehari-hari. Privasi prioritas. Hasil: rekomendasi + alasan + tombol Gunakan/Sesuaikan sendiri.

## 5. Rekomendasi perangkat (lokal, tanpa diagnostik ke server)
RAM tersedia + low-memory (bukan RAM total saja); penyimpanan bebas bertingkat; baterai/suhu bertingkat menurunkan kekuatan dan mematikan heartbeat/pekerjaan latar; maks satu retry mode lebih ringan + jeda anti naik-turun. Pemberitahuan jujur dan label "Pilihanmu: Mendalam · Sedang digunakan: Ringan (hemat baterai)".

## 6. Keamanan
Persetujuan tindakan berdampak tidak bisa dinonaktifkan; tidak ada jaringan dari mesin chat lokal; plugin/MCP/Colab tidak jalan hanya karena instruksi/JSON; izin Android tetap; chat sementara tidak jadi ingatan; model tidak menjalankan perintah sistem langsung; instruksi khusus tidak mengubah aturan; kredensial tidak masuk log. Ekspor hanya preferensi (tanpa riwayat/ingatan/token), nama/instruksi bisa dikecualikan; impor wajib validasi + pratinjau, proaktif/akses eksternal tidak otomatis aktif dari impor.

## 7. UX
Pertama buka: sambutan → cek kemampuan HP lokal → wizard → rekomendasi + alasan → pratinjau + persetujuan → terpasang → chat. Ganti profil: tabel Sebelum/Sesudah termasuk perkiraan beban HP tanpa klaim angka palsu; tombol Terapkan, snapshot rollback.

## 8. Kritik Dot
Risiko terbesar: profil terlihat berbeda di UI tetapi perilaku mesin sama. Uji T01–T14: kekuatan mengubah anggaran aktual model sama, RAM/baterai tanpa crash, ukur token pertama/tok-per-dtk/puncak RAM/energi, kualitas 20–30 soal, sementara tidak bocor ke riwayat/indeks/ingatan/ekspor/restart, ingatan manual, instruksi berbahaya tidak melewati gerbang, JSON rusak ditolak konfigurasi lama utuh, ekspor-impor identik tanpa kredensial, notifikasi batas/jam tenang/mati, offline pesawat, rollback/restart, fitur belum tersedia tidak diklaim, uji user awam. Urutan bangun Dot: validator + PolicyGate → profil + pengaturan efektif → wizard → uji perangkat.

## QC Muse atas rancangan
Adopsi: 6 profil, wizard 7, skema+validator+snapshot, ekspor/impor berpratinjau, label Pilihanmu/Sedang digunakan, jam tenang + anggaran notifikasi, gerbang persetujuan terpisah untuk proaktif/heartbeat, profil tidak mengaktifkan MCP/Colab.
Sesuaikan: angka token Dot tidak dipakai (belum benchmark) — pakai cap nyata 3.39; Heartbeat tetap pilihan nyata 3.39 (Mati/1/3/6/12 jam), bukan 30 menit; retensi/kapasitas ingatan diterapkan hanya sejauh mekanisme nyata, sisanya label jujur.
