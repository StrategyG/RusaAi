# Uji PC i5 / HP nyata — satu perintah

Status sampai dijalankan di mesin target: **NOT VERIFIED**.
Ambang PASS/FAIL tertulis sebelum uji: `docs/AMBANG-UJI-PC-HP.md`; laporan menilai tiap butir PASS/FAIL/NOT_VERIFIED terhadap ambang itu. Mode `--cepat` vonisnya NOT_VERIFIED, bukan PASS.
Versi sangat singkat untuk HP: `docs/UJI-HP-LAN-SINGKAT.md`.
Sesudah uji, isi `LAPORAN-HASIL-UJI.txt` dan kirim bersama
`laporan-uji.json` (tanpa kata sandi/kode akses/URL HP).

## PC (Windows/Linux, Python >= 3.10, tanpa GPU, Rp0)

```bash
python3 scripts/uji_pc_hp.py --laporan laporan-uji.json
```

Keluarannya melaporkan versi/OS/CPU/RAM, ukuran statis, hasil tes
penuh, health check nyata, latensi chat lokal median/p95, dan
degradasi jujur saat MCP/model besar belum terkonfigurasi. Skrip
aman: state sementara, hanya `127.0.0.1`, tanpa kredensial, tanpa
jaringan keluar, tidak mengubah state pengguna. Varian cepat tanpa
tes penuh: `python3 scripts/uji_pc_hp.py --cepat`.

Sesudah PASS, jalankan aplikasi (`jalankan-aplikasi.sh` /
`JALANKAN-APLIKASI.bat`), buka UI lokal, dan periksa manual: panel
kanan (tugas/sumber/status), upload PDF berteks di Chat Project lalu
tanya isinya (sitasi halaman), buat jadwal target agent proyek.

## HP nyata lewat LAN (opt-in ber-token)

Bawaan server tetap bind `127.0.0.1` saja. Untuk membuka UI dari HP
di Wi-Fi yang sama, jalankan di PC:

```bash
python3 -m webapp --lan
```

Server mencetak URL `http://<IP-LAN-PC>:8765/?token=...`. Buka URL
itu sekali di browser HP: token ditukar cookie HttpOnly dan URL
dibersihkan. Tanpa token yang benar semua endpoint menjawab 401.
Token acak berubah tiap server dimulai (atau tetapkan
`WEBAPP_LAN_TOKEN`); jangan bagikan URL bertoken, dan hanya pakai
di Wi-Fi tepercaya — trafik LAN ini HTTP, bukan HTTPS.

Status sampai benar-benar dibuka dari HP target: NOT VERIFIED.
Aplikasi Android native tetap belum ada. Kirim keluaran skrip uji
(`--laporan laporan-uji.json`) + tangkapan layar HP sebagai bukti;
jangan kirim token/kredensial apa pun.
