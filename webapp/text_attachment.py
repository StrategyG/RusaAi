# Modul hasil tugas coding Gemini Neon (23 Des 2026), diperiksa + dites Muse
# sebelum integrasi. Lihat docs/ANALISIS-GEMINI-NEON-RUSAAI-2026-12-24.md.
from __future__ import annotations

import csv
import io
import json
import re
import unicodedata

MAX_BYTES = 2 * 1024 * 1024  # 2 MiB
MAX_CONTROL_RATIO = 0.02
UTF8_BOM = b"\xef\xbb\xbf"

_MD_HEADING_RE = re.compile(r"(?m)^#{1,6}\s+\S")
_MD_FENCE_RE = re.compile(r"(?m)^```")
_MD_LINK_RE = re.compile(r"\[[^\]\n]+\]\([^)\n]+\)")
_MD_QUOTE_RE = re.compile(r"(?m)^>\s+\S")
_MD_LIST_RE = re.compile(r"(?m)^(?:[-*+]|\d+\.)\s+\S")
_MD_TABLE_RE = re.compile(r"(?m)^\|.+\|\r?\n\|[\s:|-]+\|$")
_MD_BOLD_RE = re.compile(r"\*\*[^*\n]+\*\*")


def _make_result(
    *,
    ok: bool,
    kind: str,
    encoding: str | None = None,
    char_count: int = 0,
    truncated: bool = False,
    preview: str = "",
    warnings: list[str] | None = None,
    error: str | None = None,
) -> dict[str, object]:
    return {
        "ok": ok,
        "kind": kind,
        "encoding": encoding,
        "char_count": char_count,
        "truncated": truncated,
        "preview": preview,
        "warnings": warnings if warnings is not None else [],
        "error": error,
    }


def _is_regional_indicator(ch: str) -> bool:
    code = ord(ch)
    return 0x1F1E6 <= code <= 0x1F1FF


def _is_grapheme_extender(ch: str) -> bool:
    code = ord(ch)
    if ch == "\u200d":  # Zero Width Joiner
        return True
    if 0xFE00 <= code <= 0xFE0F:  # Variation Selectors
        return True
    if 0x1F3FB <= code <= 0x1F3FF:  # Emoji Skin Tone Modifiers
        return True
    return unicodedata.category(ch) in ("Mn", "Mc", "Me")


def _safe_truncate_preview(text: str, max_chars: int) -> tuple[str, bool]:
    """Memotong teks maksimal max_chars tanpa membelah klaster emoji/combining mark."""
    if max_chars <= 0:
        return "", len(text) > 0
    if len(text) <= max_chars:
        return text, False

    cut = max_chars
    while cut > 0:
        next_ch = text[cut]
        prev_ch = text[cut - 1]
        if _is_grapheme_extender(next_ch) or prev_ch == "\u200d":
            cut -= 1
            continue
        if _is_regional_indicator(next_ch):
            ri_before = 0
            idx = cut - 1
            while idx >= 0 and _is_regional_indicator(text[idx]):
                ri_before += 1
                idx -= 1
            if ri_before % 2 == 1:
                cut -= 1
                continue
        break

    return text[:cut], True


def _decode_bytes(raw: bytes) -> tuple[str | None, str | None, list[str]]:
    warnings: list[str] = []
    if raw.startswith(UTF8_BOM):
        try:
            return raw.decode("utf-8-sig", errors="strict"), "utf-8-sig", warnings
        except UnicodeDecodeError:
            pass
    else:
        try:
            return raw.decode("utf-8", errors="strict"), "utf-8", warnings
        except UnicodeDecodeError:
            pass

    try:
        text = raw.decode("cp1252", errors="strict")
    except UnicodeDecodeError:
        return None, None, warnings

    warnings.append("Encoding bukan UTF-8 valid; didekode memakai fallback cp1252.")
    return text, "cp1252", warnings


def _looks_like_json_candidate(stripped: str) -> bool:
    if stripped.startswith("{"):
        return True
    if stripped.startswith("["):
        rest = stripped[1:].lstrip()
        if not rest:
            return True
        return rest[0] in '{"[-0123456789tfn]'
    return False


def _detect_csv(text: str) -> tuple[int, int, list[str]] | None:
    if _MD_FENCE_RE.search(text) or _MD_HEADING_RE.match(text.lstrip()):
        return None

    for delimiter in (",", ";"):
        try:
            reader = csv.reader(io.StringIO(text, newline=""), delimiter=delimiter, quotechar='"')
            rows = [row for row in reader if any(cell.strip() for cell in row)]
        except csv.Error:
            continue

        if len(rows) < 2:
            continue

        col_counts = [len(r) for r in rows]
        expected_cols = col_counts[0]
        if expected_cols < 2 or min(col_counts) < 2:
            continue

        matching_rows = sum(1 for c in col_counts if c == expected_cols)
        if (matching_rows / len(rows)) < 0.8:
            continue

        if len(rows) == 2 and expected_cols == 2:
            if any(len(cell.strip()) > 60 or cell.strip().endswith((".", "!", "?")) for cell in rows[0]):
                continue

        csv_warnings: list[str] = []
        if len(set(col_counts)) > 1:
            csv_warnings.append(
                f"Jumlah kolom CSV tidak konsisten (min {min(col_counts)}, maks {max(col_counts)})."
            )
        return len(rows), expected_cols, csv_warnings

    return None


