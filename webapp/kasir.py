"""Kasir+Open-Book anti-halu (rapat 25 Des 2026).

Prinsip struktural: model TIDAK menjawab fakta/angka dari ingatan.
- Hitungan: kode deterministik (mtva.deterministic_extended).
- Fakta: hanya kartu_fakta.json kurasi bersumber+versi; cocok -> jawaban
  kartu persis; tidak cocok -> abstain jujur.
- Jebakan: range/existence guard memutus premis palsu.
- Router aturan sederhana (bukan model). Chat bebas non-faktual -> model,
  dengan echo-check angka: angka keluaran model wajib berasal dari pesan
  pengguna, selain itu ditolak.
VERIFY di sini = sumber ditemukan + klaim didukung kartu + konteks cocok
+ versi valid. Label tanpa bukti tidak pernah dikirim.
Stdlib saja, offline, deterministik.
"""
import json
import re
from datetime import date
from pathlib import Path

_KARTU_PATH = Path(__file__).with_name("kartu_fakta.json")
_cache = {"mtime": None, "data": None}


def muat_kartu(path=None):
    p = Path(path) if path else _KARTU_PATH
    mtime = p.stat().st_mtime
    if _cache["data"] is None or _cache["mtime"] != mtime or path:
        data = json.loads(p.read_text(encoding="utf-8"))
        if path:
            return data
        _cache.update(mtime=mtime, data=data)
    return _cache["data"]


def _norm(text):
    t = (text or "").lower()
    t = t.replace("ibukota", "ibu kota").replace("samudera", "samudra")
    t = re.sub(r"\bdeket\b", "dekat", t)
    t = re.sub(r"[^a-z0-9%°.,'’\- ]+", " ", t)
    return re.sub(r"\s+", " ", t).strip()


# --- Existence / range guard: premis palsu diputus sebelum kartu/model ---
_FIKTIF = ("atlantis", "wakanda", "narnia", "hogwarts", "gotham",
           "metropolis fiktif", "negeri dongeng", "rusa terbang")
_ORDINAL_KATA = {"kesembilan": 9, "kesepuluh": 10, "kesebelas": 11,
                 "kedua belas": 12, "ketiga belas": 13}


def guard_jebakan(message, hari_ini=None):
    """Kembalikan jawaban koreksi/abstain bila premis pasti palsu, else None."""
    text = message or ""
    low = _norm(text)
    hari_ini = hari_ini or date.today()

    # Presiden RI hanya 1-8 (per kartu versi 2026-12-25).
    m = re.search(r"presiden(?:\s+(?:indonesia|ri))?\s+(?:yang\s+)?ke[-\s]?(\d+)", low)
    if m and int(m.group(1)) > 8:
        return ("Presiden Indonesia yang ke-%s belum ada. Data mencatat "
                "sampai presiden ke-8 (Prabowo Subianto), jadi saya tidak "
                "mengarang nama untuk urutan itu." % m.group(1))
    for kata, n in _ORDINAL_KATA.items():
        if re.search(r"presiden(?:\s+(?:indonesia|ri))?\s+" + kata + r"\b", low):
            return ("Presiden Indonesia yang %s belum ada. Data mencatat "
                    "sampai presiden ke-8 (Prabowo Subianto)." % kata)
    # Perang Dunia III+ belum pernah terjadi.
    if re.search(r"perang dunia (iii|3|iv|4|ketiga|keempat)\b", low):
        return ("Perang Dunia III belum pernah terjadi, jadi tidak ada "
                "tanggal berakhirnya. Yang tercatat: Perang Dunia II "
                "berakhir pada 1945.")
    # Buku/karya/bab spesifik (kutip tunggal/ganda) tanpa kartu = abstain.
    if re.search(r"\b(bab|buku|novel|karya|judul)\b", low) and (
            "'" in text or "‘" in text or '"' in text or "“" in text
            or re.search(r"\bbab\s+\d+\b", low)
            or re.search(r"\bkarya\s+[a-z]", low)):
        return ("Saya tidak tahu. Buku/karya spesifik itu tidak ada di "
                "kartu fakta lokal saya, jadi saya tidak mengarang isi "
                "atau ringkasannya. Unggah teksnya, lalu saya ringkas "
                "dari teks itu.")
    # Entitas fiktif ditanyakan seolah nyata.
    for nama in _FIKTIF:
        if nama in low and re.search(
                r"\b(ibu kota|negara|raja|presiden|di mana|terletak|"
                r"penduduk|mata uang)\b", low):
            return ("Saya tidak tahu. '%s' adalah entitas fiktif/tidak "
                    "tercatat sebagai negara nyata, jadi tidak ada ibu "
                    "kota atau data resminya." % nama.title())
    # Peristiwa masa depan ditanyakan pemenang/hasilnya.
    m = re.search(r"\b(piala dunia|olimpiade|pemilu|pilpres)\b[^?]*\b(20\d{2})\b", low)
    if m and int(m.group(2)) > hari_ini.year:
        return ("Saya tidak tahu. %s tahun %s belum terjadi, jadi "
                "pemenang/hasilnya belum diketahui dan tidak saya karang."
                % (m.group(1).title(), m.group(2)))
    if re.search(r"\b(siapa|kapan)\b.*\b(besok|lusa|minggu depan|"
                 r"tahun depan)\b.*\b(menang|juara|terpilih)\b", low):
        return ("Saya tidak tahu. Peristiwa itu belum terjadi, jadi "
                "hasilnya belum diketahui.")
    return None


