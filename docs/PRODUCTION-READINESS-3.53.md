# RusaAi 3.53 — release gate audit
30 Desember 2026 (WIB). **NO-GO untuk rilis publik; GO untuk uji pilot
terisolasi.** Tidak menggunakan skor persentase untuk menggantikan gate
wajib. APK pilot 3.53 tetap identik; audit menambahkan dan mengoreksi
harness/prosedur pengujian, bukan mengubah sumber aplikasi.

## Bukti eksekusi tambahan
| Pemeriksaan | Status | Bukti |
|---|---|---|
| Root aplikasi Python/Verity/Web | PASS | `python -m unittest discover -s tests -v`: 322/322, 21.131s; server SSE Verity nyata di loopback, workspace sintetis |
| Pagar CI + cold boot | PASS | `python scripts/cek_pagar_ci.py --clean-boot` |
| Pemindaian pola rahasia | PASS terbatas | 0 temuan source termasuk Java/Kotlin/XML/notebook, tidak membuktikan ketiadaan semua rahasia/histori Git |
| Oracle aritmetika independen | PASS | 10.000/10.000 |
| Oracle margin/diskon/pajak independen | PASS | 10.000/10.000 dengan integer rounding |
| Persetujuan paralel | PASS | 100/100 ronde, 16 thread/ronde, hanya satu consume |
| JVM Android | PASS | 1687/1687, statistik 45/45, tindak lanjut 47/47, HTTP Flow 56/56, prompt 15/15, keamanan 25/25, deterministic 55/55 |
| Kontrak UI sumber | PASS | 68/68, bukan perangkat |
| Colab | PASS terbatas | 29/29 recovery, 6/6 guard, mount Drive sintetis |
| Parser HP fisik | PASS terbatas | 11/11 fixture, bukan perangkat |
| Model asset asli | PASS | 546660344 byte, SHA-256 e608953f169aeb1bd7b9155fec2559825e08453fc209b84eda3a781ed0452fd2 |
| Gate asset produksi | BLOCKED | `test/run-jvm.sh --verify-assets` exit 1: manifest RAG v6 resmi belum ada |
| Gate signing produksi | BLOCKED | `test/verify-signing.sh` exit 1: konfigurasi/signing rilis tidak terverifikasi |
| Gate signing fixture | PASS | 5/5, kunci sintetis saja |

Koreksi prosedur: scanner sebelumnya tertinggal Java/IPYNB dan dapat
mengabaikan credential pattern karena kata "test" pada komentar;
sekarang credential-format tidak mendapat pengecualian seperti itu.
Fixture control plane memakai rahasia acak, bukan secret tetap.
Tes Verity sebelumnya membutuhkan path VPS lama dan server hidup;
sekarang memulai server asli SSE terisolasi, memverifikasi hash file
sintetis dan membersihkan proses. Skrip HP 3.53 awal salah menganggap
semua balasan sebagai inferensi; sekarang membedakan tiga perintah kode
dan sepuluh draf model. Python 322/322 sudah dijalankan; peringatan
ResourceWarning dari beberapa fixture lama belum seluruhnya dibereskan.

