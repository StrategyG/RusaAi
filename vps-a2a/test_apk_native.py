#!/usr/bin/env python3
"""Exact published APK -> native UI -> A2A gateway + three real loopback roles.
Only disposable Android emulator and synthetic tasks; no user device, no external endpoint.
"""
import argparse
import hashlib
import importlib.util
import json
import pathlib
import re
import secrets
import shlex
import subprocess
import tempfile
import threading
import time
import xml.etree.ElementTree as ET
import rusa_vps_a2a as server

ROOT=pathlib.Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location("smoke", ROOT/"android-ondevice/test/device-smoke.py")
smoke=importlib.util.module_from_spec(spec);spec.loader.exec_module(smoke)
node,has,center,require=smoke.node,smoke.has,smoke.center,smoke.require
PKG="id.rusaai.ondevice"
APK_SHA="5171ed9587ff338217f7ecce562bb96c435f84d54aaac651265b681866578e70"

def run(serial, apk, out, core=False, expected_sha=None, journal_notion=False):
    require(not journal_notion or core,"Journal/Notion test requires Core binary")
    markers=("QC A2A: 7/7 struktur","3/3 sitasi","belum peer review atau terbit") if journal_notion else ("Rp70000","Rp30000","QC: 2/2","belum dikerjakan")
    version=71 if core else 70
    version_name="3.57-ondevice-core" if core else "3.56-ondevice"
    expected_sha=expected_sha or APK_SHA
    require((not core and expected_sha==APK_SHA) or (core and re.fullmatch(r"[a-f0-9]{64}",expected_sha)),"A pinned Core SHA is required")
    adb=["adb","-s",serial]
    out.mkdir(parents=True,exist_ok=True)
    def call(*args,timeout=35,binary=False,check=True):
        p=subprocess.run(adb+list(args),capture_output=True,check=check,timeout=timeout)
        return p.stdout if binary else p.stdout.decode("utf-8","replace")
    def shot(name,r=None):
        (out/(name+".png")).write_bytes(call("exec-out","screencap","-p",binary=True))
        if r is not None:(out/(name+".xml")).write_bytes(ET.tostring(r,encoding="utf-8"))
    def inspect():
        try:return smoke.xml_root(call("exec-out","uiautomator","dump","/dev/tty",timeout=45))
        except (smoke.Failed,subprocess.SubprocessError):
            path="/data/local/tmp/rusaai-vps-a2a-native.xml"
            try:
                call("shell","uiautomator","dump",path,timeout=45)
                return smoke.xml_root(call("exec-out","cat",path))
            finally:call("shell","rm","-f",path,check=False)
    def tap(n):
        x,y=center(n);call("shell","input","tap",str(x),str(y))
    def wait(pred,label,seconds=60):
        end=time.monotonic()+seconds
        while time.monotonic()<end:
            try:
                r=inspect()
                if has(r,"Pixel Launcher isn't responding"):
                    n=node(r,"Close app","text")
                    if n is not None:tap(n);continue
                if pred(r):return r
            except (smoke.Failed,subprocess.SubprocessError,ET.ParseError):pass
            time.sleep(.5)
        raise smoke.Failed(label)
    def visible(r,label,by):
        n=node(r,label,by)
        if n is None:return None
        try:
            a,b,c,d=smoke.bounds(n)
            return n if 0<=(a+c)//2<412 and 25<=(b+d)//2<777 else None
        except smoke.Failed:return None
    def scroll_down():
        call("shell","input","swipe","205","680","205","220","350")
    def seek(label,by="text",scroll=False):
        if not scroll:return wait(lambda r:visible(r,label,by) is not None,"Missing "+label)
        for _ in range(35):
            r=inspect()
            if visible(r,label,by) is not None:return r
            scroll_down()
        raise smoke.Failed("Not visible while scrolling: "+label)
    def press(label,by="text",scroll=False):
        r=seek(label,by,scroll);tap(visible(r,label,by))
    def fill(label,value,hide=True,scroll=True,password=False):
        r=seek(label,"text",scroll);tap(visible(r,label,"text"))
        # Long synthetic text typed through real Android UI in bounded chunks:
        # emulator input delivery can drop events for a single long command.
        for i in range(0,len(value),80):
            chunk=value[i:i+80]
            call("shell","input","text",shlex.quote(chunk.replace(" ","%s")),timeout=90)
            time.sleep(.18)
        if not password:
            try:
                wait(lambda r:any(n.get("text","")==value for n in r.iter("node")),
                     "Exact synthetic field mismatch")
            except smoke.Failed:
                r=inspect()
                # Only the synthetic non-password input, never agent credentials.
                edits=[n.get("text","") for n in r.iter("node") if n.get("class","")=="android.widget.EditText"]
                print("Synthetic field expected length",len(value),"actual lengths",[len(x) for x in edits],flush=True)
                for actual in edits:
                    mismatch=next((i for i,(a,b) in enumerate(zip(value,actual)) if a!=b),min(len(value),len(actual)))
                    print("First differing index",mismatch,"expected",repr(value[max(0,mismatch-8):mismatch+12]),"actual",repr(actual[max(0,mismatch-8):mismatch+12]),flush=True)
                raise
        if hide:call("shell","input","keyevent","4")
    def main_chat():
        r=wait(lambda r:node(r,"Lewati","text") is not None or node(r,"Kotak tulis pesan") is not None,"Onboarding",180)
        skip=node(r,"Lewati","text")
        if skip is not None: tap(skip)
        wait(lambda r:node(r,"Kotak tulis pesan") is not None,"Chat UI",120)
    def open_agents():
        press("Buka Aktivitas","content-desc")
        press("Lainnya")
        if core:
            seek("Pengetahuan (RAG) — nonaktif",scroll=True)
            shot("core-rag-disabled")
        press("Alat bantu  ›",scroll=True)
        seek("Nama agent, mis. Agent riset saya",scroll=True)
    def read_result(shot_name):
        press("Buka Aktivitas","content-desc")
        press("Lainnya")
        press("Pusat hasil  ›",scroll=True)
        press("[Dilaksanakan] VPS QC  ›",scroll=True)
        r=wait(lambda r:all(has(r,x) for x in markers),
               "A2A artifact not displayed in APK")
        shot(shot_name,r)
        press("Tutup")
    def boot():
        end=time.monotonic()+600
        while time.monotonic()<end:
            if call("get-state",check=False,timeout=5).strip()=="device" and call("shell","getprop","sys.boot_completed",check=False,timeout=10).strip()=="1":return
            time.sleep(3)
        raise smoke.Failed("Disposable emulator boot timeout")
    boot()
    require(serial.startswith("emulator-") and (call("shell","getprop","ro.boot.qemu").strip()=="1" or call("shell","getprop","ro.kernel.qemu").strip()=="1"),"Not disposable emulator")
    require("arm64-v8a" in call("shell","getprop","ro.product.cpu.abilist"),"Native bridge unavailable")
    with apk.open("rb") as f:
        h=hashlib.file_digest(f,"sha256").hexdigest()
    require(h==expected_sha,"APK SHA differs from expected exact candidate")
    call("shell","input","keyevent","82",check=False)
    call("shell","wm","density","160");call("shell","wm","size","412x800")
    call("shell","cmd","uimode","night","no")
    call("shell","svc","wifi","disable",check=False);call("shell","svc","data","disable",check=False)
    print(call("install","-t",str(apk),timeout=300).strip(),flush=True)
    pkg=call("shell","dumpsys","package",PKG)
    require("versionCode="+str(version) in pkg and version_name in pkg and "-ui-test" not in pkg and "DEBUGGABLE" in pkg,"Wrong binary")
    require("primaryCpuAbi=arm64-v8a" in pkg,"Wrong installed ABI")
    if core:
        # Synthetic old cache only, in the new disposable emulator. Core must
        # leave it untouched and never reactivate RAG.
        call("shell","run-as",PKG,"mkdir","-p","files/rag337")
        call("shell","run-as",PKG,"sh","-c",shlex.quote("printf CORE_LEGACY_CACHE_SENTINEL > files/rag337/manifest-v6.json"))
        require(call("shell","run-as",PKG,"cat","files/rag337/manifest-v6.json").strip()=="CORE_LEGACY_CACHE_SENTINEL","Fixture old cache not staged")
    print("NATIVE 1 PASS: exact published APK installed; ARM64 translated emulator",flush=True)
    port=8791
    with tempfile.TemporaryDirectory() as tmp:
        db=str(pathlib.Path(tmp)/"tasks.db");key=secrets.token_urlsafe(32)
        def start():
            gw,roles=server.service(db,key,None,port=port,test=True,role_ports=(0,0,0))
            threading.Thread(target=gw.serve_forever,daemon=True).start()
            return gw,roles
        def stop(gw,roles):
            gw.shutdown();gw.server_close()
            for role in roles:role.shutdown();role.server_close()
            gw.coordinator.store.close()
        gw,roles=start()
        calls=[]
        gateway_calls=[]
        original_dispatch=server.Handler.dispatch
        def traced_dispatch(handler,method,params):
            if not getattr(handler.server,"role",None):gateway_calls.append(method)
            return original_dispatch(handler,method,params)
        server.Handler.dispatch=traced_dispatch
        for role in server.ROLE_NAMES:
            original=server.PROCEDURES[role]
            def spy(x,original=original,role=role):
                calls.append(role);return original(x)
            server.PROCEDURES[role]=spy
        try:
            base=gw.public_base
            call("reverse","tcp:"+str(port),"tcp:"+str(port))
            call("shell","am","start","-W","-n",PKG+"/.MainActivity",timeout=180)
            main_chat();shot("01-chat")
            print("NATIVE 2 PASS: launched published APK with real UI",flush=True)
            open_agents()
            fill("Nama agent, mis. Agent riset saya","VPS QC")
            fill("Alamat dasar agent, mis. https://agent.example",base)
            fill("Kunci (boleh kosong bila tidak diminta)",key,password=True)
            press("Simpan agent",scroll=True)
            press("Cek agent",scroll=True)
            # Card is fetched using actual stored bearer. Do not inject preferences.
            wait(lambda r:has(r,"tersambung") and has(r,"RusaAi VPS A2A Mandiri"),"Authenticated card not shown",75)
            shot("02-connected")
            print("NATIVE 3 PASS: real agent card + encrypted key entry from UI",flush=True)
            require(not gw.coordinator.store.list(),"Unexpected task on discovery")
            press("Kirim tugas",scroll=True)
            wait(lambda r:has(r,"Kirim tugas ke VPS QC"),"Task dialog missing")
            p={"nama":"QC","tujuan":"Uji","batas":100000,"langkah":[{"nama":"Desain","menit":60,"biaya":50000},{"nama":"Uji","menit":30,"biaya":20000}]}
            prompt=("@jurnal "+server.canonical(json.loads(pathlib.Path(__file__).with_name("journal_demo.json").read_text()))) if journal_notion else "@proyek "+server.canonical(p)
            fill("Tulis tugas untuk agent ini",prompt,scroll=False)
            press("Kirim ke antrean")
            wait(lambda r:has(r,"Belum ada yang dikirim"),"Did not queue default approval")
            require(not gw.coordinator.store.list(),"Task sent before approval")
            shot("03-queued")
            print("NATIVE 4 PASS: default queue sends zero tasks",flush=True)
            # Access actual user approval UI; no mutation of stored settings.
            press("Buka profil RusaAi","content-desc")
            press("Setujui",scroll=True)
            r=wait(lambda r:has(r,"Pratinjau kiriman") and has(r,base),"Preview missing")
            require(has(r,"@jurnal" if journal_notion else "@proyek"),"Missing approved payload")
            shot("04-preview",r)
            preview=next((n.get("text","") for n in r.iter("node") if "Yang dikirim persis:" in n.get("text","")),"")
            require("Yang dikirim persis:\n" in preview and "\n\nData berlabel Privat" in preview,"Preview not readable")
            payload=preview.split("Yang dikirim persis:\n",1)[1].split("\n\nData berlabel Privat",1)[0]
            require(payload==prompt,"Exact preview differs from synthetic input")
            expected=hashlib.sha256(payload.encode()).hexdigest()
            press("Tolak")
            require(not gw.coordinator.store.list(),"Rejected request sent")
            print("NATIVE 5 PASS: rejecting preview sends zero tasks",flush=True)
            press("Setujui",scroll=True)
            wait(lambda r:has(r,"Pratinjau kiriman"),"Second preview missing")
            press("Setujui")
            deadline=time.monotonic()+100
            while time.monotonic()<deadline:
                rows=gw.coordinator.store.list()
                if rows and rows[0]["state"]=="completed":break
                time.sleep(.5)
            require(len(rows)==1 and rows[0]["state"]=="completed","Real agent task did not complete")
            require(rows[0]["digest"]==expected,"Approved text digest mismatch")
            require(calls==list(server.ROLE_NAMES),"Wrong role execution order")
            require(all(x in rows[0]["artifact"] for x in markers),"Bad artifact")
            tid=rows[0]["id"]
            # App polls at 3s. Wait for persisted local result, read only test prefs.
            def selected_app_state():
                # Decode XML and JSON first: Android JSONObject may escape
                # '/' in 2/2, so searching the raw XML can falsely fail.
                raw=call("shell","run-as",PKG,"cat","shared_prefs/rusaai_dash.xml",check=False)
                try:
                    prefs=ET.fromstring(raw)
                    return {v.get("name"):json.loads(v.text or "[]")
                            for v in prefs if v.get("name") in ("pustaka","antrean_kerja","audit_kiriman")}
                except (ET.ParseError,ValueError):return {}
            def app_result():
                data=selected_app_state().get("pustaka",[])
                return any(all(x in item.get("isi","") for x in markers)
                           for item in data if isinstance(item,dict))
            end=time.monotonic()+75
            while time.monotonic()<end and not app_result():time.sleep(1)
            state=selected_app_state()
            (out/"app-result-state.json").write_text(json.dumps(state,indent=2,ensure_ascii=False))
            require(app_result(),"No decoded result returned to app storage")
            require(gateway_calls.count("SendMessage")==1 and "GetTask" in gateway_calls,"Polling or send count incorrect")
            print("NATIVE 6 PASS: exact preview approved once; three actual roles; artifact returned to APK",flush=True)
            read_result("07-result-detail")
            print("NATIVE 7 PASS: actual artifact opened in APK Pusat hasil",flush=True)
            stop(gw,roles);gw=None
            gw,roles=start()
            restored=gw.coordinator.store.get(tid)
            require(restored["state"]=="completed" and restored["digest"]==expected and len(gw.coordinator.store.list())==1,"VPS result lost after restart")
            # Force-stop only isolated test app, then reconnect with saved key.
            call("shell","am","force-stop",PKG)
            call("shell","am","start","-W","-n",PKG+"/.MainActivity",timeout=180)
            main_chat();open_agents()
            press("Cek agent",scroll=True)
            wait(lambda r:has(r,"tersambung") and has(r,"RusaAi VPS A2A Mandiri"),"Reconnect after restart failed",75)
            require(len(gw.coordinator.store.list())==1,"App restart duplicated task")
            read_result("08-recovered-result")
            print("NATIVE 8 PASS: server and app restart, saved credential and prior result; no task duplicate",flush=True)
            (out/"result.json").write_text(json.dumps({"apk_sha256":h,"version_code":version,"task_count":1,
               "role_order":calls,"gateway_calls":gateway_calls,"artifact":restored["artifact"],"state":restored["state"],"approved_payload_sha256":expected,
               "scope":"translated ARM64 emulator to real loopback HTTP A2A; no public TLS/VPN or physical phone"},indent=2))
            if core:
                require(call("shell","run-as",PKG,"cat","files/rag337/manifest-v6.json").strip()=="CORE_LEGACY_CACHE_SENTINEL","Old cache was modified or deleted")
                print("CORE NATIVE PASS: RAG visibly inactive, synthetic old cache untouched, agent workflow unchanged",flush=True)
            print("APK → VPS A2A NATIVE 8/8 PASS",flush=True)
            if journal_notion:
                # Separate official Notion connection challenge from completed A2A draft.
                (out/"journal-from-apk.md").write_text(restored["artifact"]+"\n")
                call("shell","svc","wifi","enable",check=False)
                call("shell","svc","data","enable",check=False)
                press("Buka Chat","content-desc")
                command="@mcp tambah Notion https://mcp.notion.com/mcp"
                def submit_mcp():
                    press("Kotak tulis pesan","content-desc")
                    call("shell","input","text",shlex.quote(command.replace(" ","%s")),timeout=90)
                    press("Kirim","content-desc")
                    return wait(lambda r:has(r,"Server: Notion") and has(r,"https://mcp.notion.com/mcp") and has(r,"Belum terpasang dan belum dihubungi") and any(n.get("text")=="Pasang" and n.get("enabled")=="true" for n in r.iter("node")) and any(n.get("text")=="Batal" and n.get("enabled")=="true" for n in r.iter("node")),"MCP installation consent missing")
                def chosen(label):
                    def candidate(root):
                        nodes=[n for n in root.iter("node") if n.get("text","").casefold()==label.casefold() and n.get("enabled","true")=="true"]
                        return nodes[-1] if nodes else None
                    r=wait(lambda r:candidate(r) is not None,"Missing enabled "+label)
                    tap(candidate(r))
                def mcp_state():
                    raw=call("shell","run-as",PKG,"cat","shared_prefs/rusaai_dash.xml",check=False)
                    prefs=ET.fromstring(raw)
                    v=next((v for v in prefs if v.get("name")=="mcp334_servers"),None)
                    return json.loads(v.text) if v is not None else []
                submit_mcp();shot("09-notion-consent")
                chosen("Batal")
                wait(lambda r:has(r,"tidak terpasang dan tidak dihubungi"),"MCP reject feedback missing")
                require(not mcp_state(),"MCP installed before approval")
                print("NOTION NATIVE 1 PASS: reject consent leaves registry empty",flush=True)
                submit_mcp();chosen("Pasang")
                r=wait(lambda r:has(r,"Belum terhubung") and (has(r,"HTTP 401") or has(r,"HTTP 403")),"Official Notion auth challenge not observed in APK",120)
                rows=mcp_state()
                require(len(rows)==1 and rows[0].get("url")=="https://mcp.notion.com/mcp" and not rows[0].get("tools"),"Unexpected enabled tools on unauthenticated Notion")
                shot("10-notion-auth-required",r)
                (out/"notion-registry.json").write_text(json.dumps([{"name":x.get("nama"),"url":x.get("url"),"status":x.get("status"),"tools":x.get("tools",[])} for x in rows],indent=2))
                print("NOTION NATIVE 2 PASS: endpoint registered via UI, live authentication required; no tools, no write",flush=True)
                print("JOURNAL A2A NATIVE 8/8 + NOTION AUTH GATE 2/2 PASS (Notion workspace not connected)",flush=True)
        except Exception:
            # Synthetic test only; never capture credential entry hierarchy.
            try:shot("failure",inspect() if gw and gw.coordinator.store.list() else None)
            except Exception:pass
            (out/"failure-state.json").write_text(json.dumps({"tasks":gw.coordinator.store.list() if gw else [],"roles":calls,"gateway_calls":gateway_calls},indent=2))
            raise
        finally:
            call("reverse","--remove","tcp:"+str(port),check=False)
            if gw is not None:stop(gw,roles)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--serial",required=True);p.add_argument("--apk",required=True,type=pathlib.Path)
    p.add_argument("--out",required=True,type=pathlib.Path)
    p.add_argument("--core",action="store_true")
    p.add_argument("--expected-sha")
    p.add_argument("--journal-notion",action="store_true")
    x=p.parse_args();run(x.serial,x.apk,x.out,x.core,x.expected_sha,x.journal_notion)