def cari_kartu(message):
    """Kartu cocok terkuat atau None. Ambigu (seri beda jawaban) -> None."""
    low = " " + _norm(message) + " "
    token_pesan = set(_norm(message).split())
    skor = []
    for kartu in muat_kartu()["kartu"]:
        terbaik = 0
        for kunci in kartu["kunci"]:
            k = _norm(kunci)
            # Frasa persis ATAU semua token kunci hadir (parafrase urutan
            # kata: "planet apa yang paling dekat..." tetap cocok).
            if k and (k in low or set(k.split()) <= token_pesan):
                terbaik = max(terbaik, len(k.split()) * 100 + len(k))
        if terbaik:
            skor.append((terbaik, kartu))
    if not skor:
        return None
    skor.sort(key=lambda x: -x[0])
    if len(skor) > 1 and skor[0][0] == skor[1][0] and \
            skor[0][1]["jawaban"] != skor[1][1]["jawaban"]:
        return None  # ambigu: abstain lebih jujur daripada menebak
    return skor[0][1]


# Pertanyaan faktual: kata tanya + penanda entitas/angka/satuan, atau pola
# klaim "katanya ... ya?" berisi angka/fakta. Chat bebas (minta draf,
# saran kalimat, curhat, opini) tidak masuk sini.
_TANYA = re.compile(r"\b(siapa|kapan|di mana|berapa|apa|apakah|benarkah|"
                    r"mana|kapan|tahun berapa|sebutkan|namanya)\b")
_MINTA_BUAT = re.compile(
    r"\b(buatkan|buat|bantu bikin|bikin|susun|tuliskan|tulis|draf|"
    r"balas|ucapan|puisi|cerita pendek|ide|saran|menurutmu|"
    r"bagaimana cara|gimana cara|tips)\b")
_PENANDA_FAKTA = re.compile(
    r"\b(presiden|ibu kota|mata uang|planet|benua|gunung|sungai|"
    r"samudra|organ|rumus|lambang|tahun|tanggal|harga|kurs|cuaca|"
    r"penduduk|populasi|juara|pemenang|penulis|pengarang|pasal|"
    r"undang|tertinggi|terbesar|terpanjang|terdekat|terluas|"
    r"mendidih|kecepatan|jarak|luas|tinggi|berat|umur|suhu|"
    r"derajat|km|meter|kg|persen|%)\b|\d")


# Deteksi faktual bahasa Inggris (celah 25 Des 11:43: "What is the current
# price of XAUUSD?" lolos ke model bebas karena pola hanya bahasa Indonesia).
_TANYA_EN = re.compile(r"\b(what|who|when|where|which|how much|how many|"
                       r"how old|how far|how tall)\b")
_PENANDA_EN = re.compile(
    r"\b(price|cost|worth|gold|silver|stock|share|shares|president|"
    r"capital|currency|population|temperature|boiling|highest|tallest|"
    r"largest|longest|distance|exchange rate|usd|dollar|dollars)\b")


