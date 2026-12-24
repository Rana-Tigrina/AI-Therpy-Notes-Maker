"""Conservative editing checks on already source-linked draft items.

These patterns catch specific wording in English and Hindi. They cannot
establish that a claim is correct, who spoke, or what the parties agreed.
"""

import re

CORRECTION = re.compile(
    r"\b(?:sorry[, ]+|I meant|correction|let me correct|rather than|actually[, ]+)"
    r"|मेरा मतलब|बल्कि",
    re.IGNORECASE,
)
DURATION = re.compile(
    r"\b(\d+|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)"
    r"[ -]+(minute|hour|day|week|month|year)s?\b",
    re.IGNORECASE,
)
COMMITMENT = re.compile(
    r"\b(?:(?:I|we) (?:will|agree|plan to|decided to|can do)|(?:I|we)['’]ll|"
    r"agreed|confirmed|yes|works for me|sounds good|let['’]s do that|"
    r"karunga|karungi)\b|सहमत|करूँ|करूंग|करेंग|तय किया|पक्का|हाँ",
    re.IGNORECASE,
)
NEGATED_COMMITMENT = re.compile(
    r"\b(?:will not|won['’]t|never agreed|not agreed|do not agree|did not agree|"
    r"don['’]t agree|no appointments? booked|undecided|no decision)\b|नहीं कर|सहमत नहीं",
    re.IGNORECASE,
)
CHANGE = re.compile(
    r"\b(?:improved?|improvement|worsen(?:ed)?|decreased?|increased?)\b", re.IGNORECASE
)
CHANGE_SOURCE = re.compile(
    r"\b(?:improv\w*|better|worse\w*|decreas\w*|increas\w*|more|less|fewer|"
    r"reduc\w*|longer|shorter|earlier|later|used to|now|change\w*)\b"
    r"|बेहतर|सुधार|बढ़|कम|ज़्यादा|पहले|अब",
    re.IGNORECASE,
)
PLACEHOLDER = re.compile(
    r"^(?:none\b|not (?:reported|discussed|stated|mentioned)\b|n/?a\.?$)", re.IGNORECASE
)


def check_wording(item):
    """Withhold uncertain paraphrases without failing other valid statements."""
    note = item["note"]
    if not note or item["section"] == "safety":
        return item
    evidence = " ".join(source["text"] for source in item["sources"])
    reason = None
    quote = " ".join("“" + s["text"] + "”" for s in item["sources"])
    if item["section"] == "plan" and (
        not COMMITMENT.search(evidence) or NEGATED_COMMITMENT.search(evidence)
    ):
        reason = (
            "Agreement is unclear. Check for a proposal, refusal or pending decision."
        )
    elif note in (quote, "Speaker unconfirmed — " + quote):
        return item
    elif PLACEHOLDER.search(note):
        reason = "The draft filled an empty section. Check the original wording."
    elif CORRECTION.search(evidence):
        reason = "This line may contain a correction. Verify the final detail."
    elif set(DURATION.findall(note.lower())) - set(DURATION.findall(evidence.lower())):
        reason = (
            "A duration could not be matched to the source. Check the amount and unit."
        )
    elif CHANGE.search(note) and not CHANGE_SOURCE.search(evidence):
        reason = "The draft describes a change. Check whether the source supports it."
    if reason:
        return {**item, "note": "", "warning": "Statement withheld. " + reason}
    return item
