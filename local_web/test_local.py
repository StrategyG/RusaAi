import unittest, tempfile, shutil, threading
from concurrent.futures import ThreadPoolExecutor
from app import create, HOST, Core, Simulator, Fernet


class Tests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = tmp.name + "/test.db"
        self.key = Fernet.generate_key()
        self.now = 100
        self.s = Simulator()
        self.c = Core(self.path, self.key, self.s, lambda: self.now)
        self.app = create(self.c, "code")
        self.client = self.app.test_client()
        self.h = {"Origin": "http://" + HOST}
        self.h["X-CSRF"] = self.req("/unlock", pin="code")["csrf"]
        self.a = self.account("A")
        self.con = self.connect()
        self.d = self.req("drafts", account_id=self.a, text="note")["draft_id"]

    def req(self, path, method=None, status=None, key="k", client=None, **body):
        r = (client or self.client).open(
            path if path.startswith("/") else "/v1/" + path,
            base_url="http://" + HOST,
            headers={**self.h, "Idempotency-Key": key},
            method=method or "POST",
            json=body if method != "GET" else None,
        )
        self.assertIn("request_id", r.json)
        if status:
            self.assertEqual(r.status_code, status, r.json)
        else:
            self.assertLess(r.status_code, 300, r.json)
        return r.json

    def account(self, name):
        a = self.req("accounts", alias=name)["account_id"]
        self.req("switch", account_id=a)
        self.h["X-Account"] = a
        return a

    def connect(self):
        return self.req("connections", provider="sim", account_id=self.a)[
            "connection_id"
        ]

    def plan(self, page="p42", status=201, **extra):
        return self.req(
            "plans",
            account_id=self.a,
            connection_id=self.con,
            draft_id=self.d,
            version=1,
            page_id=page,
            operation="append_note",
            status=status,
            **extra,
        )

    def approve(self, p=None, status=202, key="k", **kw):
        p = p or self.plan()
        return self.req(
            "plans/" + p["plan_id"] + "/approve",
            fingerprint=p["fingerprint"],
            status=status,
            key=key,
            **kw,
        )

    def job(self, j, state, calls=0):
        r = self.req("jobs/" + j["job_id"], "GET")
        self.assertEqual((r["state"], self.s.calls), (state, calls))
        self.assertEqual(bool(r["result_url"]), state == "SUCCEEDED")
        return r

    def revoke(self):
        self.req("connections/" + self.con + "/revoke")

    def edit(self, status=200):
        return self.req(
            "drafts/" + self.d, "PUT", base_version=1, text="next", status=status
        )

    def race(self, fn):
        barrier = threading.Barrier(2)

        def run(_):
            barrier.wait()
            return fn()

        with ThreadPoolExecutor(2) as pool:
            return list(pool.map(run, range(2)))

    def test_C02(self):
        self.edit()
        c = Core(self.path, self.key)
        c.active = self.a
        with c.tx() as db:
            d = c.get(db, "drafts", self.d)
            self.assertEqual((c.text(db, d), d["version"]), ("next", 2))

    def test_C03(self):
        self.edit()
        self.assertEqual(self.edit(409)["code"], "VERSION_CONFLICT")

    def test_C04(self):
        j = self.approve()
        self.account("B")
        for path in ["jobs/" + j["job_id"], "drafts/" + self.d]:
            self.assertEqual(
                set(self.req(path, "GET", 404)), {"request_id", "code", "next_action"}
            )

    def test_C06(self):
        j = self.approve()
        self.s.workspace = "new"
        self.c.tick()
        self.job(j, "BLOCKED")

    def test_C07(self):
        j = self.approve()
        self.s.schema = "new"
        self.c.tick()
        self.job(j, "BLOCKED")
        self.plan(status=409)

    def test_C08(self):
        self.s.append = False
        self.req("search", connection_id=self.con, query="")
        self.plan(status=403)

    def test_C10(self):
        p = self.plan()
        self.req("plans/" + p["plan_id"] + "/reject")
        self.approve(p, 409)
        self.assertFalse(self.req("jobs", "GET")["jobs"])

    def test_C11(self):
        p = self.plan()
        self.now += 300
        self.assertEqual(self.approve(p, 409)["code"], "PLAN_EXPIRED")

    def test_C12(self):
        p = self.plan()
        self.now += 299
        j = self.approve(p)
        self.now += 1
        self.c.tick()
        self.job(j, "BLOCKED")

    def test_C13(self):
        j = self.approve()
        self.s.revision["p42"] += 1
        self.c.tick()
        self.job(j, "BLOCKED")
        j = self.approve()
        self.edit()
        self.c.tick()
        self.job(j, "BLOCKED")

    def test_C14(self):
        p = self.plan()

        def approve():
            client = self.app.test_client()
            client.set_cookie(
                "host_session",
                self.client.get_cookie("host_session", domain="127.0.0.1").value,
                domain="127.0.0.1",
            )
            return self.approve(p, client=client)["job_id"]

        self.assertEqual(len(set(self.race(approve))), 1)

    def test_C15(self):
        p = self.plan()
        self.approve(p)
        p["fingerprint"] = "x"
        self.assertEqual(self.approve(p, 409)["code"], "IDEMPOTENCY_CONFLICT")

    def test_C16(self):
        j = self.approve()
        self.race(self.c.tick)
        self.c.tick()
        self.job(j, "SUCCEEDED", 1)

    def test_C17(self):
        j = self.approve()
        self.req("jobs/" + j["job_id"] + "/cancel")
        self.c.tick()
        self.job(j, "CANCELLED")

    def test_C18(self):
        j = self.approve()
        with self.assertRaises(SystemExit):
            self.c.tick(lambda: exit())
        c = Core(self.path, self.key, self.s)
        c.tick()
        self.job(j, "UNKNOWN")

    def test_C19(self):
        j = self.approve()
        self.c.tick()
        self.job(j, "VERIFYING", 1)
        self.c.tick()
        self.assertTrue(
            self.job(j, "SUCCEEDED", 1)["result_url"].startswith(
                "https://simulator.invalid/p42#"
            )
        )

    def test_C20(self):
        self.s.fault = "timeout"
        j = self.approve()
        self.c.tick()
        self.assertEqual(len(self.s.blocks), 1)
        self.req("jobs/" + j["job_id"] + "/reconcile")
        self.job(j, "UNKNOWN", 1)

    def test_C21(self):
        self.s.blocks["other"] = ("p42", "note")
        self.check_without_id()

    def check_without_id(self):
        self.s.fault = "timeout"
        j = self.approve()
        self.c.tick()
        self.c.tick()
        self.req("jobs/" + j["job_id"] + "/reconcile")
        self.job(j, "UNKNOWN", 1)

    def test_C22_W08(self):
        j = self.approve()
        shutil.copy(self.path, self.path + ".bak")
        c = Core(self.path + ".bak", self.key, self.s, restore=True)
        c.tick()
        self.assertTrue(c.readonly)
        with c.tx() as db:
            row = c.get(db, "jobs", j["job_id"], self.a)
            self.assertEqual(
                (row["state"], row["reason"], self.s.calls),
                ("BLOCKED", "RESTORED_SNAPSHOT", 0),
            )

    def test_C23_W06(self):
        for k, v in [
            ("Origin", "null"),
            ("Origin", "https://other.invalid"),
            ("X-CSRF", "wrong"),
            ("Host", "other.invalid"),
        ]:
            h = self.h.copy()
            self.h[k] = v
            self.req("accounts", status=403, alias="X")
            self.h = h

    def test_C24(self):
        j = self.approve()
        self.revoke()
        self.c.tick()
        self.job(j, "BLOCKED")

    def test_C25(self):
        marker = "secret-SYNTHETIC"
        self.req("drafts", account_id=self.a, text=marker)
        self.req("search", connection_id=self.con, query=marker)
        self.approve()
        self.c.tick()
        with self.c.tx() as db:
            tables = [r["name"] for r in db.execute(
                "SELECT name FROM sqlite_master WHERE type='table'")]
            dump = []
            for t in tables:
                dump.extend(dict(r) for r in db.execute(f'SELECT * FROM "{t}"'))
            self.assertNotIn(marker, str(dump))

    def test_C26(self):
        self.s.fault = "quota"
        j = self.approve()
        self.c.tick()
        self.assertEqual(self.job(j, "FAILED", 1)["reason"], "PROVIDER_QUOTA")
        self.assertEqual(self.req("drafts/" + self.d, "GET")["text"], "note")

    def test_W03(self):
        self.test_C20()
        self.con = self.connect()
        p = self.plan()
        self.assertEqual(self.approve(p, 409)["code"], "TARGET_BUSY")
        with self.c.tx() as db:
            self.assertEqual(self.c.get(db, "plans", p["plan_id"])["state"], "PENDING")
        self.approve(self.plan("p43"))

    def test_W04(self):
        j = self.approve()
        self.c.tick(self.revoke)
        self.job(j, "BLOCKED")

    def test_W07(self):
        for n, status in [(1000, 201), (1001, 422)]:
            self.req("drafts", account_id=self.a, text="🌳" * n, status=status)

    def test_contract(self):
        self.plan(status=422, text="injected")
        p = self.plan()
        self.approve(p)
        self.approve(p, 409, key="other")

    def test_W05(self):
        import subprocess, sys

        p = self.plan()
        script = """
import sqlite3,os,sys
db=sqlite3.connect(sys.argv[1])
db.execute('begin immediate')
db.execute("update plans set state='APPROVED'")
db.execute("insert into jobs(owner_id,account_id,job_id,plan_id,provider,workspace_id,page_id) select owner_id,account_id,'crash',plan_id,'sim',workspace_id,page_id from plans")
os._exit(17)
"""
        self.assertEqual(
            subprocess.run([sys.executable, "-c", script, self.path]).returncode, 17
        )
        with self.c.tx() as db:
            self.assertEqual(self.c.get(db, "plans", p["plan_id"])["state"], "PENDING")
            for table in ["jobs", "audit"]:
                self.assertFalse(db.execute("select * from " + table).fetchall())
        self.approve(p)

    def test_QC_index(self):
        import sqlite3

        for (
            state
        ) in "QUEUED DISPATCHING VERIFYING UNKNOWN SUCCEEDED CANCELLED FAILED BLOCKED".split():
            with self.subTest(state=state), self.c.tx() as db:
                sql = "insert into jobs(owner_id,account_id,job_id,provider,workspace_id,page_id,state) values('local',?,?,'sim','demo',?,?)"
                db.execute(sql, ("A", "first" + state, state, state))
                second = ("B", "second" + state, state, "QUEUED")
                if state in ("QUEUED", "DISPATCHING", "VERIFYING", "UNKNOWN"):
                    with self.assertRaises(sqlite3.IntegrityError):
                        db.execute(sql, second)
                else:
                    db.execute(sql, second)
                    with self.assertRaises(sqlite3.IntegrityError):
                        db.execute(
                            "update jobs set state='QUEUED' where job_id=?",
                            ("first" + state,),
                        )

    def test_after_claim_deadline(self):
        j = self.approve()
        self.c.tick(lambda: setattr(self, "now", 400))
        self.job(j, "BLOCKED")

    def test_wrong_parent(self):
        j = self.approve()
        self.c.tick()
        self.s.blocks[next(iter(self.s.blocks))] = ("p43", "note")
        self.c.tick()
        self.job(j, "UNKNOWN", 1)

    def test_clock_rollback_after_claim(self):
        j = self.approve()
        self.now += 10
        self.c.tick(lambda: setattr(self, "now", 105))
        self.job(j, "BLOCKED")
