# RusaAi On-Device (AI lokal di chipset HP)

> **Cabang uji 3.61 Bisnis RC9.1** · [Perubahan, uji ulang dan batas rilis](RC9.1-VERIFICATION.md).
> Paket terpisah; bukan pembaruan aplikasi utama. Model tidak disimpan di Git.

APK Android arm64 yang menjalankan model bahasa kecil sepenuhnya di HP:
Qwen2.5-0.5B-Instruct q8 (`.task`, 546.660.344 byte, lisensi Apache-2.0)
lewat MediaPipe LLM Inference 0.10.29. Tanpa server, tanpa API key.

- Sejak 3.33 model TERBUNDEL sebagai asset APK (tanpa kompresi);
  pertama jalan disalin ke filesDir dengan progres, diverifikasi
  ukuran + SHA256
  `e608953f169aeb1bd7b9155fec2559825e08453fc209b84eda3a781ed0452fd2`,
  sesudah itu inferensi 100% on-device tanpa unduh (mode pesawat
  tetap jalan). Unduhan Hugging Face lama hanya cadangan bila
  asset gagal.
- UI chat sederhana, menampilkan waktu token pertama, perkiraan tok/dtk,
  dan RAM aplikasi.
- Syarat: Android 8+ (API 26), CPU arm64, ruang kosong ±1,2 GB (APK 550 MB + salinan model), RAM bebas
  disarankan ≥1,5 GB saat model dimuat.

## 3.43 — UI percakapan lebih bersih dan hardening produksi

Status: **kandidat pilot; produksi tetap bergantung aset RAG resmi,
sertifikat rilis 3.41, pengujian HP ARM64 nyata, dan persetujuan pemilik.**

- Chat menjadi layar awal, melanjutkan percakapan aktif. Toolbar judul
  ringkas ada di atas pesan, akses baru/riwayat/sementara dengan target
  48dp. Detail teknis tetap tersedia di Beranda/Komputer dan Profil;
  navigasi Aktivitas tetap ada. Komposer kekuatan lokal lebih ringkas,
  menu tindakan pesan menggantikan deret tombol, sambutan sederhana,
  tema terang/gelap tetap ada. Tidak ada klaim screenshot HP.
- Android 12+ recognition memakai `createOnDeviceSpeechRecognizer`
  hanya jika tersedia; tidak fallback ke cloud. TTS memilih suara
  Indonesia offline yang telah terpasang; blokir network-only voice.
  Izin mikrofon tidak otomatis memulai rekaman, pause/lock/ganti chat
  membatalkan callback suara, dan draf/riwayat sementara tidak boleh
  bocor ke brankas saat auto-lock. Clipboard ditandai sensitif.
- Poll Activity lama dibersihkan saat destroy; background pantauan
  mengikuti opt-in proaktif dan tidak berjalan saat sementara/terkunci.
  URL pantauan HTTPS tanpa kredensial, redirect tidak diikuti, koneksi
  ditutup dan isi dibatasi. Backup cloud/device-transfer dikecualikan.
- Signing production harus sama dengan pin SHA-256 sertifikat APK rilis
  lama: isi `RUSAAI_RELEASE_CERT_SHA256` dari verifikasi APK resmi 3.41,
  serta environment signing sebelumnya. Jangan masukkan private key,
  kata sandi, atau data pribadi ke repo/percakapan. Gerbang synthetic
  key menolak pin salah, alias salah, password salah, pin kosong.
- Packaging build-tools 35.0.0: native library uncompressed, zipalign
  16KB, apksigner verify dalam CI. Model tetap ditandai sebagai model
  Qwen/LiteRT Apache 2.0; lisensi dan atribusi ada di Sesuaikan.
- Audit lint sebelumnya: 341 warnings = 191 SetTextI18n (Bahasa
  Indonesia hardcoded), 93 ApplySharedPref (jangan ubah commit
  persistensi kritis tanpa uji durability), 24 DrawAllocation,
  14 DefaultLocale (diperbaiki dengan Locale.ROOT), dan 19 lainnya.
  Data-extraction rules dan ikon monochrome diperbaiki. ARM64-only
  disengaja; perubahan dependency/model butuh pengujian HP nyata.
  Warning tidak disembunyikan/baseline palsu.

Tes: `bash test/run-jvm.sh`; `bash test/test-signing-gate.sh`;
`gradle :app:assembleDebug :app:lintDebug`. Untuk rilis:
`gradle :app:assembleRelease`, dengan seluruh asset resmi dan
pin sertifikat benar; build harus gagal bila ada ketidakcocokan.

## 3.42 — kandidat pilot pengalaman seperti Dot (29 Des 2026)

**Status: BELUM READY PRODUCTION.** Basis persis branch APK 3.41,
bukan control plane Python pada main. Tidak ada migrasi ke cloud,
perubahan model, atau pengaktifan tool eksternal otomatis.

- Chat: judul terpisah, tombol Baru/Riwayat/Sementara lebar fleksibel,
  akses Sesuaikan di header, tab Aktivitas, kartu status model hanya saat
  memuat/gagal, label chat sementara, insets Android 15, dan ikon rusa
  vektor cadangan yang dapat dibangun dari sumber tanpa gambar biner.
- Privasi: chat sementara tidak melewati router perintah, MCP, cache,
  tool/model action atau Flow; draf normal dipulihkan, draf sementara
  tidak disimpan saat pause/sistem restore, layar diberi FLAG_SECURE,
  dan keyboard diminta tidak belajar dari input sementara.
- Output model tidak boleh mengeksekusi tindakan atau membuat antrean
  persetujuan sendiri. Gunakan perintah eksplisit pengguna melalui
  validator dan kebijakan yang sudah ada. Stop/mengganti percakapan
  membatalkan request yang masih menunggu model, hasil callback lama
  diabaikan; ulang hanya untuk jawaban bebas terakhir yang cocok.
- Asset model yang hilang/rusak tidak memicu unduhan diam-diam.
  Model bundel tetap diverifikasi SHA-256. Trafik HTTP eksternal ditolak;
  loopback yang memang dikonfigurasi tetap diperbolehkan.
- Kekuatan sesi mengikuti kekuatan efektif. Statistik tetap metadata
  lokal, bukan isi chat. Gerbang rilis memeriksa model, pin manifest RAG,
  seluruh shard, loader, dan konfigurasi tanda tangan milik pemilik.
  CI Android: uji JVM, build debug/ lint; tidak menerbitkan rilis.

### Bukti dan gerbang production

| Gerbang | Hasil |
|---|---|
| Baseline 3.41 (JVM) | 1641 PASS, 0 FAIL; statistik 45/45 |
| 3.42 (JVM) | 1656 PASS, 0 FAIL; statistik 45/45 |
| Model publik Qwen | ukuran 546660344 byte dan SHA-256 cocok |
| Java Android 35 + MediaPipe 0.10.29 | kompilasi sumber berhasil via javac 17 dan aapt2 |
| Gradle 8.9 assembleDebug | gagal resolve Android Gradle Plugin 8.7.3 di lingkungan Dot (dua percobaan); CI belum dianggap lulus |
| APK pilot manual | 579429384 byte, SHA-256 `6a2b2435c8ba5cc1aa4acf73b7014087d0270dc25377c3e2c988148498703f3a`, aapt/zipalign/apksigner v2+v3 dan model in-APK valid; tanda tangan uji, debuggable |
| CI #1 | JVM lulus, SDK tidak terpasang pada runner (`sdkmanager: command not found`); workflow diperbaiki memakai arsip SDK resmi berhash |
| Gerbang asset produksi | gagal tertutup: manifest RAG v6 resmi belum tersedia |
| Keystore rilis yang sama dengan 3.41 | belum tersedia; jangan membuat keystore baru untuk upgrade |
| Instalasi, layar 320/360/412dp, keyboard, TalkBack, tema, Qwen offline, reset/pause/kill, alarm, daya/RAM | belum diuji pada Android ARM64 nyata |

Jalankan `bash test/run-jvm.sh` memakai JDK 17. Untuk rilis, masukkan
model dan aset RAG resmi ke `app/src/main/assets/`; set
`RUSAAI_RAG_MANIFEST_SHA256` dari manifest yang disetujui secara independen.
Konfigurasi tanda tangan melalui environment aman
`RUSAAI_KEYSTORE`, `RUSAAI_STORE_PASSWORD`, `RUSAAI_KEY_ALIAS`,
`RUSAAI_KEY_PASSWORD`; jangan salin rahasia ke GitHub/chat.
`gradle :app:assembleRelease` harus berhenti bila salah satu gate gagal.
Uji upgrade dari 3.41 dengan sertifikat sama dan backup yang sah sebelum
publikasi. Jangan menyebut fitur menyerupai Dot yang belum dibuktikan
sebagai aktif: sandbox/cloud computer/remote integrations tetap opt-in
atau belum tersedia; tidak ada layanan 24 jam yang dijanjikan.

## 3.41 — statistik pemakaian lokal, kode Dot di-QC Muse (29 Des 2026)
User memerintahkan Dot (ChatGPT) melakukan coding untuk APK
RusaAi. Dot menulis modul StatistikPemakaian.java +
StatistikPemakaianTest.java dan mengklaim compile+uji 63/63 di
lingkungan cloud-nya (panel komputer Dot sendiri tetap
"Browser is sleeping" sesudah satu klik wake).
Verifikasi independen Muse di mesin ini: klaim Dot TIDAK
cocok. Kode asli Dot GAGAL uji (NPE di ujiPerHari: konstanta
tengah malam 1704153600000 = 2024-01-02, sedangkan ekspektasi
uji 2023-12-31/2024-01-01; konstanta benar 1704067200000).
Sesudah perbaikan 1 baris konstanta itu: SEMUA UJI LULUS
45/45 — jumlah assertion nyata 45, bukan 63. Modul Dot
sendiri (agregasi, median, baterai, retensi, tanggal manual,
JSON, paralel) benar pada uji tersebut.
Perubahan QC Muse dari kode Dot (semua terdokumentasi di
header file): (1) profil "kustom" ditambah — profil aktif
nyata sesudah ubah manual, tanpa itu pencatatan gagal;
sehari dipetakan ke harian di lapisan integrasi; (2) cap
waktu (1970-9999), durasi (<=24 jam), panjang (<=1.000.000)
anti-overflow; (3) validasi offset zona +-24 jam;
(4) eksporJson(zonaOffsetMs) agar perHari memakai hari lokal,
bukan UTC; (5) serialisasi()/dariSerialisasi() persistensi
metadata SP1, baris rusak ditolak per baris tanpa crash.
Integrasi nyata: StatistikPemakaian.java file terpisah di
app/src/main/java/id/rusaai/ondevice/ (kredit Dot di header).
Setiap jawaban chat lokal selesai dicatat: waktu, profil
aktif, kekuatan efektif, panjang jawaban, durasi, baterai
awal/akhir (-1 bila tidak diketahui). Chat sementara TIDAK
dicatat sama sekali; profil rahasia di luar mode sementara
hanya metadata. Persistensi prefs lokal (statistik341),
dimuat saat dibuka, data rusak ditolak aman. Panel Sesuaikan
kartu "Statistik pemakaian lokal": ringkasan per profil
(jumlah, rata-rata durasi, total karakter, penurunan baterai
berlabel selisih persen terukur bukan energi presisi), hari
terakhir maks 7, Salin ringkasan JSON, Hapus statistik
dengan konfirmasi. Tanpa isi chat/prompt/jawaban/nama/
pengenal, tanpa jaringan.
Uji: StatistikPemakaianTest 45/45; LogicTest 1609 -> 1641
PASS 0 FAIL (+32 uji 3.41: pemetaan profil, sementara tidak
dicatat, kabisat 2024/2000, 2100 bukan kabisat, epoch, cap
overflow, round-trip persistensi, data rusak, ekspor offset,
ringkasan panel, hapus). APK versionCode 53, 577.805.431 byte, SHA-256
03bd030d7a198ade686b95b03c9ccbad9db622fab0a15f4099a821db00309863,
sertifikat sama f0dc7039..., apksigner v2/v3 PASS, zipalign
PASS, benchmark RAG337 8/8 + abstain 5/5. NOT VERIFIED:
install/HP nyata, pencatatan generasi Qwen nyata, tampilan
kartu statistik.

## 3.39 — hasil audit UI/UX ChatGPT + Dot diterapkan (29 Des 2026)
Sumber: `~/workspace/chatgpt-uiux-20261229/LAPORAN-UIUX-CHATGPT.md`
(audit 23/24 permukaan; mobile ChatGPT NOT VERIFIED). Adaptasi
RusaAi, bukan jiplak merek. Staging terisolasi
`rusaai-339-staging` dari baseline 3.38.
- A Chat sementara nyata: toggle di bar chat/menu +/Riwayat,
  banner+heading, pesan hanya di memori layar (riwayat, kronik,
  ingatan, rating, draf tidak disimpan; ingatan lama tidak
  dipakai sebagai konteks; perintah @ dan mutasi data ditolak
  di mode ini), tidak muncul di daftar chat, tombol Simpan chat
  menyimpan manual, Keluar kembali normal.
- B Pencarian Riwayat: tab Semua/Chat/Berkas, highlight kata
  kunci, keadaan kosong bersih, tombol Tutup kembali ke Chat
  tanpa membuka hasil (fondasi cariSemua327 sudah ada).
- C Urut chat Terakhir diperbarui (bawaan) vs Urutan manual
  (Naik/Turun), pilihan+urutan tersimpan.
- D Gelembung bercap waktu HH.mm; asisten Salin/Buat ulang/
  👍/👎, user Salin/Edit; Buat ulang hanya chat bebas (perintah
  data/@ tidak diulang agar tindakan tidak ganda); status
  "sedang menjawab…" + Stop membatalkan (Stop sudah ada).
- E Composer: tombol kirim aktif hanya bila ada isi (sebelumnya
  selalu aktif), menu + progressive disclosure.
- F Kekuatan Ringan/Seimbang/Mendalam berlabel kata + mesin
  tertulis sama di semua level (Qwen2.5-0.5B di HP ini; TIDAK
  ada ganti model diam-diam). Beda nyata: cap konteks
  280/560/1120 karakter, ingatan 2/3/6, catatan 1/2/4, cap
  lampiran lokal 500/1000/2000, suhu/topK sesi, instruksi
  kedalaman.
- G Panel Sesuaikan: Nama, Avatar, Warna, Emoji, Kepribadian
  (instruksi sistem nyata), Instruksi khusus, Kekuatan, Tema,
  Proaktif (toggle menggerbangi check-in/saran/heartbeat),
  Heartbeat Mati/1/3/6/12 jam (alarm berkala, cek pemicu
  nyata, anti-ganda per jendela, diam bila tanpa pemicu,
  menghormati Noise/anggaran), Noise Diam/Normal/Aktif
  (putusanPerhatian), Komputer (status tidur/siap jujur +
  Bangunkan lewat alur lama, tidak otomatis), Sandbox
  "Belum tersedia", Plugin/MCP (jumlah server, alat nonaktif
  bawaan), Riwayat browser "Belum tersedia", Memory/Ingatan,
  Aktivitas, Berkas, Pemakaian.
