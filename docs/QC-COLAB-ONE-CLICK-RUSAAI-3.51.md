# RusaAi 3.51 — Colab gratis satu klik: QC 30 Desember 2026 WIB

Status: **pilot layak uji**, bukan APK release atau klaim backend Colab otomatis. Baseline 3.50 hardening tetap dipertahankan.

## Workflow
- Tombol Colab langsung di composer memanggil Android ACTION_VIEW pada notebook GitHub commit a94328611876ed175932bc7bb27ee7abb2adbc1d. Tidak menyisipkan draft, history, lampiran, token atau kredensial ke URL; chat sementara/terkunci/busy tetap menolak.
- Notebook [satu sel](https://colab.research.google.com/github/StrategyG/RusaAi/blob/a94328611876ed175932bc7bb27ee7abb2adbc1d/colab/RusaAi_Gratis_Satu_Run.ipynb): login sendiri jika diminta, klik Run satu sel, instalasi CPU pin llama-cpp-python 0.3.18, verifikasi model Qwen GGUF 491400032 byte SHA256 74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db, smoke 2+3=5, permintaan manual. Run berikutnya reuse engine bila runtime sama. Tidak ada server/tunnel, heartbeat cloud, provisioning, login otomatis, Google Drive mount atau API berbayar.
- Copy tetap pratinjau + persetujuan; manual paste menyimpan hasil berlabel belum diverifikasi. IME ditutup dan kartu welcome dihilangkan ketika hasil pertama ditempel, draft dipertahankan.
- Test aktual CPU lokal: source build 0.3.18 (wheel CPU awal musl gagal, tidak digunakan); one-cell 4/4 PASS: 4+3=7, rerun 2+3=5 dengan object engine identik, blank tanpa inferensi pesan, >4000 ditolak. Google Colab asli membuka notebook dan tersambung ke Python3 CPU 12.67 GB; Run dimulai dengan prompt sintetis. Browser dipulihkan di tengah eksekusi sehingga output tidak dapat dikonfirmasi. Runtime sesi uji diterminasi, UI Manage sessions menunjukkan No active sessions. Bukan PASS penuh untuk runtime browser notebook baru. Notebook lama 3.49 punya live 7/7.

## Bukti final
Commit aplikasi a62015d08d76cd4195d5db493a7582ccbe33cbbf.
- [CI final](https://github.com/StrategyG/RusaAi/actions/runs/52590070452) 5/5 job PASS; Colab native 5/5, UI 6/6, existing 7/7, Flow/VPS fixture masing-masing 8/8. JVM 1687/1687, statistik 45/45, follow-up 47/47, HTTP 56/56, prompt 15/15, resource/RAG/consent 25/25, UI source 62/62, signing fixture 5/5. Lint 0 error, 326 warning.
- Colab 5/5 terdiri dari actual offline Android VIEW intent menuju colab.research.google.com (Chrome), draf tidak dalam URL dan tetap tersimpan; penjelasan login/Run; penolakan copy; copy disetujui tanpa kiriman; import dan label lokal. Artifact 18172768883 SHA256 8f9d3633e617815b55e0f893213391506f2a41e171b4f76a9298e55195c5a5d3.
- CI awal commit 8483ab0170770f7e90fda8b7bfd04ce65c00b47d, satu klik lulus tetapi paste result tertutup IME/welcome. Screenshot membuktikan hasil telah tersimpan; perbaikan source final lulus semua.
- [Runtime APK final Android 15 translated](https://github.com/StrategyG/RusaAi/actions/runs/52590070340) 2/2 actual inference offline (92.1 dan 78.4 detik, bukan benchmark HP); model bundel persis 546660344 byte. APK versionCode 65, 3.51-ondevice, ARM64, debug pilot signature v2/v3, zipalign 16 KB lulus. Kualitas deskriptif tetap terbatas.
- ZIP artifact 18175415692, 458518637 byte, SHA256 0bb1c9e9b4a4780f173dab402c7d8a66bd489ce96324c2da53e8c7fd1526f987. CRC semua lulus, APK 576646631 byte SHA256 6cbb7e3f376061c70f66377b1c421dbc0ab06c89a1017891228c83b3353810e5 cocok output CI. Ini exact file yang diuji, bukan repack lain.
- Bukti runtime artifact 18175310871 SHA256 d1de0b8ca17b172a6aa506126a7eebb3f059d0758ef28ae15972ebedbb78820a.
- Test HP fisik: scripts/qc-hp-rusaai351.py (fixture 9/9; belum dieksekusi native). Uji RAG resmi, signing release pemilik, migrasi, RAM/daya/suhu, kompatibilitas Android 11 native, aksesibilitas, Doze/heartbeat dan kualitas jawaban masih gerbang produksi. Jangan uninstall APK lama; gunakan perangkat uji terpisah bila signature berbeda.