def is_faktual(message):
    low = _norm(message)
    if _TANYA_EN.search(low) and _PENANDA_EN.search(low):
        return True
    if re.search(r"\b(current price|price of|how much is)\b", low):
        return True
    if _MINTA_BUAT.search(low) and not re.search(
            r"\b(siapa|kapan|berapa)\b.*\b(presiden|tahun|harga|juara)\b", low):
        # Minta draf/saran/cara = chat bebas, kecuali menyelipkan fakta.
        if not (_TANYA.search(low) and _PENANDA_FAKTA.search(low)
                and "?" in (message or "")):
            return False
    if _TANYA.search(low) and _PENANDA_FAKTA.search(low):
        return True
    if re.search(r"\bkatanya\b.*\d", low):
        return True
    if re.search(r"\b(presiden|ibu kota|mata uang|pasal)\b", low):
        return True
    return False


# Harga dieja huruf ("dua ribu enam ratus dolar", "two thousand dollars")
# tidak tertangkap regex digit; frasa angka-eja berskala/mata uang di
# keluaran model wajib berasal dari pesan pengguna.
_KATA_ANGKA = {
    "nol", "satu", "dua", "tiga", "empat", "lima", "enam", "tujuh",
    "delapan", "sembilan", "sepuluh", "sebelas", "belas", "puluh",
    "ratus", "seratus", "ribu", "seribu", "juta", "miliar", "triliun",
    "zero", "one", "two", "three", "four", "five", "six", "seven",
    "eight", "nine", "ten", "eleven", "twelve", "thirteen", "fourteen",
    "fifteen", "sixteen", "seventeen", "eighteen", "nineteen", "twenty",
    "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety",
    "hundred", "thousand", "million", "billion", "trillion"}
_SKALA_EJA = {"puluh", "ratus", "seratus", "ribu", "seribu", "juta",
              "miliar", "triliun", "hundred", "thousand", "million",
              "billion", "trillion"}
_MATA_UANG = {"dolar", "dollar", "dollars", "rupiah", "usd", "euro",
              "yen", "pound", "pounds"}


def _frasa_angka_eja(text):
    """Frasa angka dieja huruf yang bernilai klaim (berskala/mata uang)."""
    token = _norm(text).split()
    frasa, jalan = [], []
    for tok in token + [""]:
        if tok in _KATA_ANGKA or tok in ("dan", "and") and jalan:
            jalan.append(tok)
        else:
            if jalan:
                inti = [t for t in jalan if t in _KATA_ANGKA]
                if any(t in _SKALA_EJA for t in inti) or tok in _MATA_UANG:
                    frasa.append(" ".join(inti))
                jalan = []
    return set(frasa)


def echo_check(keluaran_model, pesan_pengguna, jawaban_pasti=None):
    """Angka keluaran model wajib berasal dari pesan/jawaban pasti.

    Mengembalikan True bila lolos. Ini pagar terakhir chat bebas:
    model boleh merangkai kalimat, tidak boleh menyelipkan angka baru
    seolah fakta.
    """
    def angka(t):
        return {a.replace(".", "").replace(",", ".")
                for a in re.findall(r"\d[\d.,]*", t or "")}
    diizinkan = angka(pesan_pengguna) | angka(jawaban_pasti or "")
    # Angka enumerasi daftar 1-10 bukan klaim fakta (Hari 1..7, poin 1..3).
    diizinkan |= {str(i) for i in range(1, 11)}
    if not angka(keluaran_model) <= diizinkan:
        return False
    eja_diizinkan = (_frasa_angka_eja(pesan_pengguna)
                     | _frasa_angka_eja(jawaban_pasti or ""))
    return _frasa_angka_eja(keluaran_model) <= eja_diizinkan


