# Therapy Notes

A single-user local workspace for turning a consented recording, transcript or therapist summary into an editable English progress note. It includes optional background transcription, evidence playback, a manual writing path and reviewed Word export.

**Start with a fictional pilot.** This is a documentation aid. It has no clinical validation, diagnosis function or risk screening capability. A therapist must verify speaker attribution, omissions, safety content, interventions and commitments. See [the therapist walkthrough](PILOT.md) and [review findings, sources and pilot criteria](REVIEW.md).

## Run locally

On a prepared Mac, double-click **Start Therapy Notes.command**. On Windows, run **Start Therapy Notes.bat**. Leave the terminal open. The app opens at [127.0.0.1:8765](http://127.0.0.1:8765/). Check that the header says **Local workspace**.

### One-time installation

Use a private computer, a recent browser and Python 3.12. On a Mac, uv can provide the Python runtime. Unzip the pilot archive first if using it. With internet access, run **Setup Therapy Notes.command** on macOS or **Setup Therapy Notes.bat** on Windows. The default setup downloads about 4 GB of models plus Python packages and the runtime. It checks downloaded model files against pinned SHA-256 values. No cloud credentials are needed.

For manual installation on macOS or Linux, run the following from the project folder.

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements-local.txt
.venv/bin/python prepare.py
.venv/bin/python app.py --open
```

In Windows PowerShell use the following commands.

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-local.txt
.venv\Scripts\python.exe prepare.py
.venv\Scripts\python.exe app.py --open
```

Setup can install llama.cpp b13580 on Apple Silicon, x64 Ubuntu and x64 Windows. It reuses a compatible installed `llama-server` if available. Other platforms need a compatible server on PATH or `LLAMA_SERVER` set to its path. The native workflow was tested on Apple Silicon. Windows and Linux installers still need device testing.

After setup, disconnect from the network and try a fictional case. The native application uses local files, PyAV decoding, CPU int8 faster-whisper, and one temporary llama.cpp process per draft. It does not need an external FFmpeg installation. For manual notes only, install `requirements.txt` and run the app without preparing any models.

## Choosing models

- **Speech** uses multilingual Whisper via SYSTRAN faster-whisper. The default is Whisper Large v3 Turbo. The speech selector lists installed models. Run `python prepare.py --speech small`, `--speech turbo` or `--speech both` in the virtual environment. Use the smaller option if memory is tight. Turbo is OpenAI Whisper Large v3 Turbo, distinct from Nyra CrisperWhisper 2.0 Turbo. See [the comparison](REVIEW.md).
- **Notes** use Qwen3 4B Instruct 2507 Q4_K_M in `models/notes.gguf`. For a local comparison, set `NOTE_GGUF` to a compatible instruction GGUF such as Nanbeige 4.3 3B Q4_K_M and restart. This does not download a model. Validate each alternative on the actual machine.
- An optional `.env` in the project root can specify `NOTE_GGUF`, `WHISPER_DIR` (a complete compatible CTranslate2 Whisper directory with tokenizer), `LLAMA_SERVER` or `PORT`. A custom speech directory replaces the built-in selector options. Never commit the file.
- The old `ASR_BACKEND`, `CRISPER_WHISPER_MODEL`, Gemini model overrides and public upload quota settings no longer control local inference. An existing `GEMINI_API_KEY` cannot activate a cloud fallback. Remove obsolete keys from local installations.

## What happens to a session

1. Confirm consent before recording, uploading or using session text. The application checks the confirmation on local data requests. The practice must keep its own consent records.
2. Choose a language or use detection. Audio is limited to 120 minutes and 200 MiB. Prefer a compressed recording for longer sessions. The optional background mode captures separate mono PCM blocks, preferably split during quiet periods. If a block fails, the app can process the full recording after stopping. Keep this tab and the computer awake. Check the microphone and available memory first.
3. Correct the transcript. Time markers refer to approximate segment starts. The tool cannot identify speakers. Add labels such as `Client:` and `Therapist:` when known. You can click a line and use the speaker buttons. Review Hindi, Hinglish and other code-switching carefully. Automatic detection can select the wrong language.
4. The note model reads up to 150,000 characters in overlapping excerpts with numbered lines. Output format, source IDs, digits and weekday references are checked. On a failed check the app retries once and then reports failure. Some risky statements are withheld or replaced with transcript quotations. Additional lines with English or Hindi cues for changes or actions are displayed separately when the relevant section lacks a citation. None of these checks prove meaning or completeness.
5. Compare against the full session, including uncited lines. Edit the draft and add your own observations. Only the reviewed note fields and optional metadata are exported. Original evidence panels are excluded. Quoted text inside editable fields will be included.
6. Download the unencrypted DOCX to approved private storage and verify it. Clear the session. Closing the tab loses unsaved work. There is no reload recovery. Stop the local server with Ctrl+C when finished.

### Data boundaries

Use the native app only on a trusted, private device. It has no multi-user login or remote-access protections. Keep loopback binding and avoid reverse proxies or public tunnels. The browser and local server process the content in memory. There are no application session files or content logs in the normal workflow. Clearing a tab cannot guarantee secure erasure of browser buffers, system swap, crash dumps or pending local jobs. Extensions, backups, clipboard history, synced folders and Word settings remain under device control.

**Upgrading an older installation** leaves existing audio, transcripts, downloads and logs in place. Review earlier `uploads/`, `transcript/`, `downloads/`, configured storage locations and logs under the practice’s retention policy. This update does not remove historical files or change a previously deployed website.

## Hosted demonstration

Vercel’s `api/index.py` always uses demo mode. The Docker image and Compose service are for this example too. They use a fixed fictional transcript with no editable inputs, microphone, custom file processing or export. Without a key the example is prewritten. Setting `GEMINI_API_KEY` in the hosted environment enables Gemini for the fixed text only. Calls can incur cost. Set provider limits before public exposure. For a local demo, run `PUBLIC_DEMO=1 .venv/bin/python app.py` or `docker compose up --build` at port 5000 for Docker.

The previous single-call audio, quota and public download API contract has been retired. Local clients use POST `/api/transcribe`, `/api/draft`, and `/api/export` with the consent header. The browser requests streaming for long inference and checks for an error object even after HTTP headers have arrived. The health endpoint is `/health`.

## Testing and handoff

```bash
.venv/bin/python -m unittest discover -s tests -v
node --test tests/audio.test.cjs
.venv/bin/python evaluate.py
.venv/bin/python package_pilot.py
```

With Python Playwright and Chromium installed, run `.venv/bin/python tests/browser_smoke.py` in the repository. Set `BROWSER_PATH` to use another Chromium executable. The unit tests use mocks and synthetic data. The capture tests require Node 20 or newer. The evaluator runs five fictional transcripts through the installed GGUF and prints draft items and source IDs for human scoring. The package builder writes `dist/Therapy-Notes-Pilot.zip` from an explicit file list. Distribute that source archive instead of copying a working directory. Models, session files, API keys and the virtual environment are excluded.

For setup issues, rerun the setup script to resume interrupted model downloads. If the checksum fails, investigate the source before replacing the affected model. If generation fails, keep the transcript open and use **Write manually**. If the microphone is unavailable, check the browser permission for the loopback address or upload a recording. Never include session data in bug reports.
