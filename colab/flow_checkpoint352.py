"""RusaAi Flow: bounded append-only project journal, no network or execution.
A single interactive writer only. Hashes detect accidental corruption, not trust.
"""
import hashlib
import json
import os
import re
import uuid
from pathlib import Path

SCHEMA = 1
MAX_RECORD = 2_000_000
MAX_TASKS = 64
MAX_EVENTS = 256
ID = re.compile(r"[a-z0-9][a-z0-9_-]{0,63}\Z")
REF = re.compile(r"[A-Za-z0-9_.:-]{1,160}\Z")
HEX = re.compile(r"[0-9a-f]{64}\Z")

def require(ok, msg):
    if not ok:
        raise ValueError(msg)

def bounded(s, maximum, minimum=1):
    return isinstance(s, str) and minimum <= len(s) <= maximum and not "\x00" in s

def canonical(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")

def digest(obj):
    return hashlib.sha256(canonical(obj)).hexdigest()

def unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "Kunci JSON duplikat.")
        result[key] = value
    return result

def validate(s, project):
    require(isinstance(s, dict) and set(s) == {"schema","project","generation","previous","tasks"}, "Skema checkpoint salah.")
    require(type(s["schema"]) is int and s["schema"] == SCHEMA and s["project"] == project, "Versi/ID proyek salah.")
    require(type(s["generation"]) is int and 0 <= s["generation"] < MAX_EVENTS, "Generasi salah.")
    require(s["previous"] == "" if s["generation"] == 0 else isinstance(s["previous"],str) and bool(HEX.fullmatch(s["previous"])), "Rantai salah.")
    tasks = s["tasks"]
    require(isinstance(tasks,list) and 1 <= len(tasks) <= MAX_TASKS, "Jumlah tugas salah.")
    seen = set()
    past_pending = False
    for t in tasks:
        require(isinstance(t,dict) and set(t)=={"id","title","state","evidence","artifact","a2a_ref"}, "Skema tugas salah.")
        require(isinstance(t["id"],str) and bool(ID.fullmatch(t["id"])) and t["id"] not in seen, "ID tugas salah/duplikat.")
        seen.add(t["id"])
        require(bounded(t["title"],400), "Judul salah.")
        require(t["state"] in ("menunggu","selesai"), "Status salah.")
        require(bounded(t["evidence"],4000,0) and bounded(t["artifact"],16000,0), "Bukti/artefak salah.")
        require(t["a2a_ref"]=="" or isinstance(t["a2a_ref"],str) and bool(REF.fullmatch(t["a2a_ref"])), "Referensi A2A salah.")
        if t["state"]=="selesai":
            require(not past_pending and bool(t["evidence"].strip()), "Bukti kosong atau urutan salah.")
        else:
            past_pending=True
            require(t["evidence"]=="", "Bukti tugas belum selesai tidak sah.")
    require(len(canonical(s)) < MAX_RECORD-256, "Checkpoint terlalu besar.")

