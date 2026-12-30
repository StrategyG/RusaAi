import hashlib
import tempfile
import pathlib
import copy
from production_evidence359 import GATES,inspect,SCOPE

def run():
    n=0
    def check(c,label):
        nonlocal n
        if not c:raise AssertionError(label)
        n+=1;print("PASS evidence359",label)
    def invalid(f,label):
        try:f()
        except ValueError:check(True,label)
        else:raise AssertionError(label)
    with tempfile.TemporaryDirectory() as d:
        root=pathlib.Path(d)
        m={"schema":1,"scope":SCOPE,"apk_sha256":"a"*64,
           "gates":{g:{"state":"blocked","file":None,"sha256":None} for g in GATES}}
        check(inspect(m,root)["decision"]=="NO_GO_EVIDENCE_INCOMPLETE","no evidence no GO")
        f=root/"synthetic-evidence.txt";f.write_text("fixture only, never real evidence")
        sha=hashlib.sha256(f.read_bytes()).hexdigest()
        a=copy.deepcopy(m)
        for g in GATES:a["gates"][g]={"state":"evidence","file":f.name,"sha256":sha}
        result=inspect(a,root)
        check(result["decision"]=="REVIEW_REQUIRED_NOT_CERTIFIED","hash coverage cannot certify field evidence")
        b=copy.deepcopy(a);b["gates"][GATES[0]]["sha256"]="b"*64
        check(inspect(b,root)["gates"][GATES[0]]=="HASH_MISMATCH","tamper mismatch")
        b=copy.deepcopy(a);b["gates"][GATES[0]]["file"]="missing.txt"
        check(inspect(b,root)["gates"][GATES[0]]=="MISSING","missing file")
        b=copy.deepcopy(a);b["gates"][GATES[0]]["file"]="../escape.txt"
        invalid(lambda:inspect(b,root),"traversal rejected")
        (root/"link").symlink_to(f)
        b=copy.deepcopy(a);b["gates"][GATES[0]]["file"]="link"
        invalid(lambda:inspect(b,root),"symlink rejected")
        b=copy.deepcopy(a);del b["gates"][GATES[0]]
        invalid(lambda:inspect(b,root),"missing gate rejected")
        b=copy.deepcopy(a);b["scope"]="all"
        invalid(lambda:inspect(b,root),"wrong scope denied")
    print(f"EVIDENCE359 {n}/{n} PASS")
if __name__=="__main__":run()
