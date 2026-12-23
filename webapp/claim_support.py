# Modul hasil tugas coding Gemini Neon (23 Des 2026), diperiksa + dites Muse
# sebelum integrasi. Lihat docs/ANALISIS-GEMINI-NEON-RUSAAI-2026-12-24.md.
from __future__ import annotations

import re
import unicodedata
from decimal import Decimal, InvalidOperation

MAX_TEXT_CHARS = 200_000
MIN_STEM_LENGTH = 4

THRESHOLD_SUPPORTED = 0.65
THRESHOLD_WEAK = 0.35

LEXICAL_WEIGHT = 0.70
NUMBER_WEIGHT = 0.30

SCORE_CAP_ONE_MISSING_NUMBER = 0.59
SCORE_CAP_TWO_PLUS_MISSING_NUMBERS = 0.29

STOPWORDS_ID: frozenset[str] = frozenset(
    {
        "ada", "adalah", "agar", "akan", "antara", "anda", "atau", "bagi",
        "bahwa", "belum", "berupa", "bila", "bisa", "dalam", "dan", "dapat",
        "dari", "dengan", "di", "dia", "hanya", "hingga", "ia", "ini", "itu",
        "jika", "juga", "kah", "kami", "karena", "ke", "kita", "kurang", "lah",
        "lebih", "maka", "masih", "mencapai", "merupakan", "mereka", "namun",
        "nya", "oleh", "bernilai", "senilai", "pada", "per", "pun", "saja", "sampai", "sangat", "saya",
        "sebagai", "sebanyak", "sebesar", "secara", "sekitar", "serta", "sudah",
        "tapi", "telah", "tersebut", "tetapi", "untuk", "yakni", "yaitu", "yang",
    }
)

STOPWORDS_EN: frozenset[str] = frozenset(
    {
        "a", "about", "an", "and", "are", "as", "at", "be", "been", "being",
        "but", "by", "can", "could", "did", "do", "does", "for", "from", "had",
        "has", "have", "he", "if", "in", "into", "is", "it", "its", "may",
        "might", "not", "of", "on", "or", "our", "she", "should", "so", "than",
        "that", "the", "their", "then", "these", "they", "this", "those", "to",
        "was", "we", "were", "will", "with", "would", "you", "your",
    }
)

STOPWORDS: frozenset[str] = STOPWORDS_ID | STOPWORDS_EN

# Aturan stemming akhiran Indonesia sederhana (berurutan):
# 1. Partikel (-lah, -kah, -tah, -pun)
# 2. Posesif (-nya, -ku, -mu)
# 3. Akhiran derivatif (-kan, -an, -i)
# Pemotongan hanya dilakukan jika sisa akar >= MIN_STEM_LENGTH (4 huruf)
# untuk mencegah kata pendek (mis. "hari", "bulan", "gaji") rusak.
_ID_PARTICLE_SUFFIXES = ("lah", "kah", "tah", "pun")
_ID_POSSESSIVE_SUFFIXES = ("nya", "ku", "mu")
_ID_DERIVATIONAL_SUFFIXES = ("kan", "an", "i")

_SCALE_FACTORS: dict[str, Decimal] = {
    "ribu": Decimal("1000"),
    "juta": Decimal("1000000"),
    "miliar": Decimal("1000000000"),
    "milyar": Decimal("1000000000"),
}

_NUMBER_RE = re.compile(
    r"(?<![a-z0-9_])"
    r"(?:(?P<currency>rp\.?|idr|usd|\$)\s*)?"
    r"(?P<sign>-)?"
    r"(?P<num>\d+(?:[.,]\d+)*)"
    r"(?:\s*(?P<scale>ribu|juta|miliar|milyar)\b)?"
    r"(?:\s*(?P<percent>%|persen\b|percent\b))?"
    r"(?![a-z0-9_])",
    re.IGNORECASE,
)

_WORD_RE = re.compile(r"[a-z][a-z0-9]*")


def _normalize_text(text: str) -> str:
    bounded = text[:MAX_TEXT_CHARS]
    return unicodedata.normalize("NFKC", bounded).lower()


def stem_indonesian_suffix(word: str) -> str:
    """Stemming akhiran Indonesia sederhana dengan batas panjang akar minimum."""
    stem = word
    for suffix_group in (
        _ID_PARTICLE_SUFFIXES,
        _ID_POSSESSIVE_SUFFIXES,
        _ID_DERIVATIONAL_SUFFIXES,
    ):
        for suffix in suffix_group:
            if stem.endswith(suffix) and (len(stem) - len(suffix)) >= MIN_STEM_LENGTH:
                stem = stem[: -len(suffix)]
                break
    return stem


