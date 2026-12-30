#!/usr/bin/env python3
"""Operator-side exact APK/physical ARM64 inspection and isolated cold-start checks.
No install/uninstall, settings changes, secret collection, screenshots, or upload.
Cold start explicitly force-stops RusaAi only on a dedicated test phone.
"""
import argparse, hashlib, json, pathlib, re, subprocess, time, sys, xml.etree.ElementTree as ET
PKG="id.rusaai.ondevice"
SHA=re.compile(r"[0-9a-f]{64}")
def require(condition,reason):
    if not condition:raise RuntimeError(reason)
def file_hash(p):
    require(p.is_file() and not p.is_symlink(),"regular APK required")
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def preflight(qemu,boot_qemu,abi,bridge,pkg,version):
    require(qemu.strip().lower() in ("","0","false") and boot_qemu.strip().lower() in ("","0","false"),"emulator or unknown qemu flag")
    require("arm64-v8a" in abi.split(",") and bridge.strip().lower() in ("","0","none"),"physical native ARM64 required")
    require(re.search(r"\bversionCode="+str(version)+r"\b",pkg) is not None,"wrong versionCode")
    require(re.search(r"versionName=3\." + ("59" if version==73 else "60") + r"-ondevice-core\b",pkg) is not None and "-ui-test" not in pkg,"wrong APK variant")
def path_from_pm(s):
    lines=s.splitlines();require(len(lines)==1 and lines[0].startswith("package:"),"single base APK only")
    p=lines[0][8:]
    require(re.fullmatch(r"/data/app/[A-Za-z0-9_./=+~:-]+/base\.apk",p) and ".." not in p.split("/"),"unexpected APK path")
    return p
def signer(apksigner,apk):
    r=subprocess.run([str(apksigner),"verify","--print-certs",str(apk)],capture_output=True,text=True,check=True,timeout=120)
    certs=re.findall(r"Signer #\d+ certificate SHA-256 digest:\s*([0-9a-fA-F]{64})",r.stdout)
    require(len(certs)==1,"exactly one signer required")
    return certs[0].lower()
def ready_ui(raw):
    a=raw.find("<?xml");b=raw.rfind("</hierarchy>")
    require(a>=0 and b>=a,"missing UI XML")
    root=ET.fromstring(raw[a:b+12])
    # Dedicated device: no private text is stored or printed.
    return any(n.get("package")==PKG and n.get("content-desc")=="Kotak tulis pesan" for n in root.iter("node"))
class Phone:
    def __init__(self,serial):
        require(re.fullmatch(r"[A-Za-z0-9_.:-]{1,150}",serial) is not None,"invalid serial")
        self.adb=["adb","-s",serial]
    def call(self,*args,timeout=45):
        p=subprocess.run(self.adb+list(args),capture_output=True,text=True,check=True,timeout=timeout)
        return p.stdout.strip()
    def prop(self,k):return self.call("shell","getprop",k)
    def offline(self):
        return self.call("shell","settings","get","global","airplane_mode_on")=="1" and self.call("shell","settings","get","global","wifi_on")=="0"
    def ui(self):
        try:return ready_ui(self.call("exec-out","uiautomator","dump","/dev/tty"))
        except (RuntimeError,ET.ParseError,subprocess.SubprocessError):return False
    def mem(self):
        text=self.call("shell","dumpsys","meminfo",PKG)
        m=re.search(r"TOTAL PSS:\s*(\d+)",text) or re.search(r"^\s*TOTAL\s+(\d+)",text,re.M)
        return int(m.group(1)) if m else None
    def battery(self):
        text=self.call("shell","dumpsys","battery")
        return {k:int(v) for k,v in re.findall(r"^\s*(level|temperature):\s*(-?\d+)\s*$",text,re.M)}
