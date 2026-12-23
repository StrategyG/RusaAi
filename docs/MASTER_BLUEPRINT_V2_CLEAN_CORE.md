# MASTER BLUEPRINT & ROADMAP PENGEMBANGAN RUSAAI (v2.0 — CLEAN CORE)

**Status Repositori Acuan:** `StrategyG/RusaAi` (`main` @ `a46b339`)  
**Kunci Arsitektur:** Zero RAG · Zero MCP · Direct HTTPS JSON A2A · Deterministic-First · Fail-Closed · Human-in-the-Loop (HITL)

## 1. Tesis Arsitektur & Baseline Sistem

RusaAi tidak diposisikan sebagai mesin pencarian dokumen (RAG) atau server protokol perantara berlapis (MCP). Fokus utamanya adalah **koordinator multi-agen deterministik** untuk produksi konten video dan pemasaran lintas agen eksternal, sambil mengumpulkan data latih berkualitas tinggi bagi target model lokal `RusaAi-Edge-1.54B` yang saat ini masih berstatus `DESIGN_ONLY`.

| Komponen | Kondisi Aktual (`main` @ `a46b339`) | Keputusan Arsitektur v2.0 |
| :--- | :--- | :--- |
| **Runtime & Inference** | `llm-project/serve/app.py` (1.185 baris) dan `model_runtime.py` (658 baris) bersih dari RAG/MCP; profil CPU 16 GB hanya menampung 1 generasi aktif + 3 antrean (profil 8 GB: 1 antrean) | Pertahankan bersih; pisahkan orkestrasi A2A dari beban inferensi CPU agar tidak memicu saturasi antrean |
| **Tool Gateway** | `rusa_agents/tool_gateway.py` (531 baris) bersih dari RAG/MCP | Jadikan fondasi eksekusi terkontrol bersama `rusa_agents/a2a_coordinator/` |
| **Sisa RAG & MCP** | Terisolasi di `rusa_mcp/`, `rusa_knowledge/`, `Dockerfile.rag-mcp`, `requirements-rag-*.txt`, `agent_tools.py`, `config.py`, dan `.env.example` | Hapus permanen melalui `scripts/strip_rag_and_mcp.sh` pada branch `fix/rusaai-core-no-rag-no-mcp` |
| **Infrastruktur Kontainer** | 4 layanan `docker-compose.yml`: `postgres` (`16-alpine`), `api` (`1g` RAM, port `8000`), `worker` (`2g` RAM, port `9100`), `web` (Next.js, `512m` RAM, port `3000`) | Maksimalkan 4 layanan inti tanpa menambah database vektor atau broker MCP |

## 2. Arsitektur Target 4 Lapisan

1. **Lapisan Rule & Validasi Deterministik (Zero-LLM Zone):** Menangani seluruh kalkulasi angka (margin, BEP afiliasi, durasi skrip, batas karakter, validasi UTM), pengecekan skema JSON (`schemas/a2a/generation-and-qc-envelope.schema.json`), serta penyaringan anti-AI slop sebelum atau sesudah output agen diterima.
2. **Lapisan Koordinator A2A Direct HTTPS JSON (`rusa_agents/a2a_coordinator/`):** Menggantikan seluruh jalur MCP dengan panggilan HTTP/HTTPS JSON langsung berbasis FastAPI (`fastapi_routes.py`, `http_client.py`, `router.py`) yang mengacu pada registri statis `config/external_agents.a2a.json`. Setiap panggilan wajib membawa `idempotency_key`, batas waktu tegas, dan *bounded retry* untuk kegagalan transien.
3. **Lapisan Persistensi, Antrean & Telemetri (`postgres` + `worker`):** Menyimpan status setiap tahap pipeline, riwayat revisi, payload envelope, dan audit log di PostgreSQL (`db/migrations/20261220_a2a_coordinator_state.sql`). Metrik keberhasilan tahap, rasio revisi, dan latensi agen diekspos melalui `qc_telemetry.py` (format Prometheus di `worker` port `9100`).
4. **Lapisan Approval & SFT Flywheel (`web/` Next.js + `sft_flywheel.py`):** Menyediakan gerbang *Human-in-the-Loop* di `web/` (port `3000`) untuk meninjau hasil akhir sebelum publikasi. Hanya paket produksi yang lulus `final_qc_gate` dan berstatus `APPROVED_HUMAN` yang diekspor otomatis ke JSONL oleh `sft_flywheel.py` sebagai korpus latih `RusaAi-Edge-1.54B`.

## 3. Pipeline Produksi Multi-Agen & Mekanisme Surgical Revision