class Journal:
    def __init__(self, root, project):
        require(isinstance(project,str) and bool(ID.fullmatch(project)), "ID proyek: 1–64 karakter huruf kecil, angka, _ atau -.")
        self.project = project
        self.root = Path(root).resolve()
        self.path = self.root / project
        require(not self.path.is_symlink(), "Folder proyek tidak sah.")

    def read(self):
        if not self.path.exists():
            return None, "", 0
        require(self.path.is_dir() and not self.path.is_symlink(), "Folder proyek tidak sah.")
        files = list(self.path.glob("*.json"))
        require(len(files) <= MAX_EVENTS*3, "Terlalu banyak checkpoint. Periksa folder secara manual.")
        valid = {}
        damaged = 0
        for p in files:
            try:
                require(not p.is_symlink() and p.is_file() and p.stat().st_size <= MAX_RECORD, "File checkpoint tidak sah.")
                raw=p.read_bytes()
                require(len(raw)<=MAX_RECORD, "File terlalu besar.")
                envelope=json.loads(raw,object_pairs_hook=unique_pairs)
                require(isinstance(envelope,dict) and set(envelope)=={"state","sha256"}, "Envelope salah.")
                state=envelope["state"]; h=envelope["sha256"]
                validate(state,self.project)
                require(h==digest(state), "Checksum salah.")
                valid.setdefault(state["generation"],{})[h]=state
            except (ValueError, TypeError, OSError, UnicodeError, RecursionError):
                damaged+=1
        if not valid:
            require(not files, "Tidak ada checkpoint valid; jangan buat ulang proyek di folder ini.")
            return None,"",damaged
        previous=""
        head=None
        for g in sorted(valid):
            require(g==(0 if head is None else head["generation"]+1), "Rantai checkpoint terputus; periksa backup.")
            require(len(valid[g])==1, "Konflik penulis; tidak boleh memilih checkpoint otomatis.")
            h,state=next(iter(valid[g].items()))
            require(state["previous"]==previous,"Rantai checkpoint tidak cocok.")
            if head is not None:
                self.transition(head,state)
            head,previous=state,h
        return head,previous,damaged

    @staticmethod
    def transition(old,new):
        require(len(old["tasks"])==len(new["tasks"]), "Daftar tugas berubah.")
        changed=0
        for a,b in zip(old["tasks"],new["tasks"]):
            require((a["id"],a["title"])==(b["id"],b["title"]), "Identitas tugas berubah.")
            if a!=b:
                changed+=1
                require(a["state"]=="menunggu", "Tugas selesai tidak boleh ditimpa.")
        require(changed==1, "Checkpoint harus mengubah tepat satu tugas.")

    def _append(self, state, expected):
        old,h,_=self.read()
        require(h==expected, "Checkpoint berubah; pulihkan ulang, jangan menimpa.")
        validate(state,self.project)
        if old is not None:
            require(state["generation"]==old["generation"]+1 and state["previous"]==h, "Generasi salah.")
            self.transition(old,state)
        else:
            require(state["generation"]==0, "Checkpoint pertama salah.")
        self.path.mkdir(parents=True,exist_ok=True)
        hnew=digest(state)
        payload=canonical({"state":state,"sha256":hnew})
        # Unique immutable file; never overwrite previous valid generation.
        p=self.path / ("%04d-%s-%s.json"%(state["generation"],hnew[:12],uuid.uuid4().hex))
        with p.open("xb") as f:
            f.write(payload); f.flush(); os.fsync(f.fileno())
        require(p.read_bytes()==payload, "Simpan belum terbaca kembali.")
        head,hread,damaged=self.read()
        require(hread==hnew, "Simpan belum terverifikasi.")
        return head,hread,damaged

    def create(self, titles):
        old,_,_=self.read()
        require(old is None,"Proyek sudah ada. Gunakan Pulihkan.")
        require(isinstance(titles,list) and 1<=len(titles)<=MAX_TASKS, "Masukkan 1–64 tugas.")
        state={"schema":SCHEMA,"project":self.project,"generation":0,"previous":"",
               "tasks":[{"id":"t%03d"%(i+1),"title":title,"state":"menunggu","evidence":"","artifact":"","a2a_ref":""} for i,title in enumerate(titles)]}
        return self._append(state,"")

    def update(self, task_id, artifact, a2a_ref, evidence=None, expected=None):
        state,h,_=self.read()
        require(state is not None,"Proyek belum ada.")
        require(expected is None or h==expected,"Checkpoint berubah selama pekerjaan; pulihkan ulang.")
        active=next((t for t in state["tasks"] if t["state"]=="menunggu"),None)
        require(active is not None and active["id"]==task_id,"ID bukan tugas aktif; selesai tidak diulang.")
        require(bounded(artifact,16000,0), "Artefak maks 16.000 karakter.")
        require(a2a_ref=="" or isinstance(a2a_ref,str) and bool(REF.fullmatch(a2a_ref)), "ID A2A salah.")
        if evidence is not None:
            require(bounded(evidence,4000) and bool(evidence.strip()), "Isi bukti yang telah Anda periksa.")
            active["state"]="selesai";active["evidence"]=evidence
        if artifact: active["artifact"]=artifact
        if a2a_ref: active["a2a_ref"]=a2a_ref
        state["generation"]+=1;state["previous"]=h
        return self._append(state,h)

def report(result):
    state,h,damaged=result
    require(state is not None,"Proyek belum ada.")
    tasks=state["tasks"]
    done=sum(t["state"]=="selesai" for t in tasks)
    active=next((t for t in tasks if t["state"]=="menunggu"),None)
    print("PROYEK",state["project"],"| Checkpoint",state["generation"],"|",done,"/",len(tasks),"tahap diverifikasi pengguna")
    print("SHA-256:",h)
    if damaged: print("PERINGATAN:",damaged,"file rusak diabaikan. Periksa Drive sebelum lanjut.")
    for t in tasks:
        print(t["id"],t["state"],t["title"])
    if active:
        print("Lanjut:",active["id"],active["title"])
        print("Draf/artefak tersimpan:",active["artifact"])
        print("Referensi A2A (catatan saja):",active["a2a_ref"])
    else: print("Semua tahap ditandai selesai oleh pengguna. Bukan sertifikasi otomatis.")
    return state
