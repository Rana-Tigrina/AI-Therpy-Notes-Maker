"""Work out who said each line from its label. Names and initials count too."""

import re

LABEL = re.compile(r"^(\[\d+:\d+\]\s*)?([^\W\d_][^:\n]{0,30}?)\s*:\s+")
CLIENT = {"client", "patient", "cl", "pt", "क्लाइंट", "मरीज", "मरीज़"}
THERAPIST = {
    "therapist", "clinician", "counsellor", "counselor", "psychologist",
    "psychiatrist", "doctor", "th", "थेरेपिस्ट", "चिकित्सक", "काउंसलर", "डॉक्टर",
}  # fmt: skip
TITLE = re.compile(r"^(?:dr|doctor|prof)\b", re.IGNORECASE)
OTHER = {"client": "therapist", "therapist": "client"}


def known_role(label):
    word = label.strip().strip(".").lower()
    if word in CLIENT:
        return "client"
    if word in THERAPIST or TITLE.match(word):
        return "therapist"
    return None


def label_of(line):
    match = LABEL.match(line)
    return match[2].strip() if match else None


def roles(lines):
    """Map line number to client, therapist or None. Never guess between two names."""
    labels = {i: label_of(text) for i, text in lines.items()}
    counts = {}
    for label in labels.values():
        if label:
            counts[label.lower()] = counts.get(label.lower(), 0) + 1
    # A colon inside ordinary speech is not a speaker label.
    names = {k: known_role(k) for k, n in counts.items() if known_role(k) or n > 1}
    initials = set(names) | {k for k in counts if k in {"t", "c", "p"}}
    if "t" in initials:
        names["t"] = "therapist"
        for other in {"c", "p"} & initials:
            names[other] = "client"
    elif {"c", "p"} <= initials:
        names.update(c="therapist", p="client")
    # With exactly two speakers, knowing one identifies the other.
    if len(names) == 2:
        (a, role_a), (b, role_b) = names.items()
        if role_a and not role_b:
            names[b] = OTHER[role_a]
        elif role_b and not role_a:
            names[a] = OTHER[role_b]
    return {i: names.get(label.lower()) if label else None for i, label in labels.items()}


def strip_label(line):
    return LABEL.sub("", line, count=1)
