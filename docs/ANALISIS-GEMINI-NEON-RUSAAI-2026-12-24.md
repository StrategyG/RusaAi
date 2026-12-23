# Analisis + Coding Gemini Neon — RusaAi (24 Des 2026)

Sumber: Gemini web akun dragnodoom8, model Neon penalaran Tinggi
terverifikasi, percakapan https://gemini.google.com/app/98767d81b2eb6997
(23–24 Des 2026). Perintah user: bagi tugas, Gemini ikut coding model
Neon. Masukan Gemini bukan keputusan; yang diadopsi di bawah lolos
penilaian Muse dan tetap di bawah gerbang QC, ambang tertulis, bukti
nyata, dan persetujuan user.

## Pesan 1 — analisis (ringkasan)

1. **Ambang uji PC/HP**: angka ambang saja tidak cukup; perlu fixture
   beku yang sama antar-run, definisi pengukuran persis (RAM proses vs
   sistem, swap delta, sampel p95), soak 60 menit, restart di tengah
   tulis, dan pemisahan hard fail / degraded / observasi agar satu
   angka borderline tidak memalsukan vonis.
2. **Kemauan membayar**: harga pilot lebih meyakinkan sebagai deposit
   refundable/kredit terhadap harga penuh; protokol anti-bias (jangan
   memimpin jawaban, catat penolakan apa adanya); hanya komitmen
   terukur (bayar/deposit/janji bertanggal) yang dihitung, pujian nol.
3. **Mode Flow v1**: satu operasi vertikal saja — indeks PDF besar
   bersitasi dalam antrean — dengan sandbox per pengguna, kuota
   halaman/menit, dan syarat berhenti tertulis sebelum dibangun.
4. **Merge main**: perlu instal bersih, upgrade dari versi lama,
   rollback teruji, perbandingan perilaku lama vs baru, sitasi palsu
   bridge ditolak, dan backup-restore terverifikasi sebelum merge.

## Penilaian Muse: diadopsi / ditolak

Diadopsi (penajaman definisi, ambang angka TIDAK diubah karena belum
ada hasil mesin target):

- Fixture beku + definisi pengukuran + kelas hard fail/degraded/
  observasi masuk `docs/AMBANG-UJI-PC-HP.md`; soak 60 menit dan
  restart tengah tulis dicatat sebagai butir observasi wajib lapor
  pada uji PC nyata (belum otomatis di skrip — jujur NOT VERIFIED).
- Deposit refundable/kredit + protokol anti-bias masuk kit validasi
  (`docs/KIT-VALIDASI-KEMAUAN-MEMBAYAR-RUSAAI-2026-12-23.md`); ambang
  keputusan ≥2/1/0 tidak berubah.
- Mode Flow v1 satu operasi indeks PDF besar bersitasi + sandbox per
  pengguna + kuota + syarat berhenti dicatat di DEPLOY-GATE sebagai
  rancangan yang disepakati untuk diuji sesudah sinyal bayar; endpoint
  tetap NOT VERIFIED, belum dibangun.
- Syarat merge main (instal bersih, upgrade, rollback, perbandingan
  perilaku, sitasi palsu ditolak, backup-restore) ditambah ke
  DEPLOY-GATE butir 14; checklist pra-merge mesin tetap menolak merge
  sebelum uji PC/HP PASS + persetujuan eksplisit.

Ditolak/ditunda:

- Mengubah angka ambang sebelum ada data mesin target: ditolak,
  ambang ditetapkan sebelum uji.
- Membangun Mode Flow sebelum sinyal kemauan membayar: ditunda,
  sesuai urutan validasi ChatGPT + Gemini.
- Menganggap analisis Gemini sebagai bukti pasar/keandalan: ditolak,
  bukti tetap transaksi dan uji mesin nyata.

## Pesan 2 — coding empat tugas (vonis Muse)

Kode diperiksa sebagai bahan tak tepercaya, dites di sandbox
terisolasi (tes Gemini + tes penantang Muse), pindai keamanan bersih
(tanpa eval/exec/subprocess/jaringan/pickle/FFI).

| Tugas | Modul | Vonis | Catatan |
|---|---|---|---|
| 1 Kunci antar-proses | `webapp/cross_process_lock.py` | PASS sesudah perbaikan kecil | Gemini memakai FFI Windows yang dilarang spesifikasi; diganti pendekatan aman (PID Windows tak terbukti mati → ambil alih hanya hard-stale 4×). Tes dua-proses nyata 3 penulis × 10 = 30 tanpa lost-update lulus. Windows nyata NOT VERIFIED. |
| 2 Dukungan klaim sitasi | `webapp/claim_support.py` | PASS sesudah perbaikan kecil | Satu tes Gemini sendiri gagal (klaim "bernilai Rp1.500.000" verdict lemah); kata pengisi nilai ditambah ke stopword. Fixture Muse klaim benar/salah/angka hilang sesuai label. Skor leksikal penanda tambahan, bukan label terverifikasi. |
| 3 Token LAN rotasi/TTL | `webapp/lan_token_manager.py` | PASS | Jam suntik, grace, maks 2 token, revoke, entropi ≥32 byte, compare_digest. Belum terpasang ke server LAN (wiring berikutnya); HP nyata NOT VERIFIED. |
| 4 Analisis lampiran teks | `webapp/text_attachment.py` | PASS sesudah perbaikan kecil | JSON rusak semula mengembalikan preview padahal spec preview kosong bila tidak ok; diperbaiki. Deteksi isi, BOM, cp1252 ber-warning, CSV/JSON, batas 2 MB lulus fixture. UI composer belum menampilkan statusnya. |

Duplikat unduhan Tugas 3 (dua file tes identik hash sama) dibuang
satu. Total tes baru 33 (tes Gemini + penantang Muse).

Batasan jujur: modul terintegrasi sebagai pustaka + tes; pemasangan
ke jalur hidup server/UI (token LAN, lampiran composer, dukungan isi
sitasi impor, kunci state Windows) adalah langkah berikutnya dan
belum diklaim berjalan. Gerbang tetap: uji PC i5/HP nyata, putaran
model besar manual, kemauan membayar, Mode Flow — NOT VERIFIED.