- H Tema Sistem/Terang/Gelap tersimpan+diterapkan; Terang
  memakai token audit Background #FCFCFC, Foreground #0D0D0D.
- I Badge belum dibaca di nav Beranda + judul Aktivitas,
  hilang sesudah kartu dibuka/dismiss.
- J Aktivitas urut Status/Terakhir diperbarui; Berkas kosong:
  "Belum ada berkas — Berkas yang dibuat RusaAi akan tampil
  di sini."
- K Pemakaian kata-kata Mode Lokal vs Mode Sambungan; kuota
  sambungan jujur "tidak diketahui", lokal tanpa kuota server.
Gerbang tetap: pembiayaan 0, tanpa API berbayar, MCP nonaktif
bawaan per alat, L0-L4/taint/egress utuh, privasi lokal.
LogicTest 1486 -> 1540 PASS 0 FAIL (+54 uji 339), benchmark
RAG337 8/8 + abstain 5/5. APK versionCode 51, 577.776.759
byte, SHA-256
2134cfc85be4328ad1f194f6ed0609b49a61f65d0dfb3b4a9082f32cf5c192ed,
sertifikat sama dengan 3.38 (f0dc7039…), zipalign PASS.
Install/HP nyata NOT VERIFIED sampai screenshot user; tema
gelap visual + heartbeat alarm di HP nyata juga NOT VERIFIED.

## 3.40 — konfigurasi berdasarkan kebutuhan user (29 Des 2026)
Hasil kerja bareng Dot (rancangan di
workspace/chatgpt-uiux-20261229/RANCANGAN-DOT-KONFIGURASI-RUSAAI.md)
yang di-QC Muse; QC Muse mengikat. Katalog 6 profil kebutuhan
(Hemat HP, Teman Sehari-hari, Teman Belajar, Asisten Kerja,
Fokus Tanpa Gangguan, Chat Rahasia) memetakan ke pengaturan
nyata 3.39 (Kekuatan cap konteks/ingatan/lampiran, Kepribadian
termasuk Sabar/Profesional/Langsung/Netral, mode Emoji,
Proaktif, Heartbeat Mati/1/3/6/12 jam, Noise, Tema, badge,
chat sementara untuk Chat Rahasia). Panjang jawaban
Singkat/Sedang/Rinci berefek instruksi + cap karakter chat
lokal 700/1800/4500 yang menghentikan generasi. Ingatan
Mati/Manual/Otomatis berefek nyata pada penyimpanan dan
pemakaian konteks; retensi 0/7/30/90 hari + kapasitas 25-200
hanya menghapus catatan kedaluwarsa/kelebihan tertua, ingatan
mati tidak menghapus ingatan lama. Skema schemaVersion 1 +
validator kuat (JSON rusak/key duplikat/terlalu dalam/>64KB/
versi lebih baru/field berbahaya apiKey/approvalRequired/
networkEnabled/autoToolPermission/MCP dan sejenis ditolak,
field asing ditolak, relasi sementara-ingatan dan
heartbeat-proaktif diperiksa; gagal = konfigurasi lama utuh).
UserConfig/EffectiveConfig/SecurityPolicy terpisah;
SecurityPolicy tidak bisa ditimpa konfigurasi. Profil/wizard/
impor TIDAK mengaktifkan Proaktif, Heartbeat, MCP/Plugin,
atau Komputer/Colab tanpa persetujuan eksplisit terpisah
(tombol "Terapkan + aktifkan usulan"); nilai profil hanya
usulan. Wizard 7 pertanyaan awam, pemetaan berurutan privasi
prioritas, rekomendasi + alasan, ditawarkan saat pertama buka
versi ini (bisa dilewati) dan dari Sesuaikan. Pratinjau ganti
profil Sebelum/Sesudah + beban HP kualitatif, Terapkan/Batal,
snapshot rollback. Ekspor hanya preferensi (tanpa riwayat/
ingatan/token/kredensial, opsi kecualikan nama/instruksi),
impor wajib validasi + pratinjau + persetujuan. Penasihat
perangkat lokal (RAM tersedia/low-memory, ruang bebas,
baterai, suhu bila tersedia; tanpa kirim diagnostik):
kekuatan efektif turun bertingkat saat baterai <=30/<=15%,
memori sempit, ruang <300MB, suhu >=39/42C; heartbeat mati
pada baterai kritis/panas; label "Pilihanmu: X - Sedang
digunakan: Y (alasan)", pemberitahuan sekali per perubahan,
histeresis jeda 10 menit. Ambang konservatif usulan, bukan
benchmark. Jam tenang 22.00-07.00 + anggaran notifikasi
0-3/hari menggerbangi check-in/heartbeat (mendesak di jam
tenang = kartu, bukan gangguan), terhubung Noise. Panel
Sesuaikan menampilkan profil aktif + Kekuatan pilihan vs
efektif. Sandbox/Riwayat browser tetap Belum tersedia.
versionCode 52 / 3.40-ondevice, sertifikat sama. Uji:
LogicTest 1540 -> 1609 PASS (69 baru 3.40: validator, wizard
tiap profil, gerbang persetujuan, ekspor-impor, rollback
pratinjau, jam tenang/anggaran, penasihat perangkat,
retensi, Chat Rahasia tidak tersimpan). NOT VERIFIED:
install/HP nyata, alarm heartbeat dan penasihat perangkat di
perangkat nyata. Staging terisolasi
~/workspace/rusaai-340-staging.

## 3.38 — instal MCP lewat chat (29 Des 2026)
Perintah chat: `@mcp pasang <url https>`, `@mcp tambah
<Nama> <url>`, tempel URL MCP telanjang, `@mcp daftar`,
`@mcp cek <nama>`, `@mcp hapus <nama>`. Pasang/hapus hanya
sesudah kartu konfirmasi dalam chat (nama, host, risiko,
tombol Pasang/Hapus dan Batal sekali pakai); Batal = tidak
terpasang dan server tidak dihubungi. Sesudah Pasang:
handshake initialize -> tools/list, jumlah alat dilaporkan
ke chat, SEMUA alat bawaan NONAKTIF (termasuk readOnlyHint)
sampai user aktifkan per alat di menu MCP; alat baru yang
muncul saat @mcp cek juga dipaksa nonaktif, izin lama hanya
bertahan bila pin skema sama. Gerbang L0/L3/L4, taint/egress,
pinning hash skema 3.35 utuh. Tolak http non-loopback, IP
privat/loopback/metadata (SSRF), URL berkredensial tertanam
dan kunci di chat (tidak digemakan/dicatat); kunci API hanya
kolom aman menu MCP. RAG v6 terbundel utuh. versionCode 50 /
3.38-ondevice, sertifikat sama. Uji: LogicTest 1457 -> 1486
PASS (29 baru 3.38). NOT VERIFIED: install/HP nyata,
handshake MCP live dari HP. Staging terisolasi
~/workspace/rusaai-338-staging.

## 3.37 — RAG v6 manifest terverifikasi di APK (29 Des 2026)
Menu Pengetahuan (RAG) membaca manifest RAG v6 resmi
(format rusaai-rag-v6, version 6.0.0, generation gen-0001
immutable): assets/rag6/ berisi manifest-v6.json + objek
4 korpus (affiliate/disertasi/kode/rusaai) + conflicts +
causal-relations + pmi-dictionary + knowledge-map +
gate0-report. Total 5.881 objek, 223 konflik, 273 relasi
SOURCE_ASSERTS_CAUSALITY causality_verified=0, PMI 4.226
istilah. fts5.db TIDAK dibundel (alasan: retrieval APK
BM25+char 3-4 gram+PMI+stemming Indonesia+sinonim ID-EN
digabung RRF in-memory di atas objek terverifikasi; shard
SQLite 4,6 MB tidak dipakai). Loader fail-closed:
SHA-256+byte_size tiap shard diverifikasi terhadap manifest
SEBELUM dekompresi/parsing; generasi campuran, schema
asing, path traversal, dekompresi berlebih (cap 32 MB +
rasio maks 64) REJECT tanpa hasil parsial; bukti kurang
ABSTAIN needs_evidence. 8 mode PCKB utuh (Comparative
wajib >=2 dokumen, Predictive PROYEKSI_BUKAN_FAKTA,
Critical konflik/keterbatasan wajib), sitasi
korpus/dokumen/halaman, Qwen hanya dari paket bukti,
claim verifier utuh. Drive baca-saja lewat OAuth Google
yang sudah ada: manifest-v6.json diunduh dulu, hash shard
diverifikasi terhadap manifest resmi sebelum cache
filesDir/rag337 ditulis, cap ukuran, HTTPS
googleapis saja; status jujur Belum terhubung Drive
sampai consent user. versionCode 49 / 3.37-ondevice,
sertifikat sama (update tanpa uninstall), Qwen terbundel
utuh. Uji: LogicTest 1423 -> 1457 PASS (34 baru 3.37:
korupsi shard, hash salah, generasi campuran, schema
asing, path traversal, dekompresi berlebih, shard hilang),
benchmark JVM korpus terbundel nyata 8/8 mode ok +
unanswerable abstain 5/5. NOT VERIFIED: install/HP
nyata, login Google+Drive live, jawaban Qwen di HP.
Staging terisolasi ~/workspace/rusaai-337-staging.

## 3.36 — RAG/PCKB di APK (29 Des 2026)
Diskusi user: sambungkan RAG/PCKB v5 ke APK. Menu baru
"Pengetahuan (RAG)": pilih korpus (semua/disertasi/rusaai/
affiliate/kode) + 8 mode navigasi PCKB (Analytical, Comparative
wajib >=2 dokumen, Strategic, Problem-Solving, Research,
Predictive berlabel PROYEKSI_BUKAN_FAKTA, Critical menampilkan
konflik unresolved, Implementation). Pertanyaan -> paket bukti
bersitasi korpus/dokumen/halaman; bukti kurang = needs_evidence
abstain jujur. Indeks terbundel ringkas: assets/rag/
objects.jsonl.gz 1.196.008 B (5.881 objek) + conflicts.json.gz
26.297 B + manifest-v5.json, jalan lokal tanpa internet.
Drive: shard relevan dari RusaAi-Knowledge-1TB/02-Indeks-RAG
lewat OAuth Google baca-saja 3.34, cache filesDir/rag336,
hash SHA-256 dicatat; status Belum terhubung Drive sampai user
consent. Qwen lokal menjawab hanya dari paket bukti; claim
verifier APK menandai angka tanpa bukti + kalimat tanpa sitasi.
Gerbang privasi 3.35 utuh, Qwen terbundel utuh, sertifikat sama.
Uji: LogicTest 1400 -> 1423 PASS (23 baru 3.36), A2aIT 6/6,
korpus nyata terbundel 5.881 objek terparse, unanswerable
abstain. NOT VERIFIED: install/HP nyata, login Google+Drive
live, jawaban Qwen dari bukti di HP. Staging terisolasi
~/workspace/rusaai-336-staging.

## 3.35 — Perbaikan QC P1 + gerbang aliran data (29 Des 2026)
Persetujuan user 29 Des 2026 14:19 WIB atas QC independen
82/100 + kritik Google AI Studio. Perbaikan:
1. P1: alat MCP asing tanpa readOnlyHint=true eksplisit bukan
   baca hanya karena nama (search_and_delete_all,
   get_and_send_email = L3, bawaan nonaktif).
2. Gerbang aliran data (taint/egress): argumen memuat email/
   NIK-kartu 16 digit/telepon/kredensial/konteks Gmail-Drive-
   Calendar/label Privat ke server eksternal wajib pratinjau
   payload persis + persetujuan sekali jalan, walau alat L0;
   L3 pratinjau payload masuk antrean persetujuan Profil.
3. Pinning hash nama+deskripsi+skema+annotation pada
   allowlist; berubah = izin gugur otomatis, dicek ulang dari
   tools/list sesaat sebelum tools/call. Data lama tanpa pin
   wajib izinkan ulang.
4. Anti-SSRF: HTTPS + host publik wajib; IP privat/loopback/
   link-local/metadata/.local ditolak. Loopback hanya mode
   pengembang lokal eksplisit berlabel, kunci tidak dikirim.
   Sisa risiko: nama DNS publik yang resolve ke IP privat
   tidak terlihat dari validasi alamat.
5. P2: antrean L3 EXECUTED hanya sesudah panggilan sukses
   (gagal = FAILED); cek Google memeriksa kode HTTP, error/
   email kosong tidak tampil terhubung; transport SSE-only
   jujur belum didukung (Streamable HTTP, respons SSE dibaca).
6. P3: L4 diperluas send_money/withdraw/charge/
   create_api_key/erase_account.
Uji: LogicTest 1346 -> 1400 PASS 0 FAIL (54 baru), A2aIT 6/6.
NOT VERIFIED: login Google nyata, server MCP live dari HP,
install/update di HP nyata. Staging terisolasi
~/workspace/rusaai-335-staging.

## 3.34 — Dapat terhubung ke Google + MCP (29 Des 2026)
Perintah user 29 Des 2026 14:04 WIB mengubah keputusan 3.23
(MCP dihapus): RusaAi dapat terhubung ke MCP dan akun Google.
Koreksi user 14:08 WIB: bukan terhubung 4000 MCP sekaligus;
sambungan dibuat satu per satu atas persetujuan user.
Di Alat bantu -> "Akun Google & alat luar (MCP)":
1. Google OAuth resmi Authorization Code + PKCE S256 di browser
   user, scope baca-saja pilihan user (profil/email, Drive,
   Gmail, Calendar, YouTube readonly), redirect
   id.rusaai.ondevice://oauth2redirect, state anti-CSRF sekali
   pakai. Tanpa client secret tertanam: Client ID publik diisi
   user sendiri (Google Cloud Console, OAuth client Android
   package id.rusaai.ondevice, SHA-1 sertifikat
   AA:B0:89:08:FF:68:72:FD:C7:68:FA:1A:8C:E1:DD:3B:D5:57:AC).
   Token terenkripsi Android Keystore (+ brankas akun lokal),
   refresh otomatis, cabut satu ketuk (lokal + revoke Google),
   status Belum terhubung sampai user login+consent di HP.
   Cek akun baca-saja: userinfo + Drive/YouTube/Calendar/Gmail
   hitungan sesuai scope yang diberikan.
2. Klien MCP generik Streamable HTTP (respons SSE dibaca):
   initialize -> notifications/initialized -> tools/list ->
   tools/call, sesi Mcp-Session-Id, kunci per server
   terenkripsi Keystore. Katalog/registry manifest JSON
   (impor, cari, kategori, dedupe, validasi HTTPS), kapasitas
   4000+ entri teruji 4000 entri sintetis berlabel uji
   kapasitas (bukan bukti server nyata/terhubung). Seed hanya
   URL terverifikasi disk proyek (preset 3.16): GitHub,
   Hugging Face, MCP BI/Marketing RusaAi, Notion, Canva
   (dua terakhir auth oauth, jujur belum bisa login tahap ini).
   Aktifkan on-demand per server atas ketuk user; allowlist
   per alat (baca bawaan diizinkan sesudah cek, tulis harus
   diizinkan user); gerbang L0 baca jalan, L3 tulis antre
   persetujuan Profil, L4 transaksi/kredensial kendali manusia;
   validasi isian terhadap skema; hasil alat = data; audit
   jenis+tujuan+hasil tanpa token/isi.
