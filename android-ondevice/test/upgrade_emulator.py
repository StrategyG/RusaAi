"""Synthetic, disposable Android 15 emulator only. Never uninstall or clear either app."""
import os
import pathlib
import subprocess
import time
from upgrade_guard import MAIN, TRIAL, inspect, gate


def check(ok, label):
    if not ok:
        raise RuntimeError(label)
    print("PASS:",label,flush=True)


def adb(*args, error=None):
    p = subprocess.run(["adb", "-s", "emulator-5554", *args], timeout=300,
                       capture_output=True, text=True)
    if error:
        if not p.returncode or error not in (p.stdout + p.stderr):
            raise RuntimeError("expected "+error+": "+p.stdout[:180]+p.stderr[:180])
    elif p.returncode:
        raise RuntimeError(p.stderr[:300])
    return p.stdout.strip()


def marker(pkg, value=None):
    if value:
        adb("shell", "run-as", pkg, "mkdir", "-p", "files")
        adb("shell", "run-as", pkg, "sh", "-c", "'printf "+value+" > files/qc-marker'")
    return adb("shell","run-as",pkg,"cat","files/qc-marker")


def start(pkg):
    msg=adb("shell","am","start","-W","-n",pkg+"/"+MAIN+".MainActivity")
    check("Status: ok" in msg and bool(adb("shell","pidof",pkg)),pkg+" launched")


def main():
    tools=pathlib.Path(os.environ["ANDROID_HOME"])/"build-tools"/"35.0.0"
    old,conflict,seed,trial=map(pathlib.Path,("359.apk","360.apk","seed.apk","RusaAi-3.60.1-Uji.apk"))
    testing359 = os.environ["SUITE"] == "upgrade"
    b,c,d=[inspect(tools,p) for p in (conflict,seed,trial)]
    if testing359:
        a=inspect(tools,old)
        check(gate(a,b,"ff0c2e7fc30d2bce22720e76732c3b66325aa92b6af9322385f59679e3bc8afc")=="SIGNER_MISMATCH","3.59 to 3.60 blocked before install")
    else:
        old=conflict
        check(b.code==74 and b.package==MAIN and b.signer=="533825d6f003058551240b457135af03c1a1f5be38fa3960f99fbf2c87cd5e9d", "original 3.60 verified")
    check(gate(c,d,c.signer,True)=="TRIAL_ONLY" and (c.code,d.code)==(74,75),"one trial signer, increasing version")
    adb("wait-for-device")
    for _ in range(150):
        if adb("shell","getprop","sys.boot_completed")=="1":break
        time.sleep(2)
    check(adb("shell","getprop","sys.boot_completed")=="1" and
          (adb("shell","getprop","ro.boot.qemu")=="1" or adb("shell","getprop","ro.kernel.qemu")=="1")
          and os.environ.get("GITHUB_ACTIONS")=="true", "disposable CI emulator")
    check(not adb("shell","pm","list","packages",MAIN),"no existing RusaAi apps")
    adb("shell","input","keyevent","82")
    adb("shell","svc","wifi","disable")
    adb("shell","svc","data","disable")
    check("Success" in adb("install","-t",str(old)), "installed original pilot")
    check(marker(MAIN,"ORIGINAL")=="ORIGINAL","original synthetic file written")
    if testing359:
        adb("install","-r","-t",str(conflict),error="INSTALL_FAILED_UPDATE_INCOMPATIBLE")
        check(marker(MAIN)=="ORIGINAL","Android rejects wrong signer, original file unchanged")
    check("Success" in adb("install","-t",str(seed)), "isolated seed installed alongside original")
    start(TRIAL)
    adb("shell","am","force-stop",TRIAL)
    check(marker(TRIAL,"TRIAL_74")=="TRIAL_74" and marker(MAIN)=="ORIGINAL","two independent files")
    check("Success" in adb("install","-r","-t",str(trial)),"actual signed trial update 74 -> 75")
    start(TRIAL)
    check("versionCode=75 " in adb("shell","dumpsys","package",TRIAL) and marker(TRIAL)=="TRIAL_74","updated app retained synthetic file")
    start(MAIN)
    check(marker(MAIN)=="ORIGINAL" and marker(TRIAL)=="TRIAL_74","both apps still open with separate data")
    print("SAFE UPDATE PASS; no legacy migration, no owner release attestation")


if __name__=="__main__":
    main()
