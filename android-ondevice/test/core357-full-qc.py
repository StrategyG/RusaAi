#!/usr/bin/env python3
"""Additional end-to-end UI/retention QA for the exact Core APK.
Only a new disposable emulator; no real credentials, outside calls or phone.
"""
import argparse, hashlib, importlib.util, json, pathlib, re, shlex, subprocess, time, xml.etree.ElementTree as ET
HERE=pathlib.Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location("smoke",HERE/"device-smoke.py")
smoke=importlib.util.module_from_spec(spec);spec.loader.exec_module(smoke)
SHA="02c23ce8167bebd92f247df51f5dc6a02b9bec2b1ba45e41e5f9a8f10fc79048"
PKG="id.rusaai.ondevice"
def run(serial,apk,out):
    req=smoke.require
    req(serial.startswith("emulator-"),"Not an emulator")
    adb=["adb","-s",serial]
    out.mkdir(parents=True,exist_ok=True)
    def call(*args,timeout=40,binary=False,check=True):
        p=subprocess.run(adb+list(args),capture_output=True,check=check,timeout=timeout)
        return p.stdout if binary else p.stdout.decode("utf-8","replace")
    def shot(label,root=None):
        (out/(label+".png")).write_bytes(call("exec-out","screencap","-p",binary=True))
        if root is not None:(out/(label+".xml")).write_bytes(ET.tostring(root,encoding="utf-8"))
    def root():
        try:return smoke.xml_root(call("exec-out","uiautomator","dump","/dev/tty",timeout=45))
        except (smoke.Failed,subprocess.SubprocessError):
            path="/data/local/tmp/rusaai-corefull-ui.xml"
            try:
                call("shell","uiautomator","dump",path,timeout=45)
                return smoke.xml_root(call("exec-out","cat",path))
            finally:call("shell","rm","-f",path,check=False)
    def wait(p,label,seconds=60):
        end=time.monotonic()+seconds
        while time.monotonic()<end:
            try:
                r=root()
                if p(r):return r
            except (smoke.Failed,subprocess.SubprocessError,ET.ParseError):pass
            time.sleep(.5)
        raise smoke.Failed(label)
    def visible(r,label,attr="text",prefix=False):
        for n in r.iter("node"):
            v=n.get(attr,"").casefold();needle=label.casefold()
            if not (v.startswith(needle) if prefix else v==needle):continue
            try:
                x,y=smoke.center(n)
                if 0<=x<412 and 25<=y<777:return n
            except smoke.Failed:pass
        return None
    def tap(n):
        x,y=smoke.center(n);call("shell","input","tap",str(x),str(y))
    def press(label,attr="text",prefix=False,scroll=False):
        if scroll:
            for _ in range(40):
                r=root();n=visible(r,label,attr,prefix)
                if n is not None:tap(n);return
                call("shell","input","swipe","205","684","205","230","350")
            raise smoke.Failed("Control not visible after scroll: "+label)
        r=wait(lambda r:visible(r,label,attr,prefix) is not None,"Missing "+label)
        tap(visible(r,label,attr,prefix))
    def back():call("shell","input","keyevent","4")
    def pref(file,key):
        raw=call("shell","run-as",PKG,"cat","shared_prefs/"+file+".xml",check=False)
        if not raw.strip():return None
        try:
            r=ET.fromstring(raw)
            n=next((x for x in r if x.get("name")==key),None)
            return None if n is None else n.get("value",n.text or "")
        except ET.ParseError:raise smoke.Failed("Synthetic preference XML malformed")
    def cfg():
        raw=pref("rusaai_ui339","config340")
        return json.loads(raw) if raw else None
    def memory():
        raw=pref("rusaai_dash","ingatan")
        return json.loads(raw) if raw else []
    def open_chat():
        call("shell","am","start","-W","-n",PKG+"/.MainActivity",timeout=180)
        r=wait(lambda r:visible(r,"Lewati") is not None or visible(r,"Kotak tulis pesan","content-desc") is not None,"Chat/onboarding not ready",120)
        if visible(r,"Lewati") is not None:tap(visible(r,"Lewati"))
        wait(lambda r:visible(r,"Kotak tulis pesan","content-desc") is not None,"Chat unavailable")
    def profile(name):
        press("Profil aktif:","content-desc",prefix=True,scroll=True)
        r=wait(lambda r:smoke.has(r,name),"Profile choice absent")
        n=next((n for n in r.iter("node") if n.get("text","").startswith(("● "+name,"○ "+name))),None)
        req(n is not None,"Profile label not found");tap(n)
        wait(lambda r:smoke.has(r,"Sebelum") and smoke.has(r,"Sesudah") and visible(r,"Terapkan") is not None,"Exact preview absent",60)
    def fill(label,value):
        press(label,scroll=True)
        call("shell","input","text",shlex.quote(value.replace(" ","%s")))
        wait(lambda r:smoke.has(r,value),"Synthetic input failed")
        back()
    # verify APK independent of CI shell gate, before all mutation
    with apk.open("rb") as f:req(hashlib.file_digest(f,"sha256").hexdigest()==SHA,"Exact APK hash mismatch")
    end=time.monotonic()+600
    while time.monotonic()<end:
        if call("get-state",check=False,timeout=8).strip()=="device" and call("shell","getprop","sys.boot_completed",check=False,timeout=10).strip()=="1":break
        time.sleep(3)
    else:raise smoke.Failed("Emulator boot timeout")
    req(call("shell","getprop","ro.boot.qemu").strip()=="1" or call("shell","getprop","ro.kernel.qemu").strip()=="1","Not disposable emulator")
    req("arm64-v8a" in call("shell","getprop","ro.product.cpu.abilist"),"No ARM64 translation")
    call("shell","input","keyevent","82",check=False)
    call("shell","wm","density","160");call("shell","wm","size","412x800")
    call("shell","cmd","uimode","night","no")
    call("shell","svc","wifi","disable",check=False);call("shell","svc","data","disable",check=False)
    print(call("install","-t",str(apk),timeout=300).strip(),flush=True)
    pkg=call("shell","dumpsys","package",PKG)
    req("versionCode=71" in pkg and "3.57-ondevice-core" in pkg and "-ui-test" not in pkg and "DEBUGGABLE" in pkg and "primaryCpuAbi=arm64-v8a" in pkg,"Unexpected APK")
    print("FULL 1 PASS: pinned exact APK installed, ARM64 translation, disconnected network",flush=True)
    try:
        smoke.run(serial,out/"ui-feature",ui_emulator=True,feature_smoke=True,exact_core=True)
        print("FULL 2 PASS: exact APK UI smoke and seven local feature tests",flush=True)
        # Fresh standard chat for profile test, keeping previous synthetic history.
        call("shell","am","force-stop",PKG);open_chat()
        press("Buka Sesuaikan RusaAi","content-desc")
        before=cfg();profile("Fokus Tanpa Gangguan");shot("profile-preview",root());press("Batal")
        req(cfg()==before,"Cancelled profile changed preferences")
        profile("Fokus Tanpa Gangguan");press("Terapkan")
        wait(lambda r:smoke.has(r,"Fokus Tanpa Gangguan"),"Applied profile not shown")
        c=cfg();req(c and c["profileId"]=="fokus" and c["ingatanMode"]=="manual" and c["kekuatan"]=="seimbang","Wrong profile persisted")
        req(pref("rusaai_ui339","proaktif")=="false" and pref("rusaai_ui339","heartbeat")=="mati","Profile unexpectedly enabled background work")
        shot("profile-applied",root());print("FULL 3 PASS: cancel no change, applied focus settings and no background permission",flush=True)
        call("shell","am","force-stop",PKG);open_chat()
        req(cfg()==c,"Profile not retained on restart")
        print("FULL 4 PASS: profile survives force-stop/relaunch",flush=True)
        # User explicitly adds synthetic private note, then confirms deletion.
        press("Buka Ingatan","content-desc")
        marker="QC_CORE_PRIVATE_MEMORY_357"
        fill("Mis. Pelanggan tetap suka rak warna putih",marker)
        press("Privat — hanya di HP ini, tidak pernah dikirim keluar",scroll=True)
        press("Simpan ingatan",scroll=True)
        wait(lambda r:any(x.get("teks")==marker and x.get("privat") is True for x in memory()),"Marked private memory not saved")
        req(sum(1 for x in memory() if x.get("teks")==marker)==1,"Duplicate memory")
        print("FULL 5 PASS: explicit local private note persisted with privacy flag",flush=True)
        call("shell","am","force-stop",PKG);open_chat()
        req(any(x.get("teks")==marker and x.get("privat") is True for x in memory()),"Private note lost on restart")
        press("Buka Ingatan","content-desc")
        press("Hapus ingatan",scroll=True)
        wait(lambda r:smoke.has(r,"Hapus ingatan?") and smoke.has(r,marker),"Delete confirmation not bound to note")
        press("Batal")
        req(any(x.get("teks")==marker for x in memory()),"Cancel deleted note")
        # Panel may be scrolled or reset after cancel.
        press("Hapus ingatan",scroll=True);press("Hapus")
        wait(lambda r:not any(x.get("teks")==marker for x in memory()),"Confirmed note delete failed")
        print("FULL 6 PASS: private note survives restart; cancel preserves; confirm deletes",flush=True)
        press("Buka Chat","content-desc")
        press("Buka Sesuaikan RusaAi","content-desc")
        profile("Chat Rahasia");press("Terapkan")
        wait(lambda r:smoke.has(r,"Sementara · tidak disimpan"),"Privacy profile did not activate temporary state")
        req(cfg()["profileId"]=="rahasia" and cfg()["ingatanMode"]=="mati","Privacy mode not persisted")
        # Applying preset returns to Sesuaikan; verify actual Chat, not only header.
        press("Buka Chat","content-desc")
        r=wait(lambda r:smoke.has(r,"Sementara · tidak disimpan") and smoke.node(r,"Buka Colab gratis (login dan Run manual)") is not None and smoke.node(r,"Kotak tulis pesan") is not None,"Privacy chat controls not rendered")
        colab=smoke.node(r,"Buka Colab gratis (login dan Run manual)")
        req(colab is not None and colab.get("enabled")=="false","Privacy profile leaves Colab accessible")
        shot("privacy-profile",r);print("FULL 7 PASS: secret profile activates temporary chat, memory off, Colab disabled",flush=True)
        print("EXACT CORE ADDITIONAL QC 7/7 PASS (synthetic isolated translated emulator; not production release)",flush=True)
    except Exception:
        try:shot("failure",root())
        except Exception:pass
        raise
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--serial",required=True);p.add_argument("--apk",type=pathlib.Path,required=True);p.add_argument("--out",type=pathlib.Path,required=True)
    a=p.parse_args();run(a.serial,a.apk,a.out)
