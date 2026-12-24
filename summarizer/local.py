"""A private llama.cpp process lives only for the duration of one draft."""

import json
import os
import re
import secrets
import socket
import subprocess
import time
from contextlib import contextmanager
from functools import lru_cache
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from config import config


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def server_env():
    return {
        k: v
        for k, v in os.environ.items()
        if not k.startswith(("LLAMA_", "GEMINI_", "HF_"))
    }


@lru_cache(maxsize=1)
def available_gpu():
    """Only offer local devices the installed runtime can actually address."""
    try:
        result = subprocess.run(
            [config.server_path(), "--list-devices"],
            env=server_env(),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            errors="replace",
            timeout=8,
            check=True,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    for line in result.stdout.splitlines():
        match = re.fullmatch(
            r"\s*((?:MTL|Metal|CUDA|Vulkan|ROCm|HIP|SYCL)\d+): (.+) \([1-9]\d* MiB, .*\)",
            line,
        )
        if match:
            return match.groups()
    return None


def device_args(use_gpu, weights):
    if use_gpu is False:
        return ["--device", "none", "--gpu-layers", "0", "--no-op-offload"]
    if use_gpu is not True:
        raise config.WorkflowError("Choose CPU or GPU for this draft.", 400)
    gpu = available_gpu()
    if not gpu:
        raise config.WorkflowError("GPU unavailable. Retry with CPU mode.", 400)
    args = ["--device", gpu[0], "--gpu-layers", "auto"]
    # Only the Qwen file with a prediction head showed a gain on Apple Metal.
    if weights == config.QWEN_MTP and gpu[0].startswith(("MTL", "Metal")):
        args += ["--spec-type", "draft-mtp", "--spec-draft-n-max", "2"]
    return args


@contextmanager
def local_model(variant=None, job=None, *, use_gpu=False):
    if not config.notes_ready():
        raise config.WorkflowError(
            "Install llama-server and the local note model first. You can still write notes manually.",
            503,
        )
    weights = config.note_path(variant)
    device = device_args(use_gpu, weights)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    secret = secrets.token_urlsafe(32)
    env = server_env()
    env["LLAMA_API_KEY"] = secret
    cmd = [
        config.server_path(),
        "--model",
        str(weights.resolve()),
        "--host",
        "127.0.0.1",
        "--port",
        str(port),
        "--parallel",
        "1",
        "--ctx-size",
        str(config.CONTEXT),
        *device,
        "--threads",
        str(config.CPU_THREADS),
        "--threads-batch",
        str(config.CPU_THREADS),
        "--batch-size",
        "256",
        "--ubatch-size",
        "128",
        "--reasoning",
        "off",
        "--offline",
        "--no-webui",
        "--no-slots",
        "--no-warmup",
        "--cache-ram",
        "0",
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
        if job:
            job.attach(process)
        for _ in range(600):
            if process.poll() is not None:
                if job and job.stopped:
                    raise config.WorkflowError("Draft stopped.", 409)
                raise config.WorkflowError(
                    "GPU startup failed. Retry with CPU mode."
                    if use_gpu
                    else "Failed to load local model. Check llama.cpp and the GGUF file.",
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
    except (OSError, EOFError) as error:
        if job and job.stopped:
            raise config.WorkflowError("Draft stopped.", 409) from None
        raise config.WorkflowError(
            "The local model stopped responding. Your transcript is still available. Continue manually or try a shorter summary.",
            503,
        ) from error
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
                # Reuse a shared prefix only inside this draft's single slot.
                "cache_prompt": True,
                "chat_template_kwargs": {"enable_thinking": False},
            },
        )
        choice = response["choices"][0]
        if choice["finish_reason"] != "stop":
            raise config.WorkflowError(
                "Generation stopped early. Shorten the transcript or draft manually."
            )
        return json.loads(choice["message"]["content"])
