# Hybrid Reasoning RusaAi

RusaAi = AI orchestrator lokal yang memiliki kemampuan berpikir dan bekerja:
- **Lokal (selalu):** routing T0-T4, PolicyEngine, AuditLog hash-chain,
  SOUL.md/memori/instruksi editable, akun anti-bocor, tool Verity read-only,
  model kecil CPU untuk tugas ringan.
- **Model besar (hanya finishing):** reasoning kompleks, kritik arsitektur,
  strategi, evaluasi — dipanggil sekali per tugas bila router memutuskan
  kompleks atau keyakinan lokal < 0.6.
- **Gerbang manusia:** tulis/aksi berisiko = approval; rahasia/escape/
  push/merge/deploy = deny, model besar tidak bisa melewatinya.
- **Anti-bocor:** paket finishing ter-redaksi (email/token/kunci), terbatas
  ukuran, model besar tidak mengeksekusi tool dan tidak mengubah policy.
- **Jujur saat offline:** tanpa model besar -> `BLOCKED_NEEDS_BIG_MODEL`
  + paket siap serah manual; kegagalan model besar -> fallback draf lokal.

Konfigurasi adapter HTTP (opt-in eksplisit `allow_external=True`):
`RUSA_BIG_MODEL_URL` (https, OpenAI-compatible), `RUSA_BIG_MODEL`,
`RUSA_BIG_MODEL_API_KEY` (env sesaat saja, tidak pernah disimpan/dilog).
