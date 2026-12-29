# Codespace RusaAi + Codex (konfigurasi ramping)

Konfigurasi ini menyiapkan GitHub Codespace untuk repo RusaAi dengan prioritas
satu: **Codex jalan di machine 2-core terkecil**.

- **Image ramping resmi devcontainers** —
  `mcr.microsoft.com/devcontainers/javascript-node:22` (Node.js 22 saja).
- **Muse resmi OpenAI** — paket npm `@openai/codex`, dipasang otomatis
  oleh `postCreateCommand`, lalu `codex --version` dicetak sebagai bukti.
  Paket npm tanpa scope bernama `codex` BUKAN milik OpenAI, jangan dipakai.
- **Ekstensi VS Code Codex resmi** — `OpenAI.chatgpt` saja, tanpa ekstensi
  tambahan agar build ringan.

## Kenapa diganti: kegagalan build 29 Des 2026

Konfigurasi sebelumnya memakai image `universal:2` ditambah fitur
Python 3.12 + Java 17. Build Codespace pertama (machine 2-core) **gagal**:
`creation.log` menunjukkan `no space left on device` saat menulis
`libtorch_cpu.so` dari paket torch di dalam image universal — image itu
terlalu besar untuk disk Codespace terkecil. Codespace masuk recovery mode
dan `codex` tidak terpasang (`command not found`).

Perbaikannya: image Node-only yang jauh lebih kecil, tanpa fitur
Python/Java, ekstensi hanya Codex. Python/Java **tidak** termasuk;
bila suatu saat dibutuhkan, tambahkan manual di dalam Codespace
(mis. lewat apt) atau buat konfigurasi terpisah dengan machine lebih besar —
jangan kembalikan image universal untuk machine terkecil.

## Langkah pemilik sesudah perbaikan ter-merge

1. **Hapus Codespace gagal** "probable space chainsaw" (recovery mode) —
   Codespace berhenti pun tetap menggerus kuota storage. Jangan rebuild
   Codespace itu dari konfigurasi lama.
2. Pastikan akun GitHub aman dulu: kata sandi diganti sendiri dari
   github.com, 2FA aktif, sesi/token/SSH key/OAuth app asing dicabut.
3. Buat Codespace baru dari branch basis (sesudah merge perbaikan ini):
   repo `StrategyG/RusaAi` → branch basis → tombol **Code** → tab
   **Codespaces** → **Create codespace**, machine 2-core terkecil.
4. Tunggu build; `codex --version` tercetak otomatis di terminal sebagai
   bukti Muse terpasang.
5. **Login Codex adalah langkah pemilik sendiri** — tidak ada kredensial di
   repo ini. Jalankan `codex` di terminal Codespace dan ikuti alur sign-in
   ChatGPT/OpenAI, atau sign in lewat panel ekstensi Codex. Jangan menempel
   kata sandi/API key ke file repo atau chat.
6. Selesai kerja: commit/push ke branch sendiri, lalu **stop dan hapus**
   Codespace agar tetap Rp0 — Codespaces hanya gratis dalam kuota bulanan
   terbatas (jam core + storage), sesudahnya berbayar bila ada metode
   pembayaran. Cek pemakaian di GitHub → Settings → Billing → Codespaces.

## Keamanan kredensial

- Login Codex tersimpan di home Codespace (`~/.codex/`), di luar repo.
  `.gitignore` repo mengabaikan `.codex/` dan file auth sejenis.
- Jangan commit `.env`, token, atau `auth.json`; periksa `git status`
  sebelum commit.

## Status bukti

- Kegagalan konfigurasi lama terbukti dari `creation.log` Codespace nyata
  29 Des 2026 (`no space left on device` pada libtorch_cpu.so).
- Konfigurasi ramping ini divalidasi JSON dan dipindai rahasia sebelum
  masuk repo.
- **NOT VERIFIED:** build ulang Codespace dari konfigurasi ramping ini
  belum dijalankan; terbukti hanya sesudah pemilik membuat Codespace baru
  dan `codex --version` tercetak.