def test(a):
    if a.out.exists():raise RuntimeError("output already exists")
    h=file_hash(a.apk);require(h==a.sha,"local APK digest mismatch")
    report={"apk_sha256":h,"scope":"physical device identity/cold-start only; manual review required","mode":a.mode,"rounds":[]}
    try:
        p=Phone(a.serial)
        pkg=p.call("shell","dumpsys","package",PKG)
        preflight(p.prop("ro.kernel.qemu"),p.prop("ro.boot.qemu"),p.prop("ro.product.cpu.abilist"),p.prop("ro.dalvik.vm.native.bridge"),pkg,a.version)
        installed=path_from_pm(p.call("shell","pm","path",PKG))
        installed_hash=p.call("shell","sha256sum",installed).split()[0].lower()
        require(SHA.fullmatch(installed_hash) and installed_hash==h,"installed base.apk hash differs")
        report.update({"android_api":p.prop("ro.build.version.sdk"),"installed_sha256":installed_hash,
                       "debuggable":bool(re.search(r"\bDEBUGGABLE\b",pkg))})
        if a.apksigner:
            report["certificate_sha256"]=signer(a.apksigner,a.apk)
        if a.owner_cert:
            require(a.apksigner is not None,"provide trusted apksigner path")
            require(report["certificate_sha256"]==a.owner_cert and not report["debuggable"],"owner certificate mismatch or debug build")
            report["owner_signature"]="MATCH_NOT_OWNER_CERTIFICATION"
        else:report["owner_signature"]="NOT_VERIFIED"
        if a.mode=="cold-start":
            require(a.isolated_test_device,"explicit isolated test phone required")
            require(p.offline(),"manually enable airplane mode and disable WiFi")
            require(p.ui(),"open ordinary empty test chat and finish onboarding first")
            report["battery_before"]=p.battery()
            for i in range(20):
                require(p.offline(),"network changed during test")
                p.call("shell","am","force-stop",PKG)
                start=time.monotonic()
                ret=p.call("shell","am","start","-W","-n",PKG+"/.MainActivity",timeout=60)
                require("Status: ok" in ret,"ActivityManager launch did not succeed")
                while time.monotonic()-start<30 and not p.ui():time.sleep(.5)
                elapsed=time.monotonic()-start
                require(elapsed<30 and p.ui(),"actual ordinary composer cold-start timeout")
                report["rounds"].append({"round":i+1,"wall_ms":round(elapsed*1000),"pss_kb":p.mem(),"battery":p.battery()})
                print("PASS physical cold start",i+1,flush=True)
            report["battery_after"]=p.battery()
            report["status"]="20_COLD_STARTS_PASS_OEM_BACKGROUND_AND_UPGRADE_UNTESTED"
        else:report["status"]="IDENTITY_MATCH_NOT_PRODUCTION_CERTIFICATION"
        return 0
    except Exception as e:
        report["status"]="BLOCKED_OR_FAIL"
        report["reason"]=str(e)[:300]
        return 2
    finally:
        a.out.write_text(json.dumps(report,indent=2)+"\n")
        print(report["status"])
def self_test():
    version="versionCode=74 versionName=3.60-ondevice-core"
    preflight("0","0","arm64-v8a","0",version,74)
    n=1
    for args in [("1","0","arm64-v8a","0",version),("0","1","arm64-v8a","0",version),("0","0","x86_64","0",version),("0","0","arm64-v8a","translation",version),("0","0","arm64-v8a","0",version+"-ui-test")]:
        try:preflight(*args,74);raise AssertionError("invalid accepted")
        except RuntimeError:n+=1
    assert path_from_pm("package:/data/app/~~abc/id.rusaai/base.apk").endswith("base.apk");n+=1
    for v in ["package:/data/app/a/base.apk\npackage:/data/app/a/split.apk","package:/data/app/../base.apk","package:/data/app/a/base.apk;id"]:
        try:path_from_pm(v);raise AssertionError("path accepted")
        except RuntimeError:n+=1
    assert ready_ui('<?xml version="1.0"?><hierarchy><node package="id.rusaai.ondevice" content-desc="Kotak tulis pesan"/></hierarchy>');n+=1
    assert not ready_ui('<?xml version="1.0"?><hierarchy><node package="other.pkg" content-desc="Kotak tulis pesan"/></hierarchy>');n+=1
    print(f"FIELD PHONE360 {n}/{n} PASS (parser fixtures only)")
if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--self-test",action="store_true")
    ap.add_argument("--serial");ap.add_argument("--apk",type=pathlib.Path);ap.add_argument("--sha");ap.add_argument("--version",type=int,choices=[73,74],default=74)
    ap.add_argument("--mode",choices=["verify","cold-start"],default="verify")
    ap.add_argument("--isolated-test-device",action="store_true")
    ap.add_argument("--apksigner",type=pathlib.Path);ap.add_argument("--owner-cert");ap.add_argument("--out",type=pathlib.Path)
    a=ap.parse_args()
    if a.self_test:self_test()
    else:
        if not a.serial or not a.apk or not a.sha or not SHA.fullmatch(a.sha) or not a.out:ap.error("serial, exact APK, sha, output required")
        if a.owner_cert and not SHA.fullmatch(a.owner_cert):ap.error("owner certificate SHA-256 must be lower-case hex")
        sys.exit(test(a))