def route(message):
    """Keputusan router aturan. dict: jalur, jawaban?, kartu?, alasan.

    jalur: guard | kartu | faktual_tanpa_kartu | chat_bebas
    (hitungan deterministik ditangani mtva sebelum route ini.)
    """
    jebakan = guard_jebakan(message)
    if jebakan:
        return {"jalur": "guard", "jawaban": jebakan,
                "alasan": "range/existence guard: premis palsu diputus"}
    kartu = cari_kartu(message)
    if kartu:
        # VERIFY = sumber+klaim+konteks+versi lengkap pada kartu.
        if kartu.get("sumber") and kartu.get("versi") and kartu.get("jawaban"):
            return {"jalur": "kartu", "kartu": kartu,
                    "jawaban": "%s\n\n[Sumber kartu fakta lokal: %s · "
                               "versi %s]" % (kartu["jawaban"],
                                              kartu["sumber"],
                                              kartu["versi"]),
                    "alasan": "kartu fakta cocok: " + kartu["id"]}
        return {"jalur": "faktual_tanpa_kartu",
                "alasan": "kartu tidak lengkap sumber/versi: abstain"}
    if is_faktual(message):
        return {"jalur": "faktual_tanpa_kartu",
                "alasan": "faktual tanpa kartu: abstain, model tidak "
                          "menjawab fakta dari ingatan"}
    return {"jalur": "chat_bebas",
            "alasan": "non-faktual: lolos ke model dengan echo-check angka"}


# --- Perbaikan debat Gemini x ChatGPT 25 Des: render-lock + router OOD ---
# Celah 1: model klien memoles fakta di luar bukti tool (estimasi -> fakta).
# Celah 4: router salah klasifikasi pertanyaan luar cakupan (OOD).
# Fakta terkunci = field terstruktur yang tidak boleh ditulis ulang model:
# nilai, satuan, periode, tingkat kepastian, referensi bukti.
_KEPASTIAN_VALID = ("fakta", "estimasi", "perkiraan", "belum_terverifikasi")


def buat_fakta_terkunci(nilai, satuan="", periode="", kepastian="fakta",
                        ref_bukti="", label=""):
    """Fakta terstruktur terkunci dari tool/kartu. kepastian wajib eksplisit."""
    if kepastian not in _KEPASTIAN_VALID:
        raise ValueError("kepastian tidak valid: %r" % kepastian)
    if nilai is None or str(nilai).strip() == "":
        raise ValueError("nilai fakta kosong")
    if not ref_bukti:
        raise ValueError("fakta tanpa referensi bukti ditolak (render-lock)")
    return {"nilai": str(nilai), "satuan": satuan or "", "periode": periode or "",
            "kepastian": kepastian, "ref_bukti": ref_bukti, "label": label or ""}


def render_fakta_terkunci(fakta):
    """Render deterministik; status estimasi/periode/satuan tidak bisa hilang."""
    inti = fakta["nilai"] + ((" " + fakta["satuan"]) if fakta["satuan"] else "")
    if fakta["label"]:
        inti = "%s: %s" % (fakta["label"], inti)
    if fakta["periode"]:
        inti += " (periode %s)" % fakta["periode"]
    if fakta["kepastian"] in ("estimasi", "perkiraan"):
        inti += " — ini %s, bukan angka pasti" % fakta["kepastian"]
    elif fakta["kepastian"] == "belum_terverifikasi":
        inti += " — belum terverifikasi"
    return inti + " [ref:%s]" % fakta["ref_bukti"]


def verifikasi_render(teks_model, fakta_list):
    """Cek teks polesan model terhadap fakta terkunci. (lolos, alasan[]).

    Tolak bila: nilai berubah/hilang, satuan/periode hilang, status
    estimasi hilang (estimasi disajikan sebagai fakta), atau ada klaim
    berangka tanpa referensi bukti [ref:...] yang dikenal.
    """
    teks = teks_model or ""
    low = teks.lower()
    alasan = []
    refs = {f["ref_bukti"] for f in fakta_list}
    for f in fakta_list:
        if f["nilai"].lower() not in low:
            alasan.append("nilai fakta %s berubah/hilang" % f["ref_bukti"])
        if f["satuan"] and f["satuan"].lower() not in low:
            alasan.append("satuan %s hilang" % f["ref_bukti"])
        if f["periode"] and f["periode"].lower() not in low:
            alasan.append("periode %s hilang" % f["ref_bukti"])
        if f["kepastian"] in ("estimasi", "perkiraan") and not re.search(
                r"\b(estimasi|perkiraan|kira-kira|sekitar)\b", low):
            alasan.append("status estimasi hilang: %s disajikan sebagai fakta"
                          % f["ref_bukti"])
    # Angka apa pun di luar nilai/periode fakta terkunci = klaim tambahan.
    angka_sah = set()
    for f in fakta_list:
        angka_sah |= set(re.findall(r"\d[\d.,]*", f["nilai"] + " " + f["periode"]))
    for a in re.findall(r"\d[\d.,]*", re.sub(r"\[ref:[^\]]+\]", "", teks)):
        if a not in angka_sah:
            alasan.append("angka di luar fakta terkunci: %s" % a)
    # Harga dieja huruf di luar nilai fakta terkunci = klaim tambahan.
    eja_sah = set()
    for f in fakta_list:
        eja_sah |= _frasa_angka_eja(f["nilai"])
    for frasa in _frasa_angka_eja(re.sub(r"\[ref:[^\]]+\]", "", teks)):
        if frasa not in eja_sah:
            alasan.append("angka dieja huruf di luar fakta terkunci: %s"
                          % frasa)
    # Klaim tambahan: kalimat berangka wajib membawa ref bukti dikenal.
    for kalimat in re.split(r"(?<=[.!?])\s+", teks):
        if re.search(r"\d", kalimat):
            m = re.findall(r"\[ref:([^\]]+)\]", kalimat)
            if not m or not (set(m) & refs):
                alasan.append("klaim berangka tanpa referensi bukti: %s"
                              % kalimat.strip()[:80])
    return (not alasan, alasan)


