# RusaAi UI

Tampilan RusaAi yang sederhana, bersih, dan proporsional — dirancang agar user
merasakan lebih mudah menggunakannya, terutama di HP.

Visi: RusaAi menjadi manajemen akun yang terhubung ke berbagai platform memakai
**MCP universal**, dan dapat merancang project apa saja dari plugin-plugin
tersebut menjadi **template** sesuai kebutuhan user.

## Layar

- **Chat** — sapaan "Halo, ada yang bisa dibantu?", kartu "MULAI DARI SINI"
  (Buat dokumen, Analisis, Coding, Belajar), kotak pesan dengan Lampiran,
  mikrofon, dan tombol kirim bulat.
- **Project** — template project dari plugin + project berjalan dengan
  checklist dan progres.
- **Cloud** — manajemen akun platform + katalog plugin MCP universal
  aktif/nonaktif.
- **Setelan** — mode gelap, notifikasi status, ringkasan koneksi.

## Menjalankan

UI statis tanpa dependensi. Buka `index.html` di browser, atau sajikan folder
ini dengan server statis apa pun, misalnya:

```bash
python3 -m http.server 8000 --directory rusaai-ui
```

Data (akun, plugin, template, project, setelan, chat) tersimpan lokal di
browser lewat `localStorage`.

## Status jujur

Ini papan kendali dan perancang tampilan. Akun dan plugin katalog awal
berstatus **"Belum terhubung"** dan plugin **nonaktif secara bawaan**; belum
ada koneksi nyata ke platform mana pun sampai koneksi OAuth per platform
dibuat atas izin user. Bukan production-ready.
