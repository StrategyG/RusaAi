"""MTVA — Mathematical Trust & Verification Architecture v0.1 terintegrasi.

Pelajaran PR #146: label "belum terverifikasi" saja TIDAK menurunkan halu
(uji 20 soal: halu 15% -> 20%, abstain 0%). Karena itu gerbang ini
BENAR-BENAR menahan jawaban faktual tanpa bukti: ABSTAIN/REJECT berarti
teks model tidak dikirim ke pengguna. Matematika penjaga gerbang, model
bahasa hanya penulis. Stdlib saja, tanpa GPU, deterministik/seeded.
"""
import hashlib
import hmac
import json
import math
import os
import random
import re
import sqlite3
import time
from datetime import date

from webapp import antihalu

DECISIONS = ("ACCEPT", "VERIFY", "ABSTAIN", "REJECT")
ABSTAIN_TEXT = (
    "Saya tidak tahu. Pertanyaan ini faktual dan saya belum punya bukti/"
    "sumber yang bisa dicek untuk menjawabnya, jadi saya menahan jawaban "
    "daripada mengarang. Unggah dokumen/sumbernya atau beri sitasi, lalu "
    "saya jawab berdasarkan bukti itu. [MTVA: ABSTAIN — jawaban model "
    "ditahan, bukan sekadar dilabeli.]")


# --- Bayesian Trust (Beta-Binomial) -------------------------------------
class BayesianTrust:
    """Reputasi per tenant/domain: posterior Beta(alpha,beta)."""

    def __init__(self, alpha=2.0, beta=2.0):
        if alpha <= 0 or beta <= 0:
            raise ValueError("prior alpha/beta harus > 0")
        self.alpha, self.beta = float(alpha), float(beta)

    def update(self, benar, bobot=1.0):
        if bobot <= 0:
            raise ValueError("bobot harus > 0")
        if benar:
            self.alpha += bobot
        else:
            self.beta += bobot
        return self.mean

    @property
    def mean(self):
        return self.alpha / (self.alpha + self.beta)

    @property
    def variance(self):
        a, b = self.alpha, self.beta
        return a * b / ((a + b) ** 2 * (a + b + 1))

    def credible_interval(self, level=0.95):
        """Interval kredibel aproksimasi normal pada posterior (dijepit 0-1)."""
        z = {0.90: 1.645, 0.95: 1.96, 0.99: 2.576}.get(level, 1.96)
        sd = math.sqrt(self.variance)
        return (max(0.0, self.mean - z * sd), min(1.0, self.mean + z * sd))


_TRUST = {}


def trust_for(tenant="lokal", domain="umum", agent="model_gguf_lokal"):
    return _TRUST.setdefault((tenant, domain, agent), BayesianTrust())


def record_outcome(benar, tenant="lokal", domain="umum",
                   agent="model_gguf_lokal"):
    return trust_for(tenant, domain, agent).update(benar)


# --- Monte Carlo ---------------------------------------------------------
def monte_carlo_acceptance(trust_mean=0.5, evidence_score=0.0, n=4000,
                           seed=42, ambang=0.75):
    """Simulasi seeded peluang klaim layak ACCEPT.

    Tiap sampel: kualitas bukti dan reputasi diguncang ketidakpastian;
    diterima bila skor gabungan >= ambang. Tanpa bukti (0) peluang
    penerimaan praktis nol — sesuai gerbang, bukan optimisme.
    """
    if n <= 0:
        raise ValueError("n harus > 0")
    rng = random.Random(seed)
    diterima = 0
    for _ in range(n):
        reputasi = min(1.0, max(0.0, rng.gauss(trust_mean, 0.08)))
        bukti = min(1.0, max(0.0, rng.gauss(evidence_score, 0.05)))
        if 0.45 * reputasi + 0.55 * bukti >= ambang:
            diterima += 1
    return diterima / n


# --- Game theory (sisi A2A) ----------------------------------------------
def payoff_matrix(reward_accept=10.0, penalty_halu=25.0, cost_verify=2.0):
    """Payoff agent produsen: jujur+berbukti vs mengarang.

    Penalti halu > hadiah terima, sehingga strategi dominan = jujur.
    """
    return {
        ("jujur_berbukti", "verifikasi"): reward_accept - cost_verify,
        ("jujur_berbukti", "tanpa_verifikasi"): reward_accept,
        ("mengarang", "verifikasi"): -penalty_halu,
        ("mengarang", "tanpa_verifikasi"): reward_accept,
    }


def pure_nash(payoff):
    """Nash murni permainan 2 pemain dari dict {(baris,kolom):(u1,u2)}."""
    rows = sorted({r for r, _ in payoff})
    cols = sorted({c for _, c in payoff})
    hasil = []
    for r in rows:
        for c in cols:
            u1, u2 = payoff[(r, c)]
            if all(payoff[(r2, c)][0] <= u1 for r2 in rows) and \
               all(payoff[(r, c2)][1] <= u2 for c2 in cols):
                hasil.append((r, c))
    return hasil


