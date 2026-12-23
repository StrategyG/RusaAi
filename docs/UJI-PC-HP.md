# Uji PC i5 / HP nyata — satu perintah

Status sampai dijalankan di mesin target: **NOT VERIFIED**.

## PC (Windows/Linux, Python >= 3.10, tanpa GPU, Rp0)

```bash
python3 scripts/uji_pc_hp.py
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

## HP nyata

Server sengaja bind `127.0.0.1` saja, jadi HP tidak bisa membuka UI
PC lewat Wi-Fi — itu batas keamanan yang dinyatakan, bukan bug.
Uji HP yang sah saat ini: (1) buka UI di browser PC pada lebar
360/430 px (mode perangkat) untuk audit layout, dan (2) bila Python
tersedia di HP (mis. Termux), jalankan perintah yang sama di HP dan
simpan keluarannya. Akses HP-ke-PC dan aplikasi Android native:
NOT VERIFIED/BLOCKED sampai endpoint + autentikasi ditetapkan
pemilik. Kirim keluaran skrip + tangkapan layar ke pemilik sebagai
bukti; jangan kirim token/kredensial apa pun.
