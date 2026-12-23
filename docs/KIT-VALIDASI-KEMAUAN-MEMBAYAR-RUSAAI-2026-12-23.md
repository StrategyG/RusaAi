# Kit Validasi Kemauan Membayar — Pilot Lokal RusaAi

Status: kit persiapan, 23 Des 2026. Belum ada calon pengguna dihubungi, belum ada
permintaan pasar terbukti, belum ada penjualan. Kit ini tidak mengklaim apa pun
tentang pasar; ia alat ukur untuk membuktikan atau memalsukan asumsi kemauan
membayar sebelum investasi VPS premium.

## 1. Penawaran pilot (satu halaman, jujur)

**Pilot Lokal RusaAi — 30 hari, terbatas 5 peserta.**

Yang didapat peserta:
- Aplikasi orchestrator AI lokal terpasang di PC peserta (Windows, RAM minimal
  8 GB): chat orchestrator, worker/agent, task engine, jadwal, template,
  proyek chat dengan indeks PDF bersitasi halaman, skill lokal, akses HP via
  Wi-Fi rumah berkode token.
- Pendampingan instalasi jarak jauh 1 sesi (maks 60 menit) + panduan tertulis.
- Jembatan model besar tanpa API: paket konteks teredaksi untuk disalin manual
  ke ChatGPT/Claude/Gemini pilihan peserta, jawaban diimpor kembali bersitasi.
  Akun dan langganan penyedia model adalah milik peserta sendiri.
- Kanal dukungan selama pilot, respons maksimal 1x24 jam hari kerja.
- Pembaruan perbaikan selama masa pilot.

Keterbatasan yang dinyatakan di muka:
- Ini pilot, bukan produk final. Belum production-ready.
- Mode premium VPS (worker berat jalan saat PC mati) BELUM termasuk dan belum
  dijual; baru diuji bila pilot membuktikan permintaan.
- Belum ada aplikasi Android native; HP mengakses lewat browser Wi-Fi lokal.
- Model AI lokal kecil berjalan di PC peserta; kecepatan bergantung mesin.
  Reasoning besar memakai akun penyedia milik peserta secara manual.
- Data proyek tetap di PC peserta; tidak ada server kami yang menyimpan data.

Harga pilot: **Rp149.000 sekali bayar untuk 30 hari.**
Dasar harga: tidak ada biaya server per peserta pada pilot lokal; harga menutup
waktu instalasi + pendampingan + dukungan 30 hari dan menyaring keseriusan
(pilot gratis tidak membuktikan kemauan membayar). Sebagai pembanding kasar,
langganan asisten AI cloud umumnya di kisaran ratusan ribu rupiah per bulan;
pilot ini sekali bayar, data tetap lokal, kode berlisensi Apache-2.0.

Syarat berhenti dan pengembalian:
- Bila workflow inti (pasang, chat, satu tugas worker selesai, indeks satu PDF
  dan sitasi halaman tampil) tidak berjalan di PC peserta yang memenuhi syarat
  minimum setelah pendampingan, peserta boleh berhenti dan uang kembali penuh.
- Peserta boleh berhenti kapan saja; aplikasi dan data tetap di PC peserta
  (kode Apache-2.0), dukungan pilot berakhir.
- Pilot dihentikan sepihak oleh penyelenggara bila ditemukan kehilangan data,
  akses tidak sah, atau worker bertindak di luar izin; peserta diberi tahu dan
  sisa masa pilot dikembalikan proporsional.

## 2. Naskah wawancara calon pengguna (5–8 orang, 20 menit)

Sasaran: orang dengan pekerjaan dokumen/tugas berulang nyata (UMKM, kreator,
freelancer, staf admin) yang memakai PC Windows RAM ≥8 GB. Bukan teman yang
sekadar memuji; cari yang punya masalah minggu ini.

Pembuka (2 menit):
- "Saya sedang menguji apakah alat orchestrator AI lokal ini layak dijual.
  Saya tidak menjual apa pun di wawancara ini; saya butuh cerita pekerjaan
  Anda yang sebenarnya, termasuk bila alat ini tidak cocok."

Gali masalah (8 menit):
1. Pekerjaan berulang apa yang paling menyita waktu minggu ini? Contoh terakhirnya?
2. Dokumen/PDF apa yang sering Anda cari isinya? Bagaimana cara mencarinya sekarang, berapa lama?
3. Tugas apa yang Anda delegasikan ke AI sekarang? Di mana hasilnya mengecewakan atau merepotkan?
4. Apa yang membuat Anda tidak nyaman memakai AI cloud untuk pekerjaan itu? (data, biaya, internet)
5. Pernah membayar alat bantu kerja digital? Apa, berapa, masih dipakai?

Uji reaksi penawaran (6 menit) — bacakan ringkasan penawaran di atas apa adanya,
termasuk keterbatasannya, lalu tanya:
6. Bagian mana yang paling berguna untuk pekerjaan Anda? Bagian mana yang tidak relevan?
7. Apa yang membuat Anda ragu ikut pilot Rp149.000/30 hari?
8. Bila workflow inti terbukti jalan di PC Anda, apa yang masih menghalangi Anda membayar?
9. Fitur premium "tugas tetap jalan di server saat PC mati" — untuk pekerjaan
   Anda itu kebutuhan nyata atau sekadar menarik? Contoh tugasnya?

Penutup komitmen (4 menit) — ukur tindakan, bukan pujian:
10. "Pilot dibuka untuk 5 peserta. Bila saya kirim tautan pembayaran hari ini,
    Anda ikut, menunggu, atau menolak?" Catat jawaban persis.