1. **`strategy_and_script`**: Menyusun sudut pesan, struktur hook-isi-CTA, dan estimasi durasi berbasis parameter SKU.
2. **`copy_and_funnel`**: Menghasilkan teks caption, overlay layar, dan struktur penawaran dengan tautan UTM tervalidasi.
3. **`keyframe_and_video`**: Menerjemahkan skrip menjadi daftar shot, prompt visual keyframe, dan spesifikasi aset video.
4. **`creative_packaging`**: Mengemas metadata publikasi, thumbnail brief, dan paket aset siap tayang.
5. **`final_qc_gate`**: Menilai kesesuaian suara merek, kepatuhan aturan klaim, dan kelengkapan teknis lintas 4 tahap sebelumnya.

Jika `final_qc_gate` menolak output, mekanisme **Surgical Stage-Targeted Revision** hanya mengembalikan tugas ke agen pada tahap yang gagal disertai catatan koreksi spesifik, dengan batas maksimal 2 putaran revisi per tahap (fail-closed ke `ESCALATED_MANUAL` pada kegagalan ke-3).

## 4. Roadmap Pengembangan 4 Tahap

| Tahap | Fokus Pengembangan | Deliverable Teknis Utama | Kriteria Lolos (Definition of Done) |
| :--- | :--- | :--- | :--- |
| **Tahap 1: Clean Core & Deterministic Rule Layer** | Pembersihan total RAG/MCP dan penguncian aturan deterministik | `strip_rag_and_mcp.sh`, modul `a2a_coordinator/`, validator numerik & anti-slop Python murni, `test_a2a_coordinator.py`, CI grep gate | 0 referensi RAG/MCP di seluruh repositori; seluruh kontrak envelope dan batas retry lulus uji otomatis |
| **Tahap 2: PostgreSQL A2A State & Queue Persistence** | Memindahkan state pipeline dari memori ke PostgreSQL | `db/migrations/20261220_a2a_coordinator_state.sql` (`a2a_runs`, `a2a_stage_attempts`, `a2a_qc_verdicts`, `a2a_idempotency_keys`, `a2a_human_approvals`); integrasi worker asinkron | Restart `api` atau `worker` tidak menggandakan panggilan agen eksternal dan mampu melanjutkan tahap tertunda |
| **Tahap 3: Next.js `web/` Approval & Audit Gate** | Antarmuka kendali manusia sebelum aset keluar ke kanal eksternal | Dashboard `web/` (port `3000`): diff revisi per tahap, skor QC, tombol *Approve / Reject / Request Targeted Revision*, riwayat audit | Tidak ada aset berstatus `READY_TO_PUBLISH` tanpa tanda tangan approval eksplisit di PostgreSQL |
| **Tahap 4: Production Certification & SFT Flywheel** | Sertifikasi stabilitas operasional dan jalur data latih `RusaAi-Edge-1.54B` | Uji beban profil 8 GB & 16 GB, dashboard Prometheus/alerting dari `qc_telemetry.py`, pipeline kurasi JSONL `sft_flywheel.py` | Latensi p95 API stabil dalam batas RAM `1g`/`2g`, 0 deadlock scheduler, dataset SFT tervalidasi siap latih |

## 5. Structured Risk Matrix & Failure-Mode Audit

| Kode | Mode Kegagalan | Dampak | Mekanisme Fail-Closed & Mitigasi Teknis |
| :--- | :--- | :--- | :--- |
| **R-01** | Saturasi CPU / Deadlock Antrean (profil 8–16 GB) | Timeout massal pada layanan `api` (`1g` RAM) | Pisahkan antrean A2A ke `worker` (`2g` RAM) via PostgreSQL; batas konkurensi keras & timeout HTTP eksplisit |
| **R-02** | Halusinasi angka/aturan bisnis oleh agen eksternal | Kerugian kampanye atau UTM rusak | Kalkulasi numerik/BEP/UTM dikunci di Python deterministik; tolak payload jika menyimpang dari toleransi |
| **R-03** | Duplikasi biaya & eksekusi ganda saat retry | Pemborosan kuota API dan konflik aset | Wajib `idempotency_key` deterministik per `(run_id, stage, attempt_hash)` terkunci di PostgreSQL |
| **R-04** | Loop revisi tak berujung antara generator dan QC | Pekerjaan tersangkut permanen | Hard cap maksimal 2 putaran revisi per tahap; kegagalan ke-3 otomatis `ESCALATED_MANUAL` |
| **R-05** | Regresi dependensi RAG/MCP dari merge branch lama | Konflik build dan kebocoran konfigurasi usang | CI grep gate `.github/workflows/ci-no-rag-no-mcp-gate.yml` menggagalkan PR jika ada referensi RAG/MCP |
| **R-06** | Publikasi tanpa verifikasi atau polusi dataset SFT | Kerusakan reputasi merek & degradasi model | Status publish terkunci di balik approval manusia; `sft_flywheel.py` hanya mengekspor `APPROVED_HUMAN` |
