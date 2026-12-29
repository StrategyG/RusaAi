# RusaAi 3.44 • standar UI terinspirasi Dot

Tujuan: pengalaman chat-first yang konsisten dan rapi, bukan klaim identik
piksel dengan produk pihak lain. Identitas RusaAi dan fitur lokal dipertahankan.
Tidak ada screenshot referensi Dot aktual (terang/gelap, ukuran dan versi aplikasi)
atau screenshot RusaAi 3.44 pada perangkat nyata saat dokumen ini dibuat.
Persentase kemiripan tidak diukur. Skor 100% hanya sah jika **semua** baris
penerimaan yang relevan diuji dengan bukti, bukan dibagi hanya oleh tes lulus.

## Perubahan implementasi
- 13 ikon vektor Android, viewport 24, stroke 1.8, ujung dan sudut bundar;
  warna mengikuti tema, label aksesibilitas, target sentuh minimum 48dp.
- Ripple native untuk tombol primer, tindakan chat, navigasi dan baris pengaturan.
- Header profil tidak menutupi tombol Sesuaikan; status privat lokal diletakkan
  sebelum informasi teknis. Avatar dan identitas tetap RusaAi.
- Bubble 22dp, jarak antarbaris, aksi Salin dan menu ikon konsisten.
- Komposer: input multiline, target kirim 48dp, mikrofon ikon 48dp dan ruang
  lebih luas untuk label kekuatan; nav bawah tersembunyi saat IME API 35.
- Tema native Light/Dark untuk jendela, dialog, picker dan kontrol framework.
- Pengaturan hanya memperlihatkan chevron jika benar-benar dapat dibuka;
  Back dari Sesuaikan kembali ke Chat. Gerbang keamanan tidak diubah.

## Gate penerimaan penuh (100% = 20/20 dengan bukti nyata)

| ID | Kriteria | Bukti |
|---|---|---|
| 01 | RusaAi tetap identitas sendiri, chat sebagai layar awal | screenshot perangkat |
| 02 | Header/tampilan profil konsisten, status lokal/opsional/sementara jujur | screenshot tiap keadaan |
| 03 | Ikon konsisten dan dapat dipahami tanpa font khusus | screenshot + audit |
| 04 | Gelembung, jarak dan hirarki tipografi terbaca | percakapan sintetis panjang/pendek |
| 05 | Salin, edit, menu, regenerasi tersedia sesuai kondisi | tap, hasil nyata |
| 06 | Nav empat tab, selected dan Back benar | smoke aktual |
| 07 | Komposer kosong/nonkosong, stop, multiline benar | smoke + inferensi |
| 08 | Lampiran, konteks, suara, kekuatan tidak overlap | lebar 320/360/412dp |
| 09 | Keyboard tampil tanpa menutup komposer | API 26–35 dan rotasi |
| 10 | Light/Dark/Sistem termasuk dialog dan status bar | screenshot ketiga tema |
| 11 | Ukuran teks 100%, 130%, 200% tak terpotong | matriks font/layar |
| 12 | Target sentuh minimum 48dp dan fokus TalkBack | hierarki + TalkBack |
| 13 | Kontras teks dan status minimum 4.5:1 | palet + screenshot |
| 14 | Chat sementara berbeda jelas dan keluar menghapus draf | smoke aktual |
| 15 | Riwayat, pencarian dan chat baru dapat digunakan | smoke + data sintetis |
| 16 | Sesuaikan dapat diakses, nilai tersimpan nyata | ubah dan restart |
| 17 | Aktivitas dan Ingatan dapat dipahami, status fitur jujur | navigasi + fixture data |
| 18 | Respons UI, loading, error dan pemulihan tidak membeku | model dan soak nyata |
| 19 | Dialog tindakan berdampak dan privasi tidak kehilangan gerbang | uji persetujuan |
| 20 | Perbandingan layar dengan screenshot Dot referensi yang disetujui | audit berdampingan perangkat/versi sama |

**Status initial 20 gate perangkat: belum dinilai**, bukan 20 gagal.
Source contract dan parser fixture adalah bukti terpisah, bukan pengganti gate ini.
Untuk QA, gunakan perangkat/profil kosong terisolasi dengan debug 3.44 versionCode
56. Jalankan dari android-ondevice:
```sh
python3 test/ui-contract344.py
python3 test/device-smoke.py --self-test
python3 test/device-smoke.py --serial SERIAL_UJI --isolated-test-device --out rusaai-ui-344
```
Script tidak menyetel resolusi/tema/font, tidak mengirim pesan, dan tidak
memasang atau menghapus APK. Ulangi pada konfigurasi yang ditetapkan tester.
CI artifact debug source-only tidak mengandung model; gunakan pilot
bermodel untuk uji inferensi. Rilis produksi tetap membutuhkan RAG asli,
signing pemilik dan validasi ARM64 (lihat dossier 3.43).

## Hasil verifikasi 29 Desember 2026
Source final: `7d64ad62ca06601d12c040cad1558ced14e564a6`.
[CI #10](https://github.com/StrategyG/RusaAi/actions/runs/52535893091) completed/success.
- JVM 1687 PASS, 0 FAIL; statistik 45/45; signing gate sintetis 5/5.
- Kontrak UI source 37/37; parser smoke 5/5 fixture.
- Build Android, package validation dan lint lulus. Lint 0 error, 323 warning.
  CI #9 awal menemukan 2 error atribut navigation-bar API 27; diperbaiki
  dengan mempertahankan flag runtime API 26, bukan menekan lint.
- APK pilot dengan model dibuat dari artifact CI #10 (digest ZIP
  `0fc4d0acffe75670c3f5d3be2c3e1b77e1cd27883036e5ec0e8f9bc7a7e37223`),
  menambahkan model resmi dengan hash yang cocok, zipalign 16KB, signing debug
  sementara terisolasi v2/v3. Ukuran APK 576384608 byte,
  SHA-256 `a881fb56fd7187b581202d6438b0b5b368e61a3f89eca7f0ef59e527ef3cf8e3`.
  Tidak kompatibel upgrade APK resmi atau pilot yang ditandatangani key berbeda.
- Uji layar, kemiripan pixel terhadap Dot, inferensi dan upgrade ARM64 nyata
  tetap **belum diuji**. Tidak ada screenshot perangkat atau referensi Dot
  nyata tersedia. Gate visual tidak boleh diklaim 100% lulus.
