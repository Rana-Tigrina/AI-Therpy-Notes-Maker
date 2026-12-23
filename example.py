"""Entirely fictional. The public demo never takes input from the browser."""

SAMPLE = """Client: Since my shift changed, I keep thinking about work at bedtime.
Client: I slept better on the two evenings when I put my phone away early.
Therapist: Let's try one minute of slow breathing together.
Client: My shoulders feel a little more relaxed now.
Therapist: Would you like to keep a sleep diary?
Client: No, not this week. I'll put my phone away before bed on work nights.
Therapist: Let's review how that goes at our next session.
Client: Yes, let's do that."""


def public_draft():
    """Only this hardcoded fictional text is eligible for hosted inference."""
    import json
    import os
    from urllib.request import Request, urlopen

    from config.config import WorkflowError
    from summarizer.summarizer import SCHEMA, SYSTEM, encode, transcript_lines, validate

    lines = transcript_lines(SAMPLE)
    key = os.getenv("GEMINI_API_KEY")
    if key:
        body = {
            "systemInstruction": {"parts": [{"text": SYSTEM}]},
            "contents": [{"parts": [{"text": encode(lines)}]}],
            "generationConfig": {
                "temperature": 0,
                "responseMimeType": "application/json",
                "responseJsonSchema": SCHEMA,
            },
        }
        req = Request(
            "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.1-flash-lite:generateContent",
            data=json.dumps(body).encode(),
            headers={"Content-Type": "application/json", "x-goog-api-key": key},
        )
        with urlopen(req, timeout=40) as response:
            candidate = json.load(response)["candidates"][0]
        if candidate["finishReason"] != "STOP":
            raise WorkflowError("Demo generation stopped early.")
        result = json.loads(candidate["content"]["parts"][0]["text"])
    else:
        result = {
            "items": [
                {
                    "section": "concerns",
                    "lines": [1],
                    "note": "The client described thinking about work at bedtime since changing shifts.",
                },
                {
                    "section": "progress",
                    "lines": [2],
                    "note": "The client reported better sleep on evenings when they put their phone away early.",
                },
                {
                    "section": "interventions",
                    "lines": [3],
                    "note": "The therapist proposed a minute of slow breathing together.",
                },
                {
                    "section": "response",
                    "lines": [4],
                    "note": "The client reported feeling slightly more relaxed in their shoulders.",
                },
                {
                    "section": "plan",
                    "lines": [5, 6, 7, 8],
                    "note": "The client declined a sleep diary and plans to put their phone away on work nights. Both agreed to review this next session.",
                },
            ]
        }
    items = list(validate(result, lines))
    if not items:
        raise WorkflowError("Demo returned no draft.")
    return items