Uji: LogicTest 1286 -> 1346 PASS 0 FAIL (60 baru: PKCE/state/
redirect/token/scope, registry+impor+katalog 4000 sintetis,
handshake mock lokal berlabel mock, gerbang tool L0/L3/L4,
allowlist, validasi args, audit), A2aIT 6/6 PASS,
apksigner v2+v3 PASS sertifikat sama f0dc7039...cf1acd
(update tanpa uninstall), zipalign PASS, Qwen terbundel tetap,
APK 576.301.163 byte SHA-256
c3697c31bd5104428ce54a410ceaf60be6a63d407fda5e816c538ce7c6e9e015.
NOT VERIFIED: login Google nyata (butuh Client ID user +
consent di HP), server MCP live pihak ketiga dari HP,
install/update di HP nyata. Staging terisolasi
~/workspace/rusaai-334-staging (pohon utama tidak ditimpa).

## 3.33 — Qwen terbundel di APK (29 Des 2026)
User menyetujui bundel Qwen. Qwen2.5-0.5B q8 .task
546.660.344 byte jadi asset APK tanpa kompresi (method stored,
noCompress task di gradle); pertama jalan disalin ke
filesDir/qwen25-05b-q8.task dengan progres persen, verifikasi
ukuran + SHA-256 sebelum berkas akhir diganti; sesudah itu
lokal penuh tanpa unduh. Jalur unduh lama tetap cadangan bila
asset gagal. APK 576.284.779 byte (±550 MB), SHA-256
39a9b6dd9d8324a96e6217948b3130e0cd7631fc06b5b2de11d3305979bc7d63,
versionCode 45, sertifikat sama 3.32, update tanpa uninstall.
Uji: LogicTest 1266 -> 1286 PASS 0 FAIL (20 baru: sumber
model asset/unduh/sudah-ada, persen salin, salin+hash+isi
identik, status bundel jujur), A2aIT 6/6 PASS, asset di APK
ukuran cocok + hash ekstrak cocok, apksigner v2+v3 PASS,
zipalign PASS. Install HP file besar NOT VERIFIED.

## 3.32 — Personal Agent: L0-L4, kendali, registry, modul (29 Des 2026)
Celah rancangan Personal AI Agent Platform + dokumen kedua
diterapkan sejauh cocok keputusan user: MCP tetap tidak ada di APK,
tanpa server 24 jam, fokus APK+Colab, privasi lokal, akun
terenkripsi. Tanpa biaya/API/deploy/push/merge/publish.
1. Tingkat kewenangan L0-L4 Policy Engine deterministik terpisah
   model: L0 baca/L1 draf otomatis, L2 lokal dalam izin, L3
   kirim/publish/ubah eksternal wajib persetujuan, L4 transaksi/
   kredensial/kritis kendali manusia penuh, level asing gagal
   tertutup. Level tampil di antrean persetujuan + pusat hasil.
2. Kendali agen di Beranda + Profil: Pause Agent (eksekusi baru
   berhenti, jadwal/antrean utuh), Kill Switch (tugas berjalan/
   mengantre berhenti, data utuh), Stop Task per tugas di Task
   Registry, Cabut akses Colab + agent luar. Lanjut hanya
   tindakan user.
3. Metadata memori lengkap: sumber, waktu, status bukti
   Terkonfirmasi/Dugaan/Belum terverifikasi, keyakinan, proyek,
   hak akses, masa simpan; dugaan tidak dipakai recall/saran
   sebagai fakta; filter per proyek tidak tercampur.
4. Task Registry beridentitas tetap (Kerja): tujuan, rencana +
   label peran multi-agent, progres, bukti, level; dedupe ID,
   lanjut sesudah restart tanpa ganda; dashboard Tugas/
   Persetujuan hitungan nyata.
5. Panel Profil: 12 modul status jujur (MCP Integration = Tidak
   ada keputusan user, Computer Agent = Sebagian Colab), peta
   navigasi 9 menu (Integrations Tidak ada, Computer Colab
   sebagian, Control Center = persetujuan+izin+kill switch),
   peran multi-agent Research/Planning/Coding/Data/Finance/
   Evaluator sebagai label worker deterministik, Trust Engine
   (bukti+keyakinan+verifikasi hitung+risiko dari data nyata),
   standar QC 10 uji status bukti.
Uji: LogicTest 1206 -> 1266 PASS 0 FAIL (60 baru), A2aIT 6/6 PASS.
HP nyata NOT VERIFIED.

## 3.31 — @chatgpt handoff manual + rubrik audit privasi (29 Des 2026)
Rancangan Local Qwen + MCP + ChatGPT diterapkan sejauh cocok
keputusan user: MCP tetap dihapus dari APK (3.23, tidak dihidupkan),
tanpa server 24 jam, fokus Colab, privasi lokal, akun terenkripsi
3.30 utuh. Tanpa API/biaya/deploy/push/merge/publish, tanpa
automation cookie/sesi ChatGPT, kredensial ChatGPT tidak disimpan.
1. `@chatgpt <pertanyaan>` di Chat menyiapkan prompt tersaring:
   klasifikasi Umum/Internal/Rahasia/Terlarang (Privat = Rahasia),
   Terlarang (kata sandi/token/kunci/nomor identitas) disaring,
   Rahasia (email/nomor/nominal) disamarkan sesudah persetujuan,
   pratinjau persis, tombol Salin prompt + Buka ChatGPT — user
   menempel sendiri. Audit hanya jenis+tujuan+hash.
2. Profil → Pusat privasi → Tempel jawaban ChatGPT: jawaban masuk
   DATA sumber eksternal ke antrean persetujuan; disetujui baru
   masuk ingatan Privat berlabel sumber; tidak dieksekusi.
3. Rubrik audit privasi 100 di Pusat privasi, skor hanya bukti uji
   tercatat; domain MCP tidak berlaku, penyebut 80 (akun dibuat
   64/80 = 80,0%; belum akun 56/80 = 70,0%). Panel arsitektur dua
   jalur: RusaAi utama + @chatgpt manual (Ada); ChatGPT tuan rumah
   MCP (Belum tersedia, tidak dijanjikan).
Uji: LogicTest 1206/1206 PASS, A2aIT 6/6 PASS. HP nyata NOT VERIFIED.

## 3.30 — Brankas akun lokal terenkripsi (29 Des 2026)
Akun lokal hanya di HP ini: tanpa server, tanpa email wajib,
Rp0, tanpa MCP, tanpa deploy/push/merge/publish. Semua fitur +
avatar rusa gambar user + privasi Colab 3.29 utuh. Akun dibuat
user sendiri di Lainnya → Akun lokal & enkripsi (kartu di Pusat
privasi Profil); sebelum akun dibuat perilaku lama persis dan
status jujur "belum terenkripsi".
1. Kata sandi tidak disimpan: PBKDF2-HMAC-SHA256 600.000 iterasi
   + garam acak 32 byte menurunkan kunci pembungkus; kunci data
   (DEK) acak 32 byte dibungkus AES-256-GCM oleh kunci turunan
   itu, lalu slot bungkus dibungkus lagi Android Keystore.
   Kata sandi min. 8 karakter atau PIN angka min. 6 digit tidak
   berurutan/sama; sandi umum ditolak.
2. Data sensitif terenkripsi AES-256-GCM per kelompok kunci
   SharedPreferences (ingatan, catatan, transaksi/kasir,
   produk, keranjang, aturan, kontrak izin, anggaran perhatian,
   percakapan/riwayat, pustaka hasil, worker/room/antrean,
   kronik, audit kiriman, cache hasil, proyek, riset, saran,
   umpan balik, checkpoint, token persetujuan, draf chat,
   daftar agent + kunci agent a2a_token_*, salinan karantina
   *_korup_*, check-in kartu), nonce acak unik per catatan,
   AAD nama kunci, tag 128 bit: ciphertext diutak-atik/ditukar
   antar kunci ditolak dan tidak ditimpa. Kunci sambungan Flow
   (device_token/pair_code) dibungkus DEK di atas Keystore lama.
   TIDAK terenkripsi (jujur): jadwal/judul pengingat + antrean/
   log jadwal + jam check-in (alarm harus berbunyi saat
   terkunci), profil asisten (nama/handle/avatar), status
   server, metadata akun (nama/handle/waktu/gagal). Migrasi
   data 3.29 saat akun dibuat/dibuka: verifikasi baca-balik per
   kelompok sebelum teks polos diganti, idempoten, gagal =
   teks polos dipertahankan. Saat terkunci tulisan sensitif
   ditahan agar tidak menimpa ciphertext.
3. Layar kunci saat app dibuka dan sesudah jeda pilihan user
   (segera/1/5/15/30 menit/tidak otomatis; bawaan 5 menit),
   kunci otomatis saat diam melewati jeda, tombol Kunci
   sekarang, FLAG_SECURE di layar kunci. Percobaan salah:
   3 pertama bebas, lalu jeda tunggu 30 dtk naik bertahap
   sampai 30 menit; gagal + terakhir dibuka tercatat.
   Biometrik framework Android API 28+ (USE_BIOMETRIC, tanpa
   dependensi baru) sebagai pembuka tambahan opt-in: kunci
   Keystore wajib autentikasi biometrik kuat tiap pakai dan
   gugur bila biometrik baru didaftarkan; kata sandi tetap
   jalan. Belum tersedia/belum diatur = label jujur belum aktif.
4. Kode pemulihan 160 bit (8 kelompok x 4) sekali tampil,
   wajib centang sudah disimpan; sekali pakai — sesudah dipakai
   kode lama mati, user membuat kata sandi baru + kode baru.
   Tanpa kata sandi dan tanpa kode data tidak bisa dibuka,
   dijelaskan bahasa awam sebelum akun dibuat; tanpa pintu
   belakang/reset server. Ganti kata sandi membungkus ulang
   DEK saja, data tidak dienkripsi ulang.
5. Pusat privasi: kartu Akun lokal & enkripsi menampilkan
   status akun, cakupan + hitungan kelompok terenkripsi,
   terkunci/terbuka, jeda kunci, terakhir dibuka, percobaan
   gagal, status kode pemulihan + biometrik, peringatan data
   rusak. Ekspor/ZIP tetap gerbang privasi lama.
Bukti: LogicTest 1124 -> 1176 PASS 0 FAIL (52 baru: validasi/
kekuatan sandi, meta tanpa sandi/kode/DEK polos, garam beda,
sandi salah ditolak/benar membuka, canary+nominal tidak di
ciphertext/file mentah migrasi/ekspor, nonce unik, utak-atik/
tukar kunci/kunci lain ditolak, migrasi utuh+idempoten+hitung,
jeda percobaan naik+catat, kunci otomatis jeda, ganti sandi
data utuh, pemulihan sekali pakai+kode baru+atur sandi,
ringkasan Pusat privasi), A2aIT 6 PASS 0 FAIL, string brankas
terbukti di classes.dex APK.
APK `RusaAi-OnDevice-3.30.apk` versionCode 42, 29.603.852 byte,
SHA-256 `5a7c35aba6112ebf46395c129bae72fc3b701a6f4468200b7ef7dfa815b942b1`,
apksigner v2+v3 PASS, zipalign PASS, sertifikat sama persis 3.29
(SHA-256 f0dc7039…cf1acd) — update tanpa uninstall, data utuh.
NOT VERIFIED HP nyata: buat akun/layar kunci/biometrik/migrasi
data nyata di HP user sampai user memasang dan mencoba;
biometrik bergantung perangkat + pendaftaran sidik jari/wajah.

## 3.29 — Avatar gambar rusa bawaan (29 Des 2026)
Gambar user (rusa cokelat 3D lucu latar biru, gelembung "Hai!")
jadi avatar bawaan di semua tempat avatar tampil. Tanpa MCP,
tanpa server 24 jam, Rp0, tanpa deploy/push/merge/publish.
Semua fitur + privasi 3.28 utuh.
1. Dua crop dari gambar yang sama, mask lingkaran fokus wajah,
   latar biru di dalam lingkaran: avatar >=72dp (Beranda 84dp,
   pratinjau Profil 140dp) memakai crop besar bergelembung
   "Hai!" (`avatar_rusa_besar.jpg` 512px, 25.665 byte); avatar
   kecil (header 44dp, gelembung Chat + kartu pekerjaan/hasil
   36dp) memakai crop wajah tanpa gelembung agar wajah terbaca
   (`avatar_rusa_kecil.jpg` 256px, 12.445 byte; gelembung
   dibersihkan dengan gradasi biru latar yang sama). Satu jalur
   `buatAvatar` untuk header/Beranda/Chat/Profil/kartu, jadi
   pilihan tercermin sama di semua layar; aset gagal dimuat
   jatuh ke vektor (tidak pernah kosong). Napas ringan tetap
   bila animasi hidup, diam persis bila mati.
2. Editor Profil tetap: grup pertama "Sumber avatar" —
   "Gambar rusa (bawaan)" (utama) atau "Karakter vektor" lama
   (bentuk/warna/mata/kacamata/aksesori/pendamping di bawahnya
   tetap bisa diatur dan ikut tersimpan). Pilihan persisten di
   `profil_asisten` (`sumber_avatar`), tersimpan otomatis,
   reset kembali ke gambar bawaan. Keputusan migrasi update
   dari 3.28: sumber tersimpan selalu dihormati; profil lama
   tanpa sumber yang pilihan vektornya kustom (satu saja beda
   dari bawaan lama) dihormati sebagai vektor; profil
   kosong/nama+warna saja/semua bawaan lama menjadi gambar
   bawaan baru. Data lain (nama/handle/perilaku) utuh.
3. Ikon launcher wajah rusa yang sama: adaptive icon
   foreground 432px (cakram wajah di zona aman di atas gradasi
   biru, background `#2E7CF6`), mipmap legacy 48-192px crop
   wajah; ikon pintasan + notifikasi mengikuti `ic_launcher`.
   Widget status kini menampilkan avatar lingkaran 48dp
   (`avatar_rusa_lingkaran.png` 192px). Widget/launcher =
   tanda merek gambar apa pun pilihan vektor di dalam app.
Bukti: LogicTest 1094 -> 1124 PASS 0 FAIL (30 baru: bawaan
gambar, migrasi kosong/nama+warna/bawaan-lama vs vektor kustom
dihormati, pilihan persisten dua arah, aset per ukuran
36/44/71/72/84/140dp, tanda sama semua layar + widget/launcher,
reset, simpan lengkap sumber+handle+perilaku utuh), A2aIT
6 PASS 0 FAIL, aset terbukti di APK (`unzip -l`:
res/drawable-nodpi-v4/avatar_rusa_besar.jpg 25.665,
avatar_rusa_kecil.jpg 12.445, avatar_rusa_lingkaran.png
43.638, ic_launcher_foreground.png 68.565) + string editor di
classes.dex, pratinjau crop dari aset terpaket diperiksa visual.
APK `RusaAi-OnDevice-3.29.apk` versionCode 41, 29.583.372 byte,
SHA-256 `498ae832a2228c890a247c0ca5bdd7e24646640f50e9c295192a61e99be688be`,
apksigner v2+v3 PASS, zipalign PASS, sertifikat sama persis 3.28
(SHA-256 f0dc7039…cf1acd) — update tanpa uninstall, data utuh.
NOT VERIFIED HP nyata: tampilan avatar/ikon/widget sesudah
update sampai screenshot baru user.

