"""One-time online installation. Session processing never calls this module."""

import argparse
import hashlib
import platform
import shutil
import tarfile
import tempfile
import zipfile
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from config import config

MODELS = config.MODELS
WHISPER_URL = "https://huggingface.co/Systran/faster-whisper-small/resolve/main/"
WHISPER_FILES = {
    "model.bin": "3e305921506d8872816023e4c273e75d2419fb89b24da97b4fe7bce14170d671",
    "config.json": "b55496ac7940a7ae47d2c01eab40edfd8701feec1229d9cce3b40014383fb828",
    "tokenizer.json": "fb7b63191e9bb045082c79fd742a3106a12c99513ab30df4a0d47fa6cb6fd0ab",
    "vocabulary.txt": "34ce3fe1c5041027b3f8d42912270993f986dbc4bb34cf27f951e34a1e453913",
}
TURBO_URL = "https://huggingface.co/dropbox-dash/faster-whisper-large-v3-turbo/resolve/0a363e9161cbc7ed1431c9597a8ceaf0c4f78fcf/"
TURBO_FILES = {
    "model.bin": "e76620f83d5f5b69efd3d87e3dc180c1bd21df9fbebacfd4335e5e1efcc018da",
    "config.json": "b0253ea6c0d3bea6b1e19e91a02acfd3b53f4467362efcb5a3e6b16c9b3a9b7e",
    "preprocessor_config.json": "7ccc62c6f2765af1f3b46c00c9b5894426835a05021c8b9c01eecb6dfb542711",
    "tokenizer.json": "297b13372ac43916285644fb9687add3cc62ee2a1adb60da3dc25cc94c1871fd",
    "vocabulary.json": "c69260f2ab26d659b7c398f9a2b2b48ed0df16c3b47d7326782fd9cba71690c1",
}
QWEN_URL = "https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF/resolve/a06e946bb6b655725eafa393f4a9745d460374c9/Qwen3-4B-Instruct-2507-Q4_K_M.gguf"
QWEN_HASH = "3605803b982cb64aead44f6c1b2ae36e3acdb41d8e46c8a94c6533bc4c67e597"
RUNTIMES = {
    ("Darwin", "arm64"): (
        "macos-arm64.tar.gz",
        "710cc6cd717256036c851746625bb401e9caa31cd598a3775ef5adf242ca3f82",
    ),
    ("Linux", "x86_64"): (
        "ubuntu-x64.tar.gz",
        "5efec2ff414a3d3ff1755a158a8332442ebd272bcf3e50a6995298c33d4fa05d",
    ),
    ("Windows", "amd64"): (
        "win-cpu-x64.zip",
        "227b0c48d9f150eaa96b9fe5f62cd58809cb7075fe365225db90bdf5d8e51159",
    ),
}


def verify(path, digest):
    with path.open("rb") as file:
        if hashlib.file_digest(file, "sha256").hexdigest() != digest:
            raise SystemExit(
                f"Checksum mismatch for {path.name}. Check the source before proceeding."
            )
    print(f"Verified {path.name}", flush=True)


def fetch(url, path, digest):
    if path.exists():
        verify(path, digest)
        return
    print(f"Downloading {path.name} …", flush=True)
    path.parent.mkdir(exist_ok=True, parents=True)
    partial = path.with_suffix(path.suffix + ".part")
    offset = partial.stat().st_size if partial.exists() else 0
    request = Request(url, headers={"Range": f"bytes={offset}-"} if offset else {})
    try:
        response = urlopen(request, timeout=120)
    except HTTPError as error:
        if error.code != 416 or not offset:
            raise
        # A previous run may have stopped during checksum verification.
        verify(partial, digest)
        partial.replace(path)
        return
    with response:
        append = response.status == 206 and response.headers.get(
            "Content-Range", ""
        ).startswith(f"bytes {offset}-")
        if response.status == 206 and not append:
            raise SystemExit("Unexpected download range. Please retry setup.")
        with partial.open("ab" if append else "wb") as file:
            while block := response.read(1024**2):
                file.write(block)
                if file.tell() >= 64 * 1024**2 and file.tell() // (1024**2) % 64 == 0:
                    print(f"  {file.tell() // (1024**2)} MiB", flush=True)
    verify(partial, digest)
    partial.replace(path)


def runtime():
    if shutil.which(config.SERVER):
        print("Using installed llama-server.")
        return
    target = RUNTIMES.get((platform.system(), platform.machine().lower()))
    if not target or config.SERVER != config.SERVER_NAME:
        raise SystemExit(
            "Install llama.cpp with llama-server on PATH or set LLAMA_SERVER."
        )
    name, digest = target
    url = (
        "https://github.com/ggml-org/llama.cpp/releases/download/b13580/llama-b13580-bin-"
        + name
    )
    with tempfile.TemporaryDirectory(dir=MODELS) as temp:
        archive = Path(temp) / name
        fetch(url, archive, digest)
        out = Path(temp) / "unpacked"
        if name.endswith(".zip"):
            with zipfile.ZipFile(archive) as file:
                file.extractall(out)
        else:
            with tarfile.open(archive) as file:
                file.extractall(out, filter="data")
        server = next(out.rglob(config.SERVER_NAME))
        server.parent.rename(MODELS / "runtime")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--speech", choices=("small", "turbo", "both"), default="turbo")
    args = parser.parse_args()
    MODELS.mkdir(exist_ok=True)
    runtime()
    if config.WEIGHTS == MODELS / "notes.gguf":
        fetch(QWEN_URL, config.WEIGHTS, QWEN_HASH)
    if not config.CUSTOM_SPEECH:
        if args.speech in {"small", "both"}:
            for name, digest in WHISPER_FILES.items():
                fetch(WHISPER_URL + name, MODELS / "whisper" / name, digest)
        if args.speech in {"turbo", "both"}:
            for name, digest in TURBO_FILES.items():
                fetch(TURBO_URL + name, MODELS / "whisper-turbo" / name, digest)
    if not config.notes_ready() or not config.audio_ready():
        raise SystemExit("Check your local paths and install requirements-local.txt.")
    print("Ready. Run app.py to start the local workspace.")


if __name__ == "__main__":
    main()
