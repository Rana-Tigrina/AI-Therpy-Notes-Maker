"""Score the checks on made-up drafts. No model or download needed.

The note sentences and safety lines are synthetic: written by a language model
that never saw these checks. No therapist has reviewed them.
"""

import argparse
import json
from collections import Counter
from pathlib import Path

from summarizer.safety import needs_reading
from summarizer.speakers import roles
from summarizer.summarizer import check_item, split_line

DATA = Path(__file__).resolve().parent / "tests" / "data"


def numbered(transcript):
    """Number the lines as the app does. Long lines become several."""
    lines, places = [], {}
    for i, text in enumerate(transcript, 1):
        parts = split_line(text)
        places[i] = range(len(lines) + 1, len(lines) + len(parts) + 1)
        lines += parts
    return dict(enumerate(lines, 1)), places


def score(data):
    result = Counter()
    kinds = {}
    for case in data["cases"]:
        lines, places = numbered(case["transcript"])
        speakers = roles(lines)
        for item in case["items"]:
            refs = [n for i in item["lines"] for n in places[i]][:4]
            checked = check_item(
                {"section": item["section"], "lines": refs, "note": item["note"]},
                lines,
                speakers,
            )
            # Safety lines are quoted, so the drafted wording never reaches the note.
            if not checked or not checked["note"]:
                outcome = "held"
            else:
                outcome = "quoted" if checked["note"][0] == "“" else "in_note"
            result[item["label"], outcome] += 1
            if item["label"] == "wrong":
                kinds.setdefault(item["error"], Counter())[outcome] += 1
    for line in data["safety"]:
        result["safety", line["label"], needs_reading(line["text"])] += 1
    return result, kinds


def report(name):
    result, kinds = score(json.loads((DATA / f"{name}.json").read_text("utf-8")))
    right = sum(result["ok", o] for o in ("held", "quoted", "in_note"))
    wrong = sum(result["wrong", o] for o in ("held", "quoted", "in_note"))
    yes = result["safety", "yes", True] + result["safety", "yes", False]
    no = result["safety", "no", True] + result["safety", "no", False]
    print(f"{name}")
    print(f"  right sentences put in the note   {result['ok', 'in_note']} of {right}")
    print(f"  right sentences held back         {result['ok', 'held']} of {right}")
    print(f"  wrong sentences put in the note   {result['wrong', 'in_note']} of {wrong}")
    print(f"  safety lines pointed out          {result['safety', 'yes', True]} of {yes}")
    print(f"  ordinary lines pointed out        {result['safety', 'no', True]} of {no}")
    for kind, outcomes in sorted(kinds.items()):
        print(f"    {kind:17} missed {outcomes['in_note']} of {outcomes.total()}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sets", nargs="*", default=["practice", "unseen"])
    for name in parser.parse_args().sets:
        report(name)
