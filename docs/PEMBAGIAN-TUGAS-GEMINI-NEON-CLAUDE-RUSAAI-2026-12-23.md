# Pembagian Tugas RusaAi — Gemini Neon × Muse × User

Perintah user 23 Des 2026 23:38 WIB: "Bagi tugas dengan gemini neon
dalam pengerjaan rusaai". Dokumen ini mengunci siapa mengerjakan apa
agar tidak ada duplikasi dan tidak ada gerbang yang dilompati.

Status dasar saat pembagian: branch basis `dafa7a6`, PR #136 draft ke
`main` head `126f319` CI 4/4, tes 195/195, paket uji 2250 siap, kit
kemauan membayar siap. Label jujur: pilot lokal siap uji, belum
production-ready. Gerbang tersisa: uji PC/HP nyata, putaran model
besar manual, kemauan membayar, Mode Flow, merge `main`.

## Peran

| Pihak | Peran | Bukan perannya |
|---|---|---|
| **Gemini Neon** | Analisis dan kritik: ambang uji, kemauan membayar, Mode Flow, risiko merge `main`. Mencari asumsi rapuh dan kegagalan, bukan mengonfirmasi. | Eksekusi kode, merge, publish, kontak eksternal, keputusan final. |
| **Muse** | Eksekusi dan verifikasi: kode, tes, CI, PR draft, harness gerbang, paket uji, penerapan hasil analisis yang lolos verifikasi bukti. | Mengklaim PASS tanpa bukti disk/CI/laporan nyata; merge `main`/publish/biaya tanpa persetujuan eksplisit user. |
| **User (Tuan Muda)** | Keputusan dan bukti mesin target: uji PC i5/HP nyata, putaran model besar manual, persetujuan merge/publish/biaya, pilihan harga pilot. | — |

## Paket tugas Gemini Neon (analisis/kritik, ringkasan anonim)

1. **Ambang uji PC/HP** — kritik ambang tertulis (RAM ≤1.536 MiB, swap
   ≤128 MiB, chat p95 ≤750 ms, HP chat ≤1,5 dtk, reload ≤5 dtk, pulih
   ≤15 dtk): terlalu longgar/ketat? Butir apa yang hilang sebelum
   merge `main`?
2. **Kemauan membayar** — kritik kit pilot Rp149.000/30 hari dan ambang
   ≥2 bayar lanjut VPS, 1 perpanjang, 0/8 hentikan ekspansi: harga,
   segmen, naskah wawancara, risiko janji berlebih.
3. **Mode Flow** — kritik urutan VPS vertikal satu jalur read-only
   dulu: autentikasi, isolasi tenant, biaya per pengguna, pemicu
   berhenti. Tanpa endpoint/kredensial apa pun dikirim.
4. **Merge `main`** — kritik syarat GO/NO-GO penggantian pohon PR #136
   dan checklist pra-merge mesin Muse: gerbang apa yang masih bolong?

Yang dikirim ke Gemini hanya ringkasan umum anonim: tanpa nama akun,
kredensial, token, file repo, atau data pribadi.

## Paket tugas Muse (eksekusi, sudah disiapkan)

1. **Harness penilaian laporan uji** — `nilai_laporan_uji.py` membaca
   `laporan-uji.json` + checklist HP terisi, mengeluarkan vonis
   gerbang PASS/FAIL/NOT_VERIFIED terhadap ambang tertulis. Angka HP
   di atas ambang otomatis FAIL walau ditulis PASS; PASS tanpa angka
   dan TIDAK DICOBA menjadi NOT_VERIFIED. Teruji fixture PASS (exit 0)
   dan FAIL (exit 1) berlabel tes.
2. **Checklist pra-merge `main` terperiksa mesin** —
   `cek_pra_merge_main.py` menolak merge bila PR #136 tidak
   open/draft/clean, tree PR ≠ tree basis, CI head tidak 4/4 hijau,
   `main`/arsip berubah dari `a46b339`, vonis uji PC/HP bukan PASS,
   atau persetujuan eksplisit user belum ada. Teruji fixture PASS,
   FAIL, dan tanpa persetujuan (NOT_VERIFIED).
3. **Penerapan hasil Gemini** — setiap rekomendasi yang diterima
   diterjemahkan jadi perubahan terukur (ambang/kit/urutan) lewat
   branch + PR draft ke basis, tes penuh, CI hijau; rekomendasi yang
   ditolak dicatat alasannya.
4. **Sinkronisasi PR #136** setiap basis bergerak, tree PR = tree
   basis, CI 4/4, tanpa merge `main`.

Catatan jujur: harness dan checklist di atas saat ini berkas di folder
goal; memasukkannya ke repo lewat PR draft menunggu persetujuan
pemrosesan pohon repo (pemeriksaan risiko eksekusi atas clone bersih
basis memblokir menjalankan/menguji isi clone pada sesi ini).

## Format serah-terima

Gemini → Muse, per topik, format tetap:

```
TOPIK: ambang uji | kemauan membayar | Mode Flow | merge main
VONIS: GO / NO-GO / GO BERSYARAT
ALASAN TERKUAT: (maks 3, urut dampak)
ASUMSI PALING RAPUH: (maks 3)
SYARAT TERUKUR: (angka/ambang yang bisa diperiksa mesin)
PEMICU BERHENTI: (kejadian yang membatalkan jalur)
```

Muse → user, per penerapan: yang diubah + bukti (PR/commit/CI/hash/
laporan), status PASS/FAIL/BLOCKED/NOT VERIFIED, yang ditolak dari
masukan Gemini beserta alasannya, langkah manual user tersisa.

User → Muse: `laporan-uji.json` + `LAPORAN-HASIL-UJI.txt` terisi +
tangkapan layar HP; hasil putaran model besar manual; keputusan
merge/publish/biaya dengan kata-kata eksplisit.

## Aturan yang mengikat ketiganya

1. **Masukan Gemini adalah masukan, bukan keputusan.** Tidak menimpa
   gerbang QC disk, ambang tertulis, bukti CI/laporan nyata, atau
   persetujuan eksplisit user. Klaim Gemini diverifikasi sebelum
   dipakai; skor risikonya ordinal, bukan probabilitas.
2. Ambang uji tidak diubah sesudah hasil terlihat; revisi ambang
   bertanggal + alasan + uji diulang.
3. Fixture berlabel tes hanya membuktikan harness bekerja, bukan
   bukti mesin target, pasar, atau production-ready.
4. Merge `main`, publikasi, biaya, dan kontak eksternal tetap butuh
   persetujuan eksplisit user yang menyebut cakupan.
5. Pemicu berhenti pilot: kehilangan data, restore gagal, akses tidak
   sah, kebocoran antar pengguna, worker bertindak di luar izin.
