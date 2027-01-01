# RusaAi Core 3.61 RC7: akun lokal dan bantuan presisi

**Kandidat untuk pengujian, bukan rilis produksi.** Cabang ini melanjutkan
basis Android PR #160. Perubahan mencakup penguatan perhitungan bisnis,
pustaka PDF, akun per toko dan bantuan terstruktur. Tidak ada perubahan bobot
model, sambungan akun platform, pembelian, atau publikasi otomatis.

## Batas penggunaan

- Paket mandiri `id.rusaai.ondevice.bisnis.rc160g`, kode 83, ARM64.
  Jangan menghapus aplikasi lama. RC7 bukan jalur migrasi dari paket lama.
- Ketik `@akun` dari chat biasa. Pembuatan brankas baru diproses tanpa
  mengaktifkan sesi lebih dulu. Ketika pemilik mengonfirmasi bahwa kode
  pemulihan sudah disimpan lalu menekan **Selesai**, aplikasi memeriksa
  status sesi dan kembali ke akun toko. Pembatalan, kedaluwarsa, atau
  keluar sebelum komit membatalkan penyiapan sementara. Pengunci otomatis
  brankas yang sudah ada tidak diubah.
- Buku hanya berisi catatan manual dalam satu brankas. Peran bukan izin
  platform. Tanggal pemeriksaan bukan verifikasi login. Gunakan data fiktif.
  Jangan masukkan sandi platform, OTP atau token ke chat.
- `@tepat` memberi saran menu, memeriksa kolom, mengambil satu nilai atau
  menyiapkan draf singkat. Contoh: `@tepat cek produk, stok | produk: teh`.
  Fitur ini memakai aturan lokal, tidak memanggil model atau membuka akun.

## Hasil lokal untuk kandidat yang diuji

| Pemeriksaan | Hasil dan batas bukti |
| --- | --- |
| Java | 1.698/1.698 logika inti; 120/120 buku dan 1.404 kombinasi; 338/338 bantuan presisi |
| DEX diterjemahkan ke JVM | 274/274 simulasi: 124 regresi, 50 kunci, 10 timer, 50 penyiapan, 40 bantuan presisi. Bukan uji HP fisik. |
| Buku sintetis | 24 putaran untuk 576 akun, 2.500 langkah acak dengan 250 simpan/buka; 4 proses JVM untuk ganti sandi dan pemulihan |
| Biner | Build release dengan sertifikat uji, pemeriksaan v2, integritas model, ABI ARM64, DEX dan ZIP. Tidak ada kunci privat atau model di Git. |
| Qwen di CPU Linux | 200 pasang soal sintetis. Dengan instruksi biasa, 0/200 pasang benar di kedua bentuk; dengan contoh per kategori, 42/200. Keduanya di bawah syarat 190/200. Bukan tes sampling MediaPipe di HP. |

Jumlah tes antarkelompok tidak dijumlahkan sebagai skor produksi. Pengujian DEX
menggunakan dex2jar dan ASM; ada peringatan rekonstruksi frame empat kelas
pustaka eksternal dan peringatan resource dari Robolectric. Tes komit di UI
JVM memakai penanda slot sintetis, bukan Android Keystore.

## Verifikasi APK RC7, 2 Januari 2027

