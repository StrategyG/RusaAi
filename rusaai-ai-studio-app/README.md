---
title: RusaAi
emoji: 🦌
colorFrom: blue
colorTo: gray
sdk: docker
app_port: 7860
pinned: false
license: apache-2.0
---

# RusaAi

Chat orchestrator lokal-first: chat utama memecah tugas, sub-chat worker, backend Firestore permanen paket Spark. MCP dan Mode Flow NOT VERIFIED, reasoning model besar BLOCKED_NEEDS_BIG_MODEL.

## Gerbang Authenticator 1 pengguna (TOTP)

Login hanya kode Authenticator mandiri di `/login` (tidak terkait Google,
satu secret = satu pengguna). Aktif hanya bila environment server terisi:

- `RUSAAI_TOTP_SECRET_BASE32` — secret TOTP hasil enrollment offline pemilik
- `RUSAAI_SESSION_SECRET` — secret penandatangan sesi (≥32 karakter)
- `RUSAAI_RECOVERY_HASHES` — hash SHA-256 kode pemulihan, pisah koma

Env tidak lengkap = fail-closed: `/login` dan API login 503, endpoint
terlindungi tetap 401. Jangan pasang `RUSAAI_COOKIE_INSECURE` di produksi
(hanya tes lokal http).

Sesi Authenticator membuka app mode lokal + endpoint backend non-Firestore.
Data Firestore lama terikat UID Google dan tidak terbuka di mode ini;
endpoint tugas/worker tetap wajib token Firebase. Enrollment dilakukan
pemilik sendiri secara offline; secret/QR/kode pemulihan tidak pernah
masuk repo atau chat.
