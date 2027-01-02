"""Native app entry-point tests on disposable source-only emulator, offline."""
import argparse, importlib.util, pathlib, subprocess, time
spec=importlib.util.spec_from_file_location("smoke",pathlib.Path(__file__).with_name("device-smoke.py"))
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
node,has,center,require=m.node,m.has,m.center,m.require
def run(serial,out):
    adb=["adb","-s",serial]
    def call(*args,binary=False):
        r=subprocess.run(adb+list(args),check=True,timeout=45,capture_output=True)
        return r.stdout if binary else r.stdout.decode("utf-8","replace")
    require(serial.startswith("emulator-") and (call("shell","getprop","ro.boot.qemu").strip()=="1" or call("shell","getprop","ro.kernel.qemu").strip()=="1"),"Not a disposable emulator")
    require("3.61-bisnis-rc9.1-ui-test" in call("shell","dumpsys","package","id.rusaai.ondevice.bisnis.rc160i1"),"Wrong app")
    out.mkdir(parents=True,exist_ok=True)
    def inspect():
        try:return m.xml_root(call("exec-out","uiautomator","dump","/dev/tty"))
        except Exception:
            path="/data/local/tmp/rusaai-353.xml"
            try:
                call("shell","uiautomator","dump",path);return m.xml_root(call("exec-out","cat",path))
            finally:call("shell","rm","-f",path)
    def wait(pred,msg,seconds=40):
        deadline=time.monotonic()+seconds
        while time.monotonic()<deadline:
            try:
                r=inspect()
                if has(r,"Pixel Launcher isn't responding"):
                    n=node(r,"Close app","text")
                    if n is not None:tap(n);continue
                if pred(r):return r
            except Exception:pass
            time.sleep(.6)
        (out/"failure.png").write_bytes(call("exec-out","screencap","-p",binary=True));raise m.Failed(msg)
    def tap(n):
        x,y=center(n);call("shell","input","tap",str(x),str(y))
    call("shell","pm","clear","id.rusaai.ondevice.bisnis.rc160i1")
    call("shell","svc","wifi","disable");call("shell","svc","data","disable")
    call("shell","am","start","-W","-n","id.rusaai.ondevice.bisnis.rc160i1/id.rusaai.ondevice.MainActivity")
    r=wait(lambda r:node(r,"Lewati","text") is not None or node(r,"Kotak tulis pesan") is not None,"Initial UI",80)
    if node(r,"Lewati","text") is not None:tap(node(r,"Lewati","text"))
    def send(q,needle,shot):
        r=wait(lambda r:node(r,"Kotak tulis pesan") is not None,"composer")
        tap(node(r,"Kotak tulis pesan"))
        call("shell","input","text",q.replace(" ","%s"))
        call("shell","input","keyevent","4")
        r=wait(lambda r:node(r,"Kirim") is not None and has(r,q),"input "+q)
        tap(node(r,"Kirim"))
        r=wait(lambda r:has(r,needle),"missing deterministic output: "+needle)
        (out/shot).write_bytes(call("exec-out","screencap","-p",binary=True))
        require(not has(r,"sedang menjawab"),"Unexpected model generation")
    send("@hitung 0.1+0.2","Hasil kode deterministik: 0.3","01-arithmetic.png")
    print("NATIVE 353 PASS decimal exact via chat")
    send("@margin modal=50000 harga=100000 qty=2 diskon=10 pajak=11","Margin: 44.44%","02-margin.png")
    print("NATIVE 353 PASS margin exact via chat")
    send("@faq colab","Fact-card RusaAi 3.53","03-faq.png")
    print("NATIVE 353 PASS closed fact card")
    send("@faq tidakdikenal","Tidak ada fact-card","04-abstain.png")
    print("NATIVE 353 PASS unknown fact abstains")
    send("berapa margin toko saya","Tidak saya tebak atau kirim ke LLM","05-critical.png")
    print("NATIVE 353 PASS unstructured critical query withheld")
    send("@analisis hitung margin","Tidak saya tebak atau kirim ke LLM","06-analysis-critical.png")
    print("NATIVE 354 PASS critical analysis withheld")
    # Build the exact explicit multiline decision matrix via the native composer.
    import shlex
    r=wait(lambda r:node(r,"Kotak tulis pesan") is not None,"decision composer")
    tap(node(r,"Kotak tulis pesan"))
    lines=["@banding","tujuan=pilih","kriteria=cepat:3;privasi:5","opsi=HP|4,5|lulus|bukti user","opsi=Colab|5,2|lulus|bukti user"]
    for i,line in enumerate(lines):
        if i:call("shell","input","keyevent","66")
        call("shell","input","text",shlex.quote(line.replace(" ","%s")))
    call("shell","input","keyevent","4")
    r=wait(lambda r:node(r,"Kirim") is not None and has(r,lines[-1]),"multiline decision data")
    tap(node(r,"Kirim"))
    r=wait(lambda r:has(r,"HP: 37/40") and has(r,"Colab: 25/40") and has(r,"SELISIH PUNCAK: 12"),"exact decision matrix")
    (out/"07-decision.png").write_bytes(call("exec-out","screencap","-p",binary=True))
    print("NATIVE 354 PASS exact decision matrix and gap")
    send("@holistik hitung margin","Tidak saya tebak atau kirim ke LLM","08-holistic-critical.png")
    print("NATIVE 355 PASS critical holistic withheld")
    r=wait(lambda r:node(r,"Kotak tulis pesan") is not None,"pattern composer")
    tap(node(r,"Kotak tulis pesan"))
    lines=["@pola","interval=hari","seri=A|1,2,3,4,5,6,7,8","seri=B|8,7,6,5,4,3,2,1"]
    for i,line in enumerate(lines):
        if i:call("shell","input","keyevent","66")
        call("shell","input","text",shlex.quote(line.replace(" ","%s")))
    call("shell","input","keyevent","4")
    r=wait(lambda r:node(r,"Kirim") is not None and has(r,lines[-1]),"multiline pattern data")
    tap(node(r,"Kirim"))
    r=wait(lambda r:has(r,"A ↔ B: -1.0000") and has(r,"bukan kausalitas"),"pattern correlation")
    (out/"09-pattern.png").write_bytes(call("exec-out","screencap","-p",binary=True))
    print("NATIVE 355 PASS exact negative correlation and caveat")
    send("@holistik proyek","Kerangka analisis lokal (tanpa model; belum diverifikasi)","10-scaffold.png")
    print("NATIVE 355 PASS honest local holistic scaffold, no model")
    def dialog(q,title,needle):
        r=wait(lambda r:node(r,"Kotak tulis pesan") is not None,"adaptif composer")
        tap(node(r,"Kotak tulis pesan"))
        call("shell","input","text",q.replace(" ","%s"))
        call("shell","input","keyevent","4")
        r=wait(lambda r:node(r,"Kirim") is not None and has(r,q),"adaptif input")
        tap(node(r,"Kirim"));return wait(lambda r:has(r,title) and has(r,needle),"adaptif "+needle)
    r=dialog("@adaptif analisis proyek","Pratinjau adaptif","nonaktif atau privat")
    (out/"11-adaptif-default.png").write_bytes(call("exec-out","screencap","-p",binary=True))
    tap(node(r,"Tutup","text"))
    r=dialog("@adaptif","Personalisasi adaptif","Aktifkan")
    tap(node(r,"Aktifkan","text"))
    r=dialog("@adaptif analisis proyek","Pratinjau adaptif","Adaptif: Analisis")
    require(has(r,"tidak dikirim otomatis"),"Missing manual route caveat")
    (out/"12-adaptif-active.png").write_bytes(call("exec-out","screencap","-p",binary=True))
    tap(node(r,"Tutup","text"))
    # Fresh process must load the same bounded preference state, not raw text.
    call("shell","am","force-stop","id.rusaai.ondevice.bisnis.rc160i1")
    call("shell","am","start","-W","-n","id.rusaai.ondevice.bisnis.rc160i1/id.rusaai.ondevice.MainActivity")
    r=dialog("@adaptif","Personalisasi adaptif","Nonaktifkan & hapus")
    tap(node(r,"Nonaktifkan & hapus","text"))
    r=dialog("@adaptif analisis proyek","Pratinjau adaptif","nonaktif atau privat")
    (out/"13-adaptif-deleted.png").write_bytes(call("exec-out","screencap","-p",binary=True))
    tap(node(r,"Tutup","text"))
    print("NATIVE 356 PASS default-off, explicit opt-in, preview, restart persistence, disable")
    # Fresh source-only app may have no files/ directory at all. Verify
    # run-as succeeds, then check the file's existence rather than ls folder.
    require(call("shell","run-as","id.rusaai.ondevice.bisnis.rc160i1","pwd").strip().endswith("/id.rusaai.ondevice.bisnis.rc160i1"),"run-as failed")
    exists=subprocess.run(adb+["shell","run-as","id.rusaai.ondevice.bisnis.rc160i1","test","-e","files/qwen25-05b-q8.task"],capture_output=True,timeout=15)
    require(exists.returncode==1 and not exists.stderr.strip(),"Model file present or run-as error")
    print("NATIVE 353 PASS model file absent")
    print("DETERMINISTIC & ADAPTIF NATIVE 12/12 PASS")
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--serial",required=True);p.add_argument("--out",required=True,type=pathlib.Path);a=p.parse_args();run(a.serial,a.out)