## 3.28 — Perbaikan visual screenshot HP nyata + status presisi (29 Des 2026)
Acuan screenshot HP nyata user + diskusi Dots. Tanpa MCP (tetap
dihapus sejak 3.23), tanpa server 24 jam, Rp0, tanpa
deploy/push/merge/publish. Semua fitur + privasi 3.27 utuh (label
Privat, gerbang kiriman pratinjau+persetujuan, izin-kontrak,
avatar, dashboard, paket ZIP, QC sertifikat).
1. Komposer tidak terpotong: disusun ulang baris input (isian
   fleksibel + tombol kirim bulat 48dp utuh di dalam batas) +
   baris kontrol ringkas (+ lampiran/tindakan 48dp, @ konteks
   48dp, Mode fleksibel menyusut dengan titik-titik, Suara 80dp).
   Token Logic teruji hitung: layar sempit 360dp -> ruang dalam
   312dp (margin 12+12, padding 12+12), baris kontrol total
   312dp (tetap 188 + Mode maks 124); di 320dp Mode menyusut ke
   84dp (>= minimum 72) dan kirim tetap utuh. Label jelas:
   + Lampiran/tindakan, @ Konteks, Mode: Di HP ini/Sambungan,
   Suara dengan indikator "● Suara" + bilah mendengarkan saat aktif.
2. Header rapi: baris nama/handle selebar layar tanpa chip
   menimpa, di bawahnya tiga indikator terpisah dari data nyata —
   Lokal Siap/belum siap/menyiapkan, Colab Siap/Tidur/menyambung/
   belum tersambung (Tidur hanya dari catatan tidur nyata),
   Pekerjaan N aktif — warna per kondisi (siap hijau, proses
   kuning, perhatian merah, tidur/netral redup; kontras >=4,5
   diuji), lebar chip sebanding panjang label, jumlahnya persis
   lebar dalam header. Ketuk indikator membuka layar terkait.
3. Kartu Kondisi saat ini ringkas: Pekerjaan aktif N, Menunggu
   persetujuan N, Jadwal aktif N (+ berikutnya), status Colab
   (+ terakhir tercatat); baris bernilai nol digabung satu baris
   "Tenang — 0 ..." dan baris rapat (min 48dp, padding 4).
   Kelompok dashboard bernilai nol juga digabung satu baris.
4. Status kontekstual nyata mengganti "Sedang menyiapkan di HP
   ini" yang tampil tanpa proses: nama tugas yang berjalan,
   sedang menulis/menyiapkan hanya bila benar berlangsung,
   kegagalan hari ini + langkah berikut, menunggu persetujuan,
   atau siap menerima pekerjaan (dengan keadaan Colab tidur/
   belum tersambung/siap).
5. Kondisi kosong: panduan Mulai cepat di Beranda + kartu
   sambutan Chat — 3 contoh tugas siap pakai (ketuk mengisi
   kotak tulis, kurung [..] diganti sebelum kirim), tombol
   "Sambungkan Colab untuk tugas berat" bahasa awam, penjelasan
   Colab komputer pinjaman sedangkan data harian tetap
   lokal-privat dan kiriman hanya sesudah pratinjau+persetujuan.
6. Subjudul satu baris tiap tab Beranda/Chat/Ingatan/Kerja.
   Tab Kerja jadi pusat pengawasan: Berjalan / Antrean /
   Menunggu persetujuan / Selesai / Gagal dari data nyata (tiap
   pekerjaan tepat satu kelompok, kelompok kosong satu baris
   ringkas), detail + tindakan lama tetap di bawahnya.
Bukti: LogicTest 1016 -> 1094 PASS 0 FAIL (78 baru: hitung lebar
komposer/header 360+320dp, indikator fixture tidur/belum/gagal/
siap + kontras, hitungan aktif/jadwal fixture, kondisi ringkas
nol digabung, status kontekstual, mulai cepat/subjudul, kelompok
Kerja 5 dari fixture tepat-satu, permukaan bebas jargon),
A2aIT 6 PASS 0 FAIL.
APK `RusaAi-OnDevice-3.28.apk` versionCode 40, 29.484.725 byte,
SHA-256 `6792be31325a0bd130bb670009ae568e9aef2dc1736df1d587d8f217918c303d`,
apksigner v2+v3 PASS, zipalign PASS, sertifikat sama persis 3.27
(SHA-256 f0dc7039…cf1acd) — update tanpa uninstall.
NOT VERIFIED HP nyata: tampilan sesudah update (komposer/header/
kartu) sampai screenshot baru user; install, STT/TTS, notifikasi,
pairing Colab, widget/pintasan di launcher.

## 3.27 — UI/UX bersih proporsional + chat + komputer + ZIP + riwayat terpisah (29 Des 2026)
Acuan video review Dots: chat seperti ngobrol ke orang, persona bisa
diganti, preview hasil di chat, komputer agen sedang bekerja, hasil
akhir dikemas ZIP, history terpisah bisa reset dari nol. Tanpa MCP
(tetap dihapus sejak 3.23), tanpa server 24 jam, Rp0. Semua fitur +
privasi 3.26 utuh (Privat bawaan, gerbang keluar pratinjau +
persetujuan sekali pakai + audit hash, izin-kontrak, ingatan
ber-bukti, kasir, jadwal, A2A, avatar bisa diatur, QC Dots tiga
sertifikat).
1. Sistem desain proporsional: token Logic satu sumber — spasi hanya
   4/8/12/16/24 (audit kode: padding/margin 431 nilai semua di skala,
   selain indent gelembung 48), tipografi 24 judul layar / 20 nama /
   17 judul kartu / 16 isi / 15 keterangan, radius kartu=gelembung 16,
   isian 12, komposer 24, pil tombol, target sentuh >=48dp (tombol
   52, baris 48-56), satu aksen gelap + netral hangat, kontras 7
   pasangan teks/latar >=4,5 diuji dari token yang sama dengan UI.
   Hierarki layar judul -> ringkasan -> isi -> satu aksi utama.
   Lainnya berkelompok 4 bagian (16 butir, tanpa hilang/ganda),
   Profil berkelompok 6 bagian (Persona/Komputer/Aturan & privasi/
   Mutu & catatan kiriman/Keputusan, jadwal & aturan/Pekerjaan &
   aktivitas), Beranda/Kerja/Ingatan/Pusat hasil berjudul bagian,
   sapaan besar berulang di tengah Beranda dibuang.
2. Chat seperti iMessage: gelembung user kanan satu aksen, gelembung
   asisten kiri putih + avatar kecil 36dp konsisten, bar percakapan
   (judul aktif + jumlah pesan, tombol Baru/Riwayat >=48dp) +
   indikator sedang bekerja jujur dari status tugas nyata. Hasil
   tersimpan (dokumen/konten/laporan/rapat/diskusi/tugas) tampil
   sebagai pratinjau inline di chat: label kejujuran, ringkasan isi
   nyata, sumber + waktu + jumlah karakter, tombol Buka/Bagikan/
   Paket ZIP.
3. Komputer saya (layar sendiri dari Lainnya/Profil): Sedang bekerja
   dari antrean nyata (urutan, judul, status, langkah), ringkasan
   berjalan/mengantre/menunggu pemeriksaan, Perbarui status, daftar
   komputer (HP ini/Colab/agent/PC lain Belum tersedia) + sambungan
   tambahan. Status catatan terakhir, bukan pemeriksaan karangan.
4. Paket hasil ZIP: centang hasil di Pusat hasil (label Privat
   tampil) atau tombol Paket ZIP di pratinjau chat -> berkas
   00-ringkasan.txt (daftar dokumen + label kejujuran/sumber) +
   satu .txt per hasil (judul, label, sumber, waktu, label privasi,
   bukti, isi). Bawaan data Privat tidak ikut (judul yang ditahan
   pun tidak ditulis, hanya jumlahnya); ikut hanya pilihan eksplisit
   user sesudah peringatan. Gerbang privasi tetap: butir
   boleh-dibagikan yang memuat teks Privat lain ditolak, pratinjau
   isi ZIP persis sebelum Bagikan ZIP (pilihan bagikan Android via
   penyedia berkas lokal app ini, izin baca per kiriman) atau
   Simpan ZIP (pemilih file), token persetujuan sekali pakai terikat
   hash paket + audit hash (bukan isi).
5. Riwayat terpisah: percakapan sendiri-sendiri tersimpan Privat di
   HP ini (maks 50 percakapan x 200 pesan), pesan user + jawaban
   final asisten tercatat, judul dari pesan pertama. Percakapan
   baru/reset konteks dari nol (layar kosong, sesi model segar,
   draf/lampiran dilepas) tanpa menghapus ingatan/kasir/jadwal/
   hasil/percakapan lama. Layar Riwayat: buka/hapus per percakapan
   + cari kata kunci di percakapan/pesan/hasil/kronik. Riwayat lama
   termigrasi jadi "Percakapan sebelumnya", riwayat asli tetap ada.
Bukti: LogicTest 946 -> 1016 PASS 0 FAIL (70 baru: token/kontras/
sentuh, kelompok menu/profil, pratinjau, aktivitas/indikator, ZIP
isi benar + canary Privat tidak bocor di ZIP bawaan/ringkasan +
eksplisit hanya terpilih + gerbang tolak bocor + byte ZIP terbaca
deterministik, percakapan terpisah/reset/cari/migrasi, permukaan
bebas jargon), A2aIT 6 PASS 0 FAIL.
APK `RusaAi-OnDevice-3.27.apk` versionCode 39, 29.476.533 byte,
SHA-256 `d724cd2ffd61b3a469b219e602fe521cd76c54d81a3a6281e90bf2520d03dca1`,
apksigner v2+v3 PASS, zipalign PASS, sertifikat sama persis 3.26
(SHA-256 f0dc7039…cf1acd) — update tanpa uninstall.
NOT VERIFIED HP nyata: install, tampilan/chat/ZIP share sheet di HP,
STT/TTS, notifikasi, pairing Colab, widget/pintasan di launcher.

## 3.26 — Privasi Colab presisi + konsep Dots lokal tuntas (29 Des 2026)
Tanpa server 24 jam, tanpa MCP (tetap dihapus sejak 3.23), Rp0.
1. Privasi: data baru bawaan Privat, data lama belum berlabel dianggap
   Privat (migrasi konservatif; fungsi lokal tetap jalan). Menjadi
   boleh-dibagikan hanya tindakan eksplisit user per butir dengan
   konfirmasi; asisten/alat tidak bisa menurunkan label; hasil turunan
   mewarisi Privat. Gerbang keluar satu jalur untuk Colab/agent/
   bagikan/ekspor: deteksi label, periksa payload, tolak
   Privat/belum-berlabel/campuran, pratinjau persis, token persetujuan
   sekali pakai terikat hash payload, audit kiriman dengan hash
   (bukan isi privat) di Profil, minimisasi konteks relevan.
   Ekspor tanpa data Privat.
2. Agent latar paralel: antrean bahasa bebas FIFO terlihat di Kerja,
   satu eksekusi pada satu waktu, status/batal/hasil, idempotensi,
   kontrak tugas (task_id, parent, peran, izin, label, dependensi,
   kriteria selesai) + DAG (anak menunggu induk; induk gagal = anak
   ditahan jujur), checkpoint persisten + resume tanpa ganda tercatat
   di kronologi. Skema ketat keluaran model {maksud, isi}; keputusan
   QC/eksekusi di kode deterministik.
3. Kanal lokal: chat + notifikasi lokal + Bagikan hasil (share sheet,
   ketuk user) + pintasan Chat/Jadwal + widget status + impor
   teks/transkrip. Email/Slack/iMessage belum tersedia.
4. Riset pantauan hanya-baca: sumber URL/teks pilihan user, delta
   hash saat app dibuka/check-in/Colab bangun, anggaran perhatian,
   isi halaman = data bukan perintah.
5. Komputer saya: HP ini + Colab + agent tersambung (status+waktu,
   kemampuan, antrean per tujuan); kendali PC lain belum tersedia.
   Komputer pendamping hanya menerima paket boleh-dibagikan lewat
   gerbang privasi.
6. Rapat + suara lokal: transkrip dipertahankan, keputusan terhubung
   baris/kutipan sumber; push-to-talk SpeechRecognizer + TTS bawaan,
   indikator mikrofon, transkrip dikonfirmasi user. Panggilan suara
   belum tersedia. STT/TTS HP nyata NOT VERIFIED.
7. Identitas @handle + instruksi perilaku (larangan berpola kontrak
   ditegakkan), jenis memori 5 terpisah + cari riwayat, aturan khusus
   tiga pola per tindakan (kontrak menang), tiga mekanisme terpisah
   + zona waktu, pusat privasi (cabut agent/Colab/mikrofon, audit,
   hapus per butir).
8. QC konsep Dots di Profil: checklist bukti per butir dihitung dari
   tabel status (22 butir: 17 inti + 5 penguat), fase
   privasi→keandalan→agent→interaksi→komputer, tiga sertifikat:
   Core Safety 100,0% PASS (5/5 gerbang kritis), Local Product
   100,0% PASS (18/18 bisa-lokal), Dots Parity Score 64,7%
   (9 ada + 4 sebagian/2 dari 17; 4 butir gugur keputusan user tetap
   Belum tersedia: 24 jam, cloud browser, 4000+ aplikasi, email).
Bukti: LogicTest 946 PASS 0 FAIL, A2aIT 6 PASS 0 FAIL.
APK `RusaAi-OnDevice-3.26.apk` versionCode 38, 29.464.245 byte,
SHA-256 `ed0559b8782c4756eeb48cb4f6dbc7d3498f8c7fc7c0fc8331d9f58d1f71ab7b`,
apksigner v2+v3 PASS, zipalign PASS, sertifikat sama persis 3.25
(SHA-256 f0dc7039…cf1acd) — update tanpa uninstall.
NOT VERIFIED HP nyata: install, STT/TTS, notifikasi, pairing Colab,
fetch riset nyata, widget/pintasan di launcher.

## 3.25 — Tampilan Dots: avatar bisa diatur + dashboard pekerjaan (29 Des 2026)
Atas perintah user: tampilan menyerupai Dots (asisten pribadi ber-avatar
+ nama + ruang percakapan + daftar pekerjaan, minimalis, bukan robot 3D
bergerak). MCP tetap tidak ada (dihapus sejak 3.23, tidak dihidupkan).
1. Avatar karakter di Profil > Avatar asisten: nama, bentuk
   (rusa/titik/bulat/kotak lembut), 10 warna, mata (biasa/bintang/
   senyum), kacamata ada/tidak, aksesori (tanduk/daun/topi/tidak ada),
   hewan pendamping (burung/kucing/tidak ada), animasi halus hidup/mati.
   Digambar vektor ringan di kode (Canvas), tanpa aset 3D/unduhan,
   persisten di profil_asisten (profil lama nama+warna tetap terbaca),
   pratinjau langsung berubah, pilihan tersimpan otomatis, reset ke
   bawaan tersedia. Avatar yang sama tampil di kepala app, Beranda,
   Chat, Profil, kartu pekerjaan/agent/hasil/antrean.
