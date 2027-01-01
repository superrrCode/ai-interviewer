"""Optional local Chromium integration test; exercises actual UI and HTTP API."""
import os, socket, tempfile, subprocess, time, sys
from pathlib import Path
import urllib.request
from playwright.sync_api import sync_playwright, expect
from relayproof.core import ROOT
with tempfile.TemporaryDirectory() as d:
    with socket.socket() as sk:
        sk.bind(("127.0.0.1",0));port=sk.getsockname()[1]
    base=f"http://127.0.0.1:{port}"
    env={**os.environ,"RELAY_DB":str(Path(d)/"browser.db"),"RELAY_PORT":str(port)}
    server=subprocess.Popen([sys.executable,"-m","relayproof.api"],cwd=ROOT,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    try:
        for _ in range(50):
            try:
                urllib.request.urlopen(base,timeout=1).close();break
            except OSError: time.sleep(.1)
        else: raise RuntimeError("API failed to start")
        with sync_playwright() as p:
            executable=os.environ.get("CHROMIUM_PATH") or (p.chromium.executable_path if Path(p.chromium.executable_path).is_file() else "/usr/bin/chromium")
            browser=p.chromium.launch(executable_path=executable,headless=True)
            page=browser.new_page(viewport={"width":1440,"height":1100})
            errors=[];page.on("pageerror",lambda err:errors.append(str(err)))
            page.goto(base);expect(page.get_by_text("No cases yet.")).to_be_visible()
            page.get_by_role("button",name="Submit action proposal").click()
            expect(page.get_by_text("approval",exact=True)).to_be_visible()
            page.get_by_role("button",name="Approve",exact=True).click()
            expect(page.get_by_text("queued",exact=True)).to_be_visible()
            page.get_by_role("button",name="Process one job").click()
            expect(page.get_by_text("done",exact=True).first).to_be_visible()
            page.get_by_role("button",name="Policy denial").click()
            page.get_by_role("button",name="Submit action proposal").click()
            expect(page.get_by_text("denied",exact=True)).to_be_visible()
            page.get_by_role("button",name="Verify",exact=True).click()
            expect(page.get_by_text("Trace checks passed",exact=False)).to_be_visible()
            assert not errors,errors
            if os.environ.get("RELAY_SCREENSHOT"): page.screenshot(path=os.environ["RELAY_SCREENSHOT"],full_page=True)
            page.set_viewport_size({"width":390,"height":844})
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"),"horizontal overflow"
            page.set_viewport_size({"width":1440,"height":1100})
            page.goto(base+"/release")
            expect(page.locator("#candidate")).to_have_value("all-regressions")
            page.get_by_role("button",name="Run comparison").click()
            expect(page.locator("#gate strong")).to_have_text("BLOCK")
            expect(page.locator("#regressions")).to_have_text("6")
            expect(page.get_by_text("Refund retry after a lost response")).to_be_visible()
            with page.expect_download() as download:
                page.get_by_role("button",name="Export JSON report").click()
            assert download.value.suggested_filename=="relayproof-all-regressions-42.json"
            page.locator("#candidate").select_option("safe")
            page.get_by_role("button",name="Run comparison").click()
            expect(page.locator("#gate strong")).to_have_text("ALLOW")
            expect(page.locator("#pass")).to_have_text("6")
            page.set_viewport_size({"width":390,"height":844})
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"), "release page overflow"
            assert not errors,errors
            if os.environ.get("RELAY_RELEASE_SCREENSHOT"): page.screenshot(path=os.environ["RELAY_RELEASE_SCREENSHOT"],full_page=True)
            browser.close()
        print("Browser smoke: approval → processing → policy denial → trace verification; release compare → JSON download → safe release; both mobile width checks passed.")
    finally:
        server.terminate();server.wait(timeout=10)