**12/12 skenario, 37/37 pemeriksaan dalam rangkaian Android ini lulus.**
Ini bukan kelulusan model atau izin rilis. Aset yang diuji tidak dipublikasikan
dalam Git. SHA-256 berkas terpasang diverifikasi sama dengan
[manifest biner](qa-rc7/proof7/APK.sha256). Kode aplikasi:
[6d5c62b](https://github.com/StrategyG/RusaAi/commit/6d5c62bf77397e17c1f243ddee2c713378c9b065).

Lingkungan: Android 11 virtual, x86_64 melalui penerjemah ARM64
`libndk_translation.so`, mode pesawat dan tanpa jaringan bawaan pada
awal dan akhir setiap kelompok. Emulator sempat mengalami masalah System UI
sebelum aplikasi dimulai; layanan emulator dipulihkan dan kondisi perangkat
diperiksa ulang. Jangan gunakan waktu emulator sebagai tolok ukur HP.
Seluruh data akun adalah contoh sintetis.

| Tahap | Pemeriksaan lulus |
| --- | ---: |
| `wizard` | 1 |
| `check` | 1 |
| `setup` | 2 |
| `pair` | 11 |
| `unlock` | 2 |
| `reopen` | 3 |
| `draft` | 1 |
| `return` | 2 |
| `edit` | 2 |
| `drive` | 4 |
| `margin` | 3 |
| `precise` | 5 |

Penyiapan kembali langsung ke **Tambah toko**, dan tahap `pair` mencetak
label yang benar. Aplikasi dihentikan penuh dan dijalankan lagi. Layar
kunci muncul sebelum isi buku, status dan peran dua toko tidak tercampur
setelah masuk, draf yang belum disimpan tidak diterapkan, dan perubahan
peran memerlukan pemeriksaan ulang. Uji Drive hanya memeriksa pratinjau
tautan buatan, bukan pembacaan Drive online. Tidak ada tes yang menulis
ke akun eksternal. `precise` menguji aturan `@tepat`, bukan inferensi Qwen.

## Ulangi

Dari `android-ondevice/` dengan JDK 21, Gradle 8.9, Android SDK 35 dan Python:

```bash
bash test/run-jvm.sh
python3 test/device-smoke.py --self-test
python3 test/ui-contract344.py
python3 test/png-icon-qc.py
bash test/test-signing-gate.sh
gradle --no-daemon -PrusaaiUiEmulator=true :app:assembleDebug
```

APK debug CI hanya untuk pengujian, tidak membawa model. Untuk build release
lokal, letakkan aset berlisensi yang sesuai di
`app/src/main/assets/qwen25-05b-q8.task` (SHA-256
`e608953f169aeb1bd7b9155fec2559825e08453fc209b84eda3a781ed0452fd2`).
Gunakan konfigurasi tanda tangan milik pengembang sendiri di luar Git,
lihat `app/build.gradle.kts`. Jangan menonaktifkan pemeriksaan aset atau kunci.
`qa-rc7/proof7/` mematok hash dan sidik jari publik khusus biner yang diuji,
bukan persetujuan signer lain. Hasil build ulang dengan kunci lain pasti berbeda.

Pengujian opsional biner yang dipatok dari direktori `qa-rc7/`:

- Tempatkan APK uji secara lokal. Jalankan `sha256sum -c proof7/APK.sha256`
  dan `python3 proof7/check7.py RusaAi-Bisnis-3.61-RC7-arm64.apk`.
- Untuk tes DEX, gunakan dex-tools-v2.4, reportlab, dan dependensi
  Robolectric menurut `qa6/pom.xml` dan `deps.txt`; masukkan classes.jar
  monitor dan espresso-idling-resource dengan nama masing-masing di rob.
  Jalankan `bash qa6/ulang.sh`, lalu skrip setup, tepatui, tepat, lock,
  timer, cold, beban, mix dari subdirektori yang sama.
- **Hanya emulator sekali pakai**: pastikan emulator-5556 Android 11 dengan
  dukungan ARM64 kosong, terisolasi dan tidak berisi data pengguna.
  `(cd androidqa7 && bash build.sh)`, `mkdir -p work`, `touch work/final.ready`,
  `bash install7.sh >work/install7.log`. Urutan uji:
  `bash test7.sh startup harness wizard check setup pair`,
  `bash test7.sh reload cold unlock reopen`,
  `bash test7.sh standby draft pause return edit`,
  `bash test7.sh other drive margin precise`. Mode pair harus menghasilkan
  **PASS pair**, bukan PASS first. Alat uji hanya memakai data buatan.
- Di direktori `model/`, salin model lokal yang dipatok sebagai `model.task`
  dan ekstrak `TOKENIZER_MODEL` dan `TF_LITE_PREFILL_DECODE`.
  Gunakan Python 3.12 dengan ai-edge-litert 2.5.0, sentencepiece 0.2.3,
  protobuf 7.37.1, numpy 2.6.0 di direktori deps. Jalankan `bash ulang.sh`.
  Untuk perbandingan, tautkan model.task, TOKENIZER_MODEL, TF_LITE_PREFILL_DECODE
  dan kasus.json ke subfolder kartu lalu jalankan `bash kartu/jalankan.sh`.
  Contoh pada cabang eksperimen ini tidak ditanam di APK. Hasil dinilai
  menurut format keluaran yang diminta; kunci harus benar pada soal awal dan
  variasi. Tes ini bukan bukti kecerdasan umum.

**Sebelum rilis:** verifikasi pada HP ARM64 fisik, uji Qwen langsung di
perangkat, stabilitas minimal dua jam, penerimaan pemilik dan jalur
pembaruan yang ditandatangani dengan benar. CI hijau bukan sertifikasi rilis.