2. Minimalis: maskot rusa besar bergerak di Beranda diganti avatar
   kecil; animasi hanya kedip + napas ringan pada avatar besar dan
   bisa dimatikan di Profil (mati = diam persis, tick berhenti).
   Ruang percakapan bersih, composer pill tetap.
3. Dashboard pekerjaan di Beranda + Kerja: Berjalan/mengantre, Perlu
   keputusan Anda, Terjadwal, Aktivitas sebelumnya + hitungan Pusat
   hasil — semua dari data nyata (tugas, diskusi, antrean persetujuan,
   jadwal + alarm terpicu, kronik), tiap pekerjaan tepat satu kelompok,
   kosong tampil jujur per kelompok, ketuk baris = detail kronologi +
   tombol layar terkait.
4. Status fitur Dots 17 baris tetap jujur; baris "Tampilan bisa diubah"
   diperbarui sesuai avatar baru, suara tetap Belum tersedia.
Fitur lama utuh: kasir, jadwal+check-in+anggaran perhatian, ingatan
ber-bukti+konflik, izin-kontrak, label kejujuran, Pusat hasil, A2A
Sambungkan agent, asisten rapat, buat konten/dokumen, Komputer saya,
panel performa/cache, profil kustom.
Uji: LogicTest 739 -> 777 PASS (38 baru bersih: 576 kombinasi avatar
persisten sesudah reload, tanda sama di 7 layar, pratinjau berubah per
pilihan, reset, animasi mati diam + hidup dalam batas, fixture
dashboard hitungan/urutan/kosong jujur, string permukaan bebas
jargon/MCP). HP nyata NOT VERIFIED.

## 3.24 — Fitur Dots presisi lokal, tanpa server 24 jam (29 Des 2026)
Atas perintah user: semua fitur Dots dibuat presisi/detail sejauh bisa
lokal Rp0; yang mustahil dilabeli "Belum tersedia" jujur di Profil.
1. Asisten rapat (Lainnya > Asisten rapat): tempel transkrip/catatan
   (atau pakai lampiran chat) -> keputusan, tindak lanjut (siapa/kapan
   hanya bila tertulis), pertanyaan terbuka, deterministik tanpa
   karangan. Hasil berlabel Disiapkan + transkrip sumber utuh di Pusat
   hasil; tindak lanjut masuk daftar persetujuan, baru sesudah disetujui
   jadi pengingat jadwal (bila ada jam tertulis) atau tercatat disetujui.
   Tidak ikut rapat langsung, tidak merekam.
2. Buat konten & dokumen: template dokumen/ringkasan, materi pemasaran,
   kerangka presentasi, laporan kasir dari data nyata (produk/harga/
   stok/transaksi/jadwal); isian belum terbukti ditulis [..], draf
   Disiapkan di Pusat hasil, tidak diterbitkan; publish tetap
   persetujuan user + izin-kontrak.
3. Komputer saya (Profil): Di HP ini + Colab status nyata terakhir
   beserta waktunya, kemampuan tiap komputer, pekerjaan mengantre untuk
   agent/Colab, jadwal aktif. Ambil alih = tombol membuka Colab untuk
   dikerjakan sendiri (app tidak mengendalikan layar Colab).
4. Aktivitas presisi (Profil): kronologi waktu/perubahan/langkah
   berikutnya/perlu keputusan dari catatan nyata + antrean + tugas.
5. Agent latar (delegasi) di Profil: tugas/status/hasil/batalkan untuk
   tugas agent lain, tanpa MCP (tetap dihapus sejak 3.23).
6. Kanal: chat app + notifikasi lokal. Suara/panggilan, email khusus,
   Slack, iMessage = Belum tersedia (tanpa mikrofon).
7. Profil > "Fitur seperti Dots — keadaan apa adanya": 17 baris status
   Ada/Ada sebagian/Belum tersedia sesuai kode (24 jam, komputer
   cloud+browser, 4000+ aplikasi, email, suara = Belum tersedia).
Fitur lama utuh: A2A, kasir, jadwal, ingatan ber-bukti+konflik,
izin-kontrak, anggaran perhatian, label kejujuran, Pusat hasil,
cache/panel performa, profil kustom, check-in, status Beranda.
Uji: LogicTest 692 -> 739 PASS (47 baru: fixture transkrip
keputusan/tindak/pertanyaan tepat tanpa karangan, template dari data
nyata, status komputer dari catatan, daftar fitur cocok kode, string
permukaan bebas jargon/MCP). HP nyata NOT VERIFIED.

## 3.23 — MCP dihapus total dari APK (29 Des 2026)
Atas perintah user, seluruh MCP keluar dari APK: menu/preset
"Sambungkan alat" (GitHub/Hugging Face/BI-Marketing/Notion/Canva),
klien MCP umum, daftar server/tool tersimpan, kunci MCP, dan jembatan
MCP<->A2A (UI + server lokal + endpoint /mcp). Server MCP di repo/Colab
TIDAK dihapus — yang dihapus hanya sisi APK. Tetap: alat bantu lokal,
Sambungkan agent (A2A) termasuk Minta agent luar dari Diskusi, kasir,
jadwal, ingatan ber-bukti, izin-kontrak (kirim/hapus/publish),
anggaran perhatian, label kejujuran, Pusat hasil, performa/cache/
panel, profil kustom, check-in. Migrasi update dari 3.22 berjalan
tiap app dibuka (idempoten): mcp_servers/mcp_token/mcp_token_*/
bridge_token/bridge_lan/bridge_tasks dihapus, item antrean mcp-call
dibuang, tanda jembatanAktif pada agent dibuang; data lain utuh.
Kunci brankas Keystore bersama tidak dihapus (masih menjaga kunci
sambungan/agent) — yang dihapus entri kunci MCP-nya. Riwayat hasil
lama jenis "Alat luar" tetap tampil di Pusat hasil sebagai "Hasil
tersimpan". Uji: LogicTest 769 -> 692 PASS (93 uji MCP/jembatan/
preset dihapus, 16 uji migrasi/permukaan 3.23 ditambah); BridgeIT
diganti A2aIT 6 PASS (server agent palsu nyata). HP nyata NOT VERIFIED.

## 3.22 — Performa terukur (29 Des 2026)
1. Cache hasil deterministik: perintah baca yang sama tidak dihitung
ulang selama hash data sumber (produk/transaksi/jadwal/ingatan/aturan/
hari) sama; data berubah = cache otomatis tidak cocok. Batas 50 entri,
hasil dari simpanan berlabel jujur, hapus manual di Profil >
Kecepatan & pemakaian.
2. Konteks ke model terukur: maks 3 kartu ingatan + 2 catatan, tiap
kartu dipotong, total keras 560 karakter/7 baris; ingatan konflik/
usang tidak ikut. Fixture ingatan besar benchmark: 441 -> 321 karakter.
3. Muat-lepas model otomatis: model hanya disiapkan saat pesan bahasa
bebas/pekerjaan model datang, beristirahat sesudah 5 menit idle
(state machine + catatan waktu), pilihan ukuran menurut RAM
(0,5B/1,5B; berkas terpasang tetap 0,5B, 1,5B rekomendasi kelas HP,
tidak diganti diam-diam). Perintah deterministik tidak pernah menunggu
model. Inferensi nyata di HP NOT VERIFIED.
4. Panel performa Profil > Kecepatan & pemakaian (juga Detail teknis
Ringkasan): per fitur rata-rata/terlama, gagal, coba lagi, hit
simpanan, asisten bahasa bebas vs jalan pintas — dari catatan nyata
persisten (cap 500), kosong tampil kosong, bisa direset.
5. Router jalan pintas diperluas pola Indonesia aman (hitung angka,
omzet/penjualan hari ini, daftar produk, hampir habis, agenda, masih
ada berapa, laku/ada yang beli, nominal ribu/juta) tetap lewat
validator+izin-kontrak+antrean; keluaran model JSON sempit
{intent,slot} ditegakkan validator, kunci asing/intent asing ditolak,
lolos pun masuk pipeline, tidak dieksekusi langsung.
Benchmark fixture sama 25 perintah (test/Benchmark.java, hasil
BENCHMARK-3.22.md): tepat 13/25 -> 25/25, panggilan model 11 -> 2,
halu/salah nominal/transaksi ganda 0 -> 0.
LogicTest 769 PASS 0 FAIL (690 lama + 79 baru). HP nyata NOT VERIFIED.

## 3.21 — Status Beranda, label kejujuran, bahasa awam, pusat hasil (29 Des 2026)
1. Kartu "Kondisi saat ini" di Beranda: HP ini siap/menyiapkan/belum siap,
server Colab bangun/sedang tidur/sedang bangun/belum tersambung dari
keadaan terakhir yang tercatat dari respons nyata (dengan waktunya, bukan
klaim pemeriksaan saat ini), pekerjaan menunggu giliran N, perlu
persetujuan Anda N, jadwal berikutnya. Ketuk baris membuka layar terkait;
data kosong tampil jujur.
2. Label kejujuran hasil 4 tingkat di kartu hasil/antrean/Pusat hasil:
Ditemukan, Disiapkan, Dilaksanakan, Terverifikasi. Ditentukan status
sistem + bukti tersimpan, bukan teks model; draf tidak pernah
Dilaksanakan; klaim tanpa bukti diturunkan. Hasil lama dimigrasi
konservatif (Disiapkan/Ditemukan, id stabil, idempoten).
3. Bahasa permukaan awam: "perlu persetujuan Anda", "pekerjaan menunggu
giliran", "server sedang tidur", "ada dua informasi berbeda";
MCP/A2A/JSON-RPC hanya di Detail teknis/protokol. String permukaan
diuji bebas jargon (Logic.jargonPermukaan/bahasaPermukaan).
4. Pusat hasil (Lainnya > Pusat hasil, chip Beranda): draf, dokumen
proyek, hasil alat/agent luar, bukti eksekusi jadwal/antrean dalam satu
layar dengan label + sumber + tanggal, filter per label berjumlah,
detail, hapus per item dengan konfirmasi dan tergerbang kontrak
jangan-hapus. Riwayat pesan tetap di bawahnya.
LogicTest 690 PASS 0 FAIL (621 lama + 69 baru). HP nyata NOT VERIFIED.

## 3.20 — Ingatan ber-bukti, izin-kontrak, anggaran perhatian (28 Des 2026)
1. Ingatan ber-bukti: tiap kartu menyimpan sumber (perintah Anda/chat/
data nyata/koreksi/lama/dugaan), tanggal dibuat + terakhir diverifikasi,
status Aktif/Konflik/Usang, dan riwayat. Ingatan baru yang bertabrakan
(subjek sama, nilai beda) tidak menimpa: keduanya Konflik, tampil di
kartu penyelesaian layar Ingatan, dan tidak dipakai recall/konteks/
saran sampai Anda memilih yang benar (yang lain jadi Usang, riwayat
tetap). Pernyataan eksplisit Anda mengalahkan dugaan RusaAi. Ingatan
lama dimigrasi aman (sumber "lama", tanggal apa adanya, tidak hilang).
2. Izin-kontrak (Profil > Aturan saya): aturan bahasa awam ("pantau
jangan kirim", "boleh draf jangan publish", "jangan hapus", boleh
"selama N hari"/"khusus <nama>") diterjemahkan deterministik jadi
kontrak boleh/dilarang/cakupan/kedaluwarsa yang terlihat sebelum
ditegakkan. Ditegakkan di MCP tools/call, A2A kirim tugas, jembatan
MCP↔A2A, antrean persetujuan (item terlarang tetap antre, tidak
dijalankan), dan hapus. Cabut kapan saja, langsung berlaku;
kedaluwarsa tidak menegakkan. Aturan tidak dikenal gagal tertutup.
3. Anggaran perhatian (Jadwal > Check-in): jatah gangguan mendesak
per hari (bawaan 3, bisa diatur 0-10) + jam tenang (bawaan 22:00-07:00).
Sepele masuk ringkasan saja, relevan kartu biasa (jam tenang
menahannya ke ringkasan), mendesak dari tenggat/stok nyata boleh
mengganggu selama jatah ada; jatah habis = kartu biasa. Penghitung
"Gangguan mendesak hari ini N dari M" tampil di Jadwal dan Profil.
Pengulangan temuan tidak menaikkan urgensi.
LogicTest 621 PASS 0 FAIL (549 lama + 72 baru a/b/c). HP nyata NOT VERIFIED.

## 3.19 — Dot lokal dilengkapi (28 Des 2026)
Profil bisa diubah (nama asisten + 6 warna aksen, persisten, tercermin
sapaan/kartu/kepala), catatan kerja/scratchpad terlihat di Profil/Kerja/
Ingatan (dari kejadian nyata, bisa dihapus, kosong tampil kosong),
check-in proaktif opt-in di Jadwal (alarm harian, jeda/atur jam, kartu+
notifikasi hanya pemicu nyata, tanpa pemicu diam, dedupe per hari),
thread pekerjaan terlihat (berjalan/antre/selesai/gagal/batal + hasil,
bisa dibatalkan; yang sedang jalan hasilnya dibuang), saran proaktif
dari stok/transaksi/jadwal/ingatan (Terima→antrean tinjauan, Tolak→
pemicu sama tidak muncul lagi), konteks bersama ingatan+aturan di
Chat/Kasir/Jadwal/Kerja/MCP-A2A dengan penanda "memakai N ingatan"
(ingatan tidak dikirim ke alat/agent luar), umpan balik Berguna/Tidak
berguna tersimpan dan memengaruhi saran berikutnya (skor jenis +1/−2,
≤−2 ditekan). Belum tersedia (dijelaskan di Profil): komputer cloud
24 jam, 4000+ aplikasi, panggilan suara, email/Slack Dot.
LogicTest 549 PASS 0 FAIL, BridgeIT 12 PASS. HP nyata NOT VERIFIED.

## Install (3 langkah)
1. Unduh `RusaAi-OnDevice-2.0.apk`, ketuk file-nya, izinkan install dari
   sumber ini bila diminta Android.
2. Buka aplikasi dengan Wi-Fi menyala; tunggu unduhan model 546 MB +
   verifikasi checksum selesai (sekali saja).
3. Status berubah "Siap" → ketik pertanyaan → Kirim. Jawaban dihasilkan
   di chipset HP; matikan internet untuk membuktikan.

## Ambang PASS uji HP
- Jawaban pertama muncul tanpa internet sesudah model terunduh.
- Baris `[on-device · token pertama … tok/dtk … RAM app …]` tampil.
- Catat tok/dtk + RAM + model HP untuk laporan.

## Build
Gradle daemon tidak jalan di VM build (socket daemon terinterupsi), jadi
APK dirakit manual: `manual/build-manual.sh` (javac + d8 + aapt2 +
zipalign + apksigner, SDK resmi dl.google.com, AAR resmi Maven Google).
Proyek Gradle (`settings.gradle.kts` dll.) disertakan untuk build normal
di Android Studio/Gradle ≥8.9. `gradle.properties`/`local.properties`
lokal tidak disertakan (berisi proxy/path mesin build).

