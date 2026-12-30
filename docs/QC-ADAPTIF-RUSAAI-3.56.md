# RusaAi 3.56 — Personalization / Adaptive Intelligence Engine
Status: kandidat pilot, bukan release production. Model tetap Qwen2.5-0.5B.
 
## Kebijakan
- Bawaan mati, opt-in di Sesuaikan > Personalisasi adaptif atau `@adaptif`. `@adaptif analisis proyek` adalah pratinjau lokal tanpa model, bukan eksekusi.
- Kategori terbatas: Umum (fallback), Belajar, Kerja, Analisis, Kreatif, Teknis. Hanya petunjuk eksplisit pada awal pesan; teks ambigu kembali ke preferensi dasar, tidak mengaku memahami maksud psikologis.
- Instruksi panjang eksplisit saat cocok mengalahkan kategori. Panjang dasar diubah hanya per giliran selama opt-in; Ringan/Seimbang/Mendalam menjadi batas maksimum yang sudah disesuaikan perangkat. Tidak pernah meningkatkan kekuatan. Konteks, sesi, instruksi panjang dan batas keluaran memakai putusan yang sama. Pilihan profil tidak berubah.
- Dua umpan balik searah mulai memengaruhi panjang kategori; skor jenuh -3..3, umpan balik "pas" meluruhkan satu langkah ke nol, lawan arah mengurangi satu langkah. Hanya satu umpan balik dari jawaban lokal berhasil, bukan evaluasi faktual otomatis. Koreksi berlaku untuk kategori itu saja. Umpan balik eksplisit terbaru menyesuaikan panjang kategori selanjutnya dalam batas kemampuan perangkat.
- Skema tetap `1|1|0|0|0|0|0|0`: versi, aktif, enam skor; state rusak fail closed; state disimpan lokal melalui brankas bila akun ada. Tidak ada isi chat, waktu, identitas, telemetri, atau pengiriman preferensi. Tidak melacak saat sementara, Rahasia, ingatan mati, terkunci, lampiran, atau Flow. Reset skor dan nonaktif+hapus tersedia. Bukan pembelajaran bobot model. Profil dan ekspor/impor pengaturan lama tidak menyentuh state adaptif.
- Saran Colab manual untuk Analisis/Teknis saja; tidak ada pengalihan atau pengiriman otomatis. Mode Flow, Colab, RAG, izin, kebijakan tindakan, frekuensi notifikasi tetap tidak diubah. Perintah kritis/aritmetika, `@pola`, `@banding`, kerangka `@holistik` tetap memiliki jalur deterministik terpisah.
- Kategori hanya heuristik bahasa Indonesia; tidak ada jaminan memahami setiap ungkapan, kebutuhan multi-langkah, atau jawaban faktual. Adaptasi tidak berlaku di Flow/Colab; tidak ada klaim model semakin cerdas. Tidak ada biaya/API baru.

## Uji penerimaan
- JVM: default OFF; privasi; klasifikasi, ambigu; preferensi eksplisit; batas perangkat; state strict; dua umpan balik; kategori independen; persistensi; saturasi; reset; command/critical bypass; keputusan stabil dan kekuatan tidak pernah naik pada kombinasi profil.
- Android CI: compile/lint/debug; source contract, UI emulator (native opt-in preview, restart, disable); regresi Flow/VPS/Colab/deterministik; kandidat APK bundel model diuji dengan inferensi aktual, label adaptif, umpan balik satu kali dan state penyimpanan eksak pada emulator sekali pakai.
- Tidak boleh mengklaim 100% production sebelum log CI selesai. Tetap perlu HP ARM64 fisik, model quality benchmark, RAG release assets atau scope release eksplisit, owner signing, Drive recovery dan endpoint nyata sebagaimana versi 3.55.
