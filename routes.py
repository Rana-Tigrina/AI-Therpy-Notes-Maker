"""Stateless workflow. No patient filenames, session cookies or public download paths."""

import json
import logging
from io import BytesIO
from queue import Empty, Queue
from threading import Lock, Thread

from flask import Blueprint, Response, current_app, jsonify, request, send_file

from asr import transcribe
from config.config import WorkflowError
from example import DEMO, live_draft, scripted_draft
from summarizer.docgen import document, plain_text
from summarizer.jobs import cancel, job_id, track
from summarizer.local import available_gpu, local_model
from summarizer.summarizer import draft, review_cues, transcript_lines

api_bp = Blueprint("api", __name__)
busy = Lock()


def process(function, *args, **kwargs):
    if not busy.acquire(blocking=False):
        raise WorkflowError(
            "A session is processing. Wait for it to finish, then retry.", 409
        )
    try:
        return function(*args, **kwargs)
    finally:
        busy.release()


def run_local(function, *args):
    """Keep long requests alive. Protocol 2 adds numeric progress before the result."""
    protocol = request.headers.get("X-Stream")
    if protocol not in {"1", "2"}:
        return jsonify(process(function, *args))
    result = Queue()

    def report(done, total=None):
        result.put({"progress": {"done": done, "total": total}})

    options = {"progress": report} if protocol == "2" else {}

    def work():
        try:
            data = process(function, *args, **options)
        except WorkflowError as error:
            data = {"error": str(error)}
        except Exception as error:  # noqa: BLE001 - redact model and decoder failures at the response boundary
            logging.getLogger(__name__).error(
                "Local inference failed (%s)", type(error).__name__
            )
            data = {
                "error": "Processing failed. Check your models and try again or write manually."
            }
        result.put(data)

    def stream():
        yield b"\n"
        while True:
            try:
                data = result.get(timeout=10)
            except Empty:
                yield b"\n"
            else:
                yield json.dumps(data, ensure_ascii=False).encode() + b"\n"
                if "progress" not in data:
                    return

    Thread(target=work, daemon=False).start()
    return Response(
        stream(),
        mimetype="application/x-ndjson" if protocol == "2" else "application/json",
    )


def body():
    request.max_content_length = 1024**2
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise WorkflowError("Expected a JSON object.", 400)
    return data


@api_bp.post("/process_demo")
def demo():
    request.max_content_length = 4096
    if request.get_data():
        raise WorkflowError("Only the built-in example is available here.", 403)
    if current_app.config["DEMO"]:
        live = request.headers.get("X-Draft") == "live"
        return jsonify(process(live_draft) if live else scripted_draft())
    if request.headers.get("X-Note-Model") in (None, "scripted"):
        return jsonify(scripted_draft())
    # Local examples use the same installed-model choices, never user text.
    return run_local(
        generate,
        DEMO,
        request.headers.get("X-Note-Model"),
        None,
        request.headers.get("X-Use-GPU") == "1",
    )


@api_bp.post("/api/transcribe")
def speech():
    if request.mimetype != "application/octet-stream" or not request.content_length:
        raise WorkflowError("Choose an audio file first.", 400)
    stream = BytesIO(request.get_data(cache=False))
    return run_local(
        transcribe,
        stream,
        request.headers.get("X-Language", "auto"),
        request.headers.get("X-Speech-Model"),
    )


@api_bp.get("/api/acceleration")
def acceleration():
    if current_app.config["DEMO"]:
        raise WorkflowError("Not found.", 404)
    gpu = available_gpu()
    return jsonify(gpu=gpu[1] if gpu else None)


def generate(text, variant=None, identifier=None, use_gpu=False, progress=None):
    lines = transcript_lines(text)
    with track(identifier) as job, local_model(variant, job, use_gpu=use_gpu) as model:
        skipped = []
        items = draft(text, model, progress=progress, skipped=skipped)
    return {
        "skipped": skipped,
        "items": items,
        "lines": list(lines.values()),
        "cues": review_cues(lines, items),
    }


@api_bp.post("/api/draft")
def notes():
    payload = body()
    return run_local(
        generate,
        payload.get("text"),
        payload.get("model"),
        job_id(payload.get("id")),
        payload.get("gpu", False),
    )


@api_bp.post("/api/cues")
def cues():
    """Lines to read before signing. Works with no model installed."""
    lines = transcript_lines(body().get("text"))
    return jsonify(lines=list(lines.values()), cues=review_cues(lines, []))


@api_bp.post("/api/cancel")
def stop():
    cancel(job_id(body().get("id")))
    return jsonify(ok=True)


@api_bp.post("/api/export")
def export():
    return send_file(
        document(body()),
        as_attachment=True,
        download_name="therapy-note.docx",
        mimetype="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )


@api_bp.post("/api/text")
def text_export():
    return jsonify(text=plain_text(body()))
