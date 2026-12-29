"""Produce an allowlisted source archive for a pilot. Never bundle sessions or weights."""

import argparse
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FILES = [
    "README.md",
    "docs/SETUP.md",
    "docs/PILOT.md",
    "docs/REVIEW.md",
    "docs/BENCHMARK.md",
    "docs/review.png",
    "app.py",
    "routes.py",
    "example.py",
    "prepare.py",
    "evaluate.py",
    "measure_checks.py",
    "requirements.txt",
    "requirements-local.txt",
    "config/__init__.py",
    "config/config.py",
    "asr/__init__.py",
    "summarizer/__init__.py",
    "summarizer/local.py",
    "summarizer/jobs.py",
    "summarizer/checks.py",
    "summarizer/safety.py",
    "summarizer/speakers.py",
    "summarizer/docgen.py",
    "summarizer/summarizer.py",
    "templates/index.html",
    "templates/landscape.svg",
    "static/style.css",
    "static/session.js",
    "static/editor.js",
    "static/background.js",
    "static/pcm.js",
    "tests/test_app.py",
    "tests/test_checks.py",
    "tests/data/practice.json",
    "tests/data/unseen.json",
    "tests/browser_smoke.py",
    "tests/audio.test.cjs",
    "Setup Therapy Notes.command",
    "Start Therapy Notes.command",
    "Setup Therapy Notes.bat",
    "Start Therapy Notes.bat",
]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--preview", action="store_true", help="Keep the previous pilot archive intact"
    )
    name = "Preview" if parser.parse_args().preview else "Pilot"
    output = ROOT / "dist" / f"Therapy-Notes-{name}.zip"
    output.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for filename in FILES:
            archive.write(ROOT / filename, "Therapy Notes/" + filename)
    print(output)


if __name__ == "__main__":
    main()
