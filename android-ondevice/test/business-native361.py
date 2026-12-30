"""Hermetic UI checks. Only disposable emulator, synthetic fields, no real platform signup."""
import importlib.util, pathlib, time, subprocess, os, sys, secrets, shlex
import xml.etree.ElementTree as ET
spec=importlib.util.spec_from_file_location("device",pathlib.Path(__file__).with_name("device-smoke.py"))
ui=importlib.util.module_from_spec(spec);spec.loader.exec_module(ui)
pkg="id.rusaai.ondevice.trial361"
component=pkg+"/id.rusaai.ondevice.MainActivity"
evidence=pathlib.Path("live-evidence")
def call(*args,check=True,binary=False):
    p=subprocess.run(["adb","-s","emulator-5554",*args],timeout=300,capture_output=True)
    if check and p.returncode:raise RuntimeError("ADB operation failed")
    return p.stdout if binary else p.stdout.decode("utf-8","replace").strip()
def shell(*args,**kwargs):return call("shell",*args,**kwargs)
def root():
    raw=call("exec-out","uiautomator","dump","/dev/tty")
    try:return ui.xml_root(raw)
    except Exception:
        dest="/data/local/tmp/qc361.xml"
        try:
            shell("uiautomator","dump",dest)
            return ui.xml_root(call("exec-out","cat",dest))
        finally:shell("rm","-f",dest,check=False)
def event(r,label):
    for a in ("content-desc","text"):
        for n in r.iter("node"):
            if n.get(a,"").casefold()!=label.casefold():continue
            try:x,y=ui.center(n)
            except ui.Failed:continue
            if 0<x<412 and 25<y<772:return n
def tap(n):
    x,y=ui.center(n);shell("input","tap",str(x),str(y))
def wait(find,label,limit=60):
    t=time.monotonic()
    while time.monotonic()-t<limit:
        try:
            r=root()
            if ui.has(r,"Pixel Launcher isn't responding") and event(r,"Close app") is not None:
                tap(event(r,"Close app"));continue
            if find(r):return r
        except (ui.Failed,subprocess.SubprocessError,ET.ParseError):pass
        time.sleep(.5)
    raise RuntimeError(label)
def see(text):
    return wait(lambda r:ui.has(r,text),"Missing "+text)
def seek(label):
    for direction in [1,-1]:
        last=None
        for _ in range(16):
            r=root()
            n=event(r,label)
            if n is not None:return n
            layout=tuple(n.get("bounds") for n in r.iter("node"))
            if last==layout:break
            last=layout
            a,b=("650","335") if direction==1 else ("335","650")
            shell("input","swipe","205",a,"205",b,"420")
    raise RuntimeError("Not visible: "+label)
def press(label):tap(seek(label))
def fill(label,value):
    press(label);time.sleep(.6)
    shell("input","text",shlex.quote(value.replace(" ","%s")))
    time.sleep(.5)
    if "mInputShown=true" in shell("dumpsys","input_method"):shell("input","keyevent","4")
    if label.startswith("Isian "):
        wait(lambda r:any(n.get("class")=="android.widget.EditText" and n.get("text")==value for n in r.iter("node")),"synthetic profile field was not entered: "+label,25)
def success(label):print("PASS:",label,flush=True)
def chat(cmd):
    r=wait(lambda r:event(r,"Lewati") is not None or event(r,"Kotak tulis pesan") is not None,"onboarding",160)
    if event(r,"Lewati") is not None:tap(event(r,"Lewati"))
    wait(lambda r:event(r,"Kotak tulis pesan") is not None,"chat")
    fill("Kotak tulis pesan",cmd);press("Kirim")
