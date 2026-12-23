# Rubrik Jalur Tier S RusaAi (24 Des 2026)

Provenance: sintesis dua diskusi pendapat kedua — Gemini Neon
(https://gemini.google.com/app/10395529b5cd02d6) dan ChatGPT Think
(https://chatgpt.com/c/6b2c1921-9cf0-83e8-9287-4a491883be56), ringkasan
umum anonim tanpa data pribadi/akun/kredensial/file. Status: masukan,
bukan keputusan; gerbang QC disk, ambang tertulis, dan persetujuan user
tetap di atasnya. Basis repo saat sintesis: `212e8a6`, suite 278 tes,
CI hijau, pilot lokal belum production-ready. Semua angka di bawah
adalah ambang yang ditulis sebelum uji, bukan hasil — belum ada
penguji eksternal, pembeli, atau retensi nyata.

## Kesepakatan inti kedua penilai

1. **Tier S bukan tambah kode atau tes.** Rekayasa lab sudah A−;
   produksi belum terbukti. Celah terbesar adalah pasar (Tier D),
   bukan fitur. Menambah tes dari 278 menjadi 400 tidak menaikkan tier.
2. **Tier S = bukti eksternal:** orang asing berhasil memasang,
   menyelesaikan pekerjaan nyata tanpa bantuan, membayar, dan kembali
   memakai — berulang dan terukur.
3. **Strategi vertikal:** satu pekerjaan yang dijual, yaitu **tabel
   bukti lintas PDF** untuk konsultan teknis/QA/compliance/analis
   independen. Orchestrator adalah fondasi, bukan penawaran.
4. **Bekukan fitur.** Tunda Mode Flow, jadwal autonomus sebagai
   penawaran, plugin terbuka, HP LAN sebagai fitur jual, dan
   multi-worker sebagai klaim. Jembatan model besar manual adalah
   **uji bunuh** (kill test): bila friksinya mengalahkan nilai tabel
   bukti, jalur itu gugur, bukan ditambal fitur.
5. **Tier S realistis 6–12 bulan**, bukan 90 hari. Sembilan puluh hari
   pertama hanya membuktikan layak lanjut ke arah S.

## Rubrik Tier S (ambang bukti eksternal)

| Dimensi | Ambang Tier S | Bukti yang dihitung |
|---|---|---|
| Cold install | ≥95% berhasil ≤5 menit tanpa bantuan | Penguji eksternal, mesin bersih, dicatat waktunya |
| Ketahanan | Soak 24 jam dan pemakaian 30 hari, 0 korupsi data | Log + verifikasi integritas state/indeks |
| Akurasi sitasi | ≥98–99% benar, sitasi palsu ≤1% | Audit buta klaim vs halaman sumber |
| Keberhasilan tugas | ≥85–90% selesai tanpa bantuan pembuat | Pekerjaan tabel bukti dokumen peserta sendiri |
| Penghematan waktu | Waktu kerja turun ≥50% vs cara lama peserta | Ukur sebelum/sesudah pada pekerjaan yang sama |
| Retensi | D30 ≥25% individu, atau ≥60% organisasi pilot memakai ulang | Pemakaian nyata hari ke-30, bukan login |
| Kekecewaan bila hilang | Sean Ellis ≥40% "sangat kecewa" | Survei peserta aktif, bukan pendaftar |
| Skala awal | 100 MAU aktif atau 10 organisasi pilot | Aktif = menyelesaikan pekerjaan, bukan membuka aplikasi |
| Pembayaran | ≥15–30 pembeli non-kenalan | Uang masuk; deposit refundable bukan revenue |
| Kualitas komersial | Refund <5% | Dari pembeli nyata, periode tertulis |
| Margin | ≥75–85% sesudah biaya dukungan/infrastruktur | Hitungan per pembeli, termasuk jam dukungan |
| Legal & keamanan | Legal minimum, SBOM, audit keamanan 0 temuan kritis/tinggi | Dokumen + laporan audit, bukan klaim |

Tidak ada satu dimensi yang boleh digantikan dimensi lain: retensi
tinggi tidak menambal sitasi palsu; pembayaran tidak menambal korupsi
data. Tier S dinyatakan hanya bila seluruh baris lulus pada bukti
eksternal yang sama periodenya.

## Posisi sekarang terhadap rubrik

- Rekayasa lab: **A−** (278 tes, pagar CI, fault injection, wiring).
- Produksi/mesin target: **belum terbukti** (PC i5/HP nyata, cold
  install orang lain, soak target semuanya NOT VERIFIED).
- Pasar: **D** — nol penguji eksternal, nol pembeli, nol retensi.
- Gabungan jujur: **B− sebagai eksperimen, D sebagai bisnis.**

## Jalur 90 hari menuju arah S

### Hari 1–30 — Validasi masalah + dirty desk + cold install
- Wawancara/observasi pekerjaan terakhir segmen sasaran; hanya
  komitmen (waktu, dokumen, akses PC) yang dihitung.
- Dirty-desk soak dan hostile LAN di PC i5/HP nyata (Lab 6/7).
- Cold install penguji eksternal; perbaiki hanya yang menghalangi
  siklus tabel bukti pertama.
- Uji bunuh jembatan manual pada 5 PDF kotor.

### Hari 31–60 — Pilot + bayar
- Pilot terbatas satu segmen, satu pekerjaan, ketentuan tertulis
  (legal minimum Gerbang C sebelum uang diterima).
- Audit sitasi buta; ukur penghematan waktu sebelum/sesudah.
- Minta pembayaran nyata; deposit tidak dihitung revenue/retensi.

### Hari 61–90 — Bisnis awal
- Pembayaran perpanjangan sadar sebagai sinyal retensi pertama.
- Refund, margin termasuk jam dukungan, dan Sean Ellis diukur.
- Keputusan: lanjut skala vertikal, pivot pekerjaan/segmen, atau
  berhenti komersialisasi dan lanjut open source terbatas.

## Pemicu berhenti (tertulis sebelum uji)

- **Hari 30:** tidak ada segmen dengan pekerjaan berulang yang
  terobservasi, atau cold install tetap gagal sesudah perbaikan
  dokumentasi → berhenti menambah fitur, nilai ulang pekerjaan.
- **Hari 45:** jembatan manual gagal uji bunuh (peserta memilih
  langsung ke penyedia model besar) atau sitasi palsu >1% pada audit
  → hentikan klaim tabel bukti sampai fondasi diperbaiki.
- **Hari 60:** nol pembayaran nyata dari pilot yang menyelesaikan
  pekerjaan → hentikan jalur pilot berbayar; open source terbatas
  atau pivot, bukan Mode Flow.
- **Hari 90:** retensi/perpanjangan nol, refund ≥5%, atau margin
  negatif sesudah dukungan → berhenti komersialisasi; Tier S
  dinyatakan tidak tercapai pada jalur ini, bukan ditunda diam-diam.

Kegagalan teknis yang terisolasi berarti perbaiki; kegagalan permintaan
pasar berarti pivot/berhenti. Keduanya tidak boleh dijawab dengan
menambah fitur horizontal.
