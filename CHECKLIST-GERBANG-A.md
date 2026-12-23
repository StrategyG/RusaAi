# Checklist Gerbang A — RusaAi (paket uji 24 Des 2026)
Basis: 5542d06 | Suite: 278 tes OK (skipped=1) | Pilot lokal, belum production-ready.
Ambang tertulis: docs/AMBANG-UJI-PC-HP.md — jangan diubah sesudah hasil terlihat.

## A1. PC i5 gen 6 / RAM 8 GB nyata
- [ ] Ekstrak paket, klik JALANKAN-APLIKASI.bat (atau: python3 scripts/uji_pc_hp.py --laporan laporan-uji.json)
- [ ] Catat RAM puncak, swap, chat p95, indeks PDF, antrean 6 tugas, restart
- [ ] Dirty-desk: browser 10 tab + aplikasi harian terbuka sebelum uji; soak 2 jam bila memungkinkan
- [ ] Hard-kill tengah tulis/backup 5 siklus, restart, restore utuh
- [ ] Kirim laporan-uji.json + LAPORAN-HASIL-UJI.txt terisi

## A2. HP nyata via LAN
- [ ] python3 -m webapp --lan ; buka URL bertoken dari HP (Wi-Fi sama)
- [ ] Chat, upload/indeks PDF, sitasi halaman, reload, Wi-Fi putus-nyambung
- [ ] Token salah/kedaluwarsa ditolak 401; rotasi token; layar HP mati melewati TTL lalu buka lagi
- [ ] Salin-tempel paket model besar dari browser HP (fallback bila clipboard diblokir HTTP LAN)

## A3. Putaran model besar manual
- [ ] 5 PDF nyata kotor: Bahasa Indonesia, tabel, multi-kolom, 1 file >50 halaman, 1 hasil scan
- [ ] 1 sitasi sengaja salah harus ditolak validasi; catat waktu, langkah manual, koreksi

## A4. Cold install penguji eksternal
- [ ] Orang selain pembuat, hanya paket + panduan, tanpa bantuan lisan
- [ ] Target ≤15 menit sampai 1 jawaban bersitasi terverifikasi; >30 menit = HARD FAIL
- [ ] Catat verbatim setiap titik macet

## Vonis
PASS Gerbang A hanya bila A1–A4 lulus ambang. Sesudah itu Gerbang B (merge main) menunggu persetujuan eksplisit.
Pemicu berhenti: kehilangan data, restore gagal, akses tidak sah, worker di luar izin.

## A5. Eksperimen kelayakan 14 hari (pendapat kedua ChatGPT, 24 Des 2026)
Segmen: 5 penguji konsultan teknis/QA/compliance/analis independen.
Pekerjaan: tabel bukti lintas PDF dari dokumen penguji sendiri.
- [ ] Cold install mandiri 4/5 ≤15 menit tanpa bantuan lisan
- [ ] Bridge model besar mandiri 4/5 satu putaran tanpa didampingi
- [ ] Audit sitasi 100 klaim: dokumen 100%, halaman ≥98%, dukungan isi ≥95%, klaim penting tanpa bukti 0
- [ ] Pakai ulang 3/5 pada dua hari berbeda
- [ ] Bayar pilot 30 hari 2/5 (deposit bukan revenue/retensi; retensi = pembayaran perpanjangan sadar)
Klaim penting tanpa bukti >0 = berhenti menjual tabel bukti sampai audit ulang lulus.
