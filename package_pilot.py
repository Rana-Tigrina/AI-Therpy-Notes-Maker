"""Produce an allowlisted source archive for a pilot. Never bundle sessions or weights."""

import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FILES = [
    "README.md",
    "PILOT.md",
    "REVIEW.md",
    "app.py",
    "routes.py",
    "example.py",
    "prepare.py",
    "evaluate.py",
    "requirements.txt",
    "requirements-local.txt",
    "config/__init__.py",
    "config/config.py",
    "asr/__init__.py",
    "summarizer/__init__.py",
    "summarizer/local.py",
    "summarizer/docgen.py",
    "summarizer/summarizer.py",
    "templates/index.html",
    "static/style.css",
    "static/session.js",
    "static/background.js",
    "static/pcm.js",
    "tests/test_app.py",
    "tests/audio.test.cjs",
    "Setup Therapy Notes.command",
    "Start Therapy Notes.command",
    "Setup Therapy Notes.bat",
    "Start Therapy Notes.bat",
]


def main():
    output = ROOT / "dist" / "Therapy-Notes-Pilot.zip"
    output.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for filename in FILES:
            archive.write(ROOT / filename, "Therapy Notes/" + filename)
    print(output)


if __name__ == "__main__":
    main()
