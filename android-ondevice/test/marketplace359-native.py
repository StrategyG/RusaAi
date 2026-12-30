#!/usr/bin/env python3
"""Exercise the actual marketplace panel from chat on a disposable test emulator."""
import argparse, importlib.util, pathlib, subprocess, time, shlex, xml.etree.ElementTree as ET
spec=importlib.util.spec_from_file_location("device_smoke",pathlib.Path(__file__).with_name("device-smoke.py"))
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
PKG="id.rusaai.ondevice"
def run(serial,out,exact):
    adb=["adb","-s",serial];out.mkdir(parents=True,exist_ok=True)
    def call(*args,check=True,binary=False,timeout=45):
        p=subprocess.run(adb+list(args),check=check,capture_output=True,timeout=timeout)
        return p.stdout if binary else p.stdout.decode("utf-8","replace")
    def root():
        try:return m.xml_root(call("exec-out","uiautomator","dump","/dev/tty"))
        except Exception:
            path="/data/local/tmp/rusaai-aset359.xml"
            try:call("shell","uiautomator","dump",path);return m.xml_root(call("exec-out","cat",path))
            finally:call("shell","rm","-f",path,check=False)
    def shot(name,r=None):
        (out/(name+".png")).write_bytes(call("exec-out","screencap","-p",binary=True))
        if r is not None:(out/(name+".xml")).write_bytes(ET.tostring(r,encoding="utf-8"))
    def visible(r,label,by="text"):
        for n in r.iter("node"):
            if n.get(by,"").casefold()!=label.casefold():continue
            try:
                x,y=m.center(n)
                if 0<=x<412 and 25<=y<778:return n
            except m.Failed:pass
        return None
    def tap(n):
        x,y=m.center(n);call("shell","input","tap",str(x),str(y))
    def wait(p,label,seconds=75):
        end=time.monotonic()+seconds
        while time.monotonic()<end:
            try:
                r=root()
                if m.has(r,"Pixel Launcher isn't responding"):
                    n=visible(r,"Close app")
                    if n is not None:tap(n);continue
                if p(r):return r
            except (m.Failed,ET.ParseError,subprocess.SubprocessError):pass
            time.sleep(.4)
        raise m.Failed(label)
    def swipe(down=True):
        call("shell","input","swipe","210","670" if down else "230","210","230" if down else "670","400")
    def seek(label,by="text",scroll=False):
        if not scroll:return wait(lambda r:visible(r,label,by) is not None,"Missing "+label)
        for _ in range(3):
            r=root()
            if visible(r,label,by) is not None:return r
            swipe(False)
        for _ in range(24):
            r=root()
            if visible(r,label,by) is not None:return r
            swipe(True)
        raise m.Failed("Not visible: "+label)
    def press(label,by="text",scroll=False):
        r=seek(label,by,scroll);tap(visible(r,label,by))
    def status(needle):
        for _ in range(16):
            r=root()
            if m.has(r,needle):return r
            swipe(True)
        raise m.Failed("Result not shown: "+needle)
    def current_prefs():
        return "\n".join(call("shell","run-as",PKG,"cat","shared_prefs/"+f,check=False)
                          for f in ("rusaai_dash.xml","rusaai_ui339.xml"))
    m.require(serial.startswith("emulator-") and (call("shell","getprop","ro.boot.qemu").strip()=="1" or call("shell","getprop","ro.kernel.qemu").strip()=="1"),"Only disposable emulator")
    pkg=call("shell","dumpsys","package",PKG)
    m.require("versionCode=73" in pkg and "3.59-ondevice-core" in pkg and "DEBUGGABLE" in pkg,"Wrong app")
    m.require(("primaryCpuAbi=arm64-v8a" in pkg and "-ui-test" not in pkg) if exact else ("3.59-ondevice-core-ui-test" in pkg),"Wrong test APK kind")
    try:
        # Prior runtime suite left an empty ordinary chat. No user device or data.
        press("Kotak tulis pesan","content-desc")
        call("shell","input","text","@aset")
        call("shell","input","keyevent","4")
        press("Kirim","content-desc")
        wait(lambda r:m.has(r,"Aset marketplace") and m.has(r,"CSV aset anonim"),"Dedicated local panel")
        print("ASET NATIVE 1 PASS: actual chat shortcut opens isolated CSV panel",flush=True)
        press("Hitung & susun prioritas",scroll=True);r=status("CSV kosong")
        m.require(m.has(r,"Ditahan"),"Empty input not rejected")
        print("ASET NATIVE 2 PASS: empty CSV fail-closed",flush=True)
        # Synthetic invalid data stays out of chat history, even on rejection.
        press("Tempel CSV anonim di sini",scroll=True)
        marker="qa.invalid@example.invalid"
        call("shell","input","text",shlex.quote(marker));call("shell","input","keyevent","4")
        press("Hitung & susun prioritas",scroll=True);status("Header/ukuran tidak sesuai")
        m.require(marker not in current_prefs(),"Invalid data persisted")
        print("ASET NATIVE 3 PASS: invalid PII row rejected without persistence",flush=True)
        press("Isi contoh sintetis",scroll=True);press("Hitung & susun prioritas",scroll=True)
        r=status("kontribusi Rp30700")
        m.require(m.has(r,"1 kandidat aset") and m.has(r,"2 ditahan") and m.has(r,"34.11%"),"Incorrect deterministic result")
        shot("04-local-plan",r);print("ASET NATIVE 4 PASS: sample exact profit/gates and ranking through APK",flush=True)
        def preview():
            press("Salin brief anonim",scroll=True)
            r=wait(lambda r:m.has(r,"Yang dikirim persis:") and m.has(r,"SHA-256:"),"Exact approval required")
            txt="\n".join(n.get("text","") for n in r.iter("node"))
            m.require("SKU-001" in txt and "SKU-002" not in txt and "30700" not in txt and "90000" not in txt,"Brief leaked noncandidate/financial data")
            return r
        r=preview();shot("05-safe-preview",r);press("Tolak")
        status("Dibatalkan — tidak ada yang disalin")
        print("ASET NATIVE 5 PASS: reject exact preview; anonymous brief only",flush=True)
        preview();press("Setujui")
        r=status("Brief disalin ke clipboard; belum dikirim atau diterbitkan")
        m.require("sku,harga,modal" not in current_prefs() and marker not in current_prefs(),"Raw CSV or invalid data persisted")
        print("ASET NATIVE 6 PASS: explicit authorized copy only; no raw CSV in private prefs",flush=True)
        press("Bersihkan data",scroll=True)
        r=seek("Salin brief anonim",scroll=True);n=visible(r,"Salin brief anonim")
        m.require(n.get("enabled")=="false","Stale export still enabled after clearing data")
        shot("07-cleared",r);print("ASET NATIVE 7 PASS: clear invalidates export",flush=True)
        print("MARKETPLACE359 NATIVE 7/7 PASS (synthetic data; no account or publication)",flush=True)
    except Exception:
        try:shot("failure",root())
        except Exception:pass
        raise
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--serial",required=True);p.add_argument("--out",type=pathlib.Path,required=True);p.add_argument("--exact",action="store_true")
    args=p.parse_args();run(args.serial,args.out,args.exact)