def _is_markdown(text: str) -> bool:
    score = 0
    if _MD_HEADING_RE.search(text):
        score += 2
    if _MD_FENCE_RE.search(text):
        score += 2
    if _MD_TABLE_RE.search(text):
        score += 2
    if _MD_LINK_RE.search(text):
        score += 1
    if _MD_QUOTE_RE.search(text):
        score += 1
    if len(_MD_LIST_RE.findall(text)) >= 2:
        score += 1
    if _MD_BOLD_RE.search(text):
        score += 1
    return score >= 2


def analyze_text_attachment(
    filename: str,
    data: bytes,
    max_chars: int = 20000,
) -> dict[str, object]:
    """Menganalisis lampiran berbasis isi (bukan ekstensi) dengan validasi encoding, CSV, dan JSON."""
    if not isinstance(max_chars, int) or isinstance(max_chars, bool) or max_chars < 0:
        raise ValueError("max_chars harus bilangan bulat >= 0.")
    if not isinstance(data, (bytes, bytearray)):
        return _make_result(
            ok=False,
            kind="tidak_didukung",
            error="Data lampiran harus bertipe bytes.",
        )

    _ = filename  # Klasifikasi murni berbasis isi, bukan ekstensi nama file.
    raw = bytes(data)

    if len(raw) == 0:
        return _make_result(
            ok=False,
            kind="tidak_didukung",
            error="Berkas lampiran kosong (0 byte).",
        )

    if len(raw) > MAX_BYTES:
        return _make_result(
            ok=False,
            kind="tidak_didukung",
            error=f"Ukuran berkas melebihi batas 2 MB ({len(raw)} byte).",
        )

    if b"\x00" in raw:
        return _make_result(
            ok=False,
            kind="tidak_didukung",
            error="Terdeteksi byte NUL; konten dianggap biner.",
        )

    raw_control = sum(1 for b in raw if (b < 32 and b not in (9, 10, 13)) or b == 127)
    if (raw_control / len(raw)) > MAX_CONTROL_RATIO:
        return _make_result(
            ok=False,
            kind="tidak_didukung",
            error="Rasio karakter kontrol terlalu tinggi; konten dianggap biner.",
        )

    text, encoding, warnings = _decode_bytes(raw)
    if text is None or encoding is None:
        return _make_result(
            ok=False,
            kind="tidak_didukung",
            error="Encoding tidak didukung (gagal UTF-8 dan cp1252).",
        )

    if len(text) == 0:
        return _make_result(
            ok=False,
            kind="tidak_didukung",
            encoding=encoding,
            warnings=warnings,
            error="Berkas tidak memiliki isi teks setelah BOM.",
        )

    decoded_control = sum(
        1 for ch in text if ch not in ("\t", "\n", "\r") and unicodedata.category(ch) == "Cc"
    )
    if (decoded_control / len(text)) > MAX_CONTROL_RATIO:
        return _make_result(
            ok=False,
            kind="tidak_didukung",
            encoding=encoding,
            warnings=warnings,
            error="Rasio karakter kontrol Unicode terlalu tinggi.",
        )

    preview, truncated = _safe_truncate_preview(text, max_chars)
    char_count = len(text)
    stripped = text.strip()

    if stripped and _looks_like_json_candidate(stripped):
        try:
            parsed = json.loads(stripped)
            if isinstance(parsed, (dict, list)):
                return _make_result(
                    ok=True,
                    kind="json",
                    encoding=encoding,
                    char_count=char_count,
                    truncated=truncated,
                    preview=preview,
                    warnings=warnings,
                )
        except json.JSONDecodeError as exc:
            return _make_result(
                ok=False,
                kind="json",
                encoding=encoding,
                char_count=char_count,
                truncated=truncated,
                preview=preview,
                warnings=warnings,
                error=(
                    f"JSON tidak valid pada baris {exc.lineno}, kolom {exc.colno} "
                    f"(posisi {exc.pos}): {exc.msg}"
                ),
            )

    csv_info = _detect_csv(text)
    if csv_info is not None:
        row_count, col_count, csv_warnings = csv_info
        warnings.extend(csv_warnings)
        warnings.append(f"CSV terdeteksi: {row_count} baris, {col_count} kolom.")
        return _make_result(
            ok=True,
            kind="csv",
            encoding=encoding,
            char_count=char_count,
            truncated=truncated,
            preview=preview,
            warnings=warnings,
        )

    if _is_markdown(text):
        return _make_result(
            ok=True,
            kind="markdown",
            encoding=encoding,
            char_count=char_count,
            truncated=truncated,
            preview=preview,
            warnings=warnings,
        )

    return _make_result(
        ok=True,
        kind="teks",
        encoding=encoding,
        char_count=char_count,
        truncated=truncated,
        preview=preview,
        warnings=warnings,
    )