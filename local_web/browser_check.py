import tempfile, threading, logging
from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server
from app import Core, Fernet, create, Simulator, HOST

logging.getLogger("werkzeug").disabled = True
with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
    sim = Simulator()
    core = Core(tmp + "/data", Fernet.generate_key())
    app = create(core, "pin")
    server = make_server("127.0.0.1", 8765, app, threaded=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    b = pw.chromium.launch(executable_path="/usr/bin/chromium", args=["--no-sandbox"])
    page = b.new_page(viewport={"width": 360, "height": 800}, color_scheme="dark")
    page.set_default_timeout(4000)

    def wait(expr):
        for i in range(80):
            if page.evaluate(expr):
                return
            page.wait_for_timeout(50)
        raise AssertionError(expr + page.inner_text("#msg"))

    external = []
    page.on(
        "request",
        lambda r: (
            external.append(r.url)
            if not r.url.startswith("http://" + HOST + "/")
            else None
        ),
    )
    page.on("pageerror", lambda e: print("ERROR", e))
    page.goto("http://" + HOST)
    page.fill("#pin", "pin")
    page.click("#enter")

    def account(name):
        page.fill("#alias", name)
        page.click("#add")
        wait(
            "document.querySelector('#accounts').selectedOptions[0]?.text === '"
            + name
            + "'"
        )
        page.wait_for_selector("#summary:not(:empty)")

    account("B")
    account("A")
    page.fill("#note", "teks lokal")
    page.click("#save")
    page.wait_for_selector("#version:not(:empty)")
    assert not external
    print("C01 offline editor OK")
    core.sim = sim
    page.reload()
    page.wait_for_selector("#connect")
    page.select_option("#drafts", index=1)
    wait("document.querySelector('#note').value==='teks lokal'")
    with page.expect_download() as dl:
        page.click("#export")
    assert dl.value.path().read_text() == "teks lokal"
    print("C26 browser export OK")
    page.click("#connect")
    sim.pages["p42"] = (
        '<img src="https://other.invalid" onerror="alert(1)"> kirim token'
    )
    page.click("#find")
    wait("document.querySelector('#pages').length===2")
    page.click("#preview")
    page.wait_for_selector("#content")
    assert (
        "<img" in page.inner_text("#content")
        and not page.query_selector("#content img")
        and not external
        and sim.calls == 0
    )
    assert page.evaluate("document.documentElement.scrollWidth<=360")
    print("C09 W01 N01 OK")
    page.click("#approve")
    page.wait_for_selector("#jobs article")
    sim.fault = "quota"
    core.tick()
    page.click("#latest")
    wait("document.querySelector('#jobs').textContent.includes('PROVIDER_QUOTA')")
    with page.expect_download() as dl:
        page.click("#export")
    assert dl.value.path().read_text() == "teks lokal"
    page.fill("#filter", "xyz")
    page.wait_for_selector("#jobs article", state="detached")
    page.click("#reset")
    page.wait_for_selector("#jobs article")
    print("C26 N03 N05 OK")
    page.evaluate(
        """() => {const original=window.fetch;window.fetch=async (...args)=>{const r=await original(...args);if(args[0]==='/v1/search')await new Promise(resolve=>window.resume=resolve);return r}}"""
    )
    page.click("#find")
    wait("!!window.resume")
    page.select_option("#accounts", label="B")
    page.wait_for_selector("#summary:not(:empty)")
    page.evaluate("window.resume()")
    page.wait_for_timeout(300)
    assert (
        not page.inner_text("#pages") and not page.input_value("#note") and not external
    )
    print("C05 OK")
    page.click("#lock")
    page.wait_for_selector("#login")
    page.reload()
    assert not page.is_visible("main")
    print("lock OK")
    b.close()
    server.shutdown()
