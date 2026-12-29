# Keputusan: recovery-first, bukan sesi permanen

Tanggal keputusan: 24–28 Des 2026 (rapat + uji runtime + paket infra Rp0).

## Keputusan

1. Colab gratis dipakai sebagai **meja kerja interaktif sementara**, bukan
   VPS. Sesi maks ±12 jam, idle timeout, dan larangan FAQ (SSH, remote
   desktop, bypass UI notebook) membuat "VPS permanen di Colab gratis"
   tidak sah dan tidak andal — dinilai 2–3/10 sebagai VPS harian.
2. Investasi diarahkan ke **ketahanan state**: checkpoint atomik 3 generasi
   + manifest + SHA256, restore terverifikasi dengan fallback generasi,
   heartbeat ber-timestamp agar status basi terdeteksi dari luar, supervise
   backoff. Runtime mati adalah kejadian normal yang dipulihkan, bukan
   kegagalan yang dicegah dengan anti-idle.
3. Default repo **mematikan** desktop/VS Code/SSH/tunnel. Pemilik boleh
   menyalakannya sadar risiko kebijakan akun; mitigasi teknis (password
   Secret, Tailscale fail-closed, host key tidak di Drive) mengurangi
   risiko keamanan, bukan konflik kebijakan.
4. Rumah permanen Rp0 yang sah adalah **Oracle Always Free A1**; Colab
   tidak menggantikannya. Multi-akun hanya untuk pekerjaan masing-masing,
   bukan rotasi mengakali kuota.
5. Snapshot 5 menit (bukan 15) untuk pekerjaan aktif; kode penting di git,
   checkpoint untuk state, bukan pengganti version control.

## Konsekuensi yang diterima

- Kehilangan maks ±5 menit kerja per kematian runtime.
- Tidak ada alamat tetap dari Colab; URL tunnel berotasi dan bukan fondasi.
- Run All manual tetap diperlukan sesudah runtime mati.
