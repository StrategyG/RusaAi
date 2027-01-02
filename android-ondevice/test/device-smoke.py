#!/usr/bin/env python3
"""Non-destructive UI smoke checks on a dedicated, empty Android test device.

No installation, uninstall, clear-data, account, or network operations.
Requires an explicitly selected serial and separate test profile with the 3.47 pilot.
No message is sent. Captures only the ordinary (non-temporary) screens.
"""
import argparse, pathlib, re, subprocess, time, xml.etree.ElementTree as ET
import importlib.util
_spec=importlib.util.spec_from_file_location("pixel_qc",pathlib.Path(__file__).with_name("png-icon-qc.py"))
pixel_qc=importlib.util.module_from_spec(_spec);_spec.loader.exec_module(pixel_qc)

class Failed(RuntimeError): pass

def require(condition, message):
    if not condition: raise Failed(message)

def xml_root(raw):
    i=raw.find("<?xml")
    if i<0: i=raw.find("<hierarchy")
    j=raw.rfind("</hierarchy>")
    require(i>=0 and j>=i,"UI hierarchy not returned")
    return ET.fromstring(raw[i:j+len("</hierarchy>")])

def node(root, label, by="content-desc"):
    return next((n for n in root.iter("node")
                 if n.get(by,"").casefold()==label.casefold()),None)

def bounds(n):
    require(n is not None,"UI control not found")
    m=re.fullmatch(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]",n.get("bounds",""))
    require(m is not None,"Invalid control bounds")
    a,b,c,d=map(int,m.groups())
    require(c>a and d>b,"Control is not visible")
    return a,b,c,d

def center(n):
    a,b,c,d=bounds(n)
    return (a+c)//2,(b+d)//2

def touch(n,density,label):
    a,b,c,d=bounds(n)
    w,h=(c-a)*160/density,(d-b)*160/density
    require(w>=47.5 and h>=47.5,label+f" touch target below 48dp: {w:.1f}×{h:.1f}dp")
    print(f"TOUCH: {label}: {w:.1f}×{h:.1f}dp")
    require(n.get("clickable")=="true",label+" is not clickable")

def has(root, text):
    return any(text.casefold() in n.get("text","").casefold() for n in root.iter("node"))

def self_test():
    root=xml_root('junk<?xml version="1.0"?><hierarchy><node text="Percakapan baru" content-desc="Chat sementara" bounds="[10,20][58,68]"/><node text="Sementara · tidak disimpan" /></hierarchy>trailer')
    assert node(root,"Chat sementara") is not None
    assert center(node(root,"Chat sementara"))==(34,44)
    assert has(root,"sementara · tidak disimpan")
    assert not has(root,"SECRET")
    try: center(None)
    except Failed: pass
    else: raise AssertionError("Missing control accepted")
    target=xml_root('<hierarchy><node content-desc="Tap" bounds="[0,0][48,48]" clickable="true"/></hierarchy>')
    touch(node(target,"Tap"),160,"Tap")
    for den in (320,):
        try: touch(node(target,"Tap"),den,"Tap")
        except Failed: pass
        else: raise AssertionError("Small target accepted")
    print("UI PARSER: 7/7 PASS (fixtures, not a device test)")

