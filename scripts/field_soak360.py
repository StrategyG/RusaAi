#!/usr/bin/env python3
"""2h CPU-only A2A service endurance on operator's Linux target, isolated loopback.
--smoke runs a short live fixture and is NEVER field evidence. No external accounts.
"""
import argparse, hashlib, importlib.util, json, os, pathlib, platform, re, secrets, statistics, sys, tempfile, threading, time, urllib.error, urllib.request
ROOT=pathlib.Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location("rusa_a2a",ROOT/"vps-a2a/rusa_vps_a2a.py")
a=importlib.util.module_from_spec(spec);spec.loader.exec_module(a)
def require(ok,msg):
    if not ok:raise RuntimeError(msg)
def host():
    require(sys.platform=="linux","Linux native host required")
    cpu=pathlib.Path("/proc/cpuinfo").read_text()
    model=re.search(r"^model name\s*:\s*(.*)$",cpu,re.M)
    mem=re.search(r"^MemTotal:\s*(\d+)",pathlib.Path("/proc/meminfo").read_text(),re.M)
    require(model and mem,"host facts not readable")
    vm=bool(re.search(r"^flags\s*:.*\bhypervisor\b",cpu,re.M))
    dmi=pathlib.Path("/sys/class/dmi/id/product_name")
    try:vm=vm or bool(re.search(r"virtual|kvm|vmware|qemu|hyper-v|bochs",dmi.read_text(),re.I))
    except OSError:pass
    return {"cpu_model":model.group(1),"memory_mib":int(mem.group(1))//1024,"arch":platform.machine(),"virtualization_flag":vm}
def baseline_ok(h):
    return (h["arch"] in ("x86_64","AMD64") and re.search(r"\bi5-6\d{3}[A-Za-z]*\b",h["cpu_model"],re.I)
            and 6000<=h["memory_mib"]<=9500 and not h["virtualization_flag"])
def rss():
    m=re.search(r"^VmRSS:\s*(\d+)",pathlib.Path("/proc/self/status").read_text(),re.M)
    return int(m.group(1)) if m else None
def p95(x):
    return sorted(x)[max(0,(len(x)*95+99)//100-1)] if x else None
def spawn(db,key):
    gw,roles=a.service(db,key,None,port=0,test=True,role_ports=(0,0,0))
    threading.Thread(target=gw.serve_forever,daemon=True).start()
    return gw,roles
def stop(gw,roles):
    gw.shutdown();gw.server_close()
    for x in roles:x.shutdown();x.server_close()
    gw.coordinator.store.close()
def status(base,key,path,body=None):
    req=urllib.request.Request(base+path,data=None if body is None else a.canonical(body).encode(),
        headers={"Authorization":"Bearer "+key,"A2A-Version":"1.0","Content-Type":"application/json"})
    try:
        with a.OPENER.open(req,timeout=5) as r:return r.status,json.loads(r.read())
    except urllib.error.HTTPError as e:return e.code,json.loads(e.read())
def task(gw,key,seq):
    prompt="@proyek "+a.canonical({"nama":"Field "+str(seq),"tujuan":"Synthetic planning only","batas":100000,
        "langkah":[{"nama":"Desain","menit":60,"biaya":50000},{"nama":"QC","menit":30,"biaya":20000}]})
    mid=a.ident();body=a.message_body(prompt,mid);url=gw.public_base+"/a2a"
    begin=time.monotonic();row=a.rpc_call(url,key,"SendMessage",body)["task"];tid=row["id"]
    deadline=time.monotonic()+20
    while time.monotonic()<deadline:
        r=a.rpc_call(url,key,"GetTask",{"id":tid})["task"]
        state=r["status"]["state"]
        if state=="TASK_STATE_COMPLETED":break
        require(state in ("TASK_STATE_SUBMITTED","TASK_STATE_WORKING"),"unexpected task state "+state)
        time.sleep(.1)
    else:raise RuntimeError("role timeout")
    artifact=r["artifacts"][0]["parts"][0]["text"]
    require("Rp70000" in artifact and "QC: 2/2" in artifact,"artifact verifier mismatch")
    retry=a.rpc_call(url,key,"SendMessage",body)["task"]
    require(retry["id"]==tid,"duplicate on retry")
    return tid,body,int((time.monotonic()-begin)*1000)
def main(a0):
    require(not a0.out.exists(),"output exists")
    h=host();report={"mode":"SMOKE_NOT_FIELD_EVIDENCE" if a0.smoke else "DECLARED_TARGET_FIELD_REVIEW_REQUIRED","host":h,
        "scope":"actual local A2A deterministic service only; no LLM/cloud/marketplace publication","cycles":0,"errors":0}
    begin=time.monotonic();cpu=time.process_time();lat=[];peak=rss() or 0
    try:
        if not a0.smoke:require(a0.target_confirmed and baseline_ok(h),"target i5 gen6/8GB native Linux not verified")
        duration=6 if a0.smoke else 7200
        interval=.4 if a0.smoke else 10.0
        with tempfile.TemporaryDirectory(prefix="rusa-field-") as d:
            db=str(pathlib.Path(d)/"tasks.db");key=secrets.token_urlsafe(32)
            gw,roles=spawn(db,key);restarted=False
            try:
                require(status(gw.public_base,key,"/readyz")== (200,{"ready":True}),"readiness initial")
                while time.monotonic()-begin<duration or not restarted:
                    lap=time.monotonic();tid,body,ms=task(gw,key,len(lat)+1);lat.append(ms)
                    peak=max(peak,rss() or 0)
                    require(len(gw.coordinator.store.list())==len(lat),"task count mismatch/duplicate")
                    # Actual stopped worker, then complete process restart with the same private state.
                    if not restarted and (a0.smoke and len(lat)>=2 or not a0.smoke and lap-begin>=duration/2):
                        roles[1].shutdown();roles[1].server_close()
                        require(status(gw.public_base,key,"/readyz")== (503,{"ready":False}),"worker offline did not block readiness")
                        envelope={"jsonrpc":"2.0","id":a.ident(),"method":"SendMessage","params":a.message_body("@proyek "+a.canonical({"nama":"Offline","tujuan":"Uji","batas":0,"langkah":[{"nama":"QC","menit":1,"biaya":0}]}))}
                        code,_=status(gw.public_base,key,"/a2a",envelope)
                        require(code==503 and len(gw.coordinator.store.list())==len(lat),"offline task created")
                        stop(gw,roles);gw=None
                        gw,roles=spawn(db,key)
                        require(status(gw.public_base,key,"/readyz")== (200,{"ready":True}),"restart readiness")
                        recovered=a.rpc_call(gw.public_base+"/a2a",key,"GetTask",{"id":tid})["task"]
                        require(recovered["status"]["state"]=="TASK_STATE_COMPLETED","durable result lost")
                        require(a.rpc_call(gw.public_base+"/a2a",key,"SendMessage",body)["task"]["id"]==tid,"restart replay duplicated")
                        require(len(gw.coordinator.store.list())==len(lat),"restart unexpectedly created task")
                        restarted=True
                        print("PASS worker stop 503/no new row, restart, durable result and idempotent replay",flush=True)
                    if a0.smoke or len(lat)%30==0:print("PASS cycle",len(lat),"latency_ms",ms,flush=True)
                    time.sleep(max(0,interval-(time.monotonic()-lap)))
                require(restarted and (a0.smoke or time.monotonic()-begin>=7200),"duration/restart not reached")
            finally:
                if gw is not None:stop(gw,roles)
        report["status"]="SMOKE_PASS_NOT_FIELD_EVIDENCE" if a0.smoke else "TARGET_SERVICE_SOAK_PASS_MANUAL_REVIEW_REQUIRED"
        return 0
    except Exception as e:
        report["errors"]+=1;report["status"]="FAIL_OR_BLOCKED";report["reason"]=str(e)[:300];return 2
    finally:
        report.update({"wall_s":round(time.monotonic()-begin,2),"cpu_s":round(time.process_time()-cpu,2),
            "cycles":len(lat),"latency_p50_ms":statistics.median(lat) if lat else None,"latency_p95_ms":p95(lat),"peak_rss_kb":peak})
        a0.out.write_text(json.dumps(report,indent=2)+"\n")
        print(report["status"],flush=True)
if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument("--smoke",action="store_true")
    ap.add_argument("--target-confirmed",action="store_true");ap.add_argument("--out",type=pathlib.Path,required=True)
    sys.exit(main(ap.parse_args()))
