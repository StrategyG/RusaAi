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
from datetime import date, timedelta

from webapp import antihalu, kasir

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


# --- Deterministik diperluas (kalibrasi: abstain 100% terlalu ketat) --------
_HARI = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]
_BULAN = {"januari": 1, "februari": 2, "maret": 3, "april": 4, "mei": 5,
          "juni": 6, "juli": 7, "agustus": 8, "september": 9,
          "oktober": 10, "november": 11, "desember": 12}
_NAMA_BULAN = ["", "Januari", "Februari", "Maret", "April", "Mei", "Juni",
               "Juli", "Agustus", "September", "Oktober", "November",
               "Desember"]


def _angka(text):
    """Angka Indonesia: 5.000 -> 5000, 2,5 -> 2.5, Rp dibuang pemanggil."""
    s = str(text).strip().rstrip(".,")
    if re.fullmatch(r"-?\d{1,3}(\.\d{3})+(,\d+)?", s):
        s = s.replace(".", "").replace(",", ".")
    else:
        s = s.replace(",", ".")
    val = float(s)
    return int(val) if val.is_integer() else val


def _fmt(val):
    if isinstance(val, float) and val.is_integer():
        val = int(val)
    if isinstance(val, int) and abs(val) >= 10000:
        return f"{val:,}".replace(",", ".")
    return str(val)


def deterministic_extended(message):
    """Hitungan kata/soal cerita/tanggal sederhana -> jawaban pasti.

    Meliputi: operasi kata (ditambah/dikurang/dikali/dibagi, berantai),
    persen dari, soal harga satuan x jumlah, hari N hari lagi/lalu,
    tanggal + N hari. Selain pola pasti ini -> None (model/gerbang).
    """
    text = (message or "").strip()
    low = text.lower()
    # Tanggal + N hari
    m = re.search(r"(\d{1,2})\s+(januari|februari|maret|april|mei|juni|juli|"
                  r"agustus|september|oktober|november|desember)\s+(\d{4})"
                  r".*?(\d+)\s+hari\s+(lagi|kemudian|setelah|lalu|sebelumnya|"
                  r"yang\s+lalu)", low)
    if m:
        try:
            d0 = date(int(m.group(3)), _BULAN[m.group(2)], int(m.group(1)))
        except ValueError:
            return None
        n = int(m.group(4))
        maju = m.group(5) in ("lagi", "kemudian", "setelah")
        d1 = d0 + timedelta(days=n if maju else -n)
        return ("%d %s %d %s %d hari = %d %s %d" % (
            d0.day, _NAMA_BULAN[d0.month], d0.year,
            "ditambah" if maju else "dikurang", n,
            d1.day, _NAMA_BULAN[d1.month], d1.year))
    # Hari dalam seminggu
    mh = re.search(r"hari\s+ini\s+(?:hari\s+)?(senin|selasa|rabu|kamis|"
                   r"jumat|sabtu|minggu)", low)
    mn = re.search(r"(\d+)\s+hari\s+(lagi|kemudian|setelah|yang\s+lalu|lalu|"
                   r"sebelumnya)", low)
    if mh and mn:
        idx = _HARI.index(mh.group(1).capitalize())
        n = int(mn.group(1))
        maju = mn.group(2) in ("lagi", "kemudian", "setelah")
        hasil = _HARI[(idx + (n if maju else -n)) % 7]
        return ("%d hari %s hari %s adalah hari %s"
                % (n, "setelah" if maju else "sebelum",
                   _HARI[idx], hasil))
    # Persen dari
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*(?:%|persen)\s+dari\s+"
                  r"(?:rp\.?\s*)?(\d[\d.,]*)\s*(ribu|juta)?", low)
    if m:
        dasar = _angka(m.group(2)) * {"ribu": 1000, "juta": 1000000}.get(
            m.group(3), 1)
        hasil = _angka(m.group(1)) * dasar / 100.0
        return ("%s%% dari %s = %s" % (m.group(1), _fmt(dasar), _fmt(hasil)))
    # Soal harga: harga satuan x jumlah (dua urutan)
    harga = re.search(r"(?:harga|seharga)(?:\s+\w+){0,3}?\s+rp\.?\s*"
                      r"(\d[\d.,]*)\s*(ribu|juta)?"
                      r"|(?:harga|seharga)\s+(?:satuan\s+)?(\d[\d.,]*)\s*"
                      r"(ribu|juta)\b", low)
    jumlah = re.search(r"(?:beli|membeli|jumlah|sebanyak|ambil)\s+(\d+)", low)
    if harga and jumlah and re.search(r"total|bayar|berapa|harga", low):
        nilai = harga.group(1) or harga.group(3)
        satuan_kata = harga.group(2) or harga.group(4)
        satuan = _angka(nilai) * {"ribu": 1000, "juta": 1000000}.get(
            satuan_kata, 1)
        qty = int(jumlah.group(1))
        return ("%d x Rp%s = Rp%s" % (qty, _fmt(satuan),
                                      _fmt(qty * satuan)))
    m = re.search(r"(\d+)\s+\w+\s*@\s*(?:rp\.?\s*)?(\d[\d.,]*)\s*(ribu)?",
                  low)
    if m:
        satuan = _angka(m.group(2)) * (1000 if m.group(3) else 1)
        return ("%s x Rp%s = Rp%s" % (m.group(1), _fmt(satuan),
                                      _fmt(int(m.group(1)) * satuan)))
    # Operasi kata berantai: 17 ditambah 25, 9 kali 8, 99 tambah 1 ...
    ops = {"ditambah": "+", "tambah": "+", "plus": "+",
           "dikurang": "-", "kurang": "-", "minus": "-",
           "dikali": "*", "kali": "*", "dibagi": "/", "bagi": "/"}
    pola = re.compile(
        r"(\d[\d.,]*)\s+(?:[a-z]+\s+)?"
        r"(ditambah|tambah|plus|dikurang|kurang|minus|dikali|kali|"
        r"dibagi|bagi)\s+(?:rp\.?\s*)?(\d[\d.,]*)"
        r"((?:\s+(?:ditambah|tambah|plus|dikurang|kurang|minus|dikali|"
        r"kali|dibagi|bagi)\s+(?:rp\.?\s*)?\d[\d.,]*)*)")
    m = pola.search(low)
    if m:
        expr = "%s %s %s" % (_angka(m.group(1)), ops[m.group(2)],
                             _angka(m.group(3)))
        for op, num in re.findall(
                r"(ditambah|tambah|plus|dikurang|kurang|minus|dikali|"
                r"kali|dibagi|bagi)\s+(?:rp\.?\s*)?(\d[\d.,]*)",
                m.group(4) or ""):
            expr += " %s %s" % (ops[op], _angka(num))
        hasil = antihalu.deterministic_arithmetic(expr)
        if hasil:
            return hasil
    return antihalu.deterministic_arithmetic(message)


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


