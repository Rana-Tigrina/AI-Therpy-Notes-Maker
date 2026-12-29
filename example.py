"""Entirely fictional. The public demo never takes input from the browser."""

SAMPLE = """Client: Since my shift changed, I keep thinking about work at bedtime.
Client: I slept better on the two evenings when I put my phone away early.
Therapist: Let's try one minute of slow breathing together.
Client: My shoulders feel a little more relaxed now.
Therapist: Would you like to keep a sleep diary?
Client: No, not this week. I'll put my phone away before bed on work nights.
Therapist: Let's review how that goes at our next session.
Client: Yes, let's do that."""


# The demonstration session. The draft below was written by hand, not by a model:
# five sentences are right and four are planted mistakes. The checks are real.
DEMO = """Therapist: How have things been since last week?
Client: Work is still a lot. My manager moved the deadline again and I stay late most days.
Client: I'm sleeping a bit better though. I tried the breathing four times. Sorry, twice, not four.
Therapist: Twice is a real start. What was it like?
Client: Strange at first, then my shoulders dropped and I felt calmer.
Client: My brother has been off sick with depression, so Mum calls me every night about him.
Therapist: That is a lot to carry. Does it ever feel too heavy?
Client: Kabhi kabhi, but I'm not thinking of hurting myself. I just get tired.
Therapist: Thank you for telling me. Would you like to keep a sleep diary this week?
Client: No, not a diary. I'll leave my phone outside the bedroom on work nights.
Therapist: Good. Shall we meet on Thursday at five?
Client: Thursday works."""

SCRIPTED = [
    ("concerns", [2], "The client stays late at work most days after the deadline moved again."),
    ("concerns", [6], "The client has been off sick with depression."),
    ("progress", [3], "The client is sleeping a little better."),
    ("progress", [3], "The client tried the breathing exercise four times."),
    ("interventions", [4, 5], "The therapist used CBT to challenge negative thoughts."),
    ("response", [5], "The client found the breathing strange at first and then felt calmer."),
    ("plan", [9, 10], "The client will keep a sleep diary this week."),
    ("plan", [10], "The client will leave their phone outside the bedroom on work nights."),
    ("plan", [11, 12], "They will meet on Thursday at 5."),
]  # fmt: skip


def scripted_draft():
    """Run the prewritten draft through the same checks a model's draft gets."""
    from summarizer.summarizer import review_cues, transcript_lines, validate

    lines = transcript_lines(DEMO)
    result = {
        "items": [{"section": s, "lines": n, "note": t} for s, n, t in SCRIPTED]
    }
    items = list(validate(result, lines))
    return {
        "items": items,
        "lines": list(lines.values()),
        "cues": review_cues(lines, items),
        "skipped": [],
        "scripted": True,
    }


def live_draft():
    """Hosted demo only. Sends the fixed fictional session, never visitor input."""
    import json
    import os
    from urllib.request import Request, urlopen

    from config.config import WorkflowError
    from summarizer.speakers import roles
    from summarizer.summarizer import (
        SCHEMA,
        SYSTEM,
        encode,
        review_cues,
        transcript_lines,
        validate,
    )

    key = os.getenv("GEMINI_API_KEY")
    if not key:
        raise WorkflowError("Live drafting is not set up here.", 404)
    lines = transcript_lines(DEMO)
    body = {
        "systemInstruction": {"parts": [{"text": SYSTEM}]},
        "contents": [{"parts": [{"text": encode(lines, roles(lines))}]}],
        "generationConfig": {
            "temperature": 0,
            "responseMimeType": "application/json",
            "responseJsonSchema": SCHEMA,
        },
    }
    model = os.getenv("GEMINI_MODEL", "gemini-3.1-flash-lite")
    request = Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "x-goog-api-key": key},
    )
    try:
        with urlopen(request, timeout=40) as response:
            candidate = json.load(response)["candidates"][0]
        if candidate["finishReason"] != "STOP":
            raise WorkflowError("stopped early")
        result = json.loads(candidate["content"]["parts"][0]["text"])
        items = list(validate(result, lines))
    except (OSError, KeyError, IndexError, ValueError, WorkflowError):
        items = []
    if not items:
        raise WorkflowError("The live draft is unavailable now. Try the prewritten one.", 503)
    return {
        "items": items,
        "lines": list(lines.values()),
        "cues": review_cues(lines, items),
        "skipped": [],
    }