## Bukti build sebelumnya (APK tidak berubah pada audit ini)
- [CI native 3.53 5/5](https://github.com/StrategyG/RusaAi/actions/runs/52611164622)
- [APK ARM64 runtime](https://github.com/StrategyG/RusaAi/actions/runs/52610288885),
  satu inferensi asli dan dua hasil deterministik lulus Android 15
  **native bridge**, bukan HP ARM64 fisik.
- [Dossier QC 3.53](QC-DETERMINISTIC-RUSAAI-3.53.md)
- APK SHA-256 93587db212af5cdeca82ac1ccbd7ed060a78e92a6bce8469e980b1a7e20f86bb,
  ZIP SHA-256 32bed2cb2850a7cdecf5a0e6d3327975f63ded3e6cd59cfb4762c19dfc96edbb.
- Android manifest backup dimatikan, cleartext default ditolak kecuali
  loopback yang ditetapkan, receiver jadwal/provider tidak exported.
  Ini review sumber bukan penetapan keamanan penuh.
- Model asli [Qwen](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct)
  dan [LiteRT edition pin](https://huggingface.co/litert-community/Qwen2.5-0.5B-Instruct/blob/a63e639/README.md)
  menyatakan Apache-2.0. Aplikasi memiliki halaman atribusi;
  dependency/SBOM dan dokumen privasi distribusi masih butuh review.

## Gate wajib yang masih terbuka
1. **Release asset**: pemilik harus menyediakan manifest RAG v6 dan
   shard/report resmi, serta pin SHA-256 independen. Jangan buat dummy
   atau hapus gate diam-diam. Jika pemilik memutuskan scope Core tanpa
   RAG, keputusan produk dan fitur deaktivasi harus terdokumentasi dan diuji.
2. **Owner signing**: operator rilis menyetel keystore dan pin
   sertifikat pada runner aman, jangan tempel key/password di chat; uji
   upgrade dan retention data dari versi rilis sebelumnya.
3. **HP fisik native ARM64**: setidaknya API 26/30/33/35 test matrix,
   install/upgrade aman, 10 draf lokal, 3 hitungan/fact-card, RAM/baterai,
   suhu, Stop/timeout/rotate/restart/TalkBack/alarm/Doze/16KB.
   Skrip `python3 scripts/qc-hp-rusaai353.py --serial <device> --isolated-test-device --out qc-hp.json`
   setelah pemilik menyiapkan HP uji dan airplane mode + WiFi off.
   Jangan gunakan perangkat dengan chat/draf pribadi.
4. **Drive nyata**: login manual, izin Drive oleh pemilik, buat proyek
   uji sintetis, simpan, Disconnect and delete runtime, buka lagi,
   Pulihkan ID yang sama dan bandingkan hash. Tidak ada backend VPS
   Colab gratis/tunnel/background 24 jam.
5. **Integrasi eksternal nyata yang diotorisasi** (A2A/MCP/OAuth) pada
   endpoint uji yang sah, tanpa produksi klien; kasus reject/cancel,
   challenge, token kedaluwarsa dan duplikasi. Fixture tidak membuktikan
   layanan eksternal.
6. **Soak 2 jam** dan instalasi ulang di laptop i5/8GB target jika
   workflow laptop termasuk scope produksi. Benchmark kode 64MiB tidak
   membuktikan latensi Qwen di hardware target.
7. **Kualitas dan publikasi**: dataset uji draf model, abstention,
   privasi, audit dependency/izin, review legal dan user acceptance.
   Router keyword bukan jaminan setiap parafrase kritis tertahan.
   Tidak ada publikasi Play, deployment, atau penandatanganan otomatis.

Keputusan: **tes yang benar-benar dijalankan lulus sesuai lingkup,
tetapi rilis produksi ditahan oleh gate yang belum dapat diuji.**

## Audit lanjutan: tombol penyambungan ulang Flow
CI tambahan [52614290969](https://github.com/StrategyG/RusaAi/actions/runs/52614290969)
percobaan pertama: 4/5 job lulus; Flow native gagal pada re-pair.
Enam skenario sebelumnya lulus, namun hanya satu pairing tercatat
(setelah tap re-pair yang diharapkan), sehingga ini bukan PASS.
Screenshot menunjukkan tombol Sambungkan di layar saat gagal. Bukti
ini tidak membuktikan penyebab tepat; audit sumber menemukan bahwa
tombol dapat terlihat aktif walaupun `flowBusy` membuat handler
mengabaikan tap selama pemeriksaan status.

Kandidat koreksi: tombol dinonaktifkan selama status/pair/wake berjalan
dan diperbarui di akhir. Tidak menambah retry, tidak menghapus persetujuan,
tidak mengubah token atau alamat. Tes native mempertahankan pemeriksaan
satu re-pair yang eksplisit, menahan satu respons status sintetis untuk
membuktikan tombol benar-benar nonaktif, lalu melepaskan respons,
memeriksa status autentik, dan menguji tap tunggal setelah kontrol siap.
Bukti lokal: fixture hold 9/9 dan kontrak UI sumber 70/70 PASS.
**Build, runtime dan QC native kandidat koreksi masih menunggu CI.**
APK yang dibagikan sebelumnya tidak otomatis berubah. Gate produksi
lainnya tidak berubah; status rilis tetap NO-GO.

### Hasil kandidat 8d466659, 30 Desember (WIB)
- Android CI 52676332498: 4/5 job PASS; bukti native busy gagal
  karena hold fixture 12 detik habis sebelum pemeriksaan UI selesai.
  Pairing masih satu, chat dua, nol auth error. Screenshot hasil
  menunjukkan status gagal dan tombol Periksa lagi; bukan bukti
  bahwa tombol sibuk benar-benar nonaktif.
- Preflight 52676332528 PASS; APK ARM64 runtime 52676332418 PASS.
- Koreksi harness lanjutan mempertahankan assertion nonaktif dan
  menambah sentuhan nyata saat nonaktif (tidak boleh mengirim atau
  pairing). Fixture loopback mengirim whitespace JSON valid secara
  bertahap dengan batas 60 detik hingga dilepas, sehingga inspeksi
  dapat selesai tanpa memperpanjang timeout produksi. Bukti UI
  selama hold juga disimpan. Tidak ada perubahan sumber APK pada
  koreksi harness ini. Menunggu CI native ulang, **bukan rilis**.

### Temuan UI nyata, CI 52678473835 (30 Desember 11:29 WIB)
Preflight 52678473870 PASS. Flow native tetap gagal walau status
sintetis terbukti masih ditahan; screenshot dan hierarchy menunjukkan
kartu Flow berada di bawah viewport, bukan bukti bahwa tombol masih
aktif. Kontrol pairing tidak dapat dilihat. Perbaikan aplikasi:
navigasi setelah dialog tindakan dismiss, lepaskan fokus composer
tanpa menghapus draf, buka kartu dari atas, status di baris tersendiri
dan aksi utama sebelum panduan lengkap. Peringatan server milik
pengguna dan Colab gratis manual tetap tampil sebelum aksi.
Tes native kini wajib melihat tombol nonaktif tanpa scroll manual
saat membuka panel, melakukan satu tap nonaktif tanpa permintaan,
lalu satu pairing setelah status pulih. Kontrak sumber 72/72 lulus;
build, runtime dan tes native kandidat baru belum terverifikasi.


## QC final kandidat Flow, 30 Desember 2026 11:39 WIB
Commit sumber APK: `fb2ce9592ebe04bf156e9c7e904566562e7ef088`.
- [CI Android 52679579656](https://github.com/StrategyG/RusaAi/actions/runs/52679579656): **5/5 job PASS**; Flow native **9/9** (termasuk tombol disabled pada status tertahan tanpa scroll, tap tidak mengirim, re-pair tepat sekali); VPS native **8/8**, Colab manual native **6/6**, deterministic native **6/6**. UI-only emulator untuk skenario konektor; server lokal sintetis, bukan VPS/Colab nyata.
- [Preflight 52679579723](https://github.com/StrategyG/RusaAi/actions/runs/52679579723): PASS.
- [APK runtime 52679579643](https://github.com/StrategyG/RusaAi/actions/runs/52679579643): PASS, instalasi APK ARM64 di Android 15 native bridge (bukan HP fisik), aritmetika 14 dan 5 tepat, inferensi lokal nyata berhasil.
- Model dibundel sesuai pin. APK SHA-256 `6b7e4b2051d3d7b64fae96840089edb757a224091b34b9670ac197bbb6ca0d22`; artifact ZIP SHA-256 terlapor oleh CI `15ce66ba78f1408bbee184d3b15a3a5764901368d80a570bba7e7625b29fe030`. Ini debug pilot, bukan APK dengan signing pemilik.
- Keputusan: **100% PASS dalam lingkup tes Mode Flow emulator (9/9, VPS 8/8, Colab 6/6)**. GO pilot terisolasi. Rilis publik tetap **NO-GO** sampai gate HP fisik, RAG resmi, signing pemilik, Drive nyata dengan izin, integrasi eksternal sah dan kualitas terpenuhi.
