# MTVA — Mathematical Trust & Verification Architecture

Terintegrasi di `webapp/mtva.py`, ter-wiring ke chat
(`webapp/features.py: generate_chat_answer`).

## Pelajaran penentu (PR #146)
Label "belum terverifikasi" saja tidak menurunkan halu: uji 20 soal di
Colab halu naik 15% -> 20%, abstain 0%. Karena itu MTVA **menahan**
jawaban: ABSTAIN/REJECT berarti teks model tidak dikirim ke pengguna.

## Modul
- Bayesian Trust Beta-Binomial per tenant/domain/agent + interval kredibel.
- Monte Carlo seeded peluang terima (tanpa bukti = 0%).
- Game theory A2A: penalti halu > hadiah terima; Nash jujur+verifikasi.
- Deterministic: angka/rentang/tanggal/kesetaraan + hitungan pasti.
- Evidence: cakupan, reliabilitas, kesegaran, sumber independen.
- Decision gate: ACCEPT / VERIFY / ABSTAIN / REJECT.
- HMAC attestation verifier (`RUSAAI_VERIFIER_HMAC_KEY`, tidak dicetak).
- Calibration: Brier, log loss, ECE, MCE, false-accept/reject.
- Audit repository SQLite.

## Aturan chat
- Hitungan deterministik -> dijawab pasti.
- Non-faktual spesifik (jelaskan konsep, rencana, kreatif) -> lolos model.
- Faktual tanpa bukti -> ABSTAIN "Saya tidak tahu" (jawaban ditahan).
- Faktual bukti sedang -> VERIFY berlabel wajib cek sumber.
- Faktual bukti kuat + attestation valid -> ACCEPT.
- Attestation palsu / aturan deterministik gagal -> REJECT (ditahan).

## Batas jujur
Threshold belum dikalibrasi dataset klaim berlabel manusia; ClaimVerifier
semantik independen belum ada; evidence belum otomatis terhubung ke indeks
PDF proyek. Penurunan halu wajib dibuktikan uji ulang 20 soal yang sama
sesudah merge + restart, bukan diklaim dari tes unit.
