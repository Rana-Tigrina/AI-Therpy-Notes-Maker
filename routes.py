"""Stateless workflow. No patient filenames, session cookies or public download paths."""

import json
import logging
from io import BytesIO
from queue import Empty, Queue
from threading import Lock, Thread

from flask import Blueprint, Response, current_app, jsonify, request, send_file

from asr import transcribe
from config.config import WorkflowError
from example import SAMPLE, public_draft
from summarizer.docgen import document
from summarizer.local import local_model
from summarizer.summarizer import draft, review_cues, transcript_lines

api_bp = Blueprint("api", __name__)
busy = Lock()


def process(function, *args):
    if not busy.acquire(blocking=False):
        raise WorkflowError(
            "A session is processing. Wait for it to finish, then retry.", 409
        )
    try:
        return function(*args)
    finally:
        busy.release()


def run_local(function, *args):
    """Stream whitespace while working so a long inference doesn't time out in the browser."""
    if request.headers.get("X-Stream") != "1":
        return jsonify(process(function, *args))
    result = Queue(maxsize=1)

    def work():
        try:
            data = process(function, *args)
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
                yield json.dumps(data, ensure_ascii=False).encode()
                return

    Thread(target=work, daemon=False).start()
    return Response(stream(), mimetype="application/json")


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
        return jsonify(items=process(public_draft))
    return run_local(generate, SAMPLE)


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


def generate(text):
    lines = transcript_lines(text)
    with local_model() as model:
        items = draft(text, model)
    return {
        "items": items,
        "lines": list(lines.values()),
        "cues": review_cues(lines, items),
    }


@api_bp.post("/api/draft")
def notes():
    return run_local(generate, body().get("text"))


@api_bp.post("/api/export")
def export():
    return send_file(
        document(body()),
        as_attachment=True,
        download_name="therapy-note.docx",
        mimetype="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )
