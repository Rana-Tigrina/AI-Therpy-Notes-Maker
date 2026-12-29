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
        page.route(
            "**/api/acceleration", lambda route: route.fulfill(json={"gpu": "Test GPU"})
        )
        page.goto(local)
        # Simulate transport boundaries inside a UTF-8 sequence and a heartbeat.
        assert page.evaluate(r"""async ()=>{
            const rows='\n{"progress":{"done":18}}\n{"text":"शुक्रवार"}\n';
            const bytes=new TextEncoder().encode(rows);
            const stream=new ReadableStream({start(c){for(const byte of bytes)c.enqueue(Uint8Array.of(byte));c.close()}});
            let count;
            const data=await readUpdates(new Response(stream),p=>count=p.done);
            return count===18 && data.text==="शुक्रवार";
        }""")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.click('[data-tab="type"]')
        page.click("#enter")
        assert page.is_visible("#message")
        page.check("#consent")
        page.click("#enter")
        variants = page.locator("#noteModel option").evaluate_all(
            "items => items.filter(o => !o.disabled).map(o => o.value)"
        )
        assert set(variants) <= {"qwen35-4b", "nanbeige-3b"}
        if variants:
            page.wait_for_selector("#gpuChoice")
            assert not page.is_checked("#gpu")
            assert "Test GPU" in page.inner_text("#gpuChoice")
            if "nanbeige-3b" in variants:
                page.select_option("#noteModel", "nanbeige-3b")
                assert "mixed-language" in page.inner_text("#modelHelp")
            page.select_option("#noteModel", variants[0])
        if page.query_selector("#longSource"):
            page.fill("#source", "Fictional recording. " * 260)
            assert page.is_visible("#longSource")
        page.fill("#source", "[00:03] <b>example</b>")
        page.click('[data-role="Client"]')
        assert page.input_value("#source") == "[00:03] Client: <b>example</b>"
        page.click('[data-role="Therapist"]')
        assert page.input_value("#source") == "[00:03] Therapist: <b>example</b>"
        page.click("#manual")
        page.wait_for_selector("#review")
        assert page.locator("#original b").count() == 0
        page.evaluate("""() => {
            const r=document.createRange();
            r.selectNodeContents(document.querySelector("#original span"));
            const sel=window.getSelection();
            sel.removeAllRanges();
            sel.addRange(r);
        }""")
        page.select_option("#quoteTarget", "response")
        page.click("#quoteSelection")
        assert page.input_value("#response") == "“[00:03] Therapist: <b>example</b>”"
        page.fill("#response", "")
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
        page.click("#revise")
        page.fill("#source", "Client: changed wording.")
        page.click("#back")
        assert page.input_value("#plan") == "शुक्रवार" and page.is_disabled("#export")
        assert page.input_value("#observations") == "Observation from therapist"
        assert "changed wording" in page.inner_text("#original")
        # Keep edits on redraft, including a field deliberately emptied.
        if page.query_selector("#generate").is_enabled():
            devices = []

            def mock_draft(route):
                devices.append(route.request.post_data_json["gpu"])
                route.fulfill(
                    json={
                        "lines": [
                            "Client: changed wording.",
                            "Client: I'll call on Sunday.",
                        ],
                        "items": [
                            {
                                "section": key,
                                "note": value,
                                "sources": [
                                    {"line": 1, "text": "Client: changed wording."}
                                ],
                            }
                            for key, value in [
                                ("plan", "New draft"),
                                ("progress", "New progress"),
                            ]
                        ],
                        "cues": {"plan": [2]},
                    }
                )

            page.route("**/api/draft", mock_draft)
            page.click("#revise")
            page.check("#gpu")
            page.click("#generate")
            page.get_by_text("Draft ready.", exact=False).wait_for()
            assert page.input_value("#plan") == "शुक्रवार"
            assert page.input_value("#progress") == "New progress"
            page.fill("#progress", "")
            page.click("#revise")
            page.click("#generate")
            page.get_by_text("Draft ready.", exact=False).wait_for()
            assert devices == [True, False]
            assert not page.input_value("#progress")
            page.click("#evidence-plan .cue button")
            assert page.input_value("#plan") == "शुक्रवार\n“Client: I'll call on Sunday.”"
            page.click("#revise")
            page.fill("#source", "Client: correction")
            page.click("#back")
            assert not page.locator("#evidence-plan").inner_text()
            page.unroute("**/api/draft")
            held = []
            page.route("**/api/draft", lambda route: held.append(route))
            page.click("#revise")
            page.click("#generate")
            page.wait_for_selector("#stopDraft")
            assert page.is_disabled("#reviewed")
            page.fill("#concerns", "Started while drafting")
            page.fill("#observations", "During draft")
            mock_draft(held.pop())
            page.get_by_text("Draft ready.", exact=False).wait_for()
            assert page.input_value("#concerns") == "Started while drafting"
            assert page.input_value("#observations") == "During draft"
            page.click("#revise")
            page.click("#generate")
            page.click("#stopDraft")
            page.check("#reviewed")
            held.pop().fulfill(
                json={
                    "items": [
                        {"section": "safety", "note": "Late result", "sources": []}
                    ]
                }
            )
            page.wait_for_timeout(250)
            assert page.is_checked("#reviewed")
            assert not page.input_value("#safety")
            page.unroute("**/api/draft")
        page.click("#clear")
        page.wait_for_selector("#consent")
        assert not page.is_checked("#consent") and not page.input_value("#source")
        page.click("#quick")
        assert page.is_visible("#message")
        page.check("#consent")
        page.click("#quick")
        assert page.is_hidden("#original")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.select_option("#jump", "assessment")
        assert page.evaluate("document.activeElement.id") == "assessment"
        page.fill("#assessment", "Therapist wording")
        page.fill("#plan", "Friday")
        page.check("#reviewed")
        page.select_option("#format", "soap")
        assert page.is_disabled("#viewText")
        page.check("#reviewed")
        page.click("#viewText")
        page.wait_for_selector("#plain")
        text = page.input_value("#plain")
        assert (
            "SOAP progress note" in text
            and "Therapist wording" in text
            and "Friday" in text
        )
        assert "Objective" not in text
        page.select_option("#format", "dap")
        assert not page.input_value("#plain") and page.is_disabled("#export")
        assert page.input_value("#assessment") == "Therapist wording"
        if page.is_enabled("#record"):

            def mock_voice(route):
                assert route.request.headers["x-session-consent"] == "confirmed"
                assert len(route.request.post_data_buffer) > 100
                route.fulfill(
                    json={"language": "hi", "text": "[00:00] रविवार।\n[00:01] Test."}
                )

            page.route("**/api/transcribe", mock_voice)
            dictate = page.locator("#assessmentField .dictate")
            dictate.click()
            page.wait_for_selector("#stopVoice")
            page.click("#cancelVoice")
            assert page.input_value("#assessment") == "Therapist wording"
            dictate.click()
            page.wait_for_selector("#stopVoice")
            page.wait_for_timeout(800)
            page.click("#stopVoice")
            page.wait_for_selector("#spoken")
            assert page.input_value("#spoken") == "रविवार। Test."
            page.fill("#spoken", "रविवार।")
            page.click("#addVoice")
            assert page.input_value("#assessment") == "Therapist wording\nरविवार।"
            page.unroute("**/api/transcribe")
        page.click("#clear")
        page.wait_for_selector("#consent")
        assert not page.input_value("#assessment")
        if page.is_enabled("#record"):
            page.check("#consent")
            page.click("#record")
            page.get_by_text("Recording on this device", exact=True).wait_for()
            assert page.is_disabled("#consent")
            assert page.is_disabled("#speech")
            assert page.is_visible("#level")
            page.wait_for_timeout(1250)
            page.click("#mark")
            page.click("#pause")
            assert page.is_disabled("#mark")
            page.click("#pause")
            page.click("#record")
            page.wait_for_selector("#transcribe")
            assert page.locator("#bookmarks button").count() == 1
            page.click("#bookmarks button")
            from asr import decode

            data = page.evaluate(
                "async ()=>Array.from(new Uint8Array(await audio.arrayBuffer()))"
            )
            assert len(decode(BytesIO(bytes(data)))) > 0
            page.click("#clear")
            page.wait_for_selector("#consent")
        if variants:

            def sample_response(route):
                assert not route.request.post_data
                assert route.request.headers["x-note-model"] == variants[-1]
                assert route.request.headers["x-use-gpu"] == "1"
                route.fulfill(json={"items": [], "lines": ["Fictional sample"]})

            page.route("**/process_demo", sample_response)
            page.click("#sample")
            page.select_option("#noteModel", variants[-1])
            page.check("#gpu")
            page.click("#generate")
            page.wait_for_selector("#review")
            assert page.is_visible("#finish")
            page.unroute("**/process_demo")
            page.click("#clear")
            page.wait_for_selector("#consent")
        # The prewritten sample works with no model: four mistakes stay out.
        page.click("#sample")
        page.click("#generate")
        page.wait_for_selector("#review")
        assert "diary" not in page.input_value("#plan")
        assert "4 were held back" in page.inner_text("#checkSummary")
        assert "hurting myself" in page.inner_text("#mustRead")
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
