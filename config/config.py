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
WEIGHTS = Path(os.getenv("NOTE_GGUF", MODELS / "notes.gguf"))
CUSTOM_SPEECH = os.getenv("WHISPER_DIR")
SPEECH_MODELS = (
    {"custom": ("Local speech model", Path(CUSTOM_SPEECH))}
    if CUSTOM_SPEECH
    else {
        "turbo": ("Whisper Large v3 Turbo", MODELS / "whisper-turbo"),
        "small": ("Whisper Small", MODELS / "whisper"),
    }
)
NOTE_LABEL = "Qwen3 4B Instruct" if WEIGHTS == MODELS / "notes.gguf" else WEIGHTS.name
SERVER_NAME = "llama-server.exe" if os.name == "nt" else "llama-server"
BUNDLED = MODELS / "runtime" / SERVER_NAME
SERVER = os.getenv("LLAMA_SERVER") or (
    str(BUNDLED) if BUNDLED.is_file() else SERVER_NAME
)
MAX_AUDIO = 200 * 1024**2
MAX_MINUTES = 120
MAX_TEXT = 150_000


def notes_ready():
    return WEIGHTS.is_file() and bool(shutil.which(SERVER))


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
