#!/usr/bin/env python3
"""Checklist eksekusi merge-main RusaAi yang dapat diperiksa mesin.

  python3 cek_pra_merge_main.py --bukti bukti-github.json \
      --laporan laporan-uji.json --checklist LAPORAN-HASIL-UJI.txt \
      [--persetujuan-merge-main] [--json]

Menolak (kode keluar != 0) bila satu gerbang pun belum PASS:
  1. PR #136 open/draft, base main, mergeable clean.
  2. Tree head PR == tree branch basis (hash sama persis).
  3. CI head PR semua completed/success (minimal 4 check).
  4. main dan arsip archive/main-lama-20261223 sama persis (a46b339...).
  5. Vonis gerbang uji PC/HP dari nilai_laporan_uji.py == PASS.
  6. Persetujuan eksplisit merge main dari user (--persetujuan-merge-main
     hanya boleh diberikan sesudah user menyetujui dengan kata-katanya).

File bukti GitHub (diisi Muse dari API live saat cek, bukan dari ingatan):
{"pr136": {"state": "open", "draft": true, "base": "main",
           "head_sha": "...", "head_tree": "...", "mergeable": "clean",
           "ci": [{"name": "...", "status": "completed",
                   "conclusion": "success"}]},
 "basis": {"sha": "...", "tree": "..."},
 "main_sha": "...", "arsip_sha": "..."}

Kode keluar: 0 semua gerbang PASS, 1 ada FAIL, 2 ada NOT_VERIFIED,
3 input tidak valid. Skrip ini tidak melakukan merge apa pun.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from nilai_laporan_uji import nilai_laporan  # noqa: E402

MAIN_LAMA = "a46b339195e3b2642f5fa4c82001d06f63cc1911"


def cek(bukti, laporan, teks_checklist, persetujuan):
    gerbang = {}
    pr = bukti.get("pr136") or {}
    basis = bukti.get("basis") or {}
    gerbang["pr136_open_draft_base_main"] = (
        "PASS" if pr.get("state") == "open" and pr.get("draft") is True
        and pr.get("base") == "main" else "FAIL")
    gerbang["pr136_mergeable_clean"] = (
        "PASS" if pr.get("mergeable") == "clean" else
        "NOT_VERIFIED" if not pr.get("mergeable") else "FAIL")
    gerbang["tree_pr_sama_basis"] = (
        "PASS" if pr.get("head_tree") and pr["head_tree"] == basis.get("tree")
        else "FAIL")
    ci = pr.get("ci") or []
    if len(ci) >= 4 and all(c.get("status") == "completed"
                            and c.get("conclusion") == "success" for c in ci):
        gerbang["ci_head_pr_hijau"] = "PASS"
    elif any(c.get("conclusion") in ("failure", "cancelled", "timed_out")
             for c in ci):
        gerbang["ci_head_pr_hijau"] = "FAIL"
    else:
        gerbang["ci_head_pr_hijau"] = "NOT_VERIFIED"
    gerbang["main_dan_arsip_utuh"] = (
        "PASS" if bukti.get("main_sha") == MAIN_LAMA
        and bukti.get("arsip_sha") == MAIN_LAMA else "FAIL")
    vonis_uji = nilai_laporan(laporan, teks_checklist)[
        "vonis_gerbang_uji_pc_hp"]
    gerbang["uji_pc_hp_nyata"] = vonis_uji
    gerbang["persetujuan_eksplisit_user"] = (
        "PASS" if persetujuan else "NOT_VERIFIED")
    if "FAIL" in gerbang.values():
        vonis = "FAIL"
    elif "NOT_VERIFIED" in gerbang.values():
        vonis = "NOT_VERIFIED"
    else:
        vonis = "PASS"
    return {"vonis_pra_merge_main": vonis, "gerbang": gerbang,
            "boleh_merge": vonis == "PASS",
            "catatan": "Skrip ini hanya memeriksa gerbang; merge tetap "
                       "tindakan terpisah sesudah vonis PASS."}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--bukti", required=True)
    ap.add_argument("--laporan", required=True)
    ap.add_argument("--checklist", required=True)
    ap.add_argument("--persetujuan-merge-main", action="store_true")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    try:
        bukti = json.loads(Path(args.bukti).read_text(encoding="utf-8"))
        laporan = json.loads(Path(args.laporan).read_text(encoding="utf-8"))
        teks = Path(args.checklist).read_text(encoding="utf-8")
    except (OSError, ValueError) as e:
        print("INPUT TIDAK VALID: %s" % e)
        return 3
    hasil = cek(bukti, laporan, teks, args.persetujuan_merge_main)
    if args.json:
        print(json.dumps(hasil, indent=1, ensure_ascii=False))
    else:
        for nama, status in hasil["gerbang"].items():
            print("  %-32s %s" % (nama, status))
        print("VONIS PRA-MERGE MAIN:", hasil["vonis_pra_merge_main"],
              "| boleh merge:", hasil["boleh_merge"])
    return {"PASS": 0, "FAIL": 1, "NOT_VERIFIED": 2}[
        hasil["vonis_pra_merge_main"]]


if __name__ == "__main__":
    raise SystemExit(main())
