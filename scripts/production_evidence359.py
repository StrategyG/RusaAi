#!/usr/bin/env python3
"""Local evidence inventory for Core 3.59. Completeness != authenticity or GO.
Not a compliance certification. Never creates evidence or contacts a service.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

GATES = (
    "physical_arm64_install_upgrade", "owner_release_signature", "cold_start_oem_background",
    "target_pc_soak_2h", "privacy_two_account_and_export", "semantic_quality_review",
    "paid_workflow_field_validation",
)
SCOPE="core-marketplace-local"
SCHEMA=1

def inspect(manifest, directory):
    if type(manifest) is not dict or set(manifest)!={"schema","scope","apk_sha256","gates"}:
        raise ValueError("schema fields invalid")
    if type(manifest["schema"]) is not int or manifest["schema"]!=SCHEMA or manifest["scope"]!=SCOPE:
        raise ValueError("wrong schema/scope")
    if not isinstance(manifest["apk_sha256"],str) or not re.fullmatch("[a-f0-9]{64}",manifest["apk_sha256"]):
        raise ValueError("supplied APK digest required")
    gates=manifest["gates"]
    if type(gates) is not dict or set(gates)!=set(GATES):raise ValueError("all gates required")
    directory=Path(directory).resolve(strict=True)
    results={}
    for gate in GATES:
        entry=gates[gate]
        if type(entry) is not dict or set(entry)!={"state","file","sha256"}:
            raise ValueError("invalid gate entry")
        state,file,digest=entry["state"],entry["file"],entry["sha256"]
        if state in ("blocked","fail"):
            if file is not None or digest is not None:raise ValueError("blocked/failed cannot count as a pass")
            results[gate]=state.upper();continue
        if state!="evidence" or not isinstance(file,str) or not isinstance(digest,str) or not re.fullmatch("[a-f0-9]{64}",digest):
            raise ValueError("invalid evidence reference")
        path=Path(file)
        if path.is_absolute() or ".." in path.parts or not path.parts:raise ValueError("reference outside evidence directory")
        candidate=directory
        for part in path.parts:
            candidate/=part
            if candidate.is_symlink():raise ValueError("symlink not allowed")
        if not candidate.is_file() or candidate.stat().st_size<=0:
            results[gate]="MISSING";continue
        with candidate.open("rb") as f:
            actual=hashlib.file_digest(f,"sha256").hexdigest()
        results[gate]="HASH_OK_REVIEW_REQUIRED" if actual==digest else "HASH_MISMATCH"
    complete=sum(v=="HASH_OK_REVIEW_REQUIRED" for v in results.values())
    return {"scope":SCOPE,"apk_sha256":manifest["apk_sha256"],"coverage":f"{complete}/{len(GATES)}",
            "gates":results,"decision":"REVIEW_REQUIRED_NOT_CERTIFIED" if complete==len(GATES) else "NO_GO_EVIDENCE_INCOMPLETE"}

def main():
    p=argparse.ArgumentParser();p.add_argument("manifest",type=Path);p.add_argument("--evidence-dir",type=Path,required=True);p.add_argument("--apk",type=Path,required=True)
    args=p.parse_args()
    try:
        data=json.loads(args.manifest.read_text())
        if args.apk.is_symlink() or not args.apk.is_file():raise ValueError("regular APK required")
        with args.apk.open("rb") as f:actual=hashlib.file_digest(f,"sha256").hexdigest()
        if actual!=data.get("apk_sha256"):raise ValueError("APK digest mismatch")
        result=inspect(data,args.evidence_dir)
        print(json.dumps(result,indent=2));return 0 if result["decision"]=="REVIEW_REQUIRED_NOT_CERTIFIED" else 2
    except (ValueError,TypeError,OSError,KeyError) as e:
        print("NO-GO: "+str(e),file=sys.stderr);return 2
if __name__=="__main__":sys.exit(main())