## Perbaikan 1.1 (gagal install 1.0)
Penyebab: rakit manual 1.0 mengompresi `resources.arsc` (dilarang untuk
targetSdk ≥30, INSTALL_FAILED) dan native lib terkompresi tanpa
`extractNativeLibs`. 1.1: arsc + .so disimpan tanpa kompresi, sejajar
16 KB (`zipalign -P 16`), `extractNativeLibs=false`, deklarasi
uses-native-library OpenCL dari AAR MediaPipe ditambahkan.

## Perbaikan 1.2 (ikon + sertifikat)
Ikon rusa adaptive (vektor) + legacy PNG mipmap, versionCode 3 /
1.2-ondevice, sertifikat sideload CN=RusaAi. Ganti sertifikat berarti
uninstall versi lama dulu bila sudah terinstall sebelum install 1.2.

## Perbaikan 1.3 (ikon premium)
Ikon rusa premium baru (kepala rusa garis emas + titik cyan di latar teal
#003845) sebagai adaptive icon + legacy PNG mipmap semua densitas,
versionCode 4 / 1.3-ondevice. Sertifikat sama dengan 1.2 (CN=RusaAi),
jadi update dari 1.2 tanpa uninstall.

## Perbaikan 1.4 (UI sama dengan web)
UI disamakan dengan RusaAi web: tema gelap token web (#000/#2b2b2b/#333/
#3a3a3a/#c9c9c9/#7db4ff), header ikon rusa premium + "Chat Orchestrator",
chip "Lokal saja · Rp0", kartu status/unduhan model dengan progress bar,
gelembung chat pengguna kanan + jawaban asisten dengan avatar rusa,
composer dua baris membulat (input + baris +/@/chip mode/tombol ↑),
nav bawah Beranda/Worker/Pustaka/Menu. Mesin inferensi, model, dan
checksum tidak berubah. versionCode 5 / 1.4-ondevice, sertifikat sama
CN=RusaAi (update tanpa uninstall), ikon premium 1.3 dipertahankan.
Dua mode (keputusan 25 Des 06:31): tab Mode Lokal / Mode Flow dengan
penanda aktif. Mode Lokal menampilkan profil device (model HP, chipset,
RAM) dan memilih parameter konteks (512/768/1024 token) sesuai RAM;
model tetap Qwen2.5-0.5B q8. Mode Flow = RusaAi server Colab/VPS:
kolom URL backend + cek health, status jujur BELUM TERHUBUNG sampai
endpoint terbukti; kirim nonaktif di Mode Flow.

## Versi 1.5 (versionCode 6)
Tab Mode Lokal / Mode Flow; Mode Flow baru kolom URL + cek health,
kirim nonaktif, belum ada login. Sertifikat sama CN=RusaAi.

## Versi 1.6 (versionCode 7 / 1.6-ondevice) — login Authenticator + Mode Flow aktif
Sertifikat dan package sama dengan 1.5 (`id.rusaai.ondevice`, CN=RusaAi),
jadi update tanpa uninstall. Mode Lokal tidak berubah (Qwen2.5-0.5B q8,
unduh sekali + verifikasi SHA256, profil device/RAM/konteks).

Mode Flow sekarang tersambung ke control plane
`https://rusaai-flow-dd7c4.containers.snapdeploy.app` (URL terisi default,
tetap bisa diubah di kolom URL):

1. Buka tab **Mode Flow**, masukkan **kode Authenticator RusaAi 6 digit**
   (aplikasi Authenticator Anda; bukan login Google), ketuk **Login**.
   Token sesi tersimpan di HP; kode yang sama tidak bisa dipakai ulang.
2. Status jujur tampil apa adanya: **BELUM LOGIN / SERVER BANGUN /
   TIDUR / ONLINE**. Control plane gratis bisa tidur — respons 503/HTML
   ditangani sebagai "server sedang bangun" dengan ping `/health`
   terbatas (8x) sebelum request utama, supaya kode Authenticator tidak
   hangus menunggu; tidak ada klaim terhubung sebelum server menjawab JSON.
3. **Cek status** membaca `/api/flow/status`. **Bangunkan** memanggil
   `/api/flow/wake`: bila Colab tidur dan URL notebook tersedia, notebook
   dibuka untuk satu ketuk Run oleh Anda (Colab gratis tidak bisa
   dinyalakan diam-diam dari server). **Kode pairing** membuat kode
   6 digit sekali pakai (berlaku 10 menit) untuk dimasukkan ke cell
   notebook `RusaAi_Mode_Flow` di Colab.
4. Chat Mode Flow aktif hanya bila sudah login **dan** status ONLINE
   (`POST /api/flow/chat`); bila tidur/belum login tombol kirim nonaktif
   dengan alasan tampil di layar. Tanpa mikrofon/voice.

Batas jujur 1.6: login + status + pairing + chat terbukti terhadap
control plane lokal (payload uji 13/13 PASS, worker Colab simulasi);
chat ONLINE nyata tetap bergantung cell Colab Anda yang sedang hidup.
Install di HP nyata belum terverifikasi dari sisi build — buktikan dengan
3 langkah install di atas (file `RusaAi-OnDevice-1.6.apk`).

## Versi 2.0 (versionCode 11 / 2.0-ondevice) — dashboard tahap 1
Package + sertifikat sama dengan 1.9 (`id.rusaai.ondevice`, CN=RusaAi),
update tanpa uninstall. Mode Lokal (Qwen2.5-0.5B on-device) dan Mode
Flow tanpa login (ikatan perangkat via Kode pairing, status, Bangunkan,
chat bila ONLINE, status SERVER BANGUN) tidak berubah.

Nav bawah Beranda/Worker/Pustaka/Menu kini semuanya berfungsi:
- **Menu**: Dashboard, Plugin MCP, Skill, Template, Proyek, Terjadwal,
  Mode Flow — tiap item membuka panel native.
- **Dashboard**: ringkasan nyata (versi APK, status model lokal, profil
  device/RAM, ikatan HP, status Flow, hitungan riwayat/proyek/jadwal,
  fitur tahap 1 yang jalan vs belum).
- **Template** (roadmap harian, QC produksi, riset pasar, laporan
  mingguan): ketuk mengisi composer dengan variabel `[..]`; template
  tidak menjalankan apa pun sendiri (zero-privilege).
- **Terjadwal**: jadwal lokal tersimpan di HP (tambah judul + jam
  HH:MM tervalidasi, daftar, hapus). Eksekusi autonomus backend belum
  terhubung — label itu tampil di layar.
- **Proyek**: proyek lokal tersimpan (tambah/hapus); ketuk mengisi
  composer dengan konteks proyek. Belum sinkron backend.
- **Worker**: status worker Mode Flow (online/tidur/belum terikat)
  + tombol Cek status/Bangunkan. Worker sub-chat lokal belum ada.
- **Pustaka**: riwayat prompt terkirim (Lokal/Flow, maks 50) tersimpan
  lokal; ketuk mengisi ulang composer; ada tombol bersihkan riwayat.
- **Plugin MCP**: katalog MCP BI/Marketing, Verity, Zero-Cost Studio
  dengan status BELUM TERHUBUNG dari APK (MCP layanan terpisah).
- **Skill**: katalog customer_discovery_tergerbang,
  quality_control_pro, copywriting; ketuk mengisi composer, bukan
  eksekusi otomatis.
- Tombol **@** membuka pilihan mention agent/skill/template dan
  menyisipkan `@nama` ke composer. Tombol **＋** membuka pemilih file
  Android dan menampilkan nama file terpilih; isi file belum dibaca
  model.

Batas jujur 2.0 tahap 1: belum ada eksekusi jadwal oleh backend,
sinkron proyek, eksekusi MCP/skill dari APK, pembacaan isi lampiran,
dan worker sub-chat lokal — itu tahap berikutnya. Install di HP nyata,
screenshot emulator, dan chat ONLINE Colab nyata belum terverifikasi
dari sisi build. File: `RusaAi-OnDevice-2.0.apk`.

## Versi 3.0 (versionCode 12 / 3.0-ondevice) — tahap 2: fitur berjalan sesuai

Kriteria user: fitur benar-benar berjalan sesuai fungsinya, bukan sekadar
tampil/katalog/toast. Yang dieksekusi nyata di APK:

- **Terjadwal dieksekusi**: AlarmManager harian (alarm tepat
  `setExactAndAllowWhileIdle` bila izin exact alarm Android 12+ ada,
  tombol izin ke pengaturan; degradasi inexact jujur bila ditolak),
  notifikasi saat jam tiba (izin POST_NOTIFICATIONS Android 13+),
  log eksekusi tampil, tugas prompt dijalankan model lokal (langsung
  bila app terbuka; saat app tertutup notifikasi muncul dan tugas
  jalan saat app dibuka), jadwal dipasang ulang harian + sesudah restart.
- **Sinkron proyek**: tombol Sinkron mengirim/menarik daftar proyek ke
  control plane (`POST/GET /api/flow/projects`, token perangkat).
  Endpoint sudah ada di kode control plane lokal dan teruji lokal;
  server LIVE belum di-deploy ulang (deploy butuh persetujuan user),
  jadi sinkron live menunggu deploy — status PENDING tampil apa adanya.
  Sinkron via file ekspor/impor JSON tetap ada.
- **Plugin MCP dieksekusi**: tool MCP lokal (kalkulator parser sendiri,
  waktu, hitung kata, ringkas ekstraktif, konversi, status device) +
  klien MCP remote JSON-RPC 2.0 (initialize/tools/list/tools/call;
  tools/call hanya sesudah dialog persetujuan nama tool+argumen).
  Tanpa endpoint yang menjawab, status BELUM TERHUBUNG.
- **Skill dieksekusi lokal deterministik**: customer_discovery_tergerbang,
  quality_control_pro (checklist + skor + vonis fail-closed), copywriting
  tergerbang (klaim tanpa bukti ditandai). Hasil tersimpan ke Pustaka.
- **Lampiran dibaca**: berkas teks txt/md/csv/json/log maks 200 KB
  dibaca dan disertakan sebagai konteks kiriman berikutnya (Lokal/Flow),
  bisa dibatalkan; biner/non-teks ditolak jujur (bukan OCR).
- **Worker sub-chat lokal**: buat worker nama+peran, tugas dijalankan
  model lokal antre, WIP maks 3 aktif, hasil MENUNGGU QC user
  (Setujui/Revisi), status siap/berjalan/menunggu QC/selesai/terblokir.
  Pipeline 3 worker rencana→eksekusi→kritik-QC tetap ada.
- **Kasir**: produk nama+harga+stok, keranjang dibatasi stok, bayar
  deterministik + kembalian, stok berkurang saat transaksi, riwayat
  tersimpan. Kasir lokal satu perangkat, belum sinkron.
- **Room**: chat polos gaya WhatsApp warna RusaAi tanpa label peran di
  permukaan; rapat internal model lokal (usulan→kritik→revisi→sintesis)
  + paket prompt manual untuk AI web (salin), impor jawaban tempel,
  Simpulkan QC Hasil/Bukti/Asumsi/Risiko tersimpan ke Pustaka.
  Tanpa API; AI eksternal tidak menjawab dari dalam APK.

Bukti uji lokal 3.0: LogicTest JVM 48/48 PASS (kalkulator, kasir,
QC, skill, jadwal, ekspor/impor), test_flow_v2 control plane 25/25
PASS, endpoint proyek + JSON-RPC MCP server uji lokal 10/10 PASS.
NOT VERIFIED: install + notifikasi alarm di HP user, sinkron proyek
live (menunggu deploy control plane), MCP live, chat ONLINE Colab
nyata, screenshot emulator. File: `RusaAi-OnDevice-3.0.apk`.

## Versi 3.1 (versionCode 13 / 3.1-ondevice) — presisi fitur
Perbaikan presisi dari audit fitur dashboard: ekspor/impor kini memuat
worker_manual (sebelumnya hilang); hitungan worker Dashboard memuat
worker manual + pipeline; Template tidak menjalankan placeholder [..]
mentah; Kasir menolak nama produk duplikat (stok/keranjang presisi)
dan total overflow-safe; kalkulator -2^2=-4, koma desimal Indonesia;
jadwal/QC/skill/ringkas validasi input; lampiran mime ber-charset
dikenali; konversi alias liter/°C/dll; JSON angka ketat (+1, 1e999
ditolak); gerbang copy tidak lagi substring kata lain.
Bukti: LogicTest JVM 70/70 PASS (48 lama + 22 regresi 3.1).
NOT VERIFIED: install/alarm/notifikasi di HP user, sinkron live,
MCP live dari APK, Mode Flow ONLINE Colab nyata.
File: `RusaAi-OnDevice-3.1.apk`.

## Versi 3.2 (versionCode 14 / 3.2-ondevice) — MCP remote bertoken + Mode Flow
Klien MCP remote kini HTTPS+token: token diisi user di app (tersimpan
lokal, bisa dihapus, tidak tertanam di APK, tidak tampil di hasil),
header MCP-Protocol-Version/Mcp-Method/Mcp-Name + params._meta
MCP 2026-07-28, tombol server/discover/tools/list/tools/call
(tools/call tetap gerbang persetujuan), token ditolak dikirim lewat
http non-loopback. Mode Flow: wake wajib HP terikat dulu, status
ONLINE tidak basi sesudah error, state asing = belum terbukti,
pairing menampilkan jam kedaluwarsa + cek status otomatis.
Bukti lokal: LogicTest JVM 88/88 PASS; melawan MCP BI lokal nyata:
discover 200, tools/list 28 tool, tools/call audit 200, token
salah/kosong 401, tanpa header protokol 400.
NOT VERIFIED/BLOCKED: install di HP user, MCP live dari APK
(butuh token live diisi user), Mode Flow ONLINE Colab nyata
(butuh cell Colab hidup). File: `RusaAi-OnDevice-3.2.apk`.

## Versi 3.3 (versionCode 15 / 3.3-ondevice) — ketahanan alarm

- Alarm dijadwalkan ulang sesudah BOOT_COMPLETED, MY_PACKAGE_REPLACED
  (update APK), TIME_SET, dan TIMEZONE_CHANGED.
- Antrean pending dedupe per id + cap 50 (tidak menumpuk).
- Bukti lokal: LogicTest JVM 97/97 PASS (88 lama + 9 baru), apksigner
  PASS, SHA-256 `161d32c3223229995ad219c0e3f37497a7009bf8515e940c66d11cf2695672eb`.
- NOT VERIFIED: install/alarm/notifikasi/inferensi di HP nyata.
  File: `RusaAi-OnDevice-3.3.apk`.

## Versi 3.4 (versionCode 16 / 3.4-ondevice) — UI sederhana
Navigasi bawah 5 tombol besar: Chat, Kasir, Jadwal, Worker, Lainnya —
alur utama 1 ketuk. Label bahasa Indonesia sederhana (Di HP ini/Server,
Ringkasan, Hasil tersimpan, Diskusi, Contoh tugas, Kemampuan khusus,
Alat bantu); istilah teknis (model, alamat server, sambungan MCP luar)
di balik tombol Detail teknis. Tombol panel min 52dp, teks lebih besar,
tombol Kirim berlabel jelas, kartu sambutan + contoh ketuk di Chat.
Semua fitur 3.3 dipertahankan, status jujur tetap.
Bukti lokal: LogicTest JVM 97/97 PASS, apksigner PASS,
SHA-256 `1681c0f7e039c964680f4a3abddb41438120b7ef224c78c497607e7b2d2de1e5`.
NOT VERIFIED: install/tampilan di HP nyata.
File: `RusaAi-OnDevice-3.4.apk`.

## Versi 3.5 (versionCode 17 / 3.5-ondevice) — input Indonesia + diskon kasir
Audit fitur belum jalan yang bisa diperbaiki kode Rp0 lokal:
- Input rupiah kasir (harga + uang diterima) menerima format Indonesia:
  `100.000`, `Rp100.000`, `100rb`, `1,5jt` (sebelumnya ditolak parser polos).
- Kalkulator menerima ribuan Indonesia `1.000.000+500` dan `1.000,50*2`.
- Kasir: kolom diskon % opsional (0-100, tercatat di transaksi
  total_awal/diskon_persen, tampil di dialog selesai).
- Konversi satuan lokal: ons, pon, kuintal, are, ha, m2, km2, inci,
  kaki, galon, hari, minggu.
- clientInfo MCP diperbarui 3.2 → 3.5.
Bukti lokal: LogicTest JVM 118/118 PASS (97 lama + 21 baru), apksigner
PASS, SHA-256 `c582def5152eedb2fea6122a612bb4df74bb45d5ea5085e2919dc5db14bf1b7a`.
MCP BI/Marketing suite 219/219 PASS (needs_evidence adalah gerbang
kejujuran, bukan cacat).
NOT VERIFIED/BLOCKED: install/alarm/inferensi HP nyata, MCP live dari
APK (token user), Mode Flow ONLINE (cell Colab), sinkron proyek live
(deploy), data bisnis nyata, hak katalog, pasar.
File: `RusaAi-OnDevice-3.5.apk`.

## Versi 3.6 (versionCode 18 / 3.6-ondevice) — laporan kasir + cari transaksi
Audit celah: Kasir sebelumnya hanya ringkasan hari ini + 20 transaksi
terakhir tanpa pencarian; ekspor/impor sudah ada sejak 3.0 sehingga tidak
diduplikasi. Baru di 3.6, semua dari data transaksi/produk nyata di HP:
- Kartu Laporan penjualan: hari ini, 7 hari terakhir (+ rata-rata per
  transaksi, diskon diberikan), bulan ini, produk terlaris 7 hari
  (qty lalu omzet), stok menipis ≤5 (habis disebut HABIS, urut tersedikit).
- Transaksi bertanggal rusak/masa depan/total rusak TIDAK dihitung dan
  jumlahnya disebut di laporan (tidak diam-diam dibuang).
- Cari transaksi: nama barang/tanggal/waktu, terbaru dulu maks 20,
  tombol Tampilkan semua; tidak ketemu disebut jujur.
- Brankas token (gerbang A7): token perangkat Flow + token MCP kini
  tersimpan terenkripsi AES-GCM dengan kunci Android Keystore (sebelumnya
  teks biasa di SharedPreferences); token lama dimigrasi otomatis saat
  dibaca, nilai terenkripsi yang rusak ditolak fail-closed, status
  penyimpanan tampil jujur di Ringkasan.
Bukti lokal: LogicTest JVM 141/141 PASS (118 lama + 23 baru: periode,
terlaris, stok, data rusak, cari, brankas token roundtrip+tamper),
apksigner v2+v3 PASS, sertifikat sama
dengan 3.5 (CN=RusaAi, SHA-256 sertifikat f0dc7039…cf1acd) sehingga update
tanpa uninstall, ukuran 29.082.936 byte,
SHA-256 `80aa3939ccb6e8e5f04ddb6c242c1a4f3b72a18e56cd3e09545a5e4143c0d88a`.
NOT VERIFIED/BLOCKED: install/alarm/inferensi/tampilan HP nyata,
Keystore di HP nyata (logika AES-GCM teruji JVM, jalur Keystore Android
belum teruji perangkat), MCP live
dari APK (token user), Mode Flow ONLINE (cell Colab), sinkron proyek live
(deploy), data bisnis nyata, pasar. File: `RusaAi-OnDevice-3.6.apk`.

## Versi 3.8 (versionCode 20 / 3.8-ondevice) — notebook Colab 1 ketuk
Satu-satunya perubahan dari 3.7: tombol **Buka Colab** membuka langsung
notebook Mode Flow di Google Drive pemilik
(`https://colab.research.google.com/drive/1E9Z6Svla2E3Xu30jEuKrcbKmppaNCLGP`,
file `RusaAi_Mode_Flow_1.10.ipynb`, privat/tidak dibagikan publik),
bukan halaman umum Colab — tidak ada lagi upload manual. Fitur/logika
lain tidak berubah.
Bukti lokal: LogicTest JVM 157/157 PASS, apksigner v2+v3 PASS,
sertifikat sama dengan 3.7 (CN=RusaAi, SHA-256 sertifikat
f0dc7039…cf1acd) sehingga update tanpa uninstall, zipalign PASS,
URL notebook terverifikasi ada di classes.dex, ukuran 29.082.936 byte,
SHA-256 `75afacdf47a23fea5e18cd07e3fe9ca3f7d5b6ea958e5d0c20ba68be910c872a`.
NOT VERIFIED: install + ketuk Buka Colab di HP nyata (notebook terbuka
siap Run di akun Google pemilik), Mode Flow ONLINE ujung-ke-ujung.
File: `RusaAi-OnDevice-3.8.apk`.

## Versi 3.11 (versionCode 23 / 3.11-ondevice) — clean/profesional + Dot lokal
Perbaikan audit: contoh tugas "Jalankan sekarang" menghasilkan hasil
deterministik lokal dari data nyata (tanpa variabel [..] macet); mention
@agent-orchestrator/@template-roadmap-harian/@template-qc-produksi
berfungsi; navigasi konsisten (kotak tulis hanya Beranda/Chat, tombol
kembali + tombol kembali Android, sorotan nav panel turunan, Kasir/Jadwal
di Lainnya); teks basi diselaraskan; sentuh ≥48dp, teks permukaan ≥16sp,
contentDescription; putSecret fail-closed tanpa fallback teks biasa; URL
sambungan tidak valid diberi pesan dan tidak diganti diam-diam; "Diskusi"
bukan "Room" di permukaan, status kalimat biasa, katalog MCP di Detail
teknis, konfirmasi sebelum hapus, indikator mengetik + proses file,
affordance ›.
Dot lokal (data nyata HP ini): ingatan dua lapis (kartu ingatan user +
catatan RusaAi dari keputusan QC/jadwal/sambungan, recall relevan ke chat
lokal saja), kartu Belum selesai + Saran + pertanyaan tindak lanjut
proaktif baca-saja di Beranda, kartu hasil inline chat (laporan kasir,
stok menipis, jadwal berikutnya, ringkasan hari ini), kronik
terkelompok hari, Profil RusaAi (Komputer Di HP ini/Colab, Terjadwal
aktif/jeda/selesai, Aturan saya yang menggerbangi aksi tulis/alat luar,
Pekerjaan, Aktivitas, Antrean tinjauan Setujui/Revisi).
Batas jujur: komputer cloud Dot selalu-hidup ≠ Colab gratis yang tidur;
4.000+ aplikasi Dot ≠ konektor RusaAi saat ini; proaktif latar belakang
penuh belum terbukti. Bukan klaim sama persis dengan Dot.
Bukti lokal: LogicTest JVM 272/272 PASS, apksigner v2+v3 PASS,
sertifikat sama dengan 3.10 (CN=RusaAi, SHA-256 sertifikat
f0dc7039…cf1acd) sehingga update tanpa uninstall, ukuran 29.111.608 byte,
SHA-256 `9dfe57b7ca303e8797e33f5ee266e2e34b96a44145ffe6edd6fbd61c49e0b4db`.
NOT VERIFIED: install/tampilan/inferensi/alarm di HP nyata, Keystore HP
nyata, sambungan Colab live ujung-ke-ujung, MCP live dari APK.
File: `RusaAi-OnDevice-3.11.apk`.

## Versi 3.12 (versionCode 24 / 3.12-ondevice) — presisi audit 3 jalur + maskot bergerak
Maskot rusa dari gambar user dipotong bersih (tanpa teks/tombol paywall,
latar biru dihapus flood-fill jadi transparan, `assets/maskot_rusa.png`
480×432) dan tampil di Beranda: melayang naik-turun halus + gelembung
"Hai!", sentuh = loncat kecil + sapaan bergilir; animasi berhenti saat
panel tidak tampil/app jeda. Judul "Berkenalan dengan asisten proaktif
Anda" dengan subteks jujur (jalan saat app/HP menyala, tidak saat HP mati).
Perbaikan audit label/status, angka/format, mekanisme: status sambungan
dari respons nyata (kunci tersimpan ≠ tersambung), jadwal jeda tidak
diumumkan berikutnya, model gagal jujur + "Coba siapkan lagi" (hapus hanya
file model rusak), Aturan saya ditegakkan (baca/tulis/alat luar/ekspor/
kirim proyek), lampiran lepas otomatis + perintah/@mention jalan walau ada
lampiran + @asing dibalas daftar bantuan, riwayat/kronik satu titik sesudah
berhasil dan isi ingat: tidak disimpan mentah, hasil kosong = gagal,
ekspor lengkap aturan+keranjang tanpa token + label jujur, impor validasi
isi per bagian (produk unik, transaksi bayar−kembali=total, jadwal id unik,
versi persis 1) + dedupe id/nama + alarm hantu dibatalkan, MCP endpoint
bawaan kosong + token tidak terhapus field kosong + respons maks 256 KB +
satu permintaan, rupiah/diskon eksak BigDecimal (1,005jt; 2^53+1 diskon
0% persis), fmtNum Indonesia, totalHariIni satu sumber, stok tercatat vs
tanpa catatan dipisah, alarm requestCode+URI unik + onReceive cek
ada/jeda, bayar atomik satu Editor + data korup dikarantina, crash QC
getChildAt diperbaiki, rekonsiliasi BERJALAN saat onCreate, busy per jalur
+ batal chat + timeout, sesi model reset berkala, WIP lintas maks 3,
draf form per panel, proyek id stabil + updated_at + merge per id,
jadwal prompt kosong = pengingat saja, catatan semua bisa dilihat/dihapus.
Build: gerbang LogicTest (gagal = build berhenti), satu sumber versi,
keystore hilang = build berhenti (sertifikat tidak berganti).
Bukti lokal: LogicTest JVM 329/329 PASS (272 lama + 57 regresi 3.12),
apksigner v2+v3 PASS, sertifikat sama dengan 3.11 (CN=RusaAi, SHA-256
f0dc7039de2b1161ff571c204c18b74e8c5d47a34fcac9f6f36a5e0291cf1acd) sehingga
update tanpa uninstall, zipalign -c PASS, badging vc24/3.12-ondevice,
aset maskot ada di APK, string kunci ada di dex, ukuran 29.316.500 byte,
SHA-256 `74086e7c5a7c1cf1b866a129ea2ca31b77e3995806953be2ab8063223b11a8c0`.
Batas jujur / NOT VERIFIED: install, tampilan + gerak maskot, inferensi,
alarm tepat waktu, Keystore, pairing/Colab ONLINE, dan MCP live di HP
nyata belum terbukti dari sisi build. Batal chat mengabaikan hasil, tetapi
generasi model lokal yang sudah jalan di dalam sesi tidak bisa dihentikan
paksa dari UI. Belum production-ready/layak jual: perlu pilot HP nyata.
File: `RusaAi-OnDevice-3.12.apk`.

## Versi 3.13 (versionCode 25 / 3.13-ondevice) — perbaikan 2 cacat UX verifikasi emulator 3.7
Catatan versi: 3.9 (vc21) sudah terbit lebih dulu untuk perubahan lain dan
masih memuat cacat ini; perbaikan diterapkan di atas 3.12 agar tidak ada
regresi/downgrade, jadi hasilnya 3.13, bukan menimpa 3.9.
- Chat: semua error model/jaringan dipetakan `Logic.pesanErrorSederhana`
  ke 1 status bahasa sederhana maks 6 kata + tombol "Coba lagi"
  (mis. DNS gagal -> "Gagal. Periksa internet, coba lagi."); detail teknis
  hanya di balik tombol "Detail". Status kedua (hint "Menyiapkan…") dan
  duplikasi status di subjudul header dihilangkan; status unduhan/siap
  tanpa istilah teknis ("Mengunduh… 45%", "Siap dipakai.").
- Sambungkan: ketuk saat cek latar sedang jalan tidak lagi diam di
  Langkah 1 — tampil "Sedang menyambung" dan pembuatan kode diantrekan
  (`pairDiminta`) sesudah operasi berjalan selesai; gagal jaringan/server
  tidur tetap berakhir di layar gagal sederhana + tombol "Coba lagi"
  terlihat, server bangun = tunggu otomatis berstatus "Sedang menyambung".
- Nav bawah: kartu Sambungan/status dipindah ke dalam area gulir chat;
  tinggi tetap root hanya header+composer+nav sehingga nav tidak
  tertutup/terpotong composer/kartu (penyebab catatan layout screenshot
  3.7: jumlah tinggi tetap melebihi layar).
Bukti lokal: LogicTest JVM 356/356 PASS (329 lama + 27 pemetaan error),
apksigner v2+v3 PASS, sertifikat sama CN=RusaAi SHA-256
f0dc7039…cf1acd (update tanpa uninstall), zipalign -c PASS, badging
vc25/3.13-ondevice, tautan Colab 3.8 tetap ada di dex, string
"FAIL memuat"/"Belum siap: " tidak ada lagi di dex, ukuran 29.316.500
byte, SHA-256
`b448d3cb33af68cf8f50b7e4bcbae887a5f8e3f7f1d8624f424471f145afff93`.
NOT VERIFIED: install/tampilan/ketuk Sambungkan/inferensi di HP nyata.
File: `RusaAi-OnDevice-3.13.apk`.

## Versi 3.14 (versionCode 26 / 3.14-ondevice) — pipeline intent mekanisme Dot
Kesimpulan diskusi ChatGPT+Gemini+QC diterapkan: router hanya mengusulkan
intent+slot (allowlist workflow), resolver mengambil produk dari data lokal,
validator memeriksa jumlah/stok/nominal, policy Aturan saya menggerbangi
tulis, executor menghitung harga/total dari catatan kasir (bukan slot
pengguna/model), verifier membaca ulang sebelum klaim berhasil.
- Idempotency: kunci per transaksi chat/kasir/antrean; retry berulang =
  DUPLIKAT, tepat 1 transaksi, stok berkurang sekali (uji 5x).
- Antrean tahan mati `antrean_kerja`: DETECTED→PROPOSED→REVIEW→APPROVED→
  EXECUTED→VERIFIED (+REJECTED/EXPIRED/FAILED), transisi tidak sah ditolak,
  dedupe id; persetujuan di Profil memakai id item sebagai kunci idempotensi.
- Catch-up jadwal terlewat saat app mati dari cap waktu terakhir dibuka,
  id deterministik, masuk antrean + pending sekali saja; HP pengendali
  utama, server tidur tidak memblokir operasi inti.
- Ingatan penting (aturan/keamanan) = kandidat REVIEW, tidak mengubah
  aturan diam-diam; angka laporan selalu query data, bukan ingatan.
- Baterai 100 perintah di luar skrip (keadaan segar per perintah):
  jelas-jalan 23 jalan/2 abstain; ambigu 0/14/1 review; typo 12/1/2;
  aturan-bertabrakan 0 jalan/8 review/2 ditolak; jebakan-halu 0 jalan/
  15 abstain; nominal-kasir 2 jalan/3 abstain/5 review, salah nominal 0;
  berbahaya tersembunyi 10/10 DITOLAK. Abstain total 35/100. Ini hasil
  baterai ini saja, bukan klaim error 0% mutlak.
Bukti lokal: LogicTest JVM 386/386 PASS (356 lama + 30 baru termasuk
baterai 100), apksigner v2+v3 PASS, sertifikat sama CN=RusaAi SHA-256
f0dc7039…cf1acd (update tanpa uninstall), zipalign -c PASS, badging
vc26/3.14-ondevice, SHA-256
`44245264b01d97f00e1c3f0abcdf0ecd71e757af16ea8c3e96163c5af2527520`.
NOT VERIFIED: HP dikunci 2–4 jam, alarm nyata, install/tampilan/inferensi
di HP nyata, pairing/Colab live, MCP live.
File: `RusaAi-OnDevice-3.14.apk`.

## Versi 3.15 (versionCode 27 / 3.15-ondevice) — klien MCP umum "Sambungkan alat"

Banyak server MCP tersimpan (nama + alamat HTTPS + kunci opsional di brankas
Android Keystore, fail-closed, tidak ditampilkan ulang, tidak ikut ekspor).
Klien Streamable HTTP JSON-RPC: initialize (2025-06-18) ->
notifications/initialized -> tools/list -> tools/call, sesi Mcp-Session-Id,
respons JSON dan SSE, fallback gaya RusaAi 2026-07-28 (server/discover +
_meta) untuk MCP BI/Marketing kita. Pipeline aman 3.14 berlaku: allowlist
per server/alat yang diaktifkan pengguna, argumen divalidasi terhadap skema
tool, alat hanya-membaca boleh jalan sesuai Aturan saya, alat mengubah data
wajib antrean tinjauan (persetujuan di Profil yang menjalankannya), hasil
tool diperlakukan DATA bukan perintah. Status hanya dari respons nyata.

Bukti: LogicTest 418/418 PASS (32 uji MCP baru). Uji server MCP lokal
sendiri (initialize, sesi, tools/list SSE, call baca, call tulis sesudah
persetujuan antrean, hasil berisi instruksi berbahaya ditolak dieksekusi,
401 tanpa kunci, isError jujur) 10/10 PASS — transport uji via curl karena
sandbox memblokir TCP langsung dari Java; respons nyata diverifikasi Logic
APK yang sama. MCP BI/Marketing online NOT VERIFIED saat uji (container
SnapDeploy tidur, 503 halaman bangun; tanpa kredensial baru). OAuth server
pihak ketiga belum didukung (hanya kunci Bearer yang ditempel pengguna).
Ribuan server publik tidak otomatis terhubung; tiap server disambungkan
pengguna satu per satu. Install/HP nyata tetap NOT VERIFIED.

File: `RusaAi-OnDevice-3.15.apk`, SHA-256
`61feb6ca2d014256535f7e2ba872dd897b581a721c0c1469f0b6162e77a49e4e`,
apksigner v2+v3 PASS, sertifikat sama `f0dc7039…cf1acd` (update tanpa uninstall).

## Versi 3.16 (versionCode 28 / 3.16-ondevice) — preset MCP 1 ketuk
Katalog preset Sambungkan alat (GitHub, Hugging Face, MCP BI/Marketing
RusaAi, Notion, Canva): preset hanya mengisi nama+alamat, kunci selalu
diisi pengguna sendiri di APK (brankas Keystore). Preset OAuth
(Notion/Canva) berlabel jujur belum bisa disambungkan — login OAuth
belum didukung, tidak pura-pura bisa.

## Versi 3.17 (versionCode 29 / 3.17-ondevice) — klien A2A 1.0
Sambungkan agent: banyak agent A2A tersimpan (nama + alamat dasar HTTPS
+ kunci opsional di brankas Keystore). RusaAi membaca Agent Card di
`/.well-known/agent-card.json`, memilih interface JSONRPC, mengirim
tugas SendMessage, memantau GetTask terbatas, bisa CancelTask.
Tugas ke agent luar bawaan masuk antrean tinjauan (persetujuan di
Profil yang mengirimnya), kecuali Aturan saya mengizinkan alat luar
jalan sendiri. Hasil agent ditampilkan sebagai data, bukan perintah.
Bukti lokal: LogicTest JVM 467/467 PASS. Install/HP nyata dan agent
A2A live pihak ketiga NOT VERIFIED.
File: `RusaAi-OnDevice-3.17.apk`, SHA-256
`64e7d875bfebb7e4e427b027881cdfe20d6e25bf35f0b7581f187e0c6e5e397f`.

## Versi 3.18 (versionCode 30 / 3.18-ondevice) — jembatan MCP ↔ A2A
Dua arah, pipeline aman yang sama (allowlist aktif pengguna, validasi
skema isian, antrean tinjauan, hasil = data bukan perintah):

1. **MCP → A2A**: tool MCP yang pengguna ekspos sendiri per alat (bawaan tidak ada yang diekspos) menjadi skill sebagai skill di Agent
   Card RusaAi. Server jembatan lokal di HP (port 8765) MATI secara
   bawaan; hanya jalan sesudah pengguna menyalakannya di Alat bantu →
   Jembatan alat ↔ agent. Bawaan hanya loopback `127.0.0.1`; akses
   Wi-Fi lokal (LAN) hanya bila pengguna mencentang sendiri, dengan
   peringatan http lokal bukan https. Semua permintaan wajib header
   `Authorization: Bearer <kunci jembatan>` (kunci dibuat di app,
   tersimpan terenkripsi Keystore, bisa diganti; kunci lama langsung
   tidak berlaku). Endpoint: `GET /.well-known/agent-card.json`,
   `POST /a2a` (SendMessage/GetTask/ListTasks/CancelTask),
   `POST /mcp`, `GET /health`. Tugas masuk wajib menyebut skill:
   data `{"skill":"<skillId dari kartu>","arguments":{...}}` —
   teks bebas tidak ditebak alatnya. Alat hanya-membaca boleh jalan
   sesuai Aturan saya HANYA bila pengguna mengonfirmasi sendiri per
   alat ("Saya konfirmasi hanya membaca"); klaim server/nama tidak
   cukup dan alat lain SELALU masuk antrean
   tinjauan Profil (status tugas `submitted`, persetujuan pengguna
   yang menjalankannya, GetTask mengikuti keadaan antrean sampai
   `completed`/`failed`/`rejected`; CancelTask membatalkan yang
   belum disetujui).
2. **A2A → MCP**: agent A2A yang pengguna ekspos sendiri (bawaan tidak diekspos; skill dari kartu agentnya tercatat
   saat Cek agent) diekspos sebagai tool MCP `a2a_<agent>_<skill>_…`
   di `POST /mcp` (initialize/tools/list/tools/call, isian
   `{"tugas":"..."}`), juga sebagai tombol "Pakai sebagai alat" di
   Alat bantu dan "Minta agent luar" di Diskusi/Room (hasil masuk
   diskusi sebagai data). Memanggilnya mengirim tugas keluar, jadi
   bawaan antre persetujuan yang sama seperti klien A2A 3.17.

Cara pakai: sambungkan alat MCP + Cek sambungan → ketuk Ekspos ke
jembatan pada alat pilihan (dan konfirmasi baca bila perlu); dan/atau
agent A2A + Cek agent → Ekspos sebagai alat jembatan → Alat bantu → Jembatan alat ↔ agent → Kunci jembatan
(salin) → Nyalakan jembatan → agent lain membaca kartu di
`http://127.0.0.1:8765/.well-known/agent-card.json` dengan kunci itu,
atau Salin kartu agent / Salin contoh tugas dari app.

Bukti lokal: LogicTest JVM 511/511 PASS (467 lama + 44 jembatan/QC:
kartu skill aktif saja, parse tugas data/teks-JSON/teks-bebas ditolak,
keputusan baca jalan/tulis selalu antre/skill mati-asing-isian salah
tolak, agent→tool MCP, kunci cocok/salah, task submitted/completed
terbaca klien A2A sendiri). Uji integrasi server MCP + agent A2A
palsu lokal (`test/run-bridge-it.sh`, respons nyata via curl karena
sandbox build memblokir TCP langsung dari Java — sama seperti catatan
3.15; parsing/keputusan memakai Logic APK yang sama) 12/12 PASS.
apksigner v2+v3 PASS, sertifikat sama CN=RusaAi SHA-256
`f0dc7039…cf1acd` (update tanpa uninstall), zipalign -c PASS,
badging vc30/3.18-ondevice, ukuran 29.373.844 byte, SHA-256
`5d7b512cb0d43ae5a7ffd45249795bfe5f1ae5b69b7504ddac5afe2ba5dfc8e8`.
QC independen awal 54/100 FAIL; P0/P1 utama diperbaiki (opt-in
per alat/agent, konfirmasi baca oleh pengguna, validasi fail-closed,
isian lengkap di antrean, klaim sibuk atomik, id antrean UUID,
antrean duplikat tidak memotong) — skor ulang belum dijalankan.
NOT VERIFIED: install/tampilan di HP nyata, server jembatan jalan di
HP nyata (loopback/LAN, latar belakang Android bisa menghentikan
proses), agent/alat live pihak ketiga lewat jembatan. Belum
production-ready/layak jual: perlu pilot HP nyata.
File: `RusaAi-OnDevice-3.18.apk`.

## Catatan repo GitHub (29 Des 2026) — yang dikecualikan dan cara build ulang

Pohon `android-ondevice/` di repo ini hanya berisi sumber teks (Java, XML,
Gradle, tes, README). Yang **sengaja tidak masuk repo**:

- Model Qwen2.5-0.5B `qwen25-05b-q8.task` (546.660.344 byte, Apache-2.0,
  SHA-256 `e608953f169aeb1bd7b9155fec2559825e08453fc209b84eda3a781ed0452fd2`)
  — unduh dari litert-community (Hugging Face) dan letakkan di
  `app/src/main/assets/`; verifikasi ukuran + hash sebelum build.
- Aset RAG v6 `app/src/main/assets/rag6/` (±1,4 MB .gz + manifest) —
  korpus proyek, disediakan terpisah dari arsip lokal pemilik; loader
  memverifikasi SHA-256 tiap shard terhadap manifest sebelum parsing.
- Gambar maskot/avatar/ikon (PNG/JPG) — aset biner proyek, disediakan
  terpisah; path yang diharapkan: `app/src/main/assets/maskot_rusa.png`,
  `app/src/main/res/drawable-nodpi/avatar_rusa_*.jpg|png`,
  `app/src/main/res/mipmap-*/ic_launcher.png`.
- APK/AAB hasil build, `manual/` (deps .aar/.jar, work, keystore),
  `sdk/`, `gradle-8.9/`, `emu/`, dan kunci tanda tangan apa pun.
  Keystore rilis TIDAK ada di repo; tanpa keystore yang sama, APK hasil
  build ulang tidak bisa update di atas instalasi lama.

Bukti rilis 3.41 (dibangun lokal, bukan dari repo ini):
APK `RusaAi-OnDevice-3.41.apk` 577.805.431 byte, versionCode 53,
SHA-256 `03bd030d7a198ade686b95b03c9ccbad9db622fab0a15f4099a821db00309863`,
LogicTest 1641 PASS. Modul StatistikPemakaian ditulis Dot (ChatGPT),
di-QC dan diintegrasikan Muse; klaim uji Dot 63/63 gagal verifikasi
independen (nyata 45/45 sesudah perbaikan 1 baris konstanta uji).
Install/tampilan di HP nyata NOT VERIFIED.

Build ulang (ringkas): siapkan Android SDK 35 + JDK 17, letakkan model
dan aset di path di atas, lalu `./gradlew assembleRelease` atau jalur
manual aapt2/d8/apksigner pemilik proyek. Jalankan gerbang tes dulu:
compile `MainActivity.java` + `StatistikPemakaian.java` +
`test/LogicTest.java`, jalankan `id.rusaai.ondevice.LogicTest` — build
berhenti bila tes gagal.

## Kalkulator bisnis lokal (uji, bukan rilis produksi)

Buka **Analisis bisnis → Kalkulator bisnis** atau tulis `@presisi`.
Perintah `@affiliate` dan `@afiliasi` langsung membuka rumus dampak mitra.
Tidak ada model atau akun luar yang diperlukan untuk menghitung di panel ini.

Contoh teks setelah perintah:

    @presisi Harga Rp500 ribu diskon 5% kemudian 20% dari sisa. HPP Rp190 ribu. Margin?

1. Cocokkan rumus yang diusulkan dan setiap isian dengan sumbernya. Pembaca
   teks terbatas pada bentuk tertentu dalam bahasa Indonesia. Urutan, satuan
   atau arti yang berbeda bisa membuat usulan meleset. Jangan tempel nama
   pelanggan, token, kredensial, atau data pesanan mentah.
2. Kalau belum cocok, pilih rumus manual. Ganti rumus akan menghapus isian
   hitung. Rupiah dan jumlah diisi bulat tanpa separator; persen memakai koma
   (contoh 7,5). Untuk saldo dua gudang gunakan TTTTBBHH, atau hari 1–31
   jika semua tanggal ada pada bulan yang sama dan valid.
3. Ketuk **Hitung dari isian**. Contoh di atas menghasilkan harga setelah
   diskon Rp380.000, laba kotor Rp190.000, margin 50%, markup 100%.
   Mengedit isian membatalkan hasil lama. Data panel dibersihkan ketika
   ditutup atau aplikasi masuk latar belakang.

Rumus mencakup kohor dan retur, ROAS impas dan akuisisi, diskon bertingkat,
komisi dan kontribusi tambahan. Margin memakai harga jual sebagai penyebut.
Perhitungan tambahan iklan dan affiliate mengasumsikan grup berukuran sama dan
sebanding. Biaya komisi mitra diterapkan pada semua order kelompok mitra,
bukan hanya selisih order. Hasil desimal ditampilkan dengan maksimal dua
angka di belakang koma; batas diskon diperiksa sebelum pembulatan.
Tidak ada pembayaran, perubahan anggaran, pengiriman atau izin otomatis.

**Ruang lingkup.** Pembaca teks hanya membantu mengisi formulir, tidak
menjawab soal bebas dan tidak mengubah bobot Qwen. Uji rumus dengan
`bash test/run-jvm.sh` dari direktori ini. Uji layar simulasi dengan
`gradle :app:testDebugUnitTest` (Robolectric, API 26 dan 35).
Pemeriksaan build: `gradle :app:assembleDebug :app:lintDebug`.
Gunakan SDK dan model yang diverifikasi terpisah untuk uji perangkat.
