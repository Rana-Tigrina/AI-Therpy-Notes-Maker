"""A private llama.cpp process lives only for the duration of one draft."""

import json
import os
import secrets
import socket
import subprocess
import time
from contextlib import contextmanager
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from config import config


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


@contextmanager
def local_model():
    if not config.notes_ready():
        raise config.WorkflowError(
            "Install llama-server and the local note model first. You can still write notes manually.",
            503,
        )
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    secret = secrets.token_urlsafe(32)
    env = {
        k: v
        for k, v in os.environ.items()
        if not k.startswith(("LLAMA_", "GEMINI_", "HF_"))
    }
    env["LLAMA_API_KEY"] = secret
    cmd = [
        config.SERVER,
        "--model",
        str(config.WEIGHTS.resolve()),
        "--host",
        "127.0.0.1",
        "--port",
        str(port),
        "--parallel",
        "1",
        "--ctx-size",
        "8192",
        "--reasoning",
        "off",
        "--offline",
        "--no-webui",
        "--no-slots",
        "--no-cache-prompt",
        "--log-disable",
    ]
    opener = build_opener(ProxyHandler({}), NoRedirect())

    def call(path, payload=None):
        data = (
            json.dumps(payload, ensure_ascii=False).encode()
            if payload is not None
            else None
        )
        request = Request(
            f"http://127.0.0.1:{port}/{path}",
            data=data,
            headers={
                "Content-Type": "application/json",
                "Authorization": "Bearer " + secret,
            },
        )
        with opener.open(request, timeout=300 if data else 1) as result:
            return json.load(result)

    process = subprocess.Popen(
        cmd, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    )
    try:
        for _ in range(600):
            if process.poll() is not None:
                raise config.WorkflowError(
                    "Failed to load local model. Check llama.cpp and the GGUF file.",
                    503,
                )
            try:
                if call("health").get("status") == "ok" and process.poll() is None:
                    break
            except OSError:
                pass
            time.sleep(0.15)
        else:
            raise config.WorkflowError(
                "Local model could not start. Check the GGUF, llama.cpp version and available memory.",
                503,
            )
        yield LocalModel(call)
    finally:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


class LocalModel:
    def __init__(self, call):
        self.call = call

    def count(self, text):
        return len(self.call("tokenize", {"content": text})["tokens"])

    def generate(self, system, source, schema):
        response = self.call(
            "v1/chat/completions",
            {
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": source},
                ],
                "response_format": {
                    "type": "json_schema",
                    "json_schema": {"name": "progress_note", "schema": schema},
                },
                "temperature": 0,
                "max_tokens": 1600,
                "cache_prompt": False,
                "chat_template_kwargs": {"enable_thinking": False},
            },
        )
        choice = response["choices"][0]
        if choice["finish_reason"] != "stop":
            raise config.WorkflowError(
                "Generation stopped early. Shorten the transcript or draft manually."
            )
        return json.loads(choice["message"]["content"])
