import os

from flask import Flask, jsonify, render_template, request
from werkzeug.exceptions import HTTPException

from asr import LANGUAGES
from config import config
from example import DEMO
from routes import api_bp
from summarizer.docgen import LAYOUTS
from summarizer.summarizer import SECTIONS


def create_app(demo=config.DEMO):
    app = Flask(__name__)
    app.config.update(DEMO=demo, MAX_CONTENT_LENGTH=4096 if demo else config.MAX_AUDIO)
    if not demo:
        app.config["TRUSTED_HOSTS"] = ["127.0.0.1", "localhost"]
    app.register_blueprint(api_bp)

    @app.before_request
    def protect():
        if request.endpoint == "static" and request.view_args.get("filename") not in {
            "style.css",
            "pcm.js",
            "background.js",
            "session.js",
            "editor.js",
        }:
            raise config.WorkflowError("Not found.", 404)
        if request.method == "POST":
            if not demo and request.headers.get(
                "Origin", request.host_url.rstrip("/")
            ) != request.host_url.rstrip("/"):
                raise config.WorkflowError(
                    "Please use the same browser address for this session.", 403
                )
            if demo and request.endpoint != "api.demo":
                raise config.WorkflowError(
                    "Public demo accepts only the built-in example.", 403
                )
            if (
                not demo
                and request.endpoint != "api.demo"
                and request.headers.get("X-Session-Consent")
                not in {"confirmed", "fictional"}
            ):
                raise config.WorkflowError("Confirm consent before processing.", 403)

    @app.after_request
    def privacy(response):
        response.headers.update(
            {
                "Cache-Control": "no-store",
                "Referrer-Policy": "no-referrer",
                "X-Content-Type-Options": "nosniff",
                "Permissions-Policy": "microphone=()" if demo else "microphone=(self)",
                "Content-Security-Policy": "default-src 'self'; media-src 'self' blob:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'",
            }
        )
        return response

    @app.errorhandler(Exception)
    def failed(error):
        if isinstance(error, config.WorkflowError):
            return jsonify(error=str(error)), error.status
        if isinstance(error, HTTPException):
            return jsonify(
                error="Input too large." if error.code == 413 else error.name
            ), error.code
        app.logger.error("Workflow failed (%s)", type(error).__name__)
        return jsonify(
            error="Processing failed. Check model setup or try again. No document was saved."
        ), 500

    @app.get("/")
    def home():
        return render_template(
            "index.html",
            demo=demo,
            live=demo and os.getenv("GEMINI_API_KEY"),
            sample=DEMO,
            sections=SECTIONS,
            layouts=LAYOUTS,
            languages=LANGUAGES,
            speech=config.installed_speech() if not demo else {},
            notes=config.installed_notes() if not demo else {},
            minutes=config.MAX_MINUTES,
            max_audio=config.MAX_AUDIO,
            max_text=config.MAX_TEXT,
        )

    @app.get("/health")
    def health():
        return jsonify(mode="demo" if demo else "local")

    @app.get("/favicon.ico")
    def favicon():
        return "", 204

    return app


app = create_app()

if __name__ == "__main__":
    import sys
    import webbrowser

    from waitress import create_server

    port = int(os.getenv("PORT", "8765"))
    print(f"Open http://127.0.0.1:{port}", flush=True)
    server = create_server(
        app,
        host="127.0.0.1",
        port=port,
        channel_timeout=3600,
        max_request_body_size=app.config["MAX_CONTENT_LENGTH"] + 1,
        inbuf_overflow=config.MAX_AUDIO + 1,
        outbuf_overflow=8**20,
    )
    if "--open" in sys.argv:
        webbrowser.open(f"http://127.0.0.1:{port}/")
    server.run()