11. Bila menunggu: "Bukti apa yang Anda butuhkan, dan kapan saya boleh menagih
    keputusan itu?" Catat tanggalnya.
12. "Siapa satu orang lain dengan masalah serupa yang boleh saya wawancarai?"

Aturan pewawancara: jangan membantah keraguan, jangan menjanjikan fitur di luar
penawaran, jangan menurunkan harga di tempat, catat kata-kata peserta apa adanya.

## 3. Lembar catat komitmen

| # | Tanggal | Calon (inisial) | Segmen | Masalah utama (kata peserta) | Reaksi harga | Komitmen | Bukti | Tanggal tindak lanjut |
|---|---------|-----------------|--------|------------------------------|--------------|----------|-------|-----------------------|
| 1 | | | | | | bayar / deposit / janji bertanggal / tolak | | |
| 2 | | | | | | | | |
| 3 | | | | | | | | |
| 4 | | | | | | | | |
| 5 | | | | | | | | |
| 6 | | | | | | | | |
| 7 | | | | | | | | |
| 8 | | | | | | | | |

Definisi komitmen yang dihitung: pembayaran diterima, atau deposit diterima,
atau janji tertulis bertanggal untuk membayar pada tanggal tertentu. "Menarik",
"nanti saya kabari", dan pujian tidak dihitung.

## 4. Ambang keputusan (ditulis sebelum wawancara)

- **≥2 dari 5–8 calon membayar/deposit** pada harga Rp149.000: sinyal awal
  cukup untuk lanjut ke uji VPS premium vertikal satu jalur dan hitung margin
  aktual. Bukan bukti pasar besar.
- **1 membayar:** perpanjang validasi satu putaran lagi (maks 8 wawancara
  tambahan) dengan segmen/penawaran ditinjau; VPS belum dibangun.
- **0 membayar dari 8 wawancara** dengan masalah nyata: hentikan ekspansi VPS,
  tinjau ulang segmen dan penawaran; jangan turunkan harga membabi buta dan
  jangan tambah fitur sebagai jawaban.
- **Pemicu berhenti pilot kapan pun:** kehilangan data, pemulihan backup gagal,
  akses tidak sah, kebocoran antar pengguna, worker bertindak di luar izin.

Catatan: ambang 2 pelanggan adalah usulan uji dari pendapat kedua ChatGPT
23 Des 2026, diadopsi sebagai ambang kerja, bukan hukum pasar.

## 5. Penajaman anti-bias + deposit (24 Des 2026, masukan Gemini Neon)

Ambang keputusan bagian 4 tidak berubah. Penajaman cara mengukur:

- Harga pilot ditawarkan sebagai **deposit refundable** yang menjadi
  kredit terhadap harga penuh pilot; syarat pengembalian sama dengan
  syarat berhenti di bagian 1. Deposit diterima tetap dihitung
  komitmen; janji lisan tetap tidak dihitung.
- **Protokol anti-bias**: jangan memimpin jawaban ("bukankah ini
  berguna?"), jangan membantah penolakan, catat kata penolakan apa
  adanya, dan laporkan jumlah penolakan sejujur jumlah komitmen.
  Pujian, minat, dan "nanti saya kabari" bernilai nol dalam ambang.
- Hanya tiga bukti yang dihitung: pembayaran diterima, deposit
  diterima, janji tertulis bertanggal. Di luar itu bukan sinyal.

## 6. Segmen + eksperimen kelayakan (24 Des 2026, pendapat kedua ChatGPT)

Dokumen: `docs/PENDAPAT-KEDUA-CHATGPT-KELAYAKAN-RUSAAI-2026-12-24.md`.
Vonis: LANJUT BERSYARAT sebagai eksperimen, belum bisnis tervalidasi.
Pilot lokal lanjut bersyarat, OSS Apache-2.0 lanjut terbatas (bukan
moat), Mode Flow TUNDA sampai pilot berbayar membentur batas lokal.

Pembeli pertama: **konsultan teknis / QA / compliance / analis
independen** yang membaca banyak PDF dan wajib menunjukkan bukti.
Yang dijual hasil kerja spesifik: **tabel bukti lintas PDF** (klaim,
dokumen sumber, halaman, dukungan isi) dari dokumen peserta di PC
peserta — bukan orchestrator AI generik. Sasaran wawancara bagian 2
dipersempit ke segmen ini untuk eksperimen pertama; segmen umum
(UMKM/kreator/freelancer) ditunda sampai vertikal ini terbukti/gugur.

Eksperimen 14 hari, 5 penguji segmen sama, ambang ditulis sebelum uji:
cold install mandiri 4/5 <=15 menit; bridge model besar mandiri 4/5;
audit sitasi 100 klaim — dokumen benar 100%, halaman >=98%, dukungan
isi >=95%, klaim penting tanpa bukti 0; pakai ulang 3/5 pada dua hari
berbeda; bayar pilot 2/5.

Aturan uang menajamkan bagian 4-5: **deposit bukan revenue dan bukan
retensi.** Deposit tetap bukti komitmen awal, tetapi sinyal bayar
eksperimen adalah pilot 30 hari berbayar 2/5, dan retensi hanya
terbukti oleh pembayaran perpanjangan yang sadar sesudah pilot.
Klaim penting tanpa bukti >0 pada audit sitasi = berhenti menjual
tabel bukti sampai diperbaiki dan audit diulang (citation laundering).
Local-first bukan privacy-first: paket konteks bridge dikirim manual
ke penyedia pilihan peserta; nyatakan batas itu di penawaran.
