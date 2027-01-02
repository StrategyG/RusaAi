# Aset model RC9.1

[Halaman unduhan GitHub](https://github.com/StrategyG/RusaAi/releases/tag/model-rc91-q8-r1) · [Manifest lokal](model-manifest.json) · [SHA-256](SHA256SUMS)

**Aset model Android untuk [RusaAi Bisnis 3.61 RC9.1](https://github.com/StrategyG/RusaAi/tree/7878bef472bdf76179c03a29875106dde2520f14/android-ondevice), bukan APK atau rilis produksi.**

- **qwen25-05b-q8.task**: model generatif [Qwen2.5-0.5B-Instruct Q8](https://huggingface.co/litert-community/Qwen2.5-0.5B-Instruct/tree/49bfd323c25c9dae2118906e1f3ffd16e0729b13) dari litert-community (Copyright 2024 Alibaba Cloud). Disalin tanpa perubahan isi, nama file disesuaikan. Bukan hasil fine-tuning RusaAi.
- **rusaai-router8.bin.gz**: ekspor bobot pengklasifikasi menu lokal RusaAi untuk `@tepat`. Ini bukan model percakapan. Sudah tertanam di [Bobot8.java](https://github.com/StrategyG/RusaAi/blob/7878bef472bdf76179c03a29875106dde2520f14/android-ondevice/app/src/main/java/id/rusaai/ondevice/Bobot8.java); jangan tambahkan ke folder assets.
- Lisensi Apache-2.0, atribusi, sumber, dan nilai SHA-256 terlampir.

Untuk membangun dari kode, periksa berkas unduhan dengan `sha256sum -c SHA256SUMS` di folder berisi seluruh aset. Hanya salin **qwen25-05b-q8.task** ke `android-ondevice/app/src/main/assets/`, lalu dari akar repositori jalankan `bash android-ondevice/test/run-jvm.sh --verify-assets`.

SHA-256 Qwen: `e608953f169aeb1bd7b9155fec2559825e08453fc209b84eda3a781ed0452fd2`. Tidak ada kunci penandatanganan, data akun, atau percakapan pengguna dalam aset ini.

## Unduh per berkas

- [model-manifest.json](https://github.com/StrategyG/RusaAi/releases/download/model-rc91-q8-r1/model-manifest.json) (1.741 byte)
- [NOTICE.txt](https://github.com/StrategyG/RusaAi/releases/download/model-rc91-q8-r1/NOTICE.txt) (478 byte)
- [QWEN-LICENSE.txt](https://github.com/StrategyG/RusaAi/releases/download/model-rc91-q8-r1/QWEN-LICENSE.txt) (11.343 byte)
- [qwen25-05b-q8.task](https://github.com/StrategyG/RusaAi/releases/download/model-rc91-q8-r1/qwen25-05b-q8.task) (546.660.344 byte)
- [RUSAAI-LICENSE.txt](https://github.com/StrategyG/RusaAi/releases/download/model-rc91-q8-r1/RUSAAI-LICENSE.txt) (11.363 byte)
- [rusaai-router8.bin.gz](https://github.com/StrategyG/RusaAi/releases/download/model-rc91-q8-r1/rusaai-router8.bin.gz) (79.426 byte)
- [SHA256SUMS](https://github.com/StrategyG/RusaAi/releases/download/model-rc91-q8-r1/SHA256SUMS) (504 byte)
