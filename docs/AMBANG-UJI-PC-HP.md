# Ambang Uji PC i5 / HP Nyata — ditetapkan sebelum uji

Status: ambang tertulis 23 Des 2026, sebelum uji mesin target dijalankan.
Ambang tidak diubah sesudah hasil terlihat; bila ambang terbukti salah,
perubahan dicatat sebagai revisi bertanggal dengan alasan, dan uji diulang.
Vonis per butir: PASS / FAIL / NOT_VERIFIED. Hasil VM/mesin pengembang
adalah PROXY, bukan bukti PC target. Checklist HP fisik hanya PASS bila
diisi dari HP target.

Target: PC i5 generasi 6, RAM 8 GB, tanpa GPU, Windows/Linux, Python ≥3.10.
HP: browser HP di Wi-Fi yang sama dengan PC.

| Butir | Ambang | Dasar |
|---|---:|---|
| RAM puncak proses | ≤ 1.536 MiB | ≤19% RAM 8 GB; menyisakan ruang OS/browser/model kecil |
| Kenaikan swap/pagefile | ≤ 128 MiB | Di atas itu tanda tekanan memori nyata di mesin target |
| Latensi chat/API lokal p95 (21 sampel) | ≤ 750 ms | Di atas itu UI terasa lambat untuk alur inti lokal |
| Indeks PDF fixture 3 halaman | ≤ 10 detik + terindeks | PDF kecil harus nyaris seketika; PDF besar pengguna dicatat terpisah |
| Antrean 6 tugas fixture | semua selesai ≤ 60 detik | WIP maks 3 + 1 inferensi; macet = FAIL berapa pun cepatnya |
| Restart/pemulihan state | ≤ 15 detik + tugas utuh | Muat ulang state tidak boleh menghilangkan tugas |
| Token salah/tanpa token | 401, tanpa data aplikasi | Gerbang keamanan LAN, tanpa toleransi |
| Token benar | 200 | Jalur sah tidak boleh ikut tertolak |
| Statis gzip | < 150.000 byte | Anggaran muat UI di HP/PC lemah |
| Tes penuh | semua lulus | Mode `--cepat` vonisnya NOT_VERIFIED, bukan PASS |

Checklist HP fisik (diisi manual, ambang sama sebelum uji):

| Butir | Ambang |
|---|---|
| UI tampil di browser HP | tampil utuh, tidak kepotong |
| Chat dari HP p95 (≥5 kiriman) | ≤ 1.500 ms terasa/tercatat |
| Token salah di HP | 401 tanpa data aplikasi |
| Sesi kedaluwarsa/server restart | ditolak, minta URL bertoken baru |
| Reload halaman HP | UI kembali ≤ 5 detik |
| Wi-Fi putus lalu kembali | gagal jujur saat putus; pulih ≤ 15 detik tanpa restart PC |

Cara menjalankan:

```bash
python3 scripts/uji_pc_hp.py --laporan laporan-uji.json
```

Keluar kode 0 = PASS otomatis, 1 = FAIL, 2 = NOT_VERIFIED (mis. mode
`--cepat`). Vonis gerbang mesin target = PASS otomatis di PC target
PLUS checklist HP fisik terisi PASS di `LAPORAN-HASIL-UJI.txt`.
Pemicu berhenti pilot: kehilangan data, restore gagal, akses tidak
sah, kebocoran antar pengguna, worker bertindak di luar izin.

## Penajaman definisi (24 Des 2026, masukan Gemini Neon)

Angka ambang di atas TIDAK diubah (belum ada hasil mesin target);
yang ditajamkan definisinya agar hasil antar-run sebanding:

- **Fixture beku**: PDF fixture 3 halaman dan 6 tugas fixture yang
  sama persis tiap run; mengganti fixture = revisi bertanggal + uji
  ulang, bukan penyesuaian diam-diam.
- **Definisi pengukuran**: RAM = puncak RSS proses aplikasi (bukan
  total sistem); swap = kenaikan swap/pagefile selama uji terhadap
  nilai awal; latensi p95 dari 21 sampel chat/API lokal berurutan
  sesudah pemanasan; antrean diukur dari kirim tugas pertama sampai
  tugas keenam selesai.
- **Kelas vonis**: hard fail = kehilangan data, token salah diterima,
  tugas hilang/macet, restore gagal (pilot berhenti). Degraded =
  ambang angka terlampaui tanpa kehilangan data (vonis FAIL gerbang,
  penyebab dicari, uji diulang). Observasi = dicatat, tidak mengubah
  vonis: soak 60 menit (RAM/swap/latensi berkala) dan restart di
  tengah tulis state (hasil: state utuh atau karantina korup, tidak
  pernah hilang diam-diam). Butir observasi wajib dilaporkan pada uji
  PC nyata; otomatisasi skripnya NOT VERIFIED sampai terbukti.
