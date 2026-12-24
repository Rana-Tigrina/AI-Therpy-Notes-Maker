"""Two disjoint modes. No local request uses a remote model."""

import os
import shutil
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")
DEMO = bool(
    os.getenv("VERCEL")
    or os.getenv("AWS_LAMBDA_FUNCTION_NAME")
    or os.getenv("PUBLIC_DEMO") == "1"
)
MODELS = ROOT / "models"
QWEN_MTP = MODELS / "Qwen3.5-4B-MTP-Q4_K_M.gguf"
QWEN_PLAIN = MODELS / "Qwen3.5-4B-Q4_K_M.gguf"
NOTE_MODELS = {
    "qwen35-4b": ("Qwen 3.5 4B", QWEN_MTP),
    "nanbeige-3b": ("Nanbeige 4.3 3B", MODELS / "nanbeige.gguf"),
}

CUSTOM_SPEECH = os.getenv("WHISPER_DIR")
SPEECH_MODELS = (
    {"custom": ("Local speech model", Path(CUSTOM_SPEECH))}
    if CUSTOM_SPEECH
    else {
        "turbo": ("Whisper Large v3 Turbo", MODELS / "whisper-turbo"),
        "small": ("Whisper Small", MODELS / "whisper"),
    }
)

SERVER_NAME = "llama-server.exe" if os.name == "nt" else "llama-server"
BUNDLED = MODELS / "runtime" / SERVER_NAME
MAX_AUDIO = 200 * 1024**2
MAX_MINUTES = 120
MAX_TEXT = 150_000
# Reserve room for the template, instructions and generated JSON in every excerpt.
CONTEXT = 6144
SOURCE_TOKENS = 3800
CPU_THREADS = min(4, os.cpu_count() or 1)


def server_path():
    # Setup can install a bundled runtime after this module has been imported.
    return os.getenv("LLAMA_SERVER") or (
        str(BUNDLED) if BUNDLED.is_file() else SERVER_NAME
    )


def installed_weights(key):
    path = NOTE_MODELS[key][1]
    if path == QWEN_MTP and not path.is_file():
        return QWEN_PLAIN  # Existing 4-bit installs still work without MTP.
    return path


def installed_notes():
    if not shutil.which(server_path()):
        return {}
    return {
        key: label
        for key, (label, _) in NOTE_MODELS.items()
        if installed_weights(key).is_file()
    }


def notes_ready():
    return bool(installed_notes())


def note_path(variant=None):
    installed = installed_notes()
    if variant is None:
        variant = next(iter(installed), None)
    if not isinstance(variant, str) or variant not in installed:
        raise WorkflowError("Select an installed local note model.", 400)
    return installed_weights(variant)


def installed_speech():
    from importlib.util import find_spec

    if not find_spec("faster_whisper"):
        return {}
    return {
        key: label
        for key, (label, path) in SPEECH_MODELS.items()
        if all(
            (path / f).is_file() for f in ("model.bin", "tokenizer.json", "config.json")
        )
        and (
            key != "turbo"
            or (
                (path / "model.bin").stat().st_size == 1617884929
                and (path / "preprocessor_config.json").is_file()
            )
        )
    }


def audio_ready():
    return bool(installed_speech())


class WorkflowError(Exception):
    def __init__(self, message, status=422):
        super().__init__(message)
        self.status = status
