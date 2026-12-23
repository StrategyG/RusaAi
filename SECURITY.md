# Keamanan RusaAi

- Server web lokal bind hanya `127.0.0.1`; token MCP/model besar hanya
  dari environment variable backend, tidak pernah dikirim ke browser.
- Upload Chat Project tidak dieksekusi; batas ukuran/jenis ditegakkan
  backend; PDF diekstrak lokal (stdlib), PDF terenkripsi/pindaian
  dilabeli belum terindeks, isinya tidak dikarang.
- Pindai rahasia: `python3 scripts/cek_rahasia.py .` (juga di CI).
  Jangan commit `.env`, kunci, token, state pengguna, atau backup state.
- Tugas terjadwal/agent berbau biaya, publish, komunikasi eksternal,
  atau hapus permanen berhenti menunggu persetujuan pemilik.
- Laporkan kerentanan ke pemilik repo secara privat; jangan buka issue
  publik berisi kredensial/data pribadi.
