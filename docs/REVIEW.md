# Review and pilot evidence · 23 December 2026

> Written before the current sentence checks. For what the checks catch today, see the [README](../README.md#how-well-the-checks-work).

The historical Qwen comparisons below used Qwen3 4B unless a version is given. See the [8 GB CPU results](BENCHMARK.md) for the later nine-case run. The five-case runs below document the earlier pilot and used different runtime settings.

## What changed

| Area | Finding in the earlier project | Current behavior |
|---|---|---|
| Local mode | The ASR factory could fall back to Gemini. Note generation needed a Google API key regardless of where the audio was transcribed. | The native app uses a local speech model and starts a private llama.cpp process for each draft. No Google key or cloud fallback. |
| Files | Input filenames appeared in logs. Audio, transcripts and Word files persisted in three directories. Download URLs did not require a session. | Requests carry raw audio without filenames. No session database or application archive. Download returns reviewed fields from the current request. Original files, historical data and downloads are the operator’s responsibility. |
| Exposure | Debug server listened on all interfaces. The page loaded remote fonts and libraries, and displayed model output using HTML interpolation. | Native launcher binds to IPv4 loopback, checks the host and POST origin, and serves local assets. Model output uses text nodes and form values. No permissive CORS. |
| Demo | Public testing used real uploads. Quotas relied on a cookie and duration came from the browser. | Hosted app has a fixed fictional case. No uploaded content can reach Gemini through the application. The keyless example uses a labeled prewritten note. |
| Accuracy | The prompt requested transference, resistance, clinical reasoning and suggestions. A second model response could be accepted without schema validation. Some failures returned a downloadable placeholder. | Six supported sections, transcript references, explicit review, separate therapist observations and in-memory export. No automated diagnosis, recommendations or claim of clinical validation. |
| Full sessions | Public one-minute limits also applied to local defaults. | Local audio limit is 120 minutes or 200 MiB. The decoder counts samples. The browser can transcribe sections during recording. Long transcripts are packed with the model tokenizer with overlapping lines and without silent truncation. |

## Why direct review matters

A [simulation study of ambient scribes](https://www.sciencedirect.com/science/article/pii/S2949761225000999) traced transcription errors into clinical notes. A [scoping review of usability](https://pubmed.ncbi.nlm.nih.gov/41533034/) describes how editing and verification can consume the time saved. [Psychiatric care guidance from the APA](https://www.psychiatry.org/getattachment/162a6743-6035-4f44-8f41-18f030044a99/RD-AI-in-Psychiatric-Care.pdf) also discusses inaccuracies and clinician review. These sources informed transcript correction, evidence playback, an uncited-line filter, editable sections and approval after the last edit. They do not evaluate this tool or establish outcomes in Indian therapy practice.

## Models below 8B

| Candidate | Decision |
|---|---|
| [Qwen3 4B Instruct 2507](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507) | Retired local default. Multilingual, direct instruction responses, [quantized weights](https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF). Produced drafts in both English and Hindi-English text tests. |
| [Nanbeige 4.3 3B](https://huggingface.co/Nanbeige/Nanbeige4.3-3B) | Tested Q4_K_M with thinking disabled. Captured more detail on the sleep example. Failed the mixed-language fixture checks and added statements about missing content. Now installed as a pinned 4-bit option. |
| [Qwen3.5 4B](https://huggingface.co/Qwen/Qwen3.5-4B) | Tested Q4_K_M on nine initial cases and four additional examples. Now the default 4-bit model. See the [CPU results](BENCHMARK.md) for failures and timing. |
| [Gemma 3 4B IT](https://huggingface.co/google/gemma-3-4b-it) and [Phi 4 Mini Instruct](https://huggingface.co/microsoft/Phi-4-mini-instruct) | Other instruction-tuned options. Reviewed model cards only. General benchmarks do not establish therapy note quality. |
| [Sarvam 1 2B](https://huggingface.co/sarvamai/sarvam-1) | Strong Indian-language focus. Its base model needs downstream training for instruction following. |

### Speech recognition

The earlier configuration used the unpinned `crisperwhisper` package and `small`, which [Nyra’s current loader](https://github.com/nyrahealth/CrisperWhisper/blob/main/crisperwhisper/model.py) maps to CrisperWhisper 2.0 Small. The previous actual installed version is unknown.

- [CrisperWhisper 2.0 Small](https://huggingface.co/nyralabs/CrisperWhisper2.0_small) and [2.0 Turbo](https://huggingface.co/nyralabs/CrisperWhisper2.0_turbo) offer verbatim and intended modes. Their model cards describe multilingual support and require a separate license for commercial use. Turbo is the faster option according to Nyra. Neither was benchmarked here.
- [Nyra faster_CrisperWhisper](https://huggingface.co/nyralabs/faster_CrisperWhisper) is a CTranslate2 conversion under a noncommercial license. Nyra cautions that timestamp accuracy may differ. It is distinct from [SYSTRAN faster-whisper](https://github.com/SYSTRAN/faster-whisper), the inference engine used here.
- [Whisper Small](https://huggingface.co/Systran/faster-whisper-small) and [Whisper Large v3 Turbo](https://huggingface.co/openai/whisper-large-v3-turbo) are multilingual with MIT-licensed weights. Neither provides speaker identity. [Whisper’s model card](https://huggingface.co/openai/whisper-small) describes uneven performance between languages and potential hallucinations. Do not interpret fillers or missing speech as behavioral evidence.

**Speech choice.** This build defaults to Whisper Large v3 Turbo using [the CTranslate2 conversion](https://huggingface.co/dropbox-dash/faster-whisper-large-v3-turbo). The same synthetic Hindi recording said that sleep had improved, stress remained, Tuesday was unavailable and Friday was proposed. Small preserved the change of day but garbled several words around the sleep complaint. Turbo preserved the facts in this example with both Hindi selected and automatic detection. A run on the roughly ten-second clip took about 15 seconds with Hindi selected and 24 seconds with automatic detection, including model load. An eight-second English clip took about 10 seconds with Turbo and contained a minor tense error. The timings are illustrative. They do not predict performance in real Hindi-English conversations or establish a general speed ranking. The background recording trial used Small.

On the Hindi audio, transcription and summarization made different errors. Qwen initially translated मंगलवार as Monday, so the application rejected the draft. The prompt now adds English weekday hints to the model input only. Both singular and plural English weekday references are checked against the source. In a repeated end-to-end browser run Qwen kept Tuesday unavailable, Friday available, sleep improved and work stress ongoing. The reviewed Word file retained the Hindi edit. A weekday check cannot tell which day was accepted. Read the supporting lines.

## What the tests show

The machine was an Apple Silicon Mac with Python 3.12. Test speech was synthetic. No real session was used. Times vary with memory pressure, thermal state, competing processes and context length. These examples are deliberately small and are unsuitable for an accuracy rate.

Run `python evaluate.py` for nine fictional transcripts with source IDs and a human review checklist. A single warm-model run of the baseline extraction prompt took about 4–10 seconds per case for Qwen and 10–40 seconds for Nanbeige, including a rejected Nanbeige case. Cold start and transcription are additional. A 364-line stress case made from repeated passages took about two minutes in one run. Although both chunks were read, the model duplicated content and conflated two late events. That failure led to an explicit weekday check and uncited-line review.

The initial Qwen tests correctly captured several details but sometimes dropped the phone action or the improvement in sleep. One reversed a request into a refusal. A plan-first prompt improved one example but lost multiple other facts and was rejected. A second local rewrite recovered one missed phone commitment but repeated the false refusal, added redundant scheduling details and still missed a sleep improvement. The default therefore uses a single draft with targeted checks and one retry for invalid output.

The final five-case Qwen run returned four drafts. The adversarial request produced no draft after the unsupported diagnosis/refusal wording was withheld. Self-harm content was shown as a source quotation. The sleep case still missed details in the draft, but the separate line checks displayed the phone action and reported improvement for human review. The Hindi-English example retained the rescheduling and work stress, but the improvement in sleep needed checking. The cues use limited English and Hindi phrases. They can miss statements and flag irrelevant lines.

In a two-minute browser test, a synthetic Indian-English voice read a role play with an evening shift, diary refusal, a sleep experiment and a changed appointment. The microphone stream included a repeated extract, and the test exercised pause and resume. The first 90 seconds were transcribed locally before stopping. The exported document contained the edited observations, diary refusal, three-evening phone plan and Friday follow-up. The model treated a desired walk as an agreement and repeated the sleep experiment. The review UI now flags some tentative wording cited under agreed actions. It cannot determine consent, speaker identity or intent.

### Verification boundaries

The native workflow ran in headless Brave on macOS using loopback, synthetic speech, the real Whisper and Qwen engines and a DOCX reopened with python-docx. The public keyless demo was exercised in a browser and the Gemini request was tested with a mock. No live Gemini call, deployment, clinical session or practitioner time study was performed. Docker Compose configuration was checked. The local Docker daemon was unavailable for an image build.

## Editing and direct notes

A [study of speech recognition and editing](https://pmc.ncbi.nlm.nih.gov/articles/PMC6192791/) informed the explicit correction step. A short dictation goes into a preview and is appended only after the author checks it. A quick note skips session recording and the generative model. The app does not save drafts between sessions.

The [SOAP overview](https://www.ncbi.nlm.nih.gov/books/NBK482263/) and [DAP note handout](https://www.apsu.edu/writingcenter/writing-resources/data-notes-handout.pdf) informed the optional layouts. The field mapping is a convenience for review. A clinician must check the placement of mixed content such as interventions and safety discussion against local documentation requirements. Observations and assessment stay outside the note model.

The same review gate covers Word and plain text. Copying is opt-in. Clipboard history and sync can expose a copy outside the app. Recording bookmarks and source panels stay out of the export. Direct quotations added to editable fields are included. Corrections to the transcript invalidate old citations. Redrafting preserves edited and deliberately cleared sections.

## Pilot acceptance procedure

1. Start with scripted role plays in the intended language, accent and room. Include interruptions, code-switching, silence, several speakers, declined homework, an old event concerning a relative, and a corrected appointment. Also test a full-length fictional session on each target device.
2. Have a therapist independently write the expected facts, then compare transcript, draft and final document. Record errors separately for missing or invented content, negation, timing, speaker, self-harm attribution, intervention and agreed tasks. Check whether every evidence line supports the statement.
3. Measure time to a signed-off note, including correction and export, against the therapist’s usual process. A fast model alone does not demonstrate reduced burnout or higher capacity.
4. Stop the pilot for unsupported safety conclusions, attribution errors that survive review, missing important actions or unexpected data transfer. Recheck after any model or prompt change.
5. Before real use, have the practice review consent, minors and third parties, data retention, secure storage, access controls, local requirements and incident handling. This repository does not establish legal compliance, clinical validation or suitability for unsupervised use.
