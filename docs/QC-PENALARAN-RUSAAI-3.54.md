# RusaAi 3.54 — penalaran terstruktur & keputusan deterministik
Kandidat pilot Android versionCode 68. Model HP tetap Qwen2.5-0.5B;
tidak ada klaim peningkatan parameter atau akurasi model.

## Penggunaan
- Di menu @ pilih Analisis mendalam. Contoh:
  `@analisis susun rencana membuat aplikasi inventaris offline, data yang diketahui: satu operator, batas RAM rendah. Bandingkan dua pendekatan dan cara mengujinya.`
  Tujuh bagian: tujuan, data, asumsi, opsi, risiko, uji, kesimpulan.
  Di HP, batas token dan RAM tetap berlaku (hasil pendek mungkin tidak lengkap).
  Mode Flow eksternal: satu permintaan, pratinjau payload tambahan persis,
  persetujuan terikat, tidak ada retry POST atau eksekusi model. Keluaran
  yang kurang bagian diberi label, bukan otomatis dianggap benar.
- Colab gratis: notebook Analisis 3.54 (pin commit
  c18d06fa06510de5b40f6a2a5c3fbed9c249dab1), manual login dan Run,
  maksimum 512 token keluaran analisis, budget input dibatasi dengan
  cadangan ChatML, satu panggilan per Run; model CPU sama. Draf
  clipboard berlabel analisis hanya setelah pratinjau tepat dan izin.
  Notebook checkpoint 3.53 tetap kompatibel, gunakan hasil yang
  diperiksa pengguna sebagai artefak dan jangan otomatis menandai selesai.
- `@banding` memakai data pengguna saja, tanpa model atau koneksi. Contoh:
  ```
  @banding
  tujuan=pilih cara kerja
  kriteria=cepat:3;privasi:5
  opsi=HP|4,5|lulus|nilai contoh pengguna
  opsi=Colab|5,2|belum|uji koneksi belum ada
  ```
  Bobot 1–10; skor 0–5 (lebih tinggi lebih baik). Gate belum/gagal
  menahan opsi dari ranking. Minimal dua opsi lulus untuk rekomendasi.
  Bobot × skor, selisih peringkat, serta sensitivitas semua perubahan satu
  bobot ±1 dihitung tepat oleh kode. Bila seri atau data kurang, abstain.
  Kata lulus dan bukti adalah data yang diisi pengguna, bukan hasil audit
  otomatis. Simulasi tidak menjalankan tindakan bisnis.

## QC lokal nyata
- JVM regression 3.53 tetap dijalankan; Penalaran 354 **38/38 PASS**:
  validasi, gate, skor, seri, sensitivitas, label, batas input dan kritis.
- Kontrak UI sumber **76/76 PASS** (bukan emulator).
- Colab reasoning **14/14 PASS** dengan AST fungsi notebook asli dan
  model fixture; checkpoint 29/29 dan guard 6/6 tetap lulus.
- Secret scanner 0 temuan; bukan jaminan audit keamanan penuh.
- Build debug APK, runtime model, Flow 10/10, VPS 9/9, Colab dan
  deterministic native 8/8 adalah target CI yang BELUM terverifikasi
  pada saat commit ini. Tidak mencampur PASS lama dengan 3.54.
- Kualitas bahasa/kelengkapan aktual model 0.5B belum terukur pada
  dataset representatif; format lengkap bukan fakta benar. Gate
  fisik ARM64, RAG resmi, signing pemilik, real Drive/integrasi sah
  masih terbuka. **NO-GO rilis publik**.

## Pinned source and tests
Notebook [3.54 gratis](https://colab.research.google.com/github/StrategyG/RusaAi/blob/c18d06fa06510de5b40f6a2a5c3fbed9c249dab1/colab/RusaAi_Gratis_Analisis_354.ipynb).
CI memeriksa pratinjau persis dan kiriman tunggal ke fixture lokal, matrix
lokal dari composer, dan intent notebook pin. Tidak menyamakan fixture
dengan Colab, VPS, A2A atau Google Drive live.

## QC final 3.54 (30 Desember 2026)
Semua 5/5 job Android CI 52723362917 PASS, Flow 10/10, VPS 9/9, Colab manual 6/6 dan deterministic native 8/8. Preflight 52723362932 PASS. ARM64 runtime 52723362933 PASS di Android 15 native bridge, instalasi versionCode 68, hitungan 14 & 5, model draf nyata non-kosong. APK SHA-256 `33a274d7bdc43888bc4081e673ca72064d9610ccc8d35e6803700547a85d495f`. Artifact model ZIP 18229493350, digest GitHub sha256:39803268c63715e2ee0caee40f413063dd6b893fb4c58f37eb46bdc9ab1c9f59. Kandidat 3.55 sedang diuji sesuai permintaan terbaru pengguna, sehingga 3.54 dipertahankan sebagai fallback CI; tidak dianggap sebagai besaran mutu semantik model atau rilis produksi.
