# Therapy Notes

Turns a therapy session into a draft progress, SOAP or DAP note on your own computer, and shows which sentences not to trust.

![The review screen: right sentences are in the note, a planted mistake is held back with its reason and source line](docs/review.png)

## The problem

Therapists write a note after every session. An AI model can draft one from a transcript, but small models get details wrong in ways that read well: a lost "not", a brother's illness written as the client's, a sleep diary the client turned down written as agreed. In a clinical record that is worse than no draft.

## What it does

1. **Listen or paste.** Record, upload or paste a session. Speech recognition (Whisper) runs on this computer.
2. **Draft.** A small local model (4-bit, 3B to 4B, through llama.cpp) writes short sentences. Each one must cite its transcript lines.
3. **Check.** Plain code compares every sentence with the lines it cites. A doubtful sentence stays out of the note, with the reason and the source beside it. The therapist can use it, quote the source or ignore it.
4. **Point.** Lines that mention self-harm, abuse or not wanting to be alive are listed above the note, even with no model installed. Safety wording is only ever quoted, never summarised.
5. **Sign.** The therapist edits, confirms and exports to Word or plain text. The assessment is always left to the therapist.

No session text leaves the computer, and nothing is saved until you export.

## Try it in two minutes

No model download is needed. You need Python 3.12 or newer.

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python app.py --open
```

Choose **Use sample transcript**, then **See the checked draft**. The sample is a made-up session with a prewritten draft. Four of its nine sentences are wrong on purpose. The checks that catch them are the real ones.

For recording and local drafting, follow [Setup](docs/SETUP.md). It downloads up to 7.3 GB.

## How well the checks work

Measured on made-up note sentences and spoken lines in English, Hindi and Hinglish. The "unseen" rows were written separately and were not used to build the rules.

| Unseen set | Before the current checks | Now |
|---|---:|---:|
| Right sentences that reach the note | 27 of 110 | 87 of 110 |
| Sessions where one bad sentence lost the whole draft | 14 of 30 | 0 of 30 |
| Wrong sentences that reach the note | 32 of 90 | 22 of 90 |
| Safety lines pointed out | 7 of 50 | 32 of 50 |
| Ordinary lines pointed out by mistake | 0 of 50 | 2 of 50 |

Run `.venv/bin/python measure_checks.py` to repeat the "Now" column. The data is in [tests/data](tests/data).

## Limits

- **About one wrong sentence in four still gets through, and about one safety line in three is missed.** The checks are word rules. They are weakest when a sentence is about a relative, or when the speaker corrects themself. The therapist must read the whole transcript.
- The test sentences are synthetic, written by a language model. No therapist has reviewed them, and no real session was used.
- These scores are for the checks, not for the notes a model writes. [Model speed and example outputs](docs/BENCHMARK.md) are reported separately.
- It cannot tell who is speaking. Label the lines, for example `Client:` and `Therapist:`, or use names or initials.
- It is not clinically validated, it is not a risk screen, and it has no login for several users.

## How it is built

| Part | Where |
|---|---|
| Web app and routes (Flask) | `app.py`, `routes.py` |
| Speech to text | `asr/` |
| Prompt, excerpts, source links | `summarizer/summarizer.py` |
| Who is speaking | `summarizer/speakers.py` |
| Sentence checks | `summarizer/checks.py` |
| Safety word list | `summarizer/safety.py` |
| Word and text export | `summarizer/docgen.py` |
| Local model process | `summarizer/local.py` |

Tests: `.venv/bin/python -m unittest discover -s tests` and `node --test tests/audio.test.cjs`.

More: [setup and reference](docs/SETUP.md), [first session for therapists](docs/PILOT.md), [design review and sources](docs/REVIEW.md), [speed tests](docs/BENCHMARK.md).
