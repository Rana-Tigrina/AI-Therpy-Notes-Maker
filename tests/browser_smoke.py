"""Optional headless smoke test. Run with Playwright and a Chromium installation."""

import os
import sys
from io import BytesIO
from pathlib import Path
from threading import Thread

from docx import Document
from playwright.sync_api import sync_playwright
from waitress import create_server

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import create_app


def launch(demo):
    server = create_server(create_app(demo), host="127.0.0.1", port=0)
    Thread(target=server.run, daemon=True).start()
    return f"http://127.0.0.1:{server.effective_port}/"


def main():
    os.environ.pop("GEMINI_API_KEY", None)
    local, public = launch(False), launch(True)
    errors = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            executable_path=os.getenv("BROWSER_PATH"),
            headless=True,
            args=[
                "--use-fake-device-for-media-stream",
                "--use-fake-ui-for-media-stream",
                "--disable-background-networking",
            ],
        )
        page = browser.new_page(viewport={"width": 375, "height": 812})
        page.on("pageerror", lambda e: errors.append(e.stack))
        page.on("dialog", lambda dialog: dialog.accept())
        page.set_default_timeout(12000)
        page.goto(local)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.click('[data-tab="type"]')
        page.click("#enter")
        assert page.is_visible("#message")
        page.check("#consent")
        page.click("#enter")
        page.fill("#source", "[00:03] <b>example</b>")
        page.click('[data-role="Client"]')
        assert page.input_value("#source") == "[00:03] Client: <b>example</b>"
        page.click('[data-role="Therapist"]')
        assert page.input_value("#source") == "[00:03] Therapist: <b>example</b>"
        page.click("#manual")
        assert page.locator("#original b").count() == 0
        page.fill("#observations", "Observation from therapist")
        page.fill("#plan", "शुक्रवार")
        page.check("#reviewed")
        page.fill("#find", "example")
        assert "example" in page.inner_text("#original")
        assert page.is_checked("#reviewed")
        page.fill("#reference", "EXAMPLE")
        assert page.is_disabled("#export")
        page.check("#reviewed")
        with page.expect_download() as download:
            page.click("#export")
        doc = Document(BytesIO(download.value.path().read_bytes()))
        paragraphs = [p.text for p in doc.paragraphs]
        assert "शुक्रवार" in paragraphs and "Observation from therapist" in paragraphs
        assert not any("example</b>" in text for text in paragraphs)
        page.click("#clear")
        page.wait_for_selector("#record")
        assert not page.is_checked("#consent") and not page.input_value("#source")
        if page.is_enabled("#record"):
            page.check("#consent")
            page.click("#record")
            page.get_by_text("Recording on this device", exact=True).wait_for()
            assert page.is_disabled("#consent")
            assert page.is_disabled("#speech")
            assert page.is_visible("#level")
            page.wait_for_timeout(1250)
            page.click("#pause")
            page.click("#pause")
            page.click("#record")
            page.wait_for_selector("#transcribe")
            from asr import decode

            data = page.evaluate(
                "async ()=>Array.from(new Uint8Array(await audio.arrayBuffer()))"
            )
            assert len(decode(BytesIO(bytes(data)))) > 0
            page.click("#clear")
            page.wait_for_selector("#record")
        page.goto(public)
        page.click("#sample")
        page.click("#generate")
        page.wait_for_selector("#review")
        assert page.locator("#export").count() == 0
        assert not errors, errors
        browser.close()
        print("Browser checks passed.")


if __name__ == "__main__":
    main()
