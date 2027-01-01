import hashlib, json, secrets, sqlite3, time, threading
from contextlib import contextmanager, closing
from pathlib import Path
from cryptography.fernet import Fernet


def uid():
    return secrets.token_hex(16)


def digest(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


class Error(Exception):
    def __init__(self, code="INVALID_INPUT", status=422):
        self.code, self.status = code, status


def require(ok, code="INVALID_INPUT", status=422):
    if not ok:
        raise Error(code, status)


class Simulator:
    workspace = "demo"
    schema = "v1"
    online = True
    append = True
    fault = None

    def __init__(self):
        self.pages = {"p42": "Rapat", "p43": "Proyek"}
        self.revision = dict.fromkeys(self.pages, 1)
        self.blocks = {}
        self.calls = 0

    def append_note(self, page, text):
        self.calls += 1
        if self.fault == "quota":
            return None
        block = uid()
        self.blocks[block] = (page, text)
        self.revision[page] += 1
        if self.fault == "timeout":
            raise TimeoutError
        return block

    def read_block(self, block):
        return self.blocks.get(block)


class Core:
    def __init__(self, path, key, adapter=None, clock=time.time, restore=False):
        self.path, self.box, self.sim, self.now = path, Fernet(key), adapter, clock
        self.lock = threading.RLock()
        self.owner = "local"
        self.active = None
        self.live = True
        self.last = ""
        self.high_water = clock()
        with self.tx() as db:
            db.executescript(Path(__file__).with_name("schema.sql").read_text())
            db.execute("begin immediate")
            sample = db.execute("select cipher from versions limit 1").fetchone()
            if sample:
                self.box.decrypt(sample["cipher"])
            db.execute(
                "update jobs set state='UNKNOWN',reason='RESTART',updated_at=? where state='DISPATCHING'",
                (clock(),),
            )
            if restore:
                db.execute("pragma user_version=2")
                db.execute(
                    "update jobs set state='BLOCKED',reason='RESTORED_SNAPSHOT',updated_at=? where state='QUEUED'",
                    (clock(),),
                )
            self.readonly = (
                db.execute("pragma user_version").fetchone()["user_version"] == 2
            )
            db.execute("update plans set state='INVALIDATED' where state='PENDING'")

    @contextmanager
    def tx(self):
        with self.lock, closing(sqlite3.connect(self.path)) as db, db:
            db.row_factory = lambda cur, row: dict(
                zip([d[0] for d in cur.description], row)
            )
            db.execute("pragma foreign_keys=on")
            db.execute("begin immediate")
            yield db

    def get(self, db, table, id, account=None):
        col = table[:-1] + "_id"
        row = db.execute(
            f"select * from {table} where owner_id=? and account_id=? and {col}=?",
            (self.owner, account or self.active, id),
        ).fetchone()
        require(row, "NOT_FOUND", 404)
        return row

    def text(self, db, d):
        cipher = db.execute(
            "select cipher from versions where draft_id=? and version=?",
            (d["draft_id"], d["version"]),
        ).fetchone()["cipher"]
        return self.box.decrypt(cipher).decode()

    def connection(self, c, write=False):
        s = self.sim
        require(s, "CONNECTOR_DISABLED", 503)
        require(c["enabled"], "ACCESS_REVOKED", 403)
        require(s.online, "CONNECTOR_UNAVAILABLE", 503)
        require(
            s.schema == "v1" and s.workspace == c["workspace_id"],
            "SCHEMA_OR_WORKSPACE_CHANGED",
            409,
        )
        if write:
            require(s.append and not self.readonly, "READ_ONLY", 403)

    def fingerprint(self, db, p):
        return digest(
            [
                p[k]
                for k in "owner_id account_id connection_id workspace_id page_id revision draft_id version auth_epoch schema_id expires_at".split()
            ]
            + ["append_note", self.text(db, p)]
        )

    def validate(self, db, p):
        now = self.now()
        require(
            self.high_water <= now and p["created_at"] <= now < p["expires_at"],
            "PLAN_EXPIRED",
            409,
        )
        self.high_water = now
        require(self.live, "SESSION_EXPIRED", 401)
        a = p["account_id"]
        c = self.get(db, "connections", p["connection_id"], a)
        self.connection(c, True)
        require(
            c["auth_epoch"] == p["auth_epoch"]
            and self.sim.schema == p["schema_id"]
            and self.sim.workspace == p["workspace_id"]
            and p["page_id"] in self.sim.pages
            and self.sim.revision[p["page_id"]] == p["revision"],
            "REVISION_CHANGED",
            409,
        )
        require(
            self.get(db, "drafts", p["draft_id"], a)["version"] == p["version"],
            "VERSION_CONFLICT",
            409,
        )
        require(self.fingerprint(db, p) == p["fingerprint"], "INVALID_PLAN", 409)

    def approve(self, db, p, key, fp):
        require(key and len(key) <= 128)
        old = db.execute(
            "select * from jobs where plan_id=? and idem_key=?", (p["plan_id"], key)
        ).fetchone()
        if old:
            require(old["digest"] == digest(fp), "IDEMPOTENCY_CONFLICT", 409)
            return old["job_id"]
        require(p["state"] == "PENDING", "PLAN_CONSUMED", 409)
        self.validate(db, p)
        require(fp == p["fingerprint"])
        job = uid()
        db.execute(
            "update plans set state='APPROVED',decided_at=? where plan_id=? and state='PENDING'",
            (self.now(), p["plan_id"]),
        )
        try:
            db.execute(
                "insert into jobs(owner_id,account_id,job_id,plan_id,provider,workspace_id,page_id,idem_key,digest,updated_at) values(?,?,?,?,'sim',?,?,?,?,?)",
                (
                    self.owner,
                    self.active,
                    job,
                    p["plan_id"],
                    p["workspace_id"],
                    p["page_id"],
                    key,
                    digest(fp),
                    self.now(),
                ),
            )
        except sqlite3.IntegrityError as e:
            if "jobs.owner_id" in str(e):
                raise Error("TARGET_BUSY", 409)
            raise
        return job

    def move(self, db, j, state, reason=None, url=None):
        db.execute(
            "update jobs set state=?,reason=?,updated_at=?,result_url=? where job_id=?",
            (state, reason, self.now(), url, j["job_id"]),
        )

    def verify(self, db, j, p):
        if j["state"] not in ("UNKNOWN", "VERIFYING") or not j["block_id"]:
            return
        self.connection(
            self.get(db, "connections", p["connection_id"], p["account_id"])
        )
        if j["state"] == "UNKNOWN":
            self.move(db, j, "VERIFYING")
        if self.sim.read_block(j["block_id"]) == (p["page_id"], self.text(db, p)):
            self.move(
                db,
                j,
                "SUCCEEDED",
                url="https://simulator.invalid/" + p["page_id"] + "#" + j["block_id"],
            )
        else:
            self.move(db, j, "UNKNOWN", "NO_PROOF")

    def tick(self, after_claim=lambda: None):
        with self.tx() as db:
            if not self.live:
                return
            j = db.execute(
                "select * from jobs where state in ('QUEUED','VERIFYING') order by (account_id<=?),account_id,rowid limit 1",
                (self.last,),
            ).fetchone()
            if not j:
                return
            self.last = j["account_id"]
            p = self.get(db, "plans", j["plan_id"], self.last)
            if j["state"] == "VERIFYING":
                try:
                    self.verify(db, j, p)
                except Error as e:
                    self.move(db, j, "UNKNOWN", e.code)
                return
            try:
                self.validate(db, p)
            except Error as e:
                if e.code != "CONNECTOR_UNAVAILABLE":
                    self.move(db, j, "BLOCKED", e.code)
                return
            if (
                db.execute(
                    "update jobs set state='DISPATCHING',claim_count=1,updated_at=? where job_id=? and state='QUEUED' and claim_count=0",
                    (self.now(), j["job_id"]),
                ).rowcount
                != 1
            ):
                return
        after_claim()
        # Only the in-memory simulator runs under this process lock.
        with self.lock:
            with self.tx() as db:
                try:
                    self.validate(db, p)
                except Error as e:
                    self.move(db, j, "BLOCKED", e.code)
                    return
                text = self.text(db, p)
            try:
                block = self.sim.append_note(p["page_id"], text)
            except Exception:
                with self.tx() as db:
                    self.move(db, j, "UNKNOWN", "WRITE_TIMEOUT")
                return
            with self.tx() as db:
                if not block:
                    self.move(db, j, "FAILED", "PROVIDER_QUOTA")
                else:
                    db.execute(
                        "update jobs set block_id=? where job_id=?",
                        (block, j["job_id"]),
                    )
                    self.move(db, j, "VERIFYING")
