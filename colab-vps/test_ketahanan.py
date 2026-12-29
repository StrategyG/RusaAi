import json, pathlib, sys, tempfile
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from ketahanan import checkpoint, restore, heartbeat, is_stale, supervise

def main():
    with tempfile.TemporaryDirectory() as d:
        d = pathlib.Path(d)
        ws, ck = d / "ws", d / "ck"
        (ws / "sub").mkdir(parents=True)
        (ws / "a.txt").write_text("halo")
        (ws / "sub" / "b.txt").write_text("dunia")
        (ws / ".venv").mkdir(); (ws / ".venv" / "x").write_text("skip")
        checkpoint(ws, ck, epoch=1)
        (ws / "a.txt").write_text("v2")
        checkpoint(ws, ck, epoch=2)
        assert (ck / "checkpoint-1.tar.gz").exists()
        assert (ck / "checkpoint-2.tar.gz").exists()
        # rusak generasi 1 -> restore jatuh ke generasi 2
        p = ck / "checkpoint-1.tar.gz"
        p.write_bytes(p.read_bytes()[:-10] + b"XXXXXXXXXX")
        dest = d / "pulih"
        m = restore(ck, dest)
        assert m and m["generation"] == 2 and m["epoch"] == 1, m
        assert (dest / "a.txt").read_text() == "halo"
        assert not (dest / ".venv").exists()
        # heartbeat + stale
        hb = d / "status.json"
        heartbeat(hb, {"urls": {"rusaai": "https://contoh"}})
        assert not is_stale(hb, 900)
        data = json.loads(hb.read_text()); data["ts"] -= 10000
        hb.write_text(json.dumps(data))
        assert is_stale(hb, 900)
        # supervise: gagal 2x lalu sukses
        calls = {"n": 0}
        class R: returncode = 1
        def runner(cmd):
            calls["n"] += 1
            r = R(); r.returncode = 0 if calls["n"] >= 3 else 1; return r
        assert supervise(["x"], sleep=lambda s: None, runner=runner) == 0
        assert calls["n"] == 3
    print("PASS 6/6: checkpoint 2 generasi, sha-jatuh-ke-gen2, restore isi, "
          "skip .venv, heartbeat stale, supervise backoff")

if __name__ == "__main__":
    main()
