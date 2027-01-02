#!/usr/bin/env python3
"""UI-only Android Flow integration using only loopback fixture and synthetic data."""
import argparse, hashlib, json, pathlib, subprocess, time, re, urllib.request
import importlib.util
import xml.etree.ElementTree as ET
spec=importlib.util.spec_from_file_location("smoke",pathlib.Path(__file__).with_name("device-smoke.py"))
smoke=importlib.util.module_from_spec(spec);spec.loader.exec_module(smoke)
require=smoke.require;node=smoke.node;has=smoke.has;center=smoke.center
def run(serial,port,out,vps=False):
    adb=["adb","-s",serial]
    def call(*args,timeout=25,binary=False):
        p=subprocess.run(adb+list(args),check=True,timeout=timeout,capture_output=True)
        return p.stdout if binary else p.stdout.decode("utf-8","replace")
    require(serial.startswith("emulator-"),"Only disposable emulator")
    require(call("shell","getprop","ro.boot.qemu").strip()=="1" or call("shell","getprop","ro.kernel.qemu").strip()=="1","Not an emulator")
    pkg=call("shell","dumpsys","package","id.rusaai.ondevice.bisnis.rc160i1")
    require("3.61-bisnis-rc9.1-ui-test" in pkg and "DEBUGGABLE" in pkg,"Wrong app")
    base=f"http://127.0.0.1:{port}"
    def fixture(path,body=None):
        req=urllib.request.Request(base+path,data=None if body is None else json.dumps(body).encode(),headers={"Content-Type":"application/json"})
        with urllib.request.urlopen(req,timeout=5) as r:return json.loads(r.read())
    for _ in range(20):
        try:fixture("/test/stats");break
        except Exception:time.sleep(.5)
    def stats():return fixture("/test/stats")
    def state(v):fixture("/test/state",{"state":v})
    out.mkdir(parents=True,exist_ok=True)
    def inspect():
        try:return smoke.xml_root(call("exec-out","uiautomator","dump","/dev/tty"))
        except smoke.Failed:
            path="/data/local/tmp/rusaai-flow-qc.xml"
            try:
                call("shell","uiautomator","dump",path)
                return smoke.xml_root(call("exec-out","cat",path))
            finally:call("shell","rm","-f",path)
    def wait(pred,label,seconds=35):
        end=time.monotonic()+seconds
        while time.monotonic()<end:
            try:
                r=inspect()
                if pred(r):return r
            except Exception:pass
            time.sleep(1)
        # evidence of first unexpected state; only synthetic emulator
        (out/"failure.png").write_bytes(call("exec-out","screencap","-p",binary=True))
        print("Fixture counters:",stats())
        (out/"flow-keystore-diagnostics.txt").write_text(call("shell","logcat","-d","-s","RusaAiFlow:W","*:S"))
        try:(out/"failure-hierarchy.xml").write_bytes(ET.tostring(inspect(),encoding="utf-8"))
        except (smoke.Failed,ET.ParseError,subprocess.SubprocessError):pass
        raise smoke.Failed(label)
    def tap(n):
        x,y=center(n);call("shell","input","tap",str(x),str(y))
    def find(label,by="text",scroll=False,seconds=35):
        if not scroll:return wait(lambda r:node(r,label,by)is not None,"Missing "+label,seconds)
        for _ in range(7):
            try:
                r=inspect();n=node(r,label,by)
                if n is not None:return r
            except Exception:pass
            call("shell","input","swipe","208","535","208","195","350")
            time.sleep(.25)
        return wait(lambda r:node(r,label,by)is not None,"Missing "+label,seconds)
    def press(label,by="text",scroll=False):
        r=find(label,by,scroll);tap(node(r,label,by))
    def shot(name):
        png=call("exec-out","screencap","-p",binary=True);require(png.startswith(b"\x89PNG"),"Bad image");(out/name).write_bytes(png)
    # Clear only disposable test app, never an actual device.
    call("shell","pm","clear","id.rusaai.ondevice.bisnis.rc160i1")
    call("shell","am","start","-n","id.rusaai.ondevice.bisnis.rc160i1/id.rusaai.ondevice.MainActivity")
    time.sleep(3)
    r=wait(lambda x:node(x,"Lewati","text") is not None or node(x,"Kotak tulis pesan") is not None,"Initial UI")
    if node(r,"Lewati","text") is not None:tap(node(r,"Lewati","text"))
    press("+ Lampiran/tindakan","content-desc")
    press("Sambungan Flow (opsional)")
    # No request just from opening unbound Flow.
    require(stats()["pair"]==0 and stats()["status"]==0 and stats()["chat"]==0,"Unexpected auto request")
    press("Detail",scroll=True)
    r=find("Alamat sambungan","content-desc",scroll=True);tap(node(r,"Alamat sambungan"))
    call("shell","input","keyevent","123")
    call("shell","input","keyevent",*(["67"]*100))
    call("shell","input","text",base)
    # Hide keyboard without leaving the panel.
    call("shell","input","keyevent","4")
    press("Simpan alamat",scroll=True)
    r=wait(lambda x:has(x,"Ganti alamat Flow?"),"Address confirmation missing")
    require(has(r,base),"Wrong destination preview")
    press("Simpan alamat")
    # Return scroll top for pairing.
    for _ in range(4):call("shell","input","swipe","208","205","208","535","300")
    press("Sambungkan",scroll=True)
    r=wait(lambda x:has(x,"VPS belum siap" if vps else "Kode untuk worker yang diizinkan"),"Pair UI not shown",60)
    if vps:require(not has(r,"Buka Colab") and not has(r,"347123"),"VPS should not expose code or notebook action")
    require(stats()["pair"]==1,"Pair not exactly once")
    shot("01-pairing.png")
    print("FLOW PASS: explicit address confirmation and one pairing (fixture)")
    # Simulate notebook becoming online via local fixture control, not real Colab.
    state("online")
    wait(lambda x:has(x,"Siap dipakai"),"Authenticated status did not go online",65)
    require(stats()["status"]>=1 and stats()["auth_errors"]==0 and stats()["health_auth"]==0,"Auth or health leak")
    if vps:
        wait(lambda x:has(x,"VPS siap · kiriman memerlukan persetujuan.") and not has(x,"Belum tersambung · pesan baru tidak dikirim online.") and not has(x,"Batalkan kode") and not has(x,"Pulihkan ikatan lama"),
             "VPS online status contradicts readiness or shows irrelevant actions")
    shot("02-online-fixture.png");print("FLOW PASS: pending token authenticated; health anonymous")
    # Send preview, reject first; then approve exact synthetic content.
    press("Kotak tulis pesan","content-desc")
    call("shell","input","text","QC_FLOW_347_SYNTHETIC")
    press("Kirim","content-desc")
    r=wait(lambda x:has(x,"Pratinjau kiriman") and has(x,base),"Destination preview missing")
    press("Tolak")
    require(stats()["chat"]==0,"Rejected chat was sent")
    press("Kirim","content-desc")
    r=wait(lambda x:has(x,"Pratinjau kiriman"),"Second preview missing")
    preview=next((n.get("text","") for n in r.iter("node") if "Yang dikirim persis:" in n.get("text","")),"")
    require("Yang dikirim persis:\n" in preview and "\n\nData berlabel Privat" in preview,"Exact payload preview not readable")
    expected=hashlib.sha256(preview.split("Yang dikirim persis:\n",1)[1].split("\n\nData berlabel Privat",1)[0].encode()).hexdigest()
    press("Setujui")
    wait(lambda x:has(x,"FLOW_FIXTURE_OK"),"Fixture answer missing",60)
    require(stats()["chat"]==1 and stats().get("last_sha")==expected,"Approved payload differed or chat was repeated")
    print("FLOW PASS: reject sends zero; approve sends once and receives reply")
    # Keep status online until the next POST returns 503; polling must
    # not race the intended request-failure test.
    fixture("/test/next-503",{})
    press("Kotak tulis pesan","content-desc")
    call("shell","input","text","QC_FLOW_347_SYNTHETIC")
    press("Kirim","content-desc")
    press("Setujui")
    wait(lambda x:has(x,"Belum terjawab") and has(x,"QC_FLOW_347_SYNTHETIC"),"Failure did not show/recover draft",60)
    require(stats()["chat"]==2,"Ambiguous POST was repeated")
    print("FLOW PASS: 503 no resend, draft recovery")
    # User pressing Send while already disconnected must preserve the draft
    # and not create another remote chat.
    press("Kirim","content-desc")
    time.sleep(2)
    require(stats()["chat"]==2,"Disconnected Send attempted remote chat")
    wait(lambda x:has(x,"QC_FLOW_347_SYNTHETIC") and has(x,"Belum tersambung"),"Offline draft not visible")
    print("FLOW PASS: offline Send blocked and draft preserved")
    # Return to local mode while preserving draft and no extra request.
    r=wait(lambda x:node(x,"Sambungan; ketuk kembali lokal") is not None,"Local switch missing")
    tap(node(r,"Sambungan; ketuk kembali lokal"))
    wait(lambda x:node(x,"Kekuatan jawaban lokal") is not None,"Local mode missing")
    require(stats()["chat"]==2,"Local switch triggered remote chat")
    print("FLOW PASS: return to local without sending")
    # Reopening triggers an authenticated, read-only status check. Wait
    # for that check rather than racing a tap against the busy guard.
    status_before_reopen=stats()["status"]
    press("+ Lampiran/tindakan","content-desc")
    if not vps:fixture("/test/hold-next-status",{})
    try:
        press("Sambungan Flow (opsional)")
        if not vps:
            end=time.monotonic()+8
            while time.monotonic()<end and not stats().get("status_held",False):
                time.sleep(.1)
            require(stats().get("status_held",False),"Status request did not enter the controlled hold")
            shot("03-pair-busy-initial.png")
            # No scrolling here: explicitly opening Flow from a scrolled
            # conversation must reveal its primary control by itself.
            def busy_control(r):
                if not stats().get("status_held",False):return False
                (out/"03-pair-busy-last.xml").write_bytes(ET.tostring(r,encoding="utf-8"))
                n=node(r,"Tunggu pemeriksaan sambungan selesai","content-desc")
                if n is None or n.get("enabled")!="false":return False
                a,b,c,d=smoke.bounds(n)
                return (d-b)>=48 and (c-a)>=48 and has(r,"Sambungkan HP ini")
            r=wait(busy_control,"Pair button did not visibly disable during an authenticated status request",35)
            n=node(r,"Tunggu pemeriksaan sambungan selesai","content-desc")
            shot("03-pair-busy-disabled.png")
            # Real touch on the disabled control must not pair or send.
            tap(n)
            time.sleep(.5)
            require(stats().get("status_held",False) and stats()["pair"]==1 and stats()["chat"]==2,
                    "Disabled pair tap caused a request or hold expired")
            print("FLOW PASS: pairing control disabled during real held status request")
    finally:
        if not vps:fixture("/test/release-status",{})
    # Actual v1.10 re-pair response does not repeat device_token.
    for _ in range(3):call("shell","input","swipe","208","205","208","535","300")
    if vps:
        wait(lambda x:has(x,"VPS belum siap"),"VPS sleeping status missing",45)
        press("Periksa lagi",scroll=True)
        require(stats()["pair"]==1,"VPS reconnect must not create another enrollment")
    else:
        def re_pair_ready(r):
            n=node(r,"Sambungkan","text")
            return (stats()["status"]>status_before_reopen and has(r,"Sambungkan HP ini")
                    and has(r,"Belum tersambung · pesan baru tidak dikirim online.")
                    and n is not None and n.get("enabled")=="true" and n.get("clickable")=="true")
        wait(re_pair_ready,"Authenticated sleeping status / enabled pair control missing",45)
        # Primary is already within reach after navigation. One deliberate
        # tap, never an automatic repeat of a pair POST.
        r=wait(re_pair_ready,"Pair control no longer ready",45)
        n=node(r,"Sambungkan","text")
        require(stats()["pair"]==1,"Unexpected pair before explicit re-pair")
        density=int(re.findall(r"(?:Physical|Override) density:\s*(\d+)",call("shell","wm","density"))[-1])
        smoke.touch(n,density,"Re-pair")
        shot("03-before-re-pair.png")
        (out/"03-before-re-pair.xml").write_bytes(ET.tostring(r,encoding="utf-8"))
        tap(n)
        wait(lambda x:has(x,"Kode untuk worker yang diizinkan"),"Re-pair without repeated token failed",60)
        require(stats()["pair"]==2,"Re-pair not exactly once")
    state("online")
    wait(lambda x:has(x,"Siap dipakai"),"Re-pair status did not return ONLINE",65)
    print("FLOW PASS: VPS automatic reconnect without new enrollment" if vps else "FLOW PASS: v1.10 re-pair with existing endpoint-bound token")
    # Explicit analysis gets the exact expanded wire preview; reject sends zero,
    # approve once, and generated label is not a factual verification.
    press("Kotak tulis pesan","content-desc")
    call("shell","input","keyevent","123");call("shell","input","keyevent",*(["67"]*100))
    call("shell","input","text","@analisis%sQC_FLOW_347_SYNTHETIC")
    press("Kirim","content-desc")
    r=wait(lambda x:has(x,"Pratinjau kiriman") and has(x,"[Analisis terstruktur 3.54]"),"Structured wire preview missing")
    preview=next((n.get("text","") for n in r.iter("node") if "Yang dikirim persis:" in n.get("text","")),"")
    expected=hashlib.sha256(preview.split("Yang dikirim persis:\n",1)[1].split("\n\nData berlabel Privat",1)[0].encode()).hexdigest()
    press("Tolak");require(stats()["chat"]==2,"Rejected analysis sent")
    press("Kirim","content-desc");press("Setujui")
    wait(lambda x:has(x,"Draf analisis terstruktur (belum diverifikasi)") and has(x,"KESIMPULAN: belum diverifikasi"),"Structured draft label missing",60)
    require(stats()["chat"]==3 and stats()["last_sha"]==expected,"Analysis payload differed or repeated")
    print("FLOW PASS: structured analysis exact preview and single approved send")
    press("Kotak tulis pesan","content-desc")
    call("shell","input","text","@holistik%sQC_FLOW_347_SYNTHETIC")
    press("Kirim","content-desc")
    r=wait(lambda x:has(x,"Pratinjau kiriman") and has(x,"[Analisis holistik 3.55]") and has(x,"HIPOTESIS:"),"Holistic wire preview missing")
    preview=next((n.get("text","") for n in r.iter("node") if "Yang dikirim persis:" in n.get("text","")),"")
    expected=hashlib.sha256(preview.split("Yang dikirim persis:\n",1)[1].split("\n\nData berlabel Privat",1)[0].encode()).hexdigest()
    press("Setujui")
    wait(lambda x:has(x,"Draf analisis holistik (belum diverifikasi)") and has(x,"HIPOTESIS: dugaan"),"Holistic draft label missing",60)
    require(stats()["chat"]==4 and stats()["last_sha"]==expected,"Holistic payload differed or repeated")
    print("FLOW PASS: holistic analysis exact wire + label; no automatic extra request")
    press("+ Lampiran/tindakan","content-desc")
    press("Putuskan Flow")
    press("Putuskan")
    wait(lambda x:node(x,"Kekuatan jawaban lokal") is not None,"Revoke failed to return local")
    time.sleep(1)
    before=stats()["status"]
    press("+ Lampiran/tindakan","content-desc");press("Sambungan Flow (opsional)")
    time.sleep(7)
    require(stats()["status"]==before,"Revoked token used after reopen")
    print("FLOW PASS: device credential revoke, no automatic status after reopening")
    print("VPS NATIVE SMOKE: 10/10 PASS (local synthetic server, not VM live)" if vps else "FLOW NATIVE SMOKE: 11/11 PASS (local synthetic server, not Colab live)")
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--serial",required=True);p.add_argument("--port",type=int,default=8765);p.add_argument("--out",type=pathlib.Path,required=True);p.add_argument("--vps",action="store_true");a=p.parse_args()
    try:run(a.serial,a.port,a.out,a.vps)
    except Exception as e:print("FLOW BLOCKED / FAIL:",e);raise
