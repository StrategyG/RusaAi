# RusaAi 3.53 — Deterministic-First
APK pilot ARM64, Java Android, versionCode 67. Model Qwen2.5-0.5B asli
tetap lokal; Colab gratis interaktif. Tidak ada VPS atau API berbayar
yang dibuat. Proyek tetap pada branch pengembangan, bukan release publik.

## Alur kerja nyata
1. Dari chat, pilih @ → Kerja presisi, atau ketik `@kerja`.
2. `@hitung 0.1+0.2` → 0.3 melalui BigDecimal; tidak menyalakan model.
3. `@margin modal=50000 harga=100000 qty=2 diskon=10 pajak=11`
   → bruto Rp200000, diskon Rp20000, pendapatan sebelum pajak Rp180000,
   pajak input Rp19800, tagihan Rp199800, modal Rp100000, laba kotor
   Rp80000, margin 44.44%. Tarif input eksplisit, bukan hukum pajak.
   Pembulatan rupiah per transaksi HALF_UP. Tidak menulis transaksi.
4. `@faq privasi|colab|model|a2a|persetujuan` membaca kartu fakta tetap;
   bila tidak ada, abstain. Pertanyaan bisnis kritis yang tidak cocok
   rute deterministik ditahan, bukan ditebak.
5. Jalur obrolan biasa dan worker tetap tersedia sebagai **draf AI belum
   diverifikasi**, bukan bukti eksekusi atau QC. Pertanyaan kritis
   yang terdeteksi tidak diteruskan kepada model.
6. Flow, agent A2A, MCP, clipboard Colab: pratinjau tujuan, metode, isi
   protokol; sha256 atas bidang berbingkai panjang, approval in-memory
   hanya 120 detik, satu kali, cek ulang sebelum kirim, secret/privacy
   gate dan epoch konteks/kill. Tidak ada approval terbawa restart.
   Perubahan data chat lokal menghanguskan persetujuan pembaruan data,
   dan persetujuan antrean lokal baru diminta pada eksekusi.
7. A2A card dan endpoint harus satu origin; redirect ditolak, tidak
   mengulang POST atau poll gagal; HTTPS kecuali loopback/emulator uji.
   A2A hasil hanya data. Killing di HP tidak dapat menarik kembali
   pekerjaan yang sudah diterima server. Google OAuth kedaluwarsa
   perlu sambungkan ulang; tidak refresh diam-diam.
