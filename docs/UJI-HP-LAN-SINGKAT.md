# Uji HP lewat LAN — sangat singkat
1. PC dan HP sambungkan ke Wi-Fi yang sama (tepercaya).
2. Di PC klik dua kali `JALANKAN-APLIKASI.bat`; pemeriksaan awal tidak boleh FAIL (vonis lengkap menunggu uji penuh + checklist HP, ambang di `docs/AMBANG-UJI-PC-HP.md`).
3. Salin URL baris `HP (Wi-Fi sama): http://...` yang tercetak di jendela PC.
4. Buka URL itu sekali di browser HP; UI RusaAi harus tampil.
5. Kirim chat dari HP 5x, reload halaman, matikan-nyalakan Wi-Fi HP; catat detiknya di formulir (ambang chat 1,5 dtk, reload 5 dtk, pulih 15 dtk).
6. Isi `LAPORAN-HASIL-UJI.txt`, kirim bersama `laporan-uji.json` + tangkapan layar HP.
7. Token LAN kedaluwarsa dalam 4 jam lalu berotasi otomatis: URL baru tercetak di jendela PC, token lama sah 5 menit lagi (grace). Bila HP menjawab 401, buka URL bertoken terbaru dari PC.
8. Jangan kirim URL HP, kata sandi, atau kode akses apa pun; berhenti dengan Ctrl+C di PC.
