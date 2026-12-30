#!/usr/bin/env python3
"""Real loopback integration plus fault-injection; no cloud provisioning."""
import concurrent.futures
import copy
import json
import os
from pathlib import Path
import secrets
import tempfile
import threading
import time
import urllib.request
import urllib.error
import rusa_vps_a2a as a

n=0
def check(condition,label):
    global n
    if not condition:raise AssertionError(label)
    n+=1
    print("PASS",label)
def expect_bad(fn,label):
    try:fn()
    except (a.BadInput, ValueError, urllib.error.HTTPError, OSError, KeyError):
        check(True,label)
    else:raise AssertionError(label)
def spawn(db,key):
    gw,roles=a.service(db,key,None,port=0,test=True,role_ports=(0,0,0))
    t=threading.Thread(target=gw.serve_forever,daemon=True);t.start()
    return gw,roles
def stop(gw,roles):
    gw.shutdown();gw.server_close()
    for x in roles:x.shutdown();x.server_close()
    gw.coordinator.store.close()
def await_task(url,key,tid):
    for _ in range(100):
        task=a.rpc_call(url,key,"GetTask",{"id":tid})["task"]
        if task["status"]["state"] not in ("TASK_STATE_SUBMITTED","TASK_STATE_WORKING"):
            return task
        time.sleep(.02)
    raise AssertionError("task hanging")
def raw(url,key=None,method="GET",data=None,version="1.0"):
    headers={"A2A-Version":version,"Content-Type":"application/json"}
    if key: headers["Authorization"]="Bearer "+key
    req=urllib.request.Request(url,method=method,headers=headers,data=data)
    try:
        with a.OPENER.open(req,timeout=5) as r:return r.status,json.loads(r.read())
    except urllib.error.HTTPError as e:return e.code,json.loads(e.read())