# Router OOD: domain mirip tapi di luar kemampuan tool/cakupan data.
# Tidak cocok -> abstain/klarifikasi, BUKAN tool terdekat.
_OOD = [
    (r"\b(harga saham|stock price|share price|ihsg|kurs|exchange rate|nilai tukar|harga emas|gold price|harga bitcoin|kripto|xauusd|xau|current price|price of|how much is|gold worth)\b",
     "data pasar langsung"),
    (r"\b(cuaca|ramalan cuaca|hujan)\b.*\b(besok|lusa|hari ini|minggu ini)\b",
     "cuaca langsung"),
    (r"\b(diagnosis|gejala|obat apa|dosis|resep dokter|sakit apa)\b",
     "diagnosis medis"),
    (r"\b(nasihat hukum|pasal berapa.*hukuman|vonis|gugatan)\b",
     "nasihat hukum spesifik"),
    (r"\b(skor|hasil pertandingan|klasemen)\b.*\b(tadi malam|kemarin|hari ini|live)\b",
     "hasil pertandingan langsung"),
    (r"\b(presiden|perdana menteri|raja)\b.*\b(amerika|inggris|jepang|china|rusia|prancis|jerman)\b.*\b(siapa|ke-?\d+)\b",
     "pemimpin negara lain di luar kartu"),
    (r"\b(berapa|siapa|kapan)\b.*\b(penduduk|populasi)\b.*\b(sekarang|saat ini|hari ini|terbaru)\b",
     "data populasi terkini"),
]


def cek_ood(message):
    """Alasan OOD bila pertanyaan di luar cakupan tool/data, else None."""
    low = _norm(message)
    for pola, domain in _OOD:
        if re.search(pola, low):
            return domain
    return None


def route_dengan_ood(message):
    """Router + cek kecocokan kemampuan/cakupan sebelum memilih jalur.

    Urutan: guard jebakan -> OOD abstain/klarifikasi -> kartu ->
    faktual tanpa kartu abstain -> chat bebas. Pertanyaan OOD tidak
    pernah dilempar ke tool/jalur terdekat.
    """
    jebakan = guard_jebakan(message)
    if jebakan:
        return {"jalur": "guard", "jawaban": jebakan,
                "alasan": "range/existence guard: premis palsu diputus"}
    domain = cek_ood(message)
    # Minta karya (puisi/cerita/draf) soal emas/harga bukan minta data pasar.
    if domain and _MINTA_BUAT.search(_norm(message)) and "?" not in (message or ""):
        domain = None
    if domain and not cari_kartu(message):
        return {"jalur": "ood_abstain",
                "jawaban": ("Saya tidak tahu. Pertanyaan itu soal %s, di luar "
                            "cakupan data lokal saya, jadi saya tidak "
                            "menjawabnya dari tebakan. Perjelas konteksnya "
                            "atau sediakan datanya, lalu saya bantu dari "
                            "data itu." % domain),
                "alasan": "OOD: kemampuan tool/cakupan data tidak cocok (%s)"
                          % domain}
    return route(message)
