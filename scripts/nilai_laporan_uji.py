#!/usr/bin/env python3
"""Harness penilaian laporan uji PC/HP RusaAi (stdlib saja).

  python3 nilai_laporan_uji.py laporan-uji.json LAPORAN-HASIL-UJI.txt [--json]

Membaca laporan otomatis dari scripts/uji_pc_hp.py + checklist HP fisik
yang diisi manual, lalu mengeluarkan vonis gerbang tertulis:
PASS / FAIL / NOT_VERIFIED. Ambang sama dengan docs/AMBANG-UJI-PC-HP.md
(ditetapkan sebelum uji). Fixture berlabel tes hanya membuktikan harness
bekerja, bukan bukti mesin target.

Kode keluar: 0 PASS, 1 FAIL, 2 NOT_VERIFIED, 3 input tidak valid.
"""
import argparse
import json
import re
import sys
from pathlib import Path

AMBANG_HP = {"chat_detik": 1.5, "reload_detik": 5, "pulih_detik": 15}
BUTIR_OTOMATIS = [
    "statis_gzip", "tes_penuh", "server_merespons", "degradasi_jujur",
    "chat_p95_ms", "ram_puncak_mib", "swap_delta_mib", "pdf_indeks_detik",
    "antrean", "restart", "token_salah_ditolak",
]


def _angka(teks, pola):
    m = re.search(pola, teks, re.IGNORECASE)
    if not m:
        return None
    try:
        return float(m.group(1).replace(",", "."))
    except ValueError:
        return None


def _status_baris(teks, awalan):
    """Status PASS/FAIL/TIDAK DICOBA pada baris yang diawali awalan."""
    for baris in teks.splitlines():
        if baris.strip().lower().startswith(awalan.lower()):
            atas = baris.upper()
            if "TIDAK DICOBA" in atas:
                return "NOT_VERIFIED"
            # Ambil penanda terakhir: baris memuat ambang + hasil isian.
            tanda = re.findall(r"\b(PASS|FAIL)\b", atas)
            return tanda[-1] if tanda else "NOT_VERIFIED"
    return "NOT_VERIFIED"


def nilai_checklist_hp(teks):
    butir = {}
    butir["hp_ui_tampil"] = _status_baris(teks, "UI tampil utuh")
    chat = _angka(teks, r"paling lambat[^:]*:\s*([\d.,]+)\s*dtk")
    status_chat = _status_baris(teks, "Chat dari HP")
    if chat is not None and chat > AMBANG_HP["chat_detik"]:
        status_chat = "FAIL"
    elif chat is None and status_chat == "PASS":
        status_chat = "NOT_VERIFIED"  # PASS tanpa angka tidak cukup
    butir["hp_chat"] = status_chat
    butir["hp_token_salah"] = _status_baris(teks, "Token salah")
    butir["hp_sesi_kedaluwarsa"] = _status_baris(teks, "Sesudah server")
    reload_d = _angka(teks, r"Reload halaman HP[^:]*:\s*([\d.,]+)\s*dtk")
    status_reload = _status_baris(teks, "Reload halaman HP")
    if reload_d is not None and reload_d > AMBANG_HP["reload_detik"]:
        status_reload = "FAIL"
    elif reload_d is None and status_reload == "PASS":
        status_reload = "NOT_VERIFIED"
    butir["hp_reload"] = status_reload
    pulih = _angka(teks, r"pulih berapa detik[^:]*:\s*([\d.,]+)\s*dtk")
    status_pulih = _status_baris(teks, "Wi-Fi HP")
    if pulih is not None and pulih > AMBANG_HP["pulih_detik"]:
        status_pulih = "FAIL"
    elif pulih is None and status_pulih == "PASS":
        status_pulih = "NOT_VERIFIED"
    butir["hp_koneksi_putus"] = status_pulih
    angka = {"hp_chat_detik": chat, "hp_reload_detik": reload_d,
             "hp_pulih_detik": pulih}
    return butir, angka


def nilai_laporan(laporan, teks_checklist):
    masalah = []
    penilaian = laporan.get("penilaian") or {}
    butir_otomatis = {}
    for nama in BUTIR_OTOMATIS:
        status = penilaian.get(nama, "NOT_VERIFIED")
        if status not in ("PASS", "FAIL", "NOT_VERIFIED"):
            masalah.append("status butir %s tidak dikenal: %r" % (nama, status))
            status = "NOT_VERIFIED"
        butir_otomatis[nama] = status
    if laporan.get("vonis_otomatis") != (
            "FAIL" if "FAIL" in butir_otomatis.values() else
            "NOT_VERIFIED" if "NOT_VERIFIED" in butir_otomatis.values()
            else "PASS"):
        masalah.append("vonis_otomatis tidak konsisten dengan penilaian butir")
    if (laporan.get("tests") or {}).get("pass") is not True:
        butir_otomatis["tes_penuh"] = (
            "FAIL" if (laporan.get("tests") or {}).get("pass") is False
            else "NOT_VERIFIED")
    mesin = laporan.get("machine") or {}
    if not mesin.get("os") or not mesin.get("python"):
        masalah.append("identitas mesin (os/python) kosong di laporan")
    butir_hp, angka_hp = nilai_checklist_hp(teks_checklist)
    semua = list(butir_otomatis.values()) + list(butir_hp.values())
    if masalah:
        vonis = "NOT_VERIFIED"
    elif "FAIL" in semua:
        vonis = "FAIL"
    elif "NOT_VERIFIED" in semua:
        vonis = "NOT_VERIFIED"
    else:
        vonis = "PASS"
    return {
        "vonis_gerbang_uji_pc_hp": vonis,
        "butir_otomatis": butir_otomatis,
        "butir_hp_fisik": butir_hp,
        "angka_hp": angka_hp,
        "ambang_hp": AMBANG_HP,
        "mesin": mesin,
        "masalah_input": masalah,
        "catatan": "PASS hanya berarti laporan + checklist memenuhi ambang "
                   "tertulis; fixture berlabel tes bukan bukti mesin target.",
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("laporan_json")
    ap.add_argument("checklist_hp")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    try:
        laporan = json.loads(Path(args.laporan_json).read_text(encoding="utf-8"))
        teks = Path(args.checklist_hp).read_text(encoding="utf-8")
    except (OSError, ValueError) as e:
        print("INPUT TIDAK VALID: %s" % e)
        return 3
    hasil = nilai_laporan(laporan, teks)
    if args.json:
        print(json.dumps(hasil, indent=1, ensure_ascii=False))
    else:
        for kelompok in ("butir_otomatis", "butir_hp_fisik"):
            for nama, status in hasil[kelompok].items():
                print("  %-24s %s" % (nama, status))
        for m in hasil["masalah_input"]:
            print("MASALAH:", m)
        print("VONIS GERBANG UJI PC/HP:", hasil["vonis_gerbang_uji_pc_hp"])
    return {"PASS": 0, "FAIL": 1, "NOT_VERIFIED": 2}[
        hasil["vonis_gerbang_uji_pc_hp"]]


if __name__ == "__main__":
    raise SystemExit(main())