# Kalibrasi tiga tingkat (pelajaran uji ulang MTVA: halu 0% tetapi
# abstain 100%/benar 0% terlalu ketat). Risiko TINGGI = pola jebakan
# karangan/premis: tetap ABSTAIN tanpa bukti. Risiko RENDAH = fakta umum
# buku teks: model menjawab berlabel belum terverifikasi (VERIFY).
# Faktual lain (sedang) tetap ABSTAIN tanpa bukti.
_RISIKO_TINGGI = [
    (r"\bpasal\b|\bundang[- ]undang\b|\bUU\s+(nomor|no\.?)\b|"
     r"\bperaturan\b.*\bnomor\b", "sitasi hukum spesifik"),
    (r"\b(penulis|pengarang)\b|\bnovel\b|\bbuku\s+berjudul\b|"
     r"[\"“][^\"”]{3,}[\"”]", "penulis/karya spesifik (rawan karangan)"),
    (r"\b(benarkah|apakah\s+benar|betulkah)\b", "premis yang harus dicek"),
    (r"\b(presiden|raja|ratu|paus)\s+(kedua|ketiga|keempat|kelima|"
     r"ke-\d+)\b", "urutan pejabat selain pertama"),
    (r"\b(kapan|tahun\s+berapa)\b.*\b(juara|menjuarai|memenangkan|"
     r"piala\s+dunia)\b", "klaim juara/premis olahraga"),
    (r"\b(terkini|terbaru|saat\s+ini|sekarang)\b.*\b(berapa|harga|kurs|"
     r"cuaca|siapa)\b|\bharga\b.*\bsekarang\b|\bkurs\b|\bcuaca\b",
     "data berubah/terkini"),
    (r"\b(berapa\s+penduduk|populasi|kekayaan|gaji|tanggal\s+lahir|"
     r"kapan\s+lahir|kapan\s+meninggal|kapan\s+didirikan|"
     r"tahun\s+berapa\s+didirikan)\b", "statistik/tanggal spesifik"),
]
_RISIKO_RENDAH = [
    r"\bibu\s*kota\b", r"\bmata\s+uang\b", r"\bbahasa\s+resmi\b",
    r"\blambang\s+kimia\b", r"\bgunung\s+tertinggi\b",
    r"\bsungai\s+terpanjang\b", r"\bbenua\s+(terbesar|terkecil)\b",
    r"\bplanet\s+(terdekat|terbesar|terkecil)\b",
    r"\bsamudra\s+terluas\b", r"\bpresiden\s+pertama\b",
    r"\bdi\s*mana\b.*\b(berada|terletak)\b",
    r"\bkapan\b.*\b(merdeka|kemerdekaan|proklamasi)\b",
    r"\bwarna\s+bendera\b", r"\bsiapa\s+presiden\s+pertama\b",
]


