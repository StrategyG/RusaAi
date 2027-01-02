import os, logging, threading, time
from datetime import datetime, timezone
from flask import Flask, request, jsonify, make_response, g
from werkzeug.exceptions import HTTPException
from core import Core, Simulator, Error, require, uid, Fernet

HOST = "127.0.0.1:8765"


def iso(t):
    return datetime.fromtimestamp(t, timezone.utc).isoformat()


def public(j):
    return dict(
        job_id=j["job_id"],
        state=j["state"],
        reason=j["reason"],
        updated_at=iso(j["updated_at"]),
        result_url=j["result_url"],
        next_action="RECONCILE" if j["state"] == "UNKNOWN" else "HISTORY",
    )


def create(c, pin):
    app = Flask(__name__)
    session, csrf = uid(), uid()
    c.live = False

    @app.errorhandler(Error)
    def error(e):
        return (
            jsonify(
                code=e.code,
                next_action="UNLOCK" if e.status == 401 else "REVIEW",
                request_id=g.rid,
            ),
            e.status,
        )

    @app.errorhandler(HTTPException)
    def http(e):
        return error(Error("INVALID_REQUEST", e.code))

    @app.after_request
    def protect(r):
        r.headers["Cache-Control"] = "no-store"
        r.headers["Content-Security-Policy"] = (
            "default-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
        )
        r.headers["X-Content-Type-Options"] = "nosniff"
        if r.is_json:
            r.set_data(app.json.dumps(dict(r.get_json(), request_id=g.rid)))
        return r

    @app.before_request
    def auth():
        g.rid = uid()
        origin = request.headers.get("Origin")
        write = request.method != "GET"
        require(
            request.host == HOST
            and (origin == "http://" + HOST or (not write and origin is None)),
            "FORBIDDEN",
            403,
        )
        if request.endpoint == "static" or request.path == "/":
            return
        if write:
            require(request.is_json and 0 < (request.content_length or 0) <= 32768)
            g.body = request.get_json()
            require(type(g.body) == dict)
        else:
            g.body = {}
        if request.path == "/unlock":
            return
        require(
            c.live and request.cookies.get("host_session") == session,
            "SESSION_EXPIRED",
            401,
        )
        if write:
            require(request.headers.get("X-CSRF") == csrf, "FORBIDDEN", 403)

    @app.get("/")
    def home():
        return app.send_static_file("index.html")

    @app.post("/unlock")
    def unlock():
        nonlocal pin
        with c.lock:
            require(pin and g.body == {"pin": pin}, "SESSION_EXPIRED", 401)
            pin = None
            c.live = True
            r = make_response(jsonify(csrf=csrf))
            r.set_cookie("host_session", session, httponly=True, samesite="Strict")
            return r

    @app.route("/v1/<path:path>", methods=["GET", "POST", "PUT"])
    def api(path):
        b = g.body
        parts = path.split("/")
        route = (
            request.method
            + " /"
            + ("/".join([parts[0], "{id}", *parts[2:]]) if len(parts) > 1 else path)
        )
        obj = parts[1] if len(parts) > 1 else None

        def fields(names=""):
            require(set(b) == set(names.split()))
            for k, v in b.items():
                if k in ("version", "base_version"):
                    require(type(v) == int and 0 < v < 2**63)
                else:
                    require(
                        type(v) == str
                        and (k == "query" or v.strip())
                        and len(v) <= 4096
                        and "\0" not in v
                        and not any(0xD800 <= ord(ch) <= 0xDFFF for ch in v)
                    )

        with c.tx() as db:
            require(c.live, "SESSION_EXPIRED", 401)
            a = c.active
            scope = (c.owner, a)
            if route == "GET /accounts":
                return jsonify(
                    accounts=db.execute(
                        "select account_id,alias from accounts where owner_id=?",
                        (c.owner,),
                    ).fetchall(),
                    active=a,
                    csrf=csrf,
                    simulation=bool(c.sim),
                    readonly=c.readonly,
                )
            if route == "POST /accounts":
                fields("alias")
                id = uid()
                db.execute(
                    "insert into accounts values(?,?,?)", (c.owner, id, b["alias"])
                )
                return jsonify(account_id=id), 201
            if route == "PUT /accounts/{id}":
                fields("alias")
                require(
                    obj == a and request.headers.get("X-Account") == a, "NOT_FOUND", 404
                )
                db.execute(
                    "update accounts set alias=? where account_id=? and owner_id=?",
                    (b["alias"], a, c.owner),
                )
                return jsonify(account_id=a)
            if route == "POST /switch":
                fields("account_id")
                c.get(db, "accounts", b["account_id"], b["account_id"])
                db.execute(
                    "update plans set state='INVALIDATED' where state='PENDING' and account_id=?",
                    (a,),
                )
                c.active = b["account_id"]
                return jsonify(active=c.active)
            if route == "POST /lock":
                fields()
                db.execute(
                    "update jobs set state='CANCELLED',updated_at=? where state='QUEUED'",
                    (c.now(),),
                )
                c.live = False
                return jsonify(locked=True)
            require(
                a
                and request.headers.get("X-Account") == a
                and b.get("account_id", a) == a
                and request.args.get("account_id", a) == a,
                "NOT_FOUND",
                404,
            )

            def get(table, id=obj):
                return c.get(db, table, id)

            if route == "GET /overview":
                return jsonify(
                    drafts=db.execute(
                        "select draft_id,version from drafts where account_id=? order by rowid desc",
                        (a,),
                    ).fetchall(),
                    connections=db.execute(
                        "select connection_id,workspace_id,provider,enabled from connections where account_id=?",
                        (a,),
                    ).fetchall(),
                )
            if route == "POST /connections":
                fields("account_id provider")
                require(b["provider"] == "sim")
                require(c.sim, "CONNECTOR_DISABLED", 503)
                id = uid()
                db.execute(
                    "insert into connections values(?,?,?,'sim','demo',1,1)",
                    (*scope, id),
                )
                return jsonify(connection_id=id, status="SIMULATED"), 201
            if route == "POST /connections/{id}/revoke":
                fields()
                get("connections")
                db.execute(
                    "update connections set enabled=0,auth_epoch=auth_epoch+1 where connection_id=?",
                    (obj,),
                )
                db.execute(
                    "update jobs set state='BLOCKED',reason='ACCESS_REVOKED',updated_at=? where state='QUEUED' and plan_id in (select plan_id from plans where connection_id=?)",
                    (c.now(), obj),
                )
                return jsonify(local="BLOCKED", remote="NOT_APPLICABLE")
            if route in ("POST /drafts", "PUT /drafts/{id}"):
                if obj:
                    fields("base_version text")
                    require(
                        get("drafts")["version"] == b["base_version"],
                        "VERSION_CONFLICT",
                        409,
                    )
                    v = b["base_version"] + 1
                    db.execute("update drafts set version=? where draft_id=?", (v, obj))
                else:
                    fields("account_id text")
                    obj, v = uid(), 1
                    db.execute("insert into drafts values(?,?,?,?)", (*scope, obj, v))
                text = b["text"].replace("\r\n", "\n")
                require(len(text) <= 1000 and len(text.encode()) <= 4096)
                db.execute(
                    "insert into versions values(?,?,?,?,?)",
                    (*scope, obj, v, c.box.encrypt(text.encode())),
                )
                return jsonify(draft_id=obj, version=v), 201 if v == 1 else 200
            if route == "GET /drafts/{id}":
                d = get("drafts")
                return jsonify(version=d["version"], text=c.text(db, d), draft_id=obj)
            if route == "POST /search":
                fields("connection_id query" + (" cursor" if "cursor" in b else ""))
                c.connection(get("connections", b["connection_id"]))
                return jsonify(
                    results=[
                        dict(page_id=k, title=t, workspace_id=c.sim.workspace)
                        for k, t in c.sim.pages.items()
                        if b["query"].casefold() in t.casefold()
                    ][:20],
                    cursor=None,
                )
            if route == "POST /plans":
                fields("account_id connection_id draft_id version page_id operation")
                con = get("connections", b["connection_id"])
                c.connection(con, True)
                require(b["operation"] == "append_note" and b["page_id"] in c.sim.pages)
                d = get("drafts", b["draft_id"])
                require(d["version"] == b["version"], "VERSION_CONFLICT", 409)
                now = float(c.now())
                p = dict(
                    owner_id=c.owner,
                    account_id=a,
                    plan_id=uid(),
                    connection_id=con["connection_id"],
                    draft_id=d["draft_id"],
                    version=d["version"],
                    page_id=b["page_id"],
                    revision=c.sim.revision[b["page_id"]],
                    workspace_id=con["workspace_id"],
                    auth_epoch=con["auth_epoch"],
                    schema_id=c.sim.schema,
                    created_at=now,
                    expires_at=now + 300,
                )
                p["fingerprint"] = c.fingerprint(db, p)
                db.execute(
                    "insert into plans ("
                    + ",".join(p)
                    + ") values ("
                    + ",".join("?" for _ in p)
                    + ")",
                    tuple(p.values()),
                )
                p.update(
                    created_at=iso(now),
                    expires_at=iso(now + 300),
                    state="PENDING",
                    preview=c.text(db, d),
                    title=c.sim.pages[p["page_id"]],
                )
                return jsonify(p), 201
            if route == "POST /plans/{id}/approve":
                fields("fingerprint")
                job = c.approve(
                    db,
                    get("plans"),
                    request.headers.get("Idempotency-Key"),
                    b["fingerprint"],
                )
                return jsonify(public(get("jobs", job))), 202
            if route == "POST /plans/{id}/reject":
                fields()
                require(get("plans")["state"] == "PENDING", "PLAN_CONSUMED", 409)
                db.execute(
                    "update plans set state='REJECTED',decided_at=? where plan_id=?",
                    (c.now(), obj),
                )
                return jsonify(state="REJECTED")
            if route == "GET /jobs":
                cursor = request.args.get("cursor", "9223372036854775807")
                require(
                    cursor.isascii()
                    and cursor.isdigit()
                    and len(cursor) <= 19
                    and int(cursor) < 2**63
                )
                rows = db.execute(
                    "select rowid,* from jobs where account_id=? and rowid<? order by rowid desc limit 21",
                    (a, int(cursor)),
                ).fetchall()
                return jsonify(
                    jobs=list(map(public, rows[:20])),
                    cursor=str(rows[19]["rowid"]) if len(rows) > 20 else None,
                )
            if route in (
                "GET /jobs/{id}",
                "POST /jobs/{id}/cancel",
                "POST /jobs/{id}/reconcile",
            ):
                fields()
                j = get("jobs")
                if route.endswith("/cancel"):
                    require(j["state"] == "QUEUED", "TOO_LATE", 409)
                    c.move(db, j, "CANCELLED")
                if route.endswith("/reconcile"):
                    c.verify(db, j, get("plans", j["plan_id"]))
                return jsonify(public(get("jobs")))
            raise Error("NOT_FOUND", 404)

    return app


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--simulate", action="store_true")
    parser.add_argument("--restore", action="store_true")
    opts = parser.parse_args()
    os.umask(0o077)
    core = Core(
        "local.sqlite",
        os.environ["RUSA_DRAFT_KEY"].encode(),
        Simulator() if opts.simulate else None,
        restore=opts.restore,
    )
    pin = uid()
    app = create(core, pin)
    logging.getLogger("werkzeug").disabled = True

    def worker():
        while True:
            time.sleep(2)
            core.tick()

    from werkzeug.serving import make_server

    server = make_server("127.0.0.1", 8765, app, threaded=True)
    print("http://" + HOST, "Kode sekali pakai", pin, flush=True)
    threading.Thread(target=worker, daemon=True).start()
    server.serve_forever()