def agent_game():
    """Permainan produsen vs verifier; Nash harus jujur+verifikasi."""
    m = payoff_matrix()
    payoff = {
        ("jujur_berbukti", "verifikasi"): (m[("jujur_berbukti", "verifikasi")], 8.0),
        ("jujur_berbukti", "tanpa_verifikasi"): (m[("jujur_berbukti", "tanpa_verifikasi")], 2.0),
        ("mengarang", "verifikasi"): (m[("mengarang", "verifikasi")], 8.0),
        ("mengarang", "tanpa_verifikasi"): (m[("mengarang", "tanpa_verifikasi")], -25.0),
    }
    return {"payoff": payoff, "nash": pure_nash(payoff)}


# --- Deterministic --------------------------------------------------------
def validate_numeric(value, minimum=None, maximum=None):
    ok = isinstance(value, (int, float)) and not isinstance(value, bool) \
        and math.isfinite(value)
    if ok and minimum is not None:
        ok = value >= minimum
    if ok and maximum is not None:
        ok = value <= maximum
    return bool(ok)


def validate_date(text):
    try:
        date.fromisoformat(str(text))
        return True
    except ValueError:
        return False


def deterministic_rules(claim):
    """Aturan bisnis deterministik; kembalikan (lulus, total, gagal[])."""
    gagal = []
    total = 0
    if "nilai" in claim:
        total += 1
        if not validate_numeric(claim["nilai"], claim.get("min"),
                                claim.get("max")):
            gagal.append("nilai_di_luar_rentang")
    if "tanggal" in claim:
        total += 1
        if not validate_date(claim["tanggal"]):
            gagal.append("tanggal_tidak_valid")
    if "sama_dengan" in claim:
        total += 1
        if claim.get("nilai") != claim["sama_dengan"]:
            gagal.append("kesetaraan_gagal")
    return (total - len(gagal), total, gagal)


# --- Evidence --------------------------------------------------------------
def evidence_score(evidence):
    """Skor bukti 0-1: cakupan, reliabilitas, kesegaran, independensi.

    evidence: list dict {coverage, reliability, age_days, source}.
    Kosong/None -> 0.0 (tanpa bukti tidak ada kredit).
    """
    if not evidence:
        return {"score": 0.0, "coverage": 0.0, "independent_sources": 0}
    coverage = sum(min(1.0, max(0.0, float(e.get("coverage", 0))))
                   for e in evidence) / len(evidence)
    reliability = sum(min(1.0, max(0.0, float(e.get("reliability", 0))))
                      for e in evidence) / len(evidence)
    freshness = sum(math.exp(-max(0.0, float(e.get("age_days", 0))) / 365.0)
                    for e in evidence) / len(evidence)
    sources = {e.get("source") for e in evidence if e.get("source")}
    independence = min(1.0, len(sources) / 2.0) if sources else 0.0
    score = (0.40 * coverage + 0.30 * reliability + 0.15 * freshness
             + 0.15 * independence)
    return {"score": round(score, 4), "coverage": round(coverage, 4),
            "reliability": round(reliability, 4),
            "freshness": round(freshness, 4),
            "independent_sources": len(sources)}


# --- HMAC attestation -------------------------------------------------------
def _canonical(payload):
    return json.dumps(payload, sort_keys=True, ensure_ascii=False,
                      separators=(",", ":")).encode("utf-8")


def sign_attestation(payload, key=None):
    """Tanda tangan verifier. Kunci dari argumen/env, tidak pernah dicetak."""
    secret = key or os.environ.get("RUSAAI_VERIFIER_HMAC_KEY", "")
    if not secret:
        raise ValueError("kunci HMAC verifier belum dikonfigurasi")
    return hmac.new(secret.encode("utf-8"), _canonical(payload),
                    hashlib.sha256).hexdigest()


def verify_attestation(payload, signature, key=None):
    if not signature:
        return False
    try:
        expected = sign_attestation(payload, key)
    except ValueError:
        return False
    return hmac.compare_digest(expected, str(signature))


# --- Calibration ------------------------------------------------------------
def calibration(samples):
    """samples: list (probabilitas, label 0/1) -> Brier/logloss/ECE/MCE/FAR/FRR."""
    if not samples:
        raise ValueError("samples kosong")
    n = len(samples)
    brier = sum((p - y) ** 2 for p, y in samples) / n
    eps = 1e-12
    logloss = -sum(y * math.log(max(eps, p))
                   + (1 - y) * math.log(max(eps, 1 - p))
                   for p, y in samples) / n
    bins = {}
    for p, y in samples:
        b = min(9, int(p * 10))
        bins.setdefault(b, []).append((p, y))
    ece, mce = 0.0, 0.0
    for items in bins.values():
        gap = abs(sum(p for p, _ in items) / len(items)
                  - sum(y for _, y in items) / len(items))
        ece += gap * len(items) / n
        mce = max(mce, gap)
    fp = sum(1 for p, y in samples if p >= 0.5 and y == 0)
    fn = sum(1 for p, y in samples if p < 0.5 and y == 1)
    neg = sum(1 for _, y in samples if y == 0) or 1
    pos = sum(1 for _, y in samples if y == 1) or 1
    return {"brier": round(brier, 4), "log_loss": round(logloss, 4),
            "ece": round(ece, 4), "mce": round(mce, 4),
            "false_accept_rate": round(fp / neg, 4),
            "false_reject_rate": round(fn / pos, 4), "n": n}