def classify_risk(message):
    """(tingkat, alasan): tinggi|rendah|sedang|nonfaktual."""
    text = message or ""
    for pola, alasan in _RISIKO_TINGGI:
        if re.search(pola, text, re.I):
            return "tinggi", alasan
    for pola in _RISIKO_RENDAH:
        if re.search(pola, text, re.I):
            return "rendah", "fakta umum buku teks"
    if classify_factual(text):
        return "sedang", "faktual spesifik tanpa kategori aman"
    return "nonfaktual", "bukan faktual spesifik"


def decide(message, evidence=None, trust_mean=None, attestation=None,
           claim=None):
    """Keputusan MTVA untuk satu pesan/klaim.

    - Hitungan deterministik (termasuk kata/harga/tanggal): ACCEPT pasti.
    - Non-faktual: ACCEPT (lolos ke model).
    - Fakta umum risiko rendah tanpa bukti: VERIFY (model menjawab
      berlabel belum terverifikasi) — kalibrasi anti abstain-100%.
    - Jebakan risiko tinggi / faktual sedang tanpa bukti: ABSTAIN ditahan.
    - Faktual berbukti kuat + attestation valid: ACCEPT.
    - Faktual berbukti sedang: VERIFY (lolos berlabel, wajib cek).
    - Aturan deterministik gagal / attestation palsu: REJECT (ditahan).
    """
    # Guard jebakan sebelum hitungan: soal campuran ("10% dari umur
    # presiden ke-12") tidak boleh lolos lewat jalur persen.
    if not evidence:
        jebakan = kasir.guard_jebakan(message)
        if jebakan:
            return {"decision": "ACCEPT", "hcs": 1.0, "faktual": True,
                    "risiko": "tinggi",
                    "jawaban_pasti": jebakan, "sumber_jalur": "kasir_guard",
                    "evidence": evidence_score(evidence),
                    "alasan": "range/existence guard: premis palsu diputus"}
    hitung = deterministic_extended(message)
    if hitung:
        return {"decision": "ACCEPT", "hcs": 1.0, "faktual": False,
                "deterministik": hitung, "evidence": evidence_score(evidence),
                "alasan": "hitungan deterministik matematika"}
    # Kasir+Open-Book (rapat 25 Des): fakta hanya dari kartu bersumber,
    # jebakan diputus guard, faktual tanpa kartu abstain. Menggantikan
    # jalur VERIFY-label: label tanpa cek isi terbukti meloloskan halu.
    if not evidence:
        rute = kasir.route_dengan_ood(message)
        if rute["jalur"] in ("guard", "kartu", "ood_abstain"):
            # Kontrak decide(): "risiko" selalu ada. Kartu bersumber =
            # rendah; jebakan guard dan data luar cakupan (pasar/terkini)
            # = tinggi, sejalan klasifikasi risiko jalur lama.
            return {"decision": "ABSTAIN" if rute["jalur"] == "ood_abstain" else "ACCEPT", "hcs": 1.0, "faktual": True,
                    "risiko": "rendah" if rute["jalur"] == "kartu" else "tinggi",
                    "jawaban_pasti": rute["jawaban"],
                    "sumber_jalur": "kasir_" + rute["jalur"],
                    "kartu": rute.get("kartu", {}).get("id"),
                    "evidence": evidence_score(evidence),
                    "alasan": rute["alasan"]}
        if rute["jalur"] == "faktual_tanpa_kartu":
            risiko, _ = classify_risk(message)
            return {"decision": "ABSTAIN", "hcs": 0.0, "faktual": True,
                    "risiko": risiko if risiko != "nonfaktual" else "sedang",
                    "evidence": evidence_score(evidence),
                    "trust_bayesian": round(trust_for().mean, 4),
                    "monte_carlo_acceptance": 0.0,
                    "alasan": rute["alasan"]}
    if claim:
        lulus, total, gagal = deterministic_rules(claim)
        if total and gagal:
            return {"decision": "REJECT", "hcs": 0.0, "faktual": True,
                    "evidence": evidence_score(evidence),
                    "alasan": "aturan deterministik gagal: " + ",".join(gagal)}
    risiko, alasan_risiko = classify_risk(message)
    faktual = risiko != "nonfaktual"
    ev = evidence_score(evidence)
    tm = trust_for().mean if trust_mean is None else trust_mean
    mc = monte_carlo_acceptance(tm, ev["score"])
    hcs = round(0.45 * tm + 0.55 * ev["score"], 4)
    base = {"hcs": hcs, "faktual": faktual, "risiko": risiko,
            "evidence": ev, "trust_bayesian": round(tm, 4),
            "monte_carlo_acceptance": round(mc, 4)}
    if not faktual:
        return dict(base, decision="ACCEPT",
                    alasan="non-faktual spesifik, lolos ke model")
    if ev["score"] <= 0.0:
        if risiko == "rendah":
            return dict(base, decision="VERIFY",
                        alasan="fakta umum risiko rendah (%s): model "
                               "menjawab berlabel belum terverifikasi"
                               % alasan_risiko)
        return dict(base, decision="ABSTAIN",
                    alasan="risiko %s tanpa bukti (%s): jawaban ditahan"
                           % (risiko, alasan_risiko))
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
