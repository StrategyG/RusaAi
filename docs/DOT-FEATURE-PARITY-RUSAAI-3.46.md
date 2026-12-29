# RusaAi 3.46 — audit fitur dan batas arsitektur lokal

Target pengguna: pengalaman seperti Dot, Qwen2.5-0.5B di Android, tanpa
API berbayar atau server wajib. Kesetaraan 100% tidak boleh dihasilkan dengan
menghapus butir cloud dari penyebut atau menandai butir sebagian sebagai penuh.
Ketersediaan kode bukan bukti perangkat. Dalam versi ini UI lama yang menyebut
cakupan konsep 100% diganti status implementasi yang jujur.

## 25 kategori implementasi
| Kategori | Status | Batas |
|---|---|---|
| Ingatan persisten | Ada | HP dan brankas opsional; bukan memori lintas layanan |
| Agent latar paralel | Sebagian | antrean bergiliran, bukan paralel independen |
| Komputer cloud/browser/takeover | Belum tersedia | Colab opsional bukan server selalu hidup |
| Latar 24 jam | Belum tersedia | HP mati/app dihentikan, tugas tidak terus berjalan |
| Integrasi 4000+ aplikasi | Belum tersedia | MCP/agent opt-in individual, bukan katalog Dot |
| Jadwal berulang | Sebagian | alarm Android, izin/doze dan uji HP fisik |
| Konten & produktivitas | Ada | draf/template lokal |
| Asisten rapat | Ada | analisis catatan/transkrip yang diberikan |
| Izin, keamanan, aturan | Ada | gerbang lokal; bukan audit keamanan penuh |
| Banyak kanal | Sebagian | chat dan bagikan manual, bukan chat eksternal |
| Riset proaktif | Sebagian | sumber user, pemeriksaan ketika aktif |
| Catatan aktivitas | Ada | kronik lokal |
| Komputer lokal | Sebagian | HP; bukan kendali desktop |
| Banyak komputer | Sebagian | daftar status sambungan pilihan |
| Personalisasi tampilan | Ada | lokal |
| Email sendiri | Belum tersedia | tidak ada mailbox atau pengiriman otomatis |
| Panggilan suara | Sebagian | STT offline jika tersedia/TTS lokal, bukan telepon dua arah |
| Identitas/perilaku | Ada | instruksi lokal, model terbatas |
| Jenis memori terpisah | Ada | lokal |
| Aturan per tindakan | Ada | gerbang deterministik |
| Tiga mekanisme kerja | Ada | kerja, jadwal, pantauan lokal |
| Pusat privasi | Ada | lokal |
| **Daftar tindak lanjut pribadi** | **Ada, baru** | CRUD, tanggal opsional, selesai/tertahan, restart, tanpa penjadwalan otomatis |
| **Ringkasan percakapan** | **Sebagian, baru** | cuplikan ekstraktif terbatas; bukan ringkasan semantik Dot |
| **Balas pesan tertentu** | **Sebagian, baru** | kutipan masuk draf yang bisa diedit, tidak dikirim otomatis |

Daftar ini tidak menyatakan skor QC visual, keamanan, atau model. Fitur
yang belum tersedia tidak dilonggarkan dengan menghubungkan layanan luar.

## Implementasi baru dan keamanan
- `TindakLanjut346.java`: format ketat, ID unik, maksimal 200 butir,
  tanggal kalender divalidasi, duplikasi ditolak, data rusak tidak ditimpa,
  pencarian/sortir, state selesai/tertahan/buka kembali.
- Simpan melalui `dashPrefs` dan kunci sensitif brankas. Commit lalu baca
  ulang sebelum memberi hasil berhasil. Tidak ada task luar, alarm
  otomatis, isi task di prompt kerja, atau kiriman otomatis. Cadangan proyek
  lama tidak mencakup daftar baru. Jika brankas tidak diaktifkan, data
  berada di preferensi app lokal, bukan klaim enkripsi menyeluruh.
- Perintah eksplisit `tindak lanjut: ...` dan `daftar tindak lanjut`
  diproses sebelum model/Flow. Chat sementara/terkunci menolak perubahan;
  aturan tulis dan kontrak diperiksa sebelum aksi dan saat konfirmasi.
  Hapus memakai konfirmasi terpisah. Tidak mengeksekusi keluaran model.
- Judul chat membuka ringkasan read-only dari percakapan aktif; mode
  sementara hanya mengambil pesan sementara di RAM. Dialog ditutup saat
  pause/lock/pindah panel; tidak membuat catatan hasil.
- Tindakan pesan “Balas pesan ini” mengisi draf kutipan, tidak mengirim.
  Konfirmasi mengganti draf lama tetap berlaku.
- Tidak ada pembaruan model, layanan berbayar, kredensial, atau integrasi baru.

## Verifikasi
Jalankan JVM dan parser, CI APK/lint, 6 kombinasi layar emulator dan
smoke fitur baru di emulator x86_64 sekali pakai dengan data sintetis.
Fitur list/summary/reply diuji tanpa model di emulator; model Qwen asli
ARM64, izin sistem, baterai dan integrasi eksternal harus diuji terpisah.
Release tetap fail-closed: aset RAG asli, pin sertifikat dan uji HP fisik.

## Bukti hasil 30 Desember 2026 WIB
Source commit `359237c4c77af3e2775703618557db18aa355245`,
[CI #15](https://github.com/StrategyG/RusaAi/actions/runs/52546732043)
kedua job selesai sukses.

- JVM regresi 1687 PASS, 0 FAIL; statistik 45/45; TindakLanjut346 47/47
  (juga dieksekusi langsung dengan javac 17); source UI 47/47;
  fixture parser 7/7, piksel 2/2; signing sintetis 5/5; lint 0 error, 324 warning.
- Android 35 x86_64 native UI 6/6, 320/360/412dp x terang/gelap.
- Native fitur baru 7/7: summary kosong, command eksplisit membuat daftar,
  selesai, persist setelah force-stop/restart, buka lagi/tertahan, batal hapus
  dan hapus terkonfirmasi, summary dengan pesan asli serta kutipan tanpa kirim.
  Bukti screenshot/smoke artifact 18154679002, ZIP SHA256
  `4e344dbafe5962077df1a53d6e48334f4f9634ccceab52c772615bcc4c29476e`.
- APK pilot ARM64 dari artifact CI 18155476637 (ZIP SHA256
  `1e91476961eceeea5b2aa41a79f0d11fbe42ac80f670a40005fe10b585cea662`).
  Model asli yang sesuai pin disertakan, APK size 576401081 byte,
  SHA256 `fcdd0435e836b540feeb2d28b65f076e73c1727ade45cf818324874827f9134c`,
  zipalign 16KB, debug signing v2/v3 terverifikasi. Key uji baru; tidak untuk
  upgrade resmi atau pilot lama dengan key berbeda.
- Katalog 25 kategori: 12 ada, 9 sebagian, 4 belum tersedia.
  **100% PASS hanya suite yang dijalankan, bukan kesetaraan seluruh Dot.**
  Uji fisik ARM64, inferensi Qwen, suara, alarm, font/TalkBack, daya,
  RAG resmi dan signing pemilik tetap gerbang produksi terpisah.