def run(serial, out, ui_emulator=False, feature_smoke=False):
    adb=["adb","-s",serial]
    def call(*args, timeout=20, binary=False):
        p=subprocess.run(adb+list(args),check=True,timeout=timeout,capture_output=True)
        return p.stdout if binary else p.stdout.decode("utf-8","replace")
    require(call("get-state").strip()=="device","ADB device is not ready or authorized")
    pkg=call("shell","dumpsys","package","id.rusaai.ondevice.bisnis.rc160i1")
    require(re.search(r"\bversionCode=85\b",pkg) is not None,"Pilot versionCode 85 not installed")
    require("DEBUGGABLE" in pkg,"Refusing a non-debug installation")
    abi=call("shell","getprop","ro.product.cpu.abilist").strip()
    if ui_emulator:
        require("x86_64" in abi and (call("shell","getprop","ro.boot.qemu").strip()=="1"
            or call("shell","getprop","ro.kernel.qemu").strip()=="1"),"UI-only test requires emulator x86_64")
        require("3.61-bisnis-rc9.1-ui-test" in pkg,"Refusing non-UI-only build")
    else:
        require("arm64-v8a" in abi and "-ui-test" not in pkg,"Production candidate requires ARM64")
    density_out=call("shell","wm","density")
    values=re.findall(r"(?:Physical|Override) density:\s*(\d+)",density_out)
    require(bool(values),"Display density unavailable")
    density=int(values[-1])
    print("Screen configuration (read-only):",call("shell","wm","size").strip(),";",density_out.strip())
    root=None
    def inspect():
        # /dev/tty outputs hierarchy without leaving chat data on shared storage.
        raw=call("exec-out","uiautomator","dump","/dev/tty",timeout=25)
        try:return xml_root(raw)
        except Failed:
            if not ui_emulator: raise
            # Safe only on explicitly isolated disposable emulator.
            path="/data/local/tmp/rusaai-ui-qc.xml"
            try:
                call("shell","uiautomator","dump",path,timeout=25)
                return xml_root(call("exec-out","cat",path))
            finally:call("shell","rm","-f",path)
    def wait_for(predicate,message,seconds=20):
        end=time.monotonic()+seconds
        while time.monotonic()<end:
            try:
                r=inspect()
                if predicate(r):return r
            except (Failed,ET.ParseError,subprocess.SubprocessError):pass
            time.sleep(1)
        raise Failed(message)
    def tap(n):
        x,y=center(n);call("shell","input","tap",str(x),str(y))
    def screenshot(name):
        data=call("exec-out","screencap","-p",binary=True)
        require(data.startswith(b"\x89PNG"),"screenshot is not PNG")
        (out/name).write_bytes(data)
        return data
    out.mkdir(parents=True,exist_ok=True)
    call("shell","am","start","-n","id.rusaai.ondevice.bisnis.rc160i1/id.rusaai.ondevice.MainActivity")
    if ui_emulator:
        # The fresh install wizard must not obstruct normal chat.
        time.sleep(2.5)
        root=wait_for(lambda r:node(r,"Lewati",by="text") is not None or node(r,"Kotak tulis pesan") is not None,
            "Neither first-run wizard nor chat appeared",seconds=60)
        skip=node(root,"Lewati",by="text")
        if skip is not None:tap(skip)
    root=wait_for(lambda r:has(r,"Percakapan baru") and node(r,"Kotak tulis pesan") is not None,
                  "Open empty pilot Chat and dismiss optional wizard; do not run on personal data.")
    require(not has(root,"Colab belum tersambung"),"Technical header still visible in Chat")
    require(node(root,"Buka Sesuaikan RusaAi") is not None,"Settings shortcut missing")
    require(node(root,"Riwayat percakapan") is not None,"History shortcut missing")
    if ui_emulator:
        # Capture only the ordinary empty UI even when a subsequent check fails.
        screenshot("00-before-touch-checks.png")
        (out/"ordinary-chat-hierarchy.xml").write_bytes(ET.tostring(root,encoding="utf-8"))
    controls=["Buka Sesuaikan RusaAi","Percakapan baru","Riwayat percakapan","Chat sementara",
              "+ Lampiran/tindakan","Kekuatan jawaban lokal",
              "Suara: tekan untuk bicara","Buka Colab gratis (login dan Run manual)","Buka Beranda","Buka Chat","Buka Ingatan","Buka Aktivitas"]
    for label in controls: touch(node(root,label),density,label)
    send=node(root,"Kirim")
    require(send is not None and send.get("enabled")=="false","Empty composer Send should be disabled")
    a,b,c,d=bounds(send)
    require((c-a)*160/density>=47.5 and (d-b)*160/density>=47.5,"Send target below 48dp")
    require(node(root,"Buka Chat").get("selected")=="true","Chat navigation selected state missing")
    # The composer has exactly one row; advanced choices are now one menu away.
    same_row=[node(root,k) for k in ("+ Lampiran/tindakan","Kotak tulis pesan","Suara: tekan untuk bicara","Kirim")]
    ys=[center(n)[1] for n in same_row];xs=[center(n)[0] for n in same_row]
    require(max(ys)-min(ys)<=4*density/160 and xs==sorted(xs),"Composer controls not one horizontal row")
    require(node(root,"@ Konteks: pilih bantuan khusus") is None,"Legacy second-row context shortcut still shown")
    require(center(node(root,"Kekuatan jawaban lokal"))[1]<min(ys) and center(node(root,"Buka Colab gratis (login dan Run manual)"))[1]<min(ys),"Advanced controls did not move above composer")
    shot=screenshot("01-chat-awal.png")
    tap(node(root,"+ Lampiran/tindakan"))
    rr=wait_for(lambda r:node(r,"Bantuan khusus (@)",by="text") is not None,"Context action missing from plus menu")
    tap(node(rr,"Bantuan khusus (@)",by="text"))
    wait_for(lambda r:has(r,"Pilih bantuan khusus") and has(r,"Holistik"),"Advanced help picker missing")
    call("shell","input","keyevent","4")
    root=wait_for(lambda r:node(r,"Kotak tulis pesan") is not None,"Context picker back did not return to composer")
    print("PREMIUM PASS: one-row composer, direct mode and Colab, context picker reachable")

    mic=node(root,"Suara: tekan untuk bicara")
    if ui_emulator:
        # A named and clickable view is insufficient if no icon is drawn.
        ink,pixels=pixel_qc.icon_ink(shot,bounds(mic))
        require(ink>=max(8,pixels*.025),f"Microphone icon invisible: {ink}/{pixels} contrasting pixels")
        print(f"PASS: microphone visible ({ink}/{pixels} contrasting pixels)")
    print("PASS: empty Chat, compact header, named controls, touch bounds, selected nav, empty Send")
    tap(node(root,"Chat sementara"))
    root=wait_for(lambda r:has(r,"Sementara · tidak disimpan"),"Temporary mode indicator missing")
    colab=node(root,"Buka Colab gratis (login dan Run manual)")
    require(colab is not None and colab.get("enabled")=="false","Temporary chat must block external Colab launch")
    # ASCII synthetic input, not a message; never press Send.
    tap(node(root,"Kotak tulis pesan"))
    marker="RUSA_QA_345_EPHEMERAL"
    call("shell","input","text",marker)
    wait_for(lambda r:has(r,marker),"Synthetic temporary draft not entered")
    call("shell","input","keyevent","4")  # hide keyboard; temporary mode may ask to close
    root=wait_for(lambda r:node(r,"Tutup chat sementara") is not None or node(r,"Tutup",by="text") is not None,
                  "Temporary close control missing")
    if node(root,"Tutup",by="text") is None:
        tap(node(root,"Tutup chat sementara"))
        root=wait_for(lambda r:node(r,"Tutup",by="text") is not None,"Temporary confirmation not shown")
    tap(node(root,"Tutup",by="text"))
    root=wait_for(lambda r:not has(r,marker) and not has(r,"Sementara · tidak disimpan"),"Temporary draft persisted")
    require(not has(root,marker),"Temporary marker visible outside temporary mode")
    print("PASS: temporary draft removed on exit; no send")
    tap(node(root,"Buka Sesuaikan RusaAi"))
    root=wait_for(lambda r:has(r,"Sesuaikan") and has(r,"Profil kebutuhan"),"Settings screen not reachable")
    require(not has(root,marker),"Temporary marker leaked into settings")
    require(any("Profil aktif" in n.get("text","") or "Profil aktif" in n.get("content-desc","") for n in root.iter("node")),
            "Simplified settings profile row missing")
    screenshot("02-sesuaikan.png")
    print("PASS: settings reachable; screenshots saved")
    call("shell","input","keyevent","4")
    root=wait_for(lambda r:node(r,"Kotak tulis pesan") is not None,"Settings back did not return to Chat")
    tap(node(root,"Riwayat percakapan"))
    root=wait_for(lambda r:has(r,"Riwayat percakapan") and has(r,"Cari riwayat lama"),"History not reachable")
    screenshot("03-riwayat.png")
    call("shell","input","keyevent","4")
    wait_for(lambda r:node(r,"Kotak tulis pesan") is not None,"History back did not return to Chat")
    print("PASS: back navigation settings and history")
    print("DEVICE UI SMOKE PASS (subset only; not model, signing, privacy-at-rest, or production certification)")
    if feature_smoke:
        require(ui_emulator,"Feature mutation test allowed only on disposable emulator")
        def wait(label,by="content-desc",seconds=25):
            return wait_for(lambda r:node(r,label,by) is not None,"Missing feature control: "+label,seconds)
        def press(label,by="content-desc"):
            rr=wait(label,by);tap(node(rr,label,by))
        def approval_or(label,by="text"):
            rr=wait_for(lambda x:node(x,"Ya, lanjut",by="text") is not None or node(x,label,by) is not None,
                        "Neither approval nor result: "+label,seconds=30)
            yes=node(rr,"Ya, lanjut",by="text")
            if yes is not None:tap(yes)
            return wait(label,by)
        # Summary is read-only, no model, and initially has no messages.
        press("Judul chat, buka ringkasan percakapan")
        rr=wait_for(lambda r:has(r,"Belum ada pesan dalam percakapan ini."),"Empty summary not shown")
        press("Tutup","text")
        print("FEATURE PASS: local empty summary, no model")
        # Explicit local command creates a synthetic item, not a model job.
        marker="QC_TINDAK_346"
        press("Kotak tulis pesan")
        call("shell","input","text","tindak%slanjut:%s"+marker)
        press("Kirim")
        rr=wait_for(lambda r:node(r,"Ya, lanjut",by="text") is not None or has(r,"Tindak lanjut tersimpan di HP"),
                    "Explicit command did not show approval/result",seconds=30)
        yes=node(rr,"Ya, lanjut",by="text")
        if yes is not None:tap(yes)
        wait_for(lambda r:has(r,"Tindak lanjut tersimpan di HP"),"Create not verified")
        print("FEATURE PASS: explicit command persisted (no model)")
        # Hide keyboard then open task list via Activity.
        call("shell","input","keyevent","4")
        rr=wait_for(lambda r:node(r,"Buka Aktivitas") is not None,"Activity missing after create")
        tap(node(rr,"Buka Aktivitas"))
        press("Buka Tindak lanjut saya")
        rr=wait_for(lambda r:has(r,marker) and node(r,"Tandai selesai",by="text") is not None,"Created task not in list")
        screenshot("04-tindak-lanjut.png")
        tap(node(rr,"Tandai selesai",by="text"))
        approval_or("Buka kembali")
        print("FEATURE PASS: task completed in UI")
        call("shell","am","force-stop","id.rusaai.ondevice.bisnis.rc160i1")
        call("shell","am","start","-n","id.rusaai.ondevice.bisnis.rc160i1/id.rusaai.ondevice.MainActivity")
        press("Buka Aktivitas")
        press("Buka Tindak lanjut saya")
        rr=wait_for(lambda r:has(r,marker) and node(r,"Buka kembali",by="text") is not None,"Completed task lost after process restart")
        print("FEATURE PASS: completed task persisted after process restart")
        tap(node(rr,"Buka kembali",by="text"))
        rr=approval_or("Tandai selesai")
        tap(node(rr,"Tandai tertahan",by="text"))
        approval_or("Buka kembali")
        print("FEATURE PASS: reopen and blocked status")
        # Never delete a task without a confirmation; explicitly cancel first.
        press("Hapus tindak lanjut","text")
        rr=wait_for(lambda r:has(r,"Hapus tindak lanjut?") and node(r,"Batal",by="text") is not None,"Delete confirmation missing")
        tap(node(rr,"Batal",by="text"))
        rr=wait_for(lambda r:has(r,marker) and node(r,"Hapus tindak lanjut",by="text") is not None,"Cancel unexpectedly removed task")
        tap(node(rr,"Hapus tindak lanjut",by="text"))
        press("Hapus","text")
        wait_for(lambda r:has(r,"Belum ada tindak lanjut") and not has(r,marker),"Delete was not verified")
        print("FEATURE PASS: delete cancel and explicit confirmed delete")
        # Revisit original chat, summary and quote-to-draft.
        press("Buka Chat")
        rr=wait_for(lambda r:node(r,"Judul chat, buka ringkasan percakapan") is not None,"Chat not reopened")
        press("Judul chat, buka ringkasan percakapan")
        rr=wait_for(lambda r:has(r,"Cuplikan terbaru") and has(r,marker),"Summary did not use active conversation")
        press("Tutup","text")
        rr=wait_for(lambda r:node(r,"Tindakan pesan") is not None,"Message actions missing")
        tap(node(rr,"Tindakan pesan"))
        press("Balas pesan ini","text")
        wait_for(lambda r:has(r,"Balas pesan"),"Quote not inserted into draft")
        print("FEATURE PASS: summary using active messages and quote without send")
        print("FEATURE SMOKE 7/7 PASS (disposable emulator, synthetic local data)")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--self-test",action="store_true")
    p.add_argument("--serial")
    p.add_argument("--feature-smoke",action="store_true")
    p.add_argument("--ui-emulator",action="store_true",help="Only isolated x86_64 UI debug emulator; not ARM production evidence")
    p.add_argument("--isolated-test-device",action="store_true")
    p.add_argument("--out",type=pathlib.Path,default=pathlib.Path("rusaai-device-evidence"))
    a=p.parse_args()
    if a.self_test:self_test()
    else:
        require(a.isolated_test_device and a.serial,"Explicit serial and --isolated-test-device required")
        try:run(a.serial,a.out,a.ui_emulator,a.feature_smoke)
        except (Failed,subprocess.SubprocessError,ET.ParseError) as e:
            print("BLOCKED / FAIL:",e);raise SystemExit(1)