def _parse_indonesian_number(
    raw_num: str,
    is_percent: bool,
    sign: str | None,
    scale: str | None,
    currency: str | None,
) -> Decimal | None:
    dot_count = raw_num.count(".")
    comma_count = raw_num.count(",")

    if dot_count == 0 and comma_count == 0:
        normalized = raw_num
    elif dot_count > 0 and comma_count > 0:
        if raw_num.rfind(",") > raw_num.rfind("."):
            normalized = raw_num.replace(".", "").replace(",", ".")
        else:
            normalized = raw_num.replace(",", "")
    elif dot_count > 1:
        parts = raw_num.split(".")
        if all(len(p) == 3 for p in parts[1:]):
            normalized = "".join(parts)
        else:
            return None
    elif comma_count > 1:
        parts = raw_num.split(",")
        if all(len(p) == 3 for p in parts[1:]):
            normalized = "".join(parts)
        else:
            return None
    elif dot_count == 1:
        left, right = raw_num.split(".")
        if len(right) == 3 and 1 <= len(left) <= 3 and left != "0" and not is_percent:
            normalized = left + right
        else:
            normalized = raw_num
    else:
        left, right = raw_num.split(",")
        is_usd = currency is not None and currency.lower() in ("usd", "$")
        if is_usd and len(right) == 3 and 1 <= len(left) <= 3 and left != "0" and not is_percent:
            normalized = left + right
        else:
            normalized = f"{left}.{right}"

    try:
        value = Decimal(normalized)
    except InvalidOperation:
        return None

    if scale is not None:
        value *= _SCALE_FACTORS[scale.lower()]
    if sign == "-":
        value = -value

    return value


def _extract_numbers_and_strip(
    normalized_text: str,
) -> tuple[list[tuple[str, tuple[Decimal, bool]]], str]:
    extracted: list[tuple[str, tuple[Decimal, bool]]] = []
    seen_keys: set[tuple[Decimal, bool]] = set()
    pieces: list[str] = []
    last_end = 0

    for match in _NUMBER_RE.finditer(normalized_text):
        raw_num = match.group("num")
        is_percent = match.group("percent") is not None
        value = _parse_indonesian_number(
            raw_num=raw_num,
            is_percent=is_percent,
            sign=match.group("sign"),
            scale=match.group("scale"),
            currency=match.group("currency"),
        )
        if value is None:
            continue

        pieces.append(normalized_text[last_end : match.start()])
        pieces.append(" ")
        last_end = match.end()

        key = (value, is_percent)
        if key not in seen_keys:
            seen_keys.add(key)
            extracted.append((match.group(0).strip(), key))

    pieces.append(normalized_text[last_end:])
    return extracted, "".join(pieces)


def _extract_terms(text_without_numbers: str) -> list[str]:
    terms: list[str] = []
    seen: set[str] = set()
    for token in _WORD_RE.findall(text_without_numbers):
        if len(token) < 2 or token in STOPWORDS:
            continue
        stemmed = stem_indonesian_suffix(token)
        if len(stemmed) < 2 or stemmed in STOPWORDS:
            continue
        if stemmed not in seen:
            seen.add(stemmed)
            terms.append(stemmed)
    return terms


def score_claim_support(claim: str, page_text: str) -> dict[str, object]:
    """Menilai dukungan leksikal dan kesetaraan angka antara klaim dan teks halaman."""
    if not isinstance(claim, str) or not isinstance(page_text, str):
        raise TypeError("claim dan page_text harus bertipe str.")

    norm_claim = _normalize_text(claim)
    norm_page = _normalize_text(page_text)

    claim_numbers, claim_no_num = _extract_numbers_and_strip(norm_claim)
    page_numbers, page_no_num = _extract_numbers_and_strip(norm_page)

    claim_terms = _extract_terms(claim_no_num)
    page_terms_set = set(_extract_terms(page_no_num))
    page_number_keys = {key for _, key in page_numbers}

    numbers_in_claim = [label for label, _ in claim_numbers]
    numbers_missing = [label for label, key in claim_numbers if key not in page_number_keys]

    if not claim_terms and not claim_numbers:
        return {
            "verdict": "tidak_didukung",
            "score": 0.0,
            "matched_terms": [],
            "missing_terms": [],
            "numbers_in_claim": [],
            "numbers_missing": [],
        }

    matched_terms = [t for t in claim_terms if t in page_terms_set]
    missing_terms = [t for t in claim_terms if t not in page_terms_set]

    if not norm_page.strip():
        return {
            "verdict": "tidak_didukung",
            "score": 0.0,
            "matched_terms": [],
            "missing_terms": claim_terms,
            "numbers_in_claim": numbers_in_claim,
            "numbers_missing": numbers_in_claim.copy(),
        }

    lexical_ratio = (len(matched_terms) / len(claim_terms)) if claim_terms else 0.0
    number_ratio = (
        (len(numbers_in_claim) - len(numbers_missing)) / len(numbers_in_claim)
        if numbers_in_claim
        else 0.0
    )

    if claim_terms and numbers_in_claim:
        score = (LEXICAL_WEIGHT * lexical_ratio) + (NUMBER_WEIGHT * number_ratio)
    elif claim_terms:
        score = lexical_ratio
    else:
        score = number_ratio

    missing_num_count = len(numbers_missing)
    if missing_num_count >= 2:
        score = min(score, SCORE_CAP_TWO_PLUS_MISSING_NUMBERS)
        verdict = "tidak_didukung"
    elif missing_num_count == 1:
        score = min(score, SCORE_CAP_ONE_MISSING_NUMBER)
        verdict = "lemah" if score >= THRESHOLD_WEAK else "tidak_didukung"
    else:
        if score >= THRESHOLD_SUPPORTED:
            verdict = "didukung"
        elif score >= THRESHOLD_WEAK:
            verdict = "lemah"
        else:
            verdict = "tidak_didukung"

    score = max(0.0, min(1.0, round(score, 4)))

    return {
        "verdict": verdict,
        "score": score,
        "matched_terms": matched_terms,
        "missing_terms": missing_terms,
        "numbers_in_claim": numbers_in_claim,
        "numbers_missing": numbers_missing,
    }