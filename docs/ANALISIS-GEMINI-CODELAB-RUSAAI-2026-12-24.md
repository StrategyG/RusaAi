# Analisis Gemini Neon — Codelab RusaAi (24 Des 2026)

Sumber: diskusi Gemini Neon penalaran Tinggi, akun dragnodoom8,
https://gemini.google.com/app/8e9188772cb4e17b. Masukan Gemini adalah
pendapat kedua, bukan keputusan; yang diadopsi di bawah sudah dinilai
Muse terhadap bukti repo basis `97cbb74` (suite 269 tes, PR #136
`f0215b4`). Angka ambang uji PC/HP tidak diubah.

## Ringkasan inti Gemini

1. **Urutan gerbang A–D.** A: inti lokal + penguji eksternal (PC i5
   target, HP via LAN, putaran model besar dengan 5 PDF "kotor",
   cold install oleh orang lain ≤15 menit). B: stabilisasi `main`
   (penggantian pohon PR #136) sesudah A. C: legal minimum + deposit
   pilot. D: Mode Flow opsional, hanya bila pilot nyata membentur
   batas lokal — bukan dibangun karena roadmap.
2. **Pagar CI (PP-01/PP-02).** Temuan 25 tes gaya pytest yang tidak
   pernah jalan di CI adalah kegagalan proses: suite hijau mengukur
   subset tanpa ada yang memeriksa cakupannya. Pagarnya: audit file
   tes yatim terhadap discovery/JUnit, ratchet jumlah tes minimum,
   skip wajib beralasan (allowlist), wiring e2e wajib ada, clean-profile
   boot hermetik, static scan path VPS dan default bind publik.
3. **Lab 6/7 lebih kejam.** Dirty-desk soak 2 jam di PC target dengan
   aplikasi lain terbuka, LAN hostile (token salah/rotasi/replay),
   hard-kill di tengah tulis, input patologis (PDF raksasa/rusak,
   lampiran biner). Proxy VM tidak menggantikan ini.
4. **Lab 8 remote.** Auth ditolak 100%, batas payload, timeout
   terukur, reconnect tanpa restart lokal — dibuktikan ke endpoint
   nyata, bukan loopback.
5. **Lab 9 pra-rilis.** Cold install orang lain, upgrade + rollback
   terbukti, audit klaim: klaim yang tidak didukung bukti ditolak
   tertulis sebelum rilis.
6. **Pemicu berhenti tertulis** untuk teknis (kehilangan data,
   restore gagal, akses tidak sah), legal (aliran data tanpa dasar),
   dan komersial (0 komitmen berbayar dari 8 calon, biaya per
   pengguna melebihi harga jual dua bulan berturut-turut).

## Penilaian Muse

Diadopsi penuh: urutan gerbang A–D (menggantikan urutan lama yang
menaruh merge `main` dan Mode Flow terlalu dini), pagar CI PP-01/PP-02
diimplementasikan di PR ini, syarat Lab 6–9 diperketat di rencana lab
dan DEPLOY-GATE, pemicu berhenti ditulis eksplisit.

Ditolak/ditunda: tidak ada yang ditolak substansial. Cold install
≤15 menit dan 5 PDF kotor dicatat sebagai kriteria Gerbang A, bukan
klaim — keduanya NOT VERIFIED sampai penguji eksternal dan PC target
nyata menjalankannya. Mode Flow tetap NOT VERIFIED dan kini eksplisit
opsional (Gerbang D), tidak lagi gerbang wajib sebelum pilot lokal.

Status sesudah adopsi: PASS pagar CI terpasang + dokumen gerbang
diperbarui. NOT VERIFIED: seluruh Gerbang A (PC i5/HP/model besar/
cold install). BLOCKED: merge `main` (Gerbang B, menunggu A),
legal/deposit (Gerbang C), Mode Flow (Gerbang D).