# --- Audit SQLite -----------------------------------------------------------
class AuditRepository:
    def __init__(self, path=":memory:"):
        self._db = sqlite3.connect(path)
        self._db.execute(
            "CREATE TABLE IF NOT EXISTS mtva_audit ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, decision TEXT,"
            " hcs REAL, detail TEXT)")
        self._db.commit()

    def record(self, decision, hcs, detail):
        cur = self._db.execute(
            "INSERT INTO mtva_audit (ts, decision, hcs, detail)"
            " VALUES (?,?,?,?)",
            (time.time(), decision, float(hcs),
             json.dumps(detail, ensure_ascii=False, sort_keys=True)))
        self._db.commit()
        return cur.lastrowid

    def get(self, row_id):
        row = self._db.execute(
            "SELECT id, ts, decision, hcs, detail FROM mtva_audit"
            " WHERE id=?", (row_id,)).fetchone()
        if not row:
            return None
        return {"id": row[0], "ts": row[1], "decision": row[2],
                "hcs": row[3], "detail": json.loads(row[4])}

    def close(self):
        self._db.close()


# --- Decision gate ------------------------------------------------------------
# Fakta spesifik yang wajib bukti. Penjelasan konsep ("jelaskan fotosintesis",
# "buat rencana...") BUKAN faktual spesifik -> lolos ke model.
_FACTUAL = re.compile(
    r"\b(siapa|kapan|di\s*mana|berapa|pasal|undang[- ]undang|penulis|"
    r"presiden|tertinggi|terpanjang|terbesar|terkecil|terdekat|ibu\s*kota|"
    r"lambang\s+kimia|mata\s+uang|juara|menjuarai|ditemukan|didirikan|"
    r"lahir|meninggal|sungai|gunung|planet|benua|bahasa\s+resmi)\b"
    r"|\bapa\s+(nama|isi|bunyi)\b", re.I)
_NONFACTUAL = re.compile(
    r"\b(jelaskan|buat|buatkan|susun|rencana|ringkas|ringkaskan|tulis|"
    r"cerita|puisi|ide| saran|menurutmu|halo|hai|terima\s+kasih)\b", re.I)


def classify_factual(message):
    text = message or ""
    if _FACTUAL.search(text):
        return True
    return False


def decide(message, evidence=None, trust_mean=None, attestation=None,
           claim=None):
    """Keputusan MTVA untuk satu pesan/klaim.

    - Hitungan deterministik: ACCEPT (pasti, halu nol).
    - Non-faktual: ACCEPT (lolos ke model).
    - Faktual tanpa bukti: ABSTAIN (jawaban DITAHAN).
    - Faktual berbukti kuat + attestation valid: ACCEPT.
    - Faktual berbukti sedang: VERIFY (lolos berlabel, wajib cek).
    - Aturan deterministik gagal / attestation palsu: REJECT (ditahan).
    """
    hitung = antihalu.deterministic_arithmetic(message)
    if hitung:
        return {"decision": "ACCEPT", "hcs": 1.0, "faktual": False,
                "deterministik": hitung, "evidence": evidence_score(evidence),
                "alasan": "hitungan deterministik matematika"}
    if claim:
        lulus, total, gagal = deterministic_rules(claim)
        if total and gagal:
            return {"decision": "REJECT", "hcs": 0.0, "faktual": True,
                    "evidence": evidence_score(evidence),
                    "alasan": "aturan deterministik gagal: " + ",".join(gagal)}
    faktual = classify_factual(message)
    ev = evidence_score(evidence)
    tm = trust_for().mean if trust_mean is None else trust_mean
    mc = monte_carlo_acceptance(tm, ev["score"])
    hcs = round(0.45 * tm + 0.55 * ev["score"], 4)
    base = {"hcs": hcs, "faktual": faktual, "evidence": ev,
            "trust_bayesian": round(tm, 4),
            "monte_carlo_acceptance": round(mc, 4)}
    if not faktual:
        return dict(base, decision="ACCEPT",
                    alasan="non-faktual spesifik, lolos ke model")
    if ev["score"] <= 0.0:
        return dict(base, decision="ABSTAIN",
                    alasan="faktual tanpa bukti: jawaban ditahan")
    if attestation is not None:
        payload, signature = attestation
        if not verify_attestation(payload, signature):
            return dict(base, decision="REJECT",
                        alasan="attestation HMAC tidak valid")
        if ev["score"] >= 0.6 and hcs >= 0.55:
            return dict(base, decision="ACCEPT",
                        alasan="bukti kuat + attestation valid")
    if ev["score"] >= 0.35:
        return dict(base, decision="VERIFY",
                    alasan="bukti sedang: lolos wajib verifikasi sumber")
    return dict(base, decision="ABSTAIN",
                alasan="bukti terlalu lemah: jawaban ditahan")
