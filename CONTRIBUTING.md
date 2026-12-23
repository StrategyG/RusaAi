# Kontribusi RusaAi (integrasi StrategyG)

Repo ini bagian dari payung StrategyG dengan repo terpisah: RusaAi
(orchestrator lokal), Verity MCP, dan Zero-Cost Studio MCP (layanan
VPS). Jangan menggabungkan ketiganya ke satu repo tanpa keputusan
pemilik; UI RusaAi hanya klien MCP lewat gateway backend lokal.

- Kerja lewat branch + PR draft; merge/push `main`/deploy/publikasi
  hanya atas perintah eksplisit pemilik.
- Sebelum push: `python3 -m unittest discover -s tests` hijau penuh
  dan `python3 scripts/cek_rahasia.py .` nol temuan. CI menjalankan
  perintah yang sama.
- Status jujur: fitur belum terhubung dinyatakan BLOCKED/NOT VERIFIED
  beralasan, tidak dipalsukan hijau. Gerbang: `docs/DEPLOY-GATE.md`.
- Lisensi repo belum diputuskan pemilik (lihat `LICENSE-NOTE.md`);
  jangan menambah/mengubah lisensi tanpa keputusan pemilik.
