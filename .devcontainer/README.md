# Codespace RusaAi + Codex

Konfigurasi ini menyiapkan GitHub Codespace untuk repo RusaAi dengan:

- **Muse resmi OpenAI** — paket npm `@openai/codex`, dipasang otomatis
  oleh `postCreateCommand` (`npm install -g @openai/codex`). Perhatian: paket
  npm tanpa scope bernama `codex` BUKAN milik OpenAI, jangan dipakai.
- **Ekstensi VS Code Codex resmi** — `OpenAI.chatgpt` ("Codex – OpenAI's
  coding agent", publisher OpenAI di Visual Studio Marketplace).
- Node.js 22, Python 3.12, Java 17 untuk kebutuhan repo ini (webapp Python,
  Android OnDevice Java, tooling Node).

Sumber resmi: README repo `openai/codex` di GitHub (perintah
`npm install -g @openai/codex`), dokumentasi
<https://developers.openai.com/codex/ide>, dan listing Marketplace
`OpenAI.chatgpt`.

## ⚠️ Amankan akun dulu

Jangan membuat Codespace atau login Codex sebelum akun GitHub pemilik repo
aman: kata sandi diganti sendiri dari github.com, 2FA aktif, dan sesi/token/
SSH key/OAuth app asing sudah dicabut. Codespace yang dibuat dari akun yang
terkompromi ikut terkompromi.

## ⚠️ Kuota dan biaya Codespaces

GitHub Codespaces **bukan gratis tanpa batas**: akun personal mendapat kuota
gratis terbatas per bulan (jam core + storage), sesudahnya berbayar bila ada
metode pembayaran. Agar tetap Rp0:

1. Pakai machine type terkecil (2-core) saat membuat Codespace.
2. **Stop** Codespace sesudah selesai kerja (jangan dibiarkan jalan).
3. **Hapus** Codespace yang sudah tidak dipakai — storage Codespace berhenti
   pun tetap menggerus kuota.
4. Cek pemakaian di GitHub → Settings → Billing → Codespaces sebelum
   membuat yang baru.

## Cara membuat Codespace (langkah pemilik)

1. Buka repo `StrategyG/RusaAi` di GitHub, pilih branch yang memuat folder
   `.devcontainer/` ini (branch PR ini, atau branch basis sesudah merge).
2. Tombol hijau **Code** → tab **Codespaces** → **Create codespace on
   <branch>**, pilih machine 2-core.
3. Tunggu build selesai; `postCreateCommand` memasang Muse dan mencetak
   `codex --version` di terminal sebagai bukti terpasang.
4. **Login Codex adalah langkah pemilik sendiri** — tidak ada kredensial di
   repo ini. Di terminal Codespace jalankan `codex`, lalu ikuti alur
   sign-in ChatGPT/OpenAI yang ditampilkan; atau buka panel ekstensi Codex
   di sidebar VS Code dan sign in dari sana. Jangan pernah menempel kata
   sandi/API key ke file repo atau chat.
5. Selesai kerja: commit/push pekerjaan ke branch sendiri, lalu stop dan
   hapus Codespace.

## Keamanan kredensial

- Login Codex tersimpan di home Codespace (`~/.codex/`), di luar repo.
  `.gitignore` repo mengabaikan `.codex/` dan file auth sejenis sebagai
  pengaman tambahan bila ada yang tersalin ke workspace.
- Jangan commit `.env`, token, atau `auth.json`. Bila ragu, jalankan
  `git status` sebelum commit dan periksa daftar file-nya.

## Status bukti

- Konfigurasi ini divalidasi JSON dan dipindai rahasia sebelum masuk repo.
- **NOT VERIFIED:** Codespace dari konfigurasi ini belum pernah dibuat/
  dijalankan dari sini (pembuatan dan login adalah langkah pemilik), jadi
  keberhasilan build image + pemasangan Codex di Codespace nyata belum
  terbukti sampai pemilik menjalankannya sekali.