8. Tetap gratis interaktif: [Colab draf](https://colab.research.google.com/github/StrategyG/RusaAi/blob/815a297e249b8af5c853d76fda46217d12ec6056/colab/RusaAi_Gratis_Satu_Run_353.ipynb),
   [Flow checkpoint Drive](https://colab.research.google.com/github/StrategyG/RusaAi/blob/815a297e249b8af5c853d76fda46217d12ec6056/colab/RusaAi_Flow_Checkpoint_353.ipynb).
   Kedua notebook menahan input kritis sebelum model disiapkan; pekerjaan
   hitung dilakukan di APK, lalu hasilnya bisa disimpan manual ke jurnal.
   Jurnal schema 1 dan folder Drive 3.52 tetap kompatibel. User login,
   izin Drive, Run dan perpindahan hasil manual.

## Uji nyata lokal
`cd android-ondevice; JAVA_HOME=<jdk17> bash test/run-jvm.sh`
Regresi JVM 1687/1687, statistik 45/45, tindak lanjut 47/47, transport Flow 56/56, prompt 15/15, resource/RAG/consent 25/25; modul baru 55/55 PASS:
BigDecimal, slot wajib, batas, margin/diskon/pajak, FAQ yang tidak ada,
approval tujuan/metode/payload/TTL/epoch/replay, credential canary,
A2A HTTP loopback nyata (satu origin berhasil, origin berbeda/redirect
tidak dikirim, 401/429/503 nol retry, kill nol request).

`python3 test/ui-contract344.py`: 68/68 PASS (kontrak sumber, bukan UI).
`python3 colab/test_checkpoint352.py`: 29/29 PASS.
`python3 colab/test_deterministic353.py`: 6/6 PASS (kode notebook asli,
mount disimulasikan; tidak menjalankan Google/LLM untuk input kritis).

Benchmark sintetis terpisah di komputer Dot dengan JDK17, -Xmx64m,
20.000 kalkulasi margin identik diverifikasi:
```
20000/20000 exact margin calculations, 1.555 s, 12866 ops/s, max Java heap 64 MiB
```
Ini bukan benchmark laptop i5 gen-6, bukan latensi aplikasi atau LLM,
dan bukan soak test dua jam. Tidak ada GPU atau panggilan model dalam
benchmark tersebut.

## Batasan
- Router kata kunci/pola bukan filter semantik sempurna; tidak menjamin
  semua permintaan kritis yang diparafrase akan tertangkap. Draf model
  bebas bisa salah. Jangan gunakan sebagai keputusan angka/kebijakan.
- FAQ versi ini kartu fakta produk bawaan, bukan basis fakta pelanggan
  dari RAG. Tidak membangun RAG/MCP tambahan. Jalur eksternal yang ada
  diuji dengan fixture, bukan akun produksi, tidak menyimpan data klien.
- Approval di jalur pratinjau tidak mencakup seluruh kemungkinan
  transaksi manual di layanan eksternal. Permintaan yang sudah keluar
  mungkin berakhir di server; jangan mengulang tanpa cek status.
- Belum uji live Google Drive 3.53, agen A2A pihak ketiga, perangkat HP
  ARM64 fisik, laptop i5 8GB soak 2 jam, instalasi ulang <=15 menit,
  signing pemilik, corpus RAG resmi, atau kualitas model menyeluruh.
  Tidak ada klaim 100% siap production.

## CI final dan APK terverifikasi
Sumber aplikasi yang dibangun: commit 70b26e265807b520a67464b6942cdf090e3264a1.
[Runtime APK ARM64](https://github.com/StrategyG/RusaAi/actions/runs/52610288885):
compile/signature/zipalign, install dan launch sukses pada Android 15 native bridge,
dua hitungan deterministik 14 dan 5, satu draf inferensi lokal asli.
Model 546660344 byte cocok pin. Ini emulator x86_64 dengan translasi
ARM64, bukan performa perangkat fisik. Artifact 18182319308:
ZIP 458532275 byte SHA-256
32bed2cb2850a7cdecf5a0e6d3327975f63ded3e6cd59cfb4762c19dfc96edbb.
APK 576663015 byte SHA-256
93587db212af5cdeca82ac1ccbd7ed060a78e92a6bce8469e980b1a7e20f86bb.
ZIP CRC dan hash APK cocok setelah unduhan. Penandatanganan debug pilot,
bukan signing pemilik. Tidak ada model/asset produksi palsu.

[CI final](https://github.com/StrategyG/RusaAi/actions/runs/52611164622): 5/5 job lulus
(source debug, native UI, Flow, VPS fixture, Colab/Deterministic fixture).
Lint 0 error, 327 warning. Job 162801470254:
```
COLAB MANUAL NATIVE SMOKE 6/6 PASS
NATIVE 353 PASS decimal exact via chat
NATIVE 353 PASS margin exact via chat
NATIVE 353 PASS closed fact card
NATIVE 353 PASS unknown fact abstains
NATIVE 353 PASS unstructured critical query withheld
NATIVE 353 PASS model file absent
DETERMINISTIC NATIVE 6/6 PASS
```
Artifact bukti native 18181843434, SHA-256
cc3e10eb3005cee67dcbb171adcf320c96d40503c04d4450e3bc3f92ff97cf46.
Kandidat pertama gagal compile karena penjaga epoch terpasang pada pembaca
asset lokal (bukan unduhan). Diperbaiki sebelum build APK akhir.
Percobaan native sebelum CI final lulus 5 skenario baru, tetapi langkah
akhir `ls files` gagal karena folder belum dibuat. Test diganti cek
`run-as pwd` + `test -e files/qwen25-05b-q8.task`, bukan melonggarkan
pagar. Commit QA 40d1fa133dd696d92665e421e92a5d20bf1ae158 tidak mengubah
sumber aplikasi. CI final membuktikan model file belum ada pada fixture
source-only; APK asli diuji terpisah di runtime di atas.

Benchmark dapat diulang dari root repo:
```sh
mkdir -p /tmp/rusa-bench
javac -d /tmp/rusa-bench android-ondevice/app/src/main/java/id/rusaai/ondevice/Deterministik353.java scripts/Bench353.java
java -Xmx64m -cp /tmp/rusa-bench id.rusaai.ondevice.Bench353
```
