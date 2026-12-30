from pathlib import Path
import subprocess as sp, sys, time, re, xml.etree.ElementTree as ET, os, hashlib, shutil

trial=os.environ.get("RUSA_TRIAL")=="1"
pkgname="id.rusaai.ondevice.trial361" if trial else "id.rusaai.ondevice"
component=pkgname+"/id.rusaai.ondevice.MainActivity"
expected_version=76 if trial else 74
expected_name="3.61-core-trial" if trial else "3.60-ondevice-core"
ROOT=Path.cwd(); OUT=ROOT/"live-evidence"; OUT.mkdir(exist_ok=True)
ADB=[shutil.which("adb") or "adb","-s","emulator-5554"]
def adb(*a,timeout=30,binary=False,check=True):
    p=sp.run(ADB+list(a),capture_output=True,timeout=timeout,check=check)
    return p.stdout if binary else p.stdout.decode(errors="replace")
def step(s):print("QC:",s,flush=True)
def wait(fn,seconds,msg):
    t=time.monotonic(); last=0
    while time.monotonic()-t<seconds:
        try:
            r=fn()
            if r:return r
        except (sp.SubprocessError,ET.ParseError,RuntimeError,OSError):pass
        if time.monotonic()-last>=30:
            step(f"Waiting {msg}: {int(time.monotonic()-t)}s")
            last=time.monotonic()
        time.sleep(3)
    raise RuntimeError("BLOCKED: "+msg)
def root():
    raw=adb("exec-out","uiautomator","dump","/dev/tty",timeout=45)
    a=raw.find("<?xml"); b=raw.rfind("</hierarchy>")
    if a>=0 and b>=a:
        return ET.fromstring(raw[a:b+12])
    path="/data/local/tmp/rusaai-pilot-qc.xml"
    try:
        adb("shell","uiautomator","dump",path,timeout=45)
        return ET.fromstring(adb("exec-out","cat",path,timeout=20))
    finally:adb("shell","rm","-f",path,check=False)
def node(r,label,by="content-desc"):
    return next((n for n in r.iter("node") if n.get(by,"").casefold()==label.casefold()),None)
