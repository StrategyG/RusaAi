"""Disposable Android UI-only smoke; exact offline intent receiver, no Google login."""
import argparse
import importlib.util
import pathlib
import subprocess
import time

spec=importlib.util.spec_from_file_location("smoke",pathlib.Path(__file__).with_name("device-smoke.py"))
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
node,has,center,require=m.node,m.has,m.center,m.require

def run(serial,out):
    adb=["adb","-s",serial]
    def call(*args,binary=False):
        r=subprocess.run(adb+list(args),check=True,timeout=40,capture_output=True)
        return r.stdout if binary else r.stdout.decode("utf-8","replace")
    require(serial.startswith("emulator-") and (call("shell","getprop","ro.boot.qemu").strip()=="1" or call("shell","getprop","ro.kernel.qemu").strip()=="1"),"Not a disposable emulator")
    pkg=call("shell","dumpsys","package","id.rusaai.ondevice.bisnis.rc160i1")
    require("3.61-bisnis-rc9.1-ui-test" in pkg and "DEBUGGABLE" in pkg,"Wrong UI app")
    out.mkdir(parents=True,exist_ok=True)
    def inspect():
        try:return m.xml_root(call("exec-out","uiautomator","dump","/dev/tty"))
        except Exception:
            path="/data/local/tmp/rusaai-colab-qc.xml"
            try:
                call("shell","uiautomator","dump",path)
                return m.xml_root(call("exec-out","cat",path))
            finally:call("shell","rm","-f",path)
    def wait(pred,msg,seconds=35):
        end=time.monotonic()+seconds
        while time.monotonic()<end:
            try:
                r=inspect()
                # A system launcher ANR is independent of RusaAi. Dismiss only
                # this named system dialog, never an app under test failure.
                if has(r,"Pixel Launcher isn't responding"):
                    n=node(r,"Close app","text")
                    if n is not None:tap(n);time.sleep(1);continue
                if pred(r):return r
            except Exception:pass
            time.sleep(.6)
        (out/"failure.png").write_bytes(call("exec-out","screencap","-p",binary=True))
        raise m.Failed(msg)
    def tap(n):
        x,y=center(n);call("shell","input","tap",str(x),str(y))
    def press(text,by="text"):
        r=wait(lambda r:node(r,text,by) is not None,"Missing "+text)
        tap(node(r,text,by))
    def menu():
        # Android 13+ clipboard preview can temporarily intercept taps over
        # the composer after an app copies text. Wait for the system overlay,
        # then retry only if the app menu is still not visible.
        for attempt in range(3):
            r=inspect()
            if node(r,"Colab gratis (interaktif)","text") is not None:
                tap(node(r,"Colab gratis (interaktif)","text"));return
            press("+ Lampiran/tindakan","content-desc")
            deadline=time.monotonic()+8
            while time.monotonic()<deadline:
                r=inspect()
                n=node(r,"Colab gratis (interaktif)","text")
                if n is not None:tap(n);return
                time.sleep(.5)
        raise m.Failed("Colab menu did not open after native clipboard overlay")
    def shot(name):
        (out/name).write_bytes(call("exec-out","screencap","-p",binary=True))
    require("id.rusaai.qc.colab" in call("shell","cmd","package","resolve-activity","--brief","-a","android.intent.action.VIEW","-d","https://colab.research.google.com/github/StrategyG/RusaAi"),"Missing offline Colab intent receiver")
    def restore_app():
        call("shell","am","force-stop","id.rusaai.qc.colab")
        call("shell","am","start","-W","-n","id.rusaai.ondevice.bisnis.rc160i1/id.rusaai.ondevice.MainActivity")
    call("shell","pm","clear","id.rusaai.ondevice.bisnis.rc160i1")
    call("shell","am","start","-n","id.rusaai.ondevice.bisnis.rc160i1/id.rusaai.ondevice.MainActivity")
    r=wait(lambda r:node(r,"Lewati","text") is not None or node(r,"Kotak tulis pesan") is not None,"Initial UI",60)
    if node(r,"Lewati","text") is not None:tap(node(r,"Lewati","text"))
    # Offline emulator only. Exercise actual one-tap Android VIEW intent without
    # hitting Google, and prove no private marker is transferred in the URI.
    call("shell","svc","wifi","disable")
    call("shell","svc","data","disable")
    press("Kotak tulis pesan","content-desc")
    call("shell","input","text","QC_COLAB_FREE_349")
    call("shell","input","keyevent","4")
    call("logcat","-c")
    press("Buka Colab gratis (login dan Run manual)","content-desc")
    deadline=time.monotonic()+30
    evidence=""
    while time.monotonic()<deadline:
        logs=call("logcat","-d","-s","RusaAiColabFixture:I","*:S")
        evidence="\n".join(line for line in logs.splitlines()
            if "RECEIVED https://colab.research.google.com/github/StrategyG/RusaAi/blob/0421d12535c6d5ce42cdbf1ef899ec36df67ed00/colab/RusaAi_Gratis_Holistik_355.ipynb" in line)
        if evidence:break
        time.sleep(1)
    require(bool(evidence),"One tap did not emit the official Colab VIEW intent")
    require(evidence.strip().endswith("RusaAi_Gratis_Holistik_355.ipynb"),"Unexpected data in external URL")
    require("QC_COLAB_FREE_349" not in evidence,"Draft leaked in external URL")
    (out/"one-click-intent.txt").write_text(evidence+"\n")
    restore_app()
    wait(lambda r:has(r,"QC_COLAB_FREE_349"),"Draft not preserved after browser launch")
    print("COLAB PASS: one-tap official browser intent, no draft in URL, draft preserved")
    # New project entry opens pinned recovery notebook, no draft or identifier.
    menu();call("logcat","-c");press("Lanjutkan / buat proyek (Drive)")
    deadline=time.monotonic()+30
    evidence=""
    while time.monotonic()<deadline:
        logs=call("logcat","-d","-s","RusaAiColabFixture:I","*:S")
        evidence="\n".join(line for line in logs.splitlines()
            if "RECEIVED https://colab.research.google.com/github/StrategyG/RusaAi/blob/815a297e249b8af5c853d76fda46217d12ec6056/colab/RusaAi_Flow_Checkpoint_353.ipynb" in line)
        if evidence:break
        time.sleep(1)
    require(bool(evidence),"Project resume did not emit pinned notebook VIEW intent")
    require(evidence.strip().endswith("RusaAi_Flow_Checkpoint_353.ipynb"),"Unexpected data in project URL")
    require("QC_COLAB_FREE_349" not in evidence,"Draft leaked in project URL")
    (out/"project-resume-intent.txt").write_text(evidence+"\n")
    restore_app()
    wait(lambda r:has(r,"QC_COLAB_FREE_349"),"Draft not preserved after project launch")
    print("COLAB PASS: project recovery notebook intent, no draft in URI")
    # Existing menu still provides disclosure before a manual open.
    menu();press("Buka notebook gratis")
    wait(lambda r:has(r,"Buka notebook gratis?") and has(r,"Login Google dan Run sel dilakukan oleh Anda"),"Missing honest login/Run explanation")
    press("Batal");print("COLAB PASS: manual login/Run explanation; no browser launch from menu")
    menu();press("Salin draf (manual)")
    r=wait(lambda r:has(r,"Pratinjau kiriman") and has(r,"QC_COLAB_FREE_349"),"Exact preview missing")
    require(has(r,"Google belum menerima pesan"),"Missing manual transfer disclosure")
    shot("01-exact-preview.png");press("Tolak")
    wait(lambda r:has(r,"QC_COLAB_FREE_349"),"Draft disappeared after refusal")
    print("COLAB PASS: exact user draft, reject preserves it")
    menu();press("Salin draf (manual)");press("Setujui")
    wait(lambda r:has(r,"Draf disalin · belum dikirim ke Google.") and has(r,"QC_COLAB_FREE_349"),"Copy falsely shown as sent")
    shot("02-copy-result.png");print("COLAB PASS: explicit copy, no send, draft preserved")
    time.sleep(6)  # system clipboard confirmation is not app navigation
    menu();press("Tempel hasil Colab")
    press("Hasil notebook manual","content-desc")
    call("shell","input","text","QC_COLAB_RESULT_349")
    press("Simpan ke chat lokal")
    r=wait(lambda r:has(r,"Hasil Colab · ditempel manual (belum diverifikasi)") and has(r,"QC_COLAB_RESULT_349"),"Manual result not labeled")
    require(not has(r,"Ada yang bisa saya bantu?"),"Welcome obscures imported result")
    require(has(r,"QC_COLAB_FREE_349"),"Draft lost after importing result")
    shot("03-result-local.png");print("COLAB PASS: pasted result stored locally and labeled unverified")
    print("COLAB MANUAL NATIVE SMOKE 6/6 PASS (offline synthetic emulator; no Google login or runtime)")

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--serial",required=True);p.add_argument("--out",type=pathlib.Path,required=True);a=p.parse_args();run(a.serial,a.out)