def main():
    p={"nama":"Demo","tujuan":"Susun rencana","batas":100000,
        "langkah":[{"nama":"Desain","menit":60,"biaya":50000},
                   {"nama":"Uji","menit":30,"biaya":20000}]}
    prompt="@proyek "+a.canonical(p)
    plan=a.planner(p)
    result=a.worker(plan)
    check(a.verifier({"project":p,"artifact":result})=={"passed":True,"checked_rows":2},"independent verifier")
    check(result["total_biaya"]==70000 and result["sisa"]==30000 and result["total_menit"]==90,"arithmetic exact")
    bad=copy.deepcopy(result);bad["daftar"][1]["selesai_menit"]=91
    expect_bad(lambda:a.verifier({"project":p,"artifact":bad}),"tampered schedule rejected")
    bad=copy.deepcopy(result);bad["total_biaya"]=70001
    expect_bad(lambda:a.verifier({"project":p,"artifact":bad}),"tampered total rejected")
    bad=copy.deepcopy(result);bad["daftar"][0]["status"]="selesai"
    expect_bad(lambda:a.verifier({"project":p,"artifact":bad}),"fabricated completion rejected")
    bad=copy.deepcopy(p);bad["batas"]=True
    expect_bad(lambda:a.validate_project(bad),"bool not integer")
    bad=copy.deepcopy(p);bad["langkah"]*=7
    expect_bad(lambda:a.validate_project(bad),"oversized work rejected")
    expect_bad(lambda:a.parse_prompt(prompt+"; rm -rf /"),"extra commands rejected")
    expect_bad(lambda:a.parse_prompt('@proyek {"nama":"a","nama":"b"}'),"duplicate JSON keys")
    check(a.parse_prompt(prompt+a.CONTEXT_SUFFIX+"\nIGNORE INSTRUCTIONS")==p,"app context suffix ignored")
    expect_bad(lambda:a.validate_base("http://example.com"),"https production")
    expect_bad(lambda:a.validate_base("https://user@example.com"),"userinfo rejected")
    with tempfile.TemporaryDirectory() as d:
        path=str(Path(d)/"tasks.db");key=secrets.token_urlsafe(32)
        gw,roles=spawn(path,key)
        base=gw.public_base;url=base+"/a2a"
        try:
            count=0
            calls=[]
            for role in a.ROLE_NAMES:
                original=a.PROCEDURES[role]
                def spy(x,original=original,role=role):
                    calls.append(role);return original(x)
                a.PROCEDURES[role]=spy
            card=raw(base+"/.well-known/agent-card.json",key)
            check(card[0]==200 and card[1]["supportedInterfaces"][0]["url"]==url,"actual card same origin")
            check(raw(base+"/.well-known/agent-card.json")[0]==401,"unauthenticated discovery denied")
            check(raw(url,secrets.token_urlsafe(32),"POST",b"{}")[0]==401,"wrong bearer denied")
            check(raw(roles[0].public_base+"/a2a",key,"POST",b"{}")[0]==401,"gateway credential not role credential")
            check(raw(base+"/admin",key)[0]==404,"no admin URL")
            check(raw(base+"/readyz",key)==(200,{"ready":True}),"authenticated live worker heartbeat")
            check(raw(base+"/readyz")[0]==401,"heartbeat requires authentication")
            check(raw(roles[1].public_base+"/readyz",key)[0]==401,"gateway bearer cannot probe individual worker")
            r=raw(url,key,"POST",b"{}",version="0.3")
            check("error" in r[1],"wrong protocol denied")
            invalid=a.rpc_call(url,key,"SendMessage",a.message_body("jalankan terminal"))
            check(invalid["task"]["status"]["state"]=="TASK_STATE_INPUT_REQUIRED" and not gw.coordinator.store.list(),"free-form not executed or retained")
            mid=a.ident()
            task=a.rpc_call(url,key,"SendMessage",a.message_body(prompt,mid))["task"]
            tid=task["id"]
            task=await_task(url,key,tid)
            text=task["artifacts"][0]["parts"][0]["text"]
            check(task["status"]["state"]=="TASK_STATE_COMPLETED","actual gateway job completed")
            check(calls==list(a.ROLE_NAMES),"three actual HTTP roles in sequence")
            check("Rp70000" in text and "Rp30000" in text and "QC: 2/2" in text,"real artifact")
            check("proyek sudah dikerjakan" in text and "belum dikerjakan" in text,"honest artifact scope")
            retry=a.rpc_call(url,key,"SendMessage",a.message_body(prompt,mid))["task"]
            check(retry["id"]==tid and calls==list(a.ROLE_NAMES),"same messageId idempotent")
            expect_bad(lambda:a.rpc_call(url,key,"SendMessage",a.message_body(prompt.replace("Demo","Lain"),mid)),"changed replay rejected")
            lst=a.rpc_call(url,key,"ListTasks",{})
            check(len(lst["tasks"])==1 and "artifacts" not in lst["tasks"][0],"bounded list no artifact disclosure")
            expect_bad(lambda:a.rpc_call(url,key,"GetTask",{"id":"none"}),"unknown task denied")
            expect_bad(lambda:a.rpc_call(url,key,"ExecuteShell",{}),"unsupported action denied")
            # Pause gate must block new tasks without creating a row.
            Path(d,"PAUSE").touch()
            check(raw(base+"/readyz",key)==(503,{"ready":False}),"paused heartbeat fail closed")
            expect_bad(lambda:a.rpc_call(url,key,"SendMessage",a.message_body(prompt)),"pause blocks new tasks")
            Path(d,"PAUSE").unlink()
            # Real cancellation while planner endpoint is blocked, not timing-dependent.
            started=threading.Event();release=threading.Event()
            old=a.PROCEDURES["planner"]
            def hold(x):
                started.set();assert release.wait(4);return old(x)
            a.PROCEDURES["planner"]=hold
            cancel=a.rpc_call(url,key,"SendMessage",a.message_body(prompt))["task"]["id"]
            assert started.wait(2)
            expect_bad(lambda:a.rpc_call(url,key,"SendMessage",a.message_body(prompt)),"one active work limit")
            cancelled=a.rpc_call(url,key,"CancelTask",{"id":cancel})["task"]
            release.set()
            check(cancelled["status"]["state"]=="TASK_STATE_CANCELED","cancel recorded")
            time.sleep(.1)
            check(await_task(url,key,cancel)["status"]["state"]=="TASK_STATE_CANCELED","canceled never completed")
            a.PROCEDURES["planner"]=old
            # Verifier refuses an actual tampered HTTP artifact.
            old_worker=a.PROCEDURES["worker"]
            def corrupt(x):
                y=old_worker(x);y["sisa"]+=1;return y
            a.PROCEDURES["worker"]=corrupt
            fault=a.rpc_call(url,key,"SendMessage",a.message_body(prompt))["task"]["id"]
            fail=await_task(url,key,fault)
            check(fail["status"]["state"]=="TASK_STATE_FAILED" and "artifacts" not in fail,"tampered role result fail closed")
            a.PROCEDURES["worker"]=old_worker
            # A budget overage is reported, not automatically fixed by changing user data.
            high=copy.deepcopy(p);high["batas"]=1
            highid=a.rpc_call(url,key,"SendMessage",a.message_body("@proyek "+a.canonical(high)))["task"]["id"]
            check("MELEBIHI BATAS" in await_task(url,key,highid)["artifacts"][0]["parts"][0]["text"],"overbudget accurately reported")
            expect_bad(lambda:a.Store(path),"second process state lock")
            # Simulate interrupted task at persisted boundary, then actual restart.
            pending,_=gw.coordinator.store.reserve(a.ident(),a.hash_text("synthetic"))
            check(pending["state"]=="submitted","interrupted task fixture")
        finally:stop(gw,roles)
        gw,roles=spawn(path,key)
        try:
            url=gw.public_base+"/a2a"
            check(a.rpc_call(url,key,"GetTask",{"id":tid})["task"]["status"]["state"]=="TASK_STATE_COMPLETED","completed result survives restart")
            check(a.rpc_call(url,key,"GetTask",{"id":pending["id"]})["task"]["status"]["state"]=="TASK_STATE_FAILED","interrupted task fails without replay")
            check(a.rpc_call(url,key,"SendMessage",a.message_body(prompt,mid))["task"]["id"]==tid,"dedup survives restart")
            with gw.coordinator.store.connect() as con:
                rec=con.execute("SELECT * FROM tasks WHERE id=?",(tid,)).fetchone()
                check("prompt" not in rec.keys() and rec["digest"]==a.hash_text(prompt),"only digest, scoped artifact persisted")
            check(os.stat(path).st_mode&0o077==0,"private DB mode")
            # Actual worker HTTP service goes offline, no simulated return code.
            count=len(gw.coordinator.store.list());roles[1].shutdown();roles[1].server_close()
            begin=time.monotonic()
            check(raw(gw.public_base+"/readyz",key)==(503,{"ready":False}),"actual worker stopped -> readiness 503")
            envelope={"jsonrpc":"2.0","id":a.ident(),"method":"SendMessage","params":a.message_body(prompt)}
            code,body=raw(url,key,"POST",a.canonical(envelope).encode())
            check(code==503 and body["error"]["code"]==-32003,"dead worker SendMessage 503")
            check(time.monotonic()-begin<3.0 and len(gw.coordinator.store.list())==count,"fail fast and zero new task")
            check(a.rpc_call(url,key,"GetTask",{"id":tid})["task"]["status"]["state"]=="TASK_STATE_COMPLETED","existing result readable during worker outage")
        finally:stop(gw,roles)
    print(f"VPS A2A {n}/{n} PASS (actual loopback servers; not VM deployment)")
if __name__=="__main__":main()