def tap(n):
    a,b,c,d=map(int,re.fullmatch(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]",n.get("bounds")).groups())
    adb("shell","input","tap",str((a+c)//2),str((b+d)//2))
def shot(name,r=None):
    (OUT/(name+".png")).write_bytes(adb("exec-out","screencap","-p",binary=True,timeout=30))
    if r is not None:(OUT/(name+".xml")).write_bytes(ET.tostring(r,encoding="utf-8"))
def text(r):return "\n".join(n.get("text","") for n in r.iter("node") if n.get("text"))
def fail_capture():
    try:shot("failure",root())
    except Exception:pass
    try:(OUT/"logcat.txt").write_text(adb("logcat","-d","-t","2000",timeout=30,check=False))
    except Exception:pass
def main():
    wait(lambda:adb("get-state",timeout=5,check=False).strip()=="device",240,"ADB emulator boot")
    if not (adb("shell","getprop","ro.boot.qemu").strip()=="1" or adb("shell","getprop","ro.kernel.qemu").strip()=="1"):
        raise RuntimeError("Not a disposable emulator")
    wait(lambda:adb("shell","getprop","sys.boot_completed",timeout=10,check=False).strip()=="1",600,"Android boot complete")
    step("ANDROID BOOT PASS; "+adb("shell","getprop","ro.build.version.release").strip()+", ABI "+adb("shell","getprop","ro.product.cpu.abilist").strip())
    abi=adb("shell","getprop","ro.product.cpu.abilist").strip()
    assert "arm64-v8a" in abi,"ARM64 ABI absent"
    step("Native bridge "+adb("shell","getprop","ro.dalvik.vm.native.bridge").strip())
    adb("shell","input","keyevent","82",check=False)
    adb("shell","wm","density","160",check=False);adb("shell","wm","size","412x800",check=False)
    adb("shell","svc","wifi","disable",check=False);adb("shell","svc","data","disable",check=False)
    step("Installing compiled candidate APK with exact model and debug signature")
    print(adb("install","-t",str(ROOT/("RusaAi-3.61-Uji.apk" if trial else "RusaAi-3.60-Core-pilot.apk")),timeout=300))
    pkg=adb("shell","dumpsys","package",pkgname,timeout=60)
    assert f"versionCode={expected_version} " in pkg and expected_name in pkg
    assert "primaryCpuAbi=arm64-v8a" in pkg or "arm64-v8a" in pkg
    step(f"APK INSTALL PASS versionCode {expected_version}, ARM64")
    print(adb("shell","am","start","-W","-n",component,timeout=180))
    r=wait(lambda:(lambda r:r if node(r,"Lewati","text") is not None or node(r,"Kotak tulis pesan") is not None else None)(root()),300,"onboarding/chat screen")
    shot("01-initial",r); skip=node(r,"Lewati","text")
    if skip is not None:tap(skip)
    r=wait(lambda:(lambda r:r if node(r,"Kotak tulis pesan") is not None else None)(root()),240,"main chat input")
    shot("02-chat",r);step("APK LAUNCH PASS; chat composer rendered")
    # Before any model is needed, exercise the actual arithmetic entry point.
    r=root();tap(node(r,"Kotak tulis pesan"))
    adb("shell","input","text","@hitung%s2+3*4",timeout=45)
    r=wait(lambda:(lambda r:r if node(r,"Kirim") is not None and "@hitung" in text(r) else None)(root()),30,"deterministic composer")
    tap(node(r,"Kirim"))
    r=wait(lambda:(lambda r:r if "Hasil kode deterministik: 14" in text(r) else None)(root()),60,"exact arithmetic")
    shot("02a-deterministic",r)
    step("DETERMINISTIC ARITHMETIC PASS: 14")
    # The complex local path is explicitly a no-model preparation sheet;
    # previous genuine holistic inference timed out twice at 120s.
    r=root();tap(node(r,"Kotak tulis pesan"))
    adb("shell","input","text","@holistik%spilih%scara%smembuat%sproyek%ssederhana.",timeout=45)
    r=wait(lambda:(lambda r:r if node(r,"Kirim") is not None and "@holistik" in text(r).casefold() else None)(root()),45,"holistic composer")
    tap(node(r,"Kirim"))
    # Require both original assertions on the visible screen. A long bubble
    # can extend under the keyboard; scroll like a real user if needed.
    def scaffold():
        r=root()
        if "Kerangka analisis lokal (tanpa model; belum diverifikasi)" in text(r) and "0/9" in text(r):
            return r
        if "@holistik" in text(r):
            adb("shell","input","swipe","210","380","210","166","400")
            step("Scrolled chat to inspect long reply")
        return None
    r=wait(scaffold,45,"actual local scaffold")
    shot("02b-holistic-scaffold",r)
    step("HOLISTIC LOCAL SCAFFOLD PASS: deterministic, no model; full mode via Flow/Colab")
    # Explicit opt-in. Neither the preview nor the engine performs networking.
    r=root();tap(node(r,"Kotak tulis pesan"))
    adb("shell","input","text","@adaptif",timeout=45)
    r=wait(lambda:(lambda r:r if node(r,"Kirim") is not None and "@adaptif" in text(r) else None)(root()),45,"adaptive composer")
    tap(node(r,"Kirim"))
    r=wait(lambda:(lambda r:r if node(r,"Aktifkan","text") is not None else None)(root()),45,"adaptive opt-in dialog")
    tap(node(r,"Aktifkan","text"))
    step("ADAPTIF OPT-IN PASS")
    # Separate genuine ordinary local inference: never count scaffold as model output.
    r=root();input_node=node(r,"Kotak tulis pesan");assert input_node is not None
    tap(input_node);adb("shell","input","text","Buat%scerita%ssatu%skalimat%stentang%srusa%sdi%shutan.",timeout=45)
    r=wait(lambda:(lambda r:r if node(r,"Kirim") is not None and "rusa" in text(r).casefold() else None)(root()),100,"ordinary model text input")
    tap(node(r,"Kirim"))
    step("Sent synthetic ordinary free-language prompt to local app, no Flow")
    def ready():
        output=adb("shell","run-as",pkgname,"ls","-l","files/qwen25-05b-q8.task",timeout=20,check=False)
        return "546660344" in output
    wait(ready,240,"model copied into private app files")
    step("On-device bundled model extracted, correct size 546660344")
    def answer():
        if not adb('shell','pidof',pkgname,timeout=15,check=False).strip():
            raise AssertionError('APK process died during native inference; crash log captured')
        r=root()
        txt=text(r)
        if "Dijawab di HP ini" in txt and "Draf AI (belum diverifikasi)" in txt and "Adaptif: Kreatif" in txt:
            return r
        if "Belum terjawab" in txt:
            (OUT/"model-failed-ui.txt").write_text(txt)
        return None
    r=wait(answer,180,"actual native model response (Dijawab di HP ini)")
    shot("03-inference",r)
    print("APP OUTPUT:\n"+text(r),flush=True)
    step("ACTUAL ORDINARY LOCAL INFERENCE PASS: non-empty model draft; separate from holistic scaffold")
    # The real completed local response exposes a one-shot preference feedback.
    r=wait(lambda:(lambda r:r if node(r,"Sesuaikan jawaban berikutnya","text") is not None else None)(root()),45,"adaptive feedback button")
    tap(node(r,"Sesuaikan jawaban berikutnya","text"))
    r=wait(lambda:(lambda r:r if node(r,"Lebih ringkas","text") is not None else None)(root()),45,"adaptive feedback dialog")
    tap(node(r,"Lebih ringkas","text"))
    r=wait(lambda:(lambda r:r if "Preferensi disimpan lokal" in text(r) else None)(root()),45,"feedback persisted")
    shot("03a-adaptive-feedback",r)
    # Disposable test account uses plain private preferences; verify exact bounded encoded state.
    xml=adb("shell","run-as",pkgname,"cat","shared_prefs/rusaai_dash.xml",timeout=30)
    prefs=ET.fromstring(xml)
    state=next((v.text for v in prefs if v.attrib.get("name")=="adaptif356"),None)
    assert state=="1|1|0|0|0|0|-1|0",repr(state)
    step("ADAPTIF FEEDBACK PASS: exact one bounded category vote in private preferences")
    # A second explicit prompt must get a fresh completion, not stale UI.
    r=root(); tap(node(r,"Kotak tulis pesan"))
    adb("shell","input","text","Jawab%sangka%ssaja:%sdua%sditambah%stiga.",timeout=45)
    r=wait(lambda:(lambda r:r if node(r,"Kirim") is not None and "ditambah" in text(r) else None)(root()),30,"second composer")
    tap(node(r,"Kirim"))
    step("Second turn submitted")
    def answer2():
        if not adb('shell','pidof',pkgname,timeout=15,check=False).strip():
            raise AssertionError("APK process died")
        rr=root(); tt=text(rr)
        if "Hasil kode deterministik: 5" in tt and "ditambah" in tt:
            return rr
        return None
    r=wait(answer2,180,"second deterministic calculation")
    shot("04-second-inference",r)
    second=text(r)
    print("SECOND APP OUTPUT:\n"+second,flush=True)
    step("SECOND DETERMINISTIC TURN PASS (exact 5)")
    (OUT/"result.txt").write_text("Candidate APK compiled, installed and launched; one actual adaptive local model draft plus one verified preference vote, holistic deterministic scaffold and two arithmetic turns; translated ARM64 on x86 with KVM, not physical device. Review content quality separately.")
    step("COMPLETE: ARM64 APK runtime smoke on translated emulator")
if __name__=="__main__":
    try:main()
    except Exception as e:
        step(str(e));fail_capture();sys.exit(1)
