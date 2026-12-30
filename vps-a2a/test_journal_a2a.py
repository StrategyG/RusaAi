#!/usr/bin/env python3
"""Real local role HTTP trial and draft artifact. No Notion write or model inference."""
import argparse, copy, json, secrets, tempfile, threading, time
from pathlib import Path
import rusa_vps_a2a as a
import journal_a2a as j

def main(out):
    data=json.loads(Path(__file__).with_name("journal_demo.json").read_text())
    prompt="@jurnal "+a.canonical(data)
    task=a.parse_prompt(prompt);plan=a.planner(task);result=a.worker(plan)
    n=0
    def check(ok,label):
        nonlocal n
        if not ok:raise AssertionError(label)
        n+=1;print("PASS JURNAL",label)
    check(j.verify(task,result)=={"passed":True,"sections":7,"sources":3},"verifier checks headings and sources")
    for changed in ("## Abstrak","https://doi.org/10.6028/NIST.AI.100-1"):
        bad=copy.deepcopy(result);bad["content"]=bad["content"].replace(changed,"TAMPER")
        try:j.verify(task,bad)
        except ValueError:check(True,"tampered article rejected")
        else:raise AssertionError("tampered article accepted")
    invalid=copy.deepcopy(data);invalid["sumber"][0]["url"]="https://untrusted.example/article"
    try:a.parse_prompt("@jurnal "+a.canonical(invalid))
    except a.BadInput:check(True,"unapproved source domain declined")
    else:raise AssertionError("invalid source accepted")
    with tempfile.TemporaryDirectory() as d:
        token=secrets.token_urlsafe(32)
        gw,roles=a.service(str(Path(d)/"state.db"),token,None,port=0,test=True,role_ports=(0,0,0))
        threading.Thread(target=gw.serve_forever,daemon=True).start()
        calls=[]
        for role in a.ROLE_NAMES:
            base=a.PROCEDURES[role]
            def traced(x,role=role,base=base):
                calls.append(role);return base(x)
            a.PROCEDURES[role]=traced
        url=gw.public_base+"/a2a";mid=a.ident()
        try:
            sent=a.rpc_call(url,token,"SendMessage",a.message_body(prompt,mid))["task"]
            tid=sent["id"]
            for _ in range(100):
                final=a.rpc_call(url,token,"GetTask",{"id":tid})["task"]
                if final["status"]["state"] not in ("TASK_STATE_SUBMITTED","TASK_STATE_WORKING"):break
                time.sleep(.05)
            check(final["status"]["state"]=="TASK_STATE_COMPLETED","actual task completed via HTTP")
            check(calls==list(a.ROLE_NAMES),"planner worker verifier actually invoked in order")
            artifact=final["artifacts"][0]["parts"][0]["text"]
            check("QC A2A: 7/7 struktur, 3/3 sitasi" in artifact,"actual QC returned")
            check("belum peer review atau terbit" in artifact and len(artifact)<=3500,"honest bounded draft")
            check(artifact.startswith("# "+data["judul"]),"requested title preserved")
            repeat=a.rpc_call(url,token,"SendMessage",a.message_body(prompt,mid))["task"]
            check(repeat["id"]==tid and len(gw.coordinator.store.list())==1,"idempotency and one durable task")
            if out:
                out.mkdir(parents=True,exist_ok=True)
                (out/"Draf-Jurnal-AI-A2A.md").write_text(artifact+"\n")
                (out/"journal-result.json").write_text(json.dumps({"scope":"real loopback A2A","state":final["status"]["state"],"roles":calls,"task_id":tid,
                   "input_sha256":a.hash_text(prompt),"artifact_sha256":a.hash_text(artifact),"notion_write":"not attempted; requires authorization","verification":"structure and supplied notes integrity only"},indent=2))
        finally:
            gw.shutdown();gw.server_close()
            for role in roles:role.shutdown();role.server_close()
            gw.coordinator.store.close()
    print(f"JOURNAL A2A {n}/{n} PASS (real loopback, no publication)")
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--out",type=Path)
    main(p.parse_args().out)