def secure():
    w,h,c,rows=ui.pixel_qc.rgb_pixels(call("exec-out","screencap","-p",binary=True))
    sample=[max(rows[y][x*c:x*c+3]) for y in range(h//5,4*h//5,6) for x in range(w//8,7*w//8,5)]
    ui.require(sample and sum(v<=5 for v in sample)/len(sample)>=.99,"secure surface not blanked")
def rawprefs():
    return shell("run-as",pkg,"cat","shared_prefs/rusaai_dash.xml",check=False)
def launch():shell("am","start","-W","-n",component)
def main():
    ui.require(os.getenv("GITHUB_ACTIONS")=="true","Only CI")
    call("wait-for-device")
    for _ in range(180):
        if shell("getprop","sys.boot_completed")=="1":break
        time.sleep(2)
    ui.require(shell("getprop","sys.boot_completed")=="1" and (shell("getprop","ro.boot.qemu")=="1" or shell("getprop","ro.kernel.qemu")=="1"),"No emulator")
    ui.require(not shell("pm","list","packages",pkg),"Not blank")
    shell("input","keyevent","82");shell("wm","density","160");shell("wm","size","412x800")
    shell("svc","wifi","disable");shell("svc","data","disable")
    ui.require("Success" in call("install","-t","RusaAi-3.61-Uji.apk"),"Install failed")
    installed=shell("dumpsys","package",pkg)
    ui.require("versionCode=76 " in installed and "3.61-core-trial" in installed and "primaryCpuAbi=arm64-v8a" in installed,"wrong binary")
    launch()
    if sys.argv[1]=="business":
        chat("@bisnis");see("Analisis bisnis");secure();success("business panel secure on Android 15")
        press("Coba contoh toko")
        r=see("Prioritas")
        for val in ["Rp2.200.000","Rp800.000","ROAS 2×","2,5×","30 pesanan","40 pesanan"]:
            ui.require(ui.has(r,val),"Missing metric "+val)
        success("contribution bridge, ad threshold, conversion and goal")
        for tab,val in [("BI","Kinerja bisnis"),("Marketing","ROAS 2"),("Sales","Target omzet")]:
            press("Fokus "+tab);see(val)
        success("BI, marketing and sales views")
        press("Kosongkan angka");see("Data dibersihkan")
        press("Analisis");see("Periksa data");success("empty input blocked")
        press("Coba contoh toko");see("Prioritas")
        shell("input","keyevent","3");time.sleep(2);launch()
        r=wait(lambda x:ui.has(x,"Data dibersihkan") or event(x,"Kotak tulis pesan") is not None or
                         ui.has(x,"Analisis bisnis") or ui.has(x,"Coba contoh toko"),"return to protected form")
        if event(r,"Kotak tulis pesan") is not None:
            chat("@bisnis");r=see("Analisis bisnis")
        ui.require(not ui.has(r,"Rp2.200.000") and not ui.has(r,"Contoh simulasi") and "7800000" not in rawprefs(),"data retained")
        # Check the actual sensitive fields in addition to the summary label.
        for label in ("Kini Omzet bersih","Kini Biaya variabel tanpa iklan","Lalu Omzet bersih"):
            field=seek(label)
            ui.require(field.get("text","") in ("","Kini","Lalu"),"cleared business field still contains a value")
        success("verified actual input values empty after resume")
        success("background clears inputs and report, no business sample in prefs")
        print("BUSINESS NATIVE PASS")
    elif sys.argv[1]=="registration":
        chat("@registrasi");see("Akses platform");see("39 panduan")
        (evidence/"platforms.png").write_bytes(call("exec-out","screencap","-p",binary=True))
        press("Google Ads  ›");see("Jangan mendaftar dulu");press("Situs resmi")
        see("Buka situs resmi?");see("https://ads.google.com/");press("Batal")
        see("Akses platform");success("review target then cancel; no external account used")
        press("Profil pendaftaran");see("Brankas wajib");secure();success("no plaintext fallback without vault")
        press("Buka brankas");see("Akun lokal & enkripsi")
        pw="Demo"+secrets.token_hex(10)
        fill("Nama akun (mis. nama Anda)","TokoQC")
        fill("Kata sandi baru (min. 8 karakter)",pw)
        fill("Ulangi kata sandi",pw)
        press("Buat akun lokal & enkripsi data")
        press("Saya paham, buat akun")
        see("Kode pemulihan Anda")
        # Ephemeral test identity only; do not capture, print or export its code.
        press("Sudah saya simpan di tempat aman");press("Selesai")
        press("Kembali ke pendaftaran");see("Informasi usaha")
        fill("Isian Nama usaha","BungaQC");fill("Isian Email usaha","bunga@example.org")
        success("both synthetic fields verified in actual EditText controls")
        press("Simpan terenkripsi")
        r=wait(lambda r:any(ui.has(r,v) for v in ("Profil terenkripsi tersimpan","Periksa nama, email","Penyimpanan belum terverifikasi")),"profile status",25)
        ui.require(ui.has(r,"Profil terenkripsi tersimpan"),"validation error" if ui.has(r,"Periksa nama, email") else "save not verified")
        data=rawprefs()
        ui.require(all(x not in data for x in (pw,"BungaQC","bunga@example.org")),"plaintext in prefs")
        ui.require(any(n.get("name")=="profil_pendaftaran361" and (n.text or "").startswith("v330:") for n in ET.fromstring(data)),"missing encrypted record")
        success("local synthetic vault and encrypted registration profile")
        press("Kembali ke platform");press("Google Ads  ›");press("Status")
        press("Perlu akses admin");press("Google Ads  ›")
        r=see("Hentikan pendaftaran")
        ui.require(event(r,"Situs resmi") is None and event(r,"Draf lokal") is None,"admin gate not closed")
        success("blocked admin path has no signup or launch")
        press("Status");press("Belum punya akun");press("Google Ads  ›");press("Draf lokal")
        r=see("Draf lokal · Google Ads")
        ui.require(seek("Isian Nama usaha").get("text")=="BungaQC" and seek("Isian Email usaha").get("text")=="bunga@example.org","missing draft")
        secure();success("explicit local draft loads; screenshot protected")
        press("Hapus profil lokal");press("Hapus")
        time.sleep(.8)
        ui.require(seek("Isian Nama usaha").get("text","") in ("Nama usaha",""),"field not cleared")
        ui.require("profil_pendaftaran361" not in rawprefs(),"deletion failed")
        success("profile deleted locally")
        print("REGISTRATION NATIVE PASS; offline only, no platform submission")
    else:raise ValueError("invalid suite")
if __name__=="__main__":main()
