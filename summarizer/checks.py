"""Compare one drafted sentence with the transcript lines it cites.

Every check returns a reason a therapist can act on, or None. A reason holds the
sentence outside the note until the therapist decides. The rules are plain word
rules, strongest in English. They cannot prove that a sentence is right, and the
measured hit and false alarm rates are in the README.
"""

import re

from .speakers import label_of, strip_label

WORD = re.compile(r"[^\W_]+(?:[\u0900-\u097F]+|['’][^\W\d_]+)*[\u0900-\u097F]*")
INDIC = re.compile(r"[\u0900-\u0D7F]")
HINGLISH = re.compile(
    r"\b(?:main|mai|mujhe|maine|mera|meri|mere|hai|hain|hoon|hun|tha|thi|nahi|nahin|"
    r"haan|kya|aur|lekin|bahut|raha|rahi|rahe|karta|karti|karna|toh|woh|yeh|usko|unko|"
    r"ko|ka|ki|ke|se|mein|aap|hum|hota|hoti|gaya|gayi|diya|kiya|abhi|matlab|theek|thoda)\b",
    re.IGNORECASE,
)


def words(text):
    return [w.lower().replace("’", "'") for w in WORD.findall(text)]


def is_english(text):
    found = words(text)
    return not INDIC.search(text) and len(HINGLISH.findall(text)) < max(
        2, len(found) * 0.12
    )


# ---------------------------------------------------------------- numbers
UNITS = dict(
    zip(
        "zero one two three four five six seven eight nine ten eleven twelve thirteen "
        "fourteen fifteen sixteen seventeen eighteen nineteen".split(),
        range(20),
    )
)
TENS = dict(
    zip(
        "twenty thirty forty fifty sixty seventy eighty ninety".split(),
        range(20, 100, 10),
    )
)
ORDINALS = {
    "fourth": 4, "fifth": 5, "sixth": 6, "seventh": 7, "eighth": 8, "ninth": 9,
    "tenth": 10, "eleventh": 11, "twelfth": 12, "thirteenth": 13, "fourteenth": 14,
    "fifteenth": 15, "sixteenth": 16, "seventeenth": 17, "eighteenth": 18,
    "nineteenth": 19, "twentieth": 20, "thirtieth": 30,
}  # fmt: skip
LOOSE = {"once": 1, "twice": 2, "thrice": 3, "couple": 2, "pair": 2, "both": 2, "dozen": 12}
HINDI_NUMBERS = {
    "ek": 1, "do": 2, "teen": 3, "char": 4, "chaar": 4, "paanch": 5, "panch": 5,
    "chhe": 6, "che": 6, "chhah": 6, "saat": 7, "sat": 7, "aath": 8, "nau": 9,
    "das": 10, "dus": 10, "gyarah": 11, "barah": 12, "baarah": 12, "pandrah": 15,
    "bees": 20, "pachees": 25, "tees": 30, "chalis": 40, "chalees": 40, "pachaas": 50,
    "pachas": 50, "saath": 60, "sau": 100, "hazaar": 1000, "hazar": 1000, "dedh": 1.5, "dhai": 2.5,
    "एक": 1, "दो": 2, "तीन": 3, "चार": 4, "पाँच": 5, "पांच": 5, "छह": 6, "छः": 6,
    "छे": 6, "सात": 7, "आठ": 8, "नौ": 9, "दस": 10, "ग्यारह": 11, "बारह": 12, "तेरह": 13,
    "चौदह": 14, "पंद्रह": 15, "पन्द्रह": 15, "सोलह": 16, "सत्रह": 17, "अठारह": 18,
    "बीस": 20, "पच्चीस": 25, "तीस": 30, "चालीस": 40, "पचास": 50, "साठ": 60, "सत्तर": 70,
    "अस्सी": 80, "नब्बे": 90, "सौ": 100, "हज़ार": 1000, "हजार": 1000, "डेढ़": 1.5, "ढाई": 2.5,
}  # fmt: skip
UNIT_WORDS = {
    "minute": r"minutes?|mins?|मिनट", "hour": r"hours?|hrs?|ghant\w*|घंट\S*|घण्ट\S*",
    "day": r"days?|nights?|evenings?|mornings?|din|dino|raat\w*|दिन\S*|रात\S*",
    "week": r"weeks?|haft\w*|हफ़?्\S*|सप्ताह", "month": r"months?|mahin\w*|महीन\S*",
    "year": r"years?|saal\w*|साल\S*|वर्ष",
}  # fmt: skip


def numbers(text, hindi=False):
    """All values in the text, with number words, as {value: following unit or None}."""
    text = re.sub(r"\ban? (?=(?:minute|hour|day|week|month|year)\b)", "one ", text, flags=re.IGNORECASE)
    found = {}
    tokens = re.findall(r"\d+(?:[.,]\d+)*|" + WORD.pattern, text.lower().replace("-", " "))
    i = 0

    def add(value, end):
        unit = None
        for following in tokens[end : end + 2]:
            for name, pattern in UNIT_WORDS.items():
                if unit is None and re.fullmatch(pattern, following):
                    unit = name
        found.setdefault(value, set()).add(unit)

    while i < len(tokens):
        token = tokens[i]
        end = i + 1
        digits = re.match(r"\d+(?:[.,]\d+)*", token)
        if digits:
            # Python reads Devanagari digits as numbers too.
            number = float(digits[0].replace(",", ""))if digits[0].count(".") < 2 else 0
            add(int(number) if number == int(number) else number, end)
        elif token in UNITS or token in TENS:
            value, last = 0, 0
            j = i
            while j < len(tokens):
                t = tokens[j]
                if t in TENS and (last == 0 or last == 100):
                    value, last = value + TENS[t], 10
                elif t in UNITS and last in (0, 10, 100) and not (last == 10 and UNITS[t] > 9):
                    value, last = value + UNITS[t], 1
                elif t == "hundred" and value:
                    value, last = value * 100, 100
                elif t == "thousand" and value:
                    value, last = value * 1000, 100
                elif t == "and" and last == 100 and j + 1 < len(tokens) and (
                    tokens[j + 1] in UNITS or tokens[j + 1] in TENS
                ):
                    pass
                else:
                    break
                j += 1
            end = max(j, i + 1)
            add(value, end)
            # "one forty-two" is how many people say 142.
            if token in UNITS and 0 < UNITS[token] < 10 and end < len(tokens):
                rest = tokens[end]
                tail = TENS.get(rest, UNITS.get(rest, 0))
                if tail >= 10:
                    extra = UNITS.get(tokens[end + 1], 0) if end + 1 < len(tokens) and tail >= 20 else 0
                    add(UNITS[token] * 100 + tail + (extra if extra < 10 else 0), end + 1)
        elif token in ORDINALS:
            add(ORDINALS[token], end)
        elif re.fullmatch(r"(?:twenty|thirty)", token):
            add(TENS[token], end)
        elif token in LOOSE:
            add(LOOSE[token], end)
        elif hindi and token in HINDI_NUMBERS:
            value = HINDI_NUMBERS[token]
            if i + 1 < len(tokens) and HINDI_NUMBERS.get(tokens[i + 1]) in (100, 1000):
                value *= HINDI_NUMBERS[tokens[i + 1]]
                end += 1
            add(value, end)
        i = end
    return found


def number_problem(note, evidence):
    claimed = numbers(re.sub(r"\bone (?:more|of|another|side)\b", "", note, flags=re.IGNORECASE))
    if re.search(r"\bboth\b|\bcouple\b", note, re.IGNORECASE) and claimed.get(2) == {None}:
        claimed.pop(2)
    # "one" is usually a word, not a count, unless a unit follows.
    if not re.search(r"\b1\b", note) and claimed.get(1) == {None}:
        claimed.pop(1)
    if not claimed:
        return None
    source = numbers(evidence, hindi=not is_english(evidence))
    if re.search(r"\b(?:an?|half an?|per|every|each) (?:minute|hour|day|week|month|year)\b", evidence, re.I):
        source.setdefault(1, set()).add(None)
    for value, units in claimed.items():
        if value not in source:
            return "A number in this sentence is not in the cited lines. Check the amount."
        said = source[value] - {None}
        if units - {None} and said and None not in source[value] and not (units & said):
            return "The number is there but with a different unit. Check days, weeks or months."
        for unit in units - {None} if not said else ():
            if not re.search(rf"(?<!\w)(?:{UNIT_WORDS[unit]})(?!\w)", evidence, re.IGNORECASE):
                return "The number is there, but not as a length of time. Check what was counted."
    if is_english(evidence) and len(claimed) == 1:
        # The number exists, but does it belong to this statement or to another one?
        wanted = {w for w in content(note) if not w.startswith("#")}
        rated = [(len(wanted & content(c)), set(numbers(c))) for c in clauses(evidence)]
        for value in claimed:
            own = max((score for score, found in rated if value in found), default=0)
            other = max((score for score, found in rated if found and value not in found), default=0)
            if other >= own + 2:
                return "Another number fits this statement better. Check which amount belongs here."
    return None


# ------------------------------------------------------------------- days
DAYS = {
    "monday": r"\bmon(?:day)?s?\b|somv?w?a+r|सोमवार",
    "tuesday": r"\btue(?:s|sday)?s?\b|mangal(?:v|w)?a*r?\b|मंगलवार|मंगल को",
    "wednesday": r"\bwed(?:nesday)?s?\b|budh(?:v|w)a+r|बुधवार|बुध को",
    "thursday": r"\bthu(?:r|rs|rsday)?s?\b|guru(?:v|w)a+r|बृहस्पतिवार|गुरुवार|गुरूवार|वीरवार",
    "friday": r"\bfri(?:day)?s?\b|shukra?(?:v|w)a+r|शुक्रवार",
    "saturday": r"\bsat(?:urday)?s?\b|shani(?:v|w)a+r|शनिवार",
    "sunday": r"\bsun(?:day)?s?\b|ravi(?:v|w)a+r|itwa+r|इतवार|रविवार",
}


def days(text):
    # "sat" and "sun" are words too, so short names need a capital letter.
    text = re.sub(r"\b(?:sat|sun|mon|wed)\b", "", text)
    return {d for d, pattern in DAYS.items() if re.search(pattern, text, re.IGNORECASE)}


DATES = {
    "january": "jan|जनवरी", "february": "feb|फ़रवरी|फरवरी", "april": "apr|अप्रैल", "june": "jun|जून",
    "july": "jul|जुलाई", "august": "aug|अगस्त", "september": "sept?|सितंबर|सितम्बर", "october": "oct|अक्टूबर",
    "november": "nov|नवंबर|नवम्बर", "december": "dec|दिसंबर|दिसम्बर", "christmas": "xmas|क्रिसमस", "easter": "easter",
    "diwali": "deepawali|दिवाली|दीवाली", "holi": "होली", "eid": "id|ईद", "tomorrow": "kal|कल|next day|today|aaj", "yesterday": "kal|कल|last night",
}  # fmt: skip


def day_problem(note, evidence):
    for name, others in DATES.items():
        if re.search(rf"\b{name}\b", note, re.IGNORECASE) and not re.search(rf"(?<!\w)(?:{name}|{others})", evidence, re.IGNORECASE):
            if name not in {"tomorrow", "yesterday"} or days(evidence):
                return "The date in this sentence is not in the cited lines."
    if {d for d in DAYS if re.search(rf"\b{d}s?\b", note, re.IGNORECASE)} - days(evidence):
        return "The day in this sentence is not in the cited lines."
    return None


# -------------------------------------------------- clauses and polarity
NEGATIVE = re.compile(
    r"\b(?:no|not|never|none|nobody|nothing|neither|nor|cannot|without|nah|nope|nahi|nahin|nhi|mat|"
    r"\w+n['’]t|dunno|refus\w*|declin\w*|den(?:y|ies|ied)|reject\w*|stop(?:ped|s)?|quit|gave up|given up|"
    r"unable|turn(?:ed|ing|s)? down|kept? [\w ]{3,40} from|fail(?:ed|s)?|avoid(?:ed|s|ing)?|skipp?(?:ed|s)?|miss(?:ed|es)?|lack\w*|unwilling|against|hardly|barely|no longer|"
    r"instead of|rather than|chhod\w*|band)\b|नहीं|नही|मना|मत |छोड़|बंद|ना ",
    re.IGNORECASE,
)
SPLIT = re.compile(
    r"[.?!;:।,—–]+|\s-\s|\b(?:but|because|so|although|though|while|then|lekin|magar|par|kyunki|isliye|aur)\b|लेकिन|मगर|क्योंकि|और|\band (?=(?:i|he|she|they|we|it|then|now|the|will|would|plans?|agree\w*|declin\w*|refus\w*)\b)",
    re.IGNORECASE,
)
STOP = set(
    """a an the and or but of to in on at for with from by as is are was were be been being am has have had having do does did
    done will would shall should can could may might must that this these those it its their his her him he she they them who which what when
    where how than then there here so very really just also too about into over after before during while up out off again more most some any
    all each every other own such both between within because if client patient therapist counsellor counselor clinician psychologist reported
    reports report said says say stated states described describes feels felt feeling feel agreed agrees agree plans plan planned intends intend
    expressed expresses noted notes mentioned mentions explained shared shares told tells tell discussed asked asks suggested suggests proposed
    proposes offered offers encouraged invited not no never without been get gets got getting go goes going went i me my we our us you your yes
    one like well now still back way thing things lot much many bit new time times himself herself themself themselves s t d ll re ve m
    currently recently since until instead rather who's experiencing experienced experiences continue continues continued keep keeps kept
    finds found find able unable make makes made making take takes took taking use uses used using try tries tried trying want wants wanted
    think thinks thought thinking believe believes believed""".split()
)
IRREGULAR = {
    "slept": "sleep", "sleeping": "sleep", "ate": "eat", "eaten": "eat", "drank": "drink", "drove": "drive", "drew": "draw",
    "drawings": "draw", "wrote": "write", "written": "write", "writing": "write", "spoke": "speak", "spoken": "speak", "rang": "ring",
    "ran": "run", "running": "run", "woke": "wake", "waking": "wake", "wakes": "wake", "lost": "lose", "left": "leave", "leaving": "leave",
    "mum": "mother", "mom": "mother", "mummy": "mother", "dad": "father", "papa": "father", "husband's": "husband", "phone": "call",
    "phoned": "call", "ring": "call", "ringing": "call", "calling": "call", "called": "call", "calls": "call", "bought": "buy", "paid": "pay",
    "children": "child", "kids": "child", "kid": "child", "met": "meet", "meeting": "meet", "sat": "sit", "began": "begin", "began": "start",
    "cried": "cry", "crying": "cry", "worse": "worsen", "better": "improve", "improved": "improve", "improving": "improve", "improvement": "improve",
    "tablet": "medication", "tablets": "medication", "pill": "medication", "pills": "medication", "medicine": "medication", "meds": "medication",
    "job": "work", "worked": "work", "working": "work", "anxiety": "anxious", "worried": "worry", "worries": "worry", "worrying": "worry",
}  # fmt: skip


def stem(word):
    word = word.split("'")[0]
    word = IRREGULAR.get(word, word)
    for ending, replacement in (
        ("iest", "y"), ("ies", "y"), ("ied", "y"), ("ing", ""), ("ness", ""), ("ment", ""),
        ("edly", ""), ("ed", ""), ("ly", ""), ("es", ""), ("s", ""), ("e", ""),
    ):  # fmt: skip
        if word.endswith(ending) and len(word) - len(ending) >= 3:
            word = word[: len(word) - len(ending)] + replacement
            break
    if len(word) > 3 and word[-1] == word[-2]:
        word = word[:-1]
    return IRREGULAR.get(word, word)


def content(text):
    found = {
        stem(w)
        for w in words(text)
        if w not in STOP and not w.isdigit() and w not in UNITS and len(w) > 1
    }
    return found | {f"#{value}" for value in numbers(text) if value != 1}


def clauses(text):
    return [part.strip() for part in SPLIT.split(text) if part and len(words(part)) > 0]


def best_clauses(note, evidence):
    """The parts of the source that share the most content words with the note."""
    wanted = content(note)
    scored = [(len(wanted & content(part)), part) for part in clauses(evidence)]
    top = max((score for score, _ in scored), default=0)
    if not top:
        return 0, []
    return top, [part for score, part in scored if score == top]


def is_negative(text):
    text = re.sub(r"\b(?:instead of|rather than)\b.*|\bsay(?:ing|s)? no\b|\bno problem\b", " ", text, flags=re.IGNORECASE)
    return bool(NEGATIVE.search(text))


SAYS_NO = re.compile(r"^(?:\W|um|uh|oh|hmm|honestly|sorry|well)*\b(?:no|nah|nope|not|nahi|nahin|never|I (?:don['’]t|can['’]t|won['’]t|couldn['’]t|wouldn['’]t|['’]d rather not))\b|^\W*(?:नहीं|नही|ना)(?=\W|$)", re.IGNORECASE)


def polarity_problem(note, cited):
    """Compare yes and no between the note and the part of the source it matches."""
    reason = "One side says yes and the other says no. Check for a missing or added “not”."
    parts = []
    for i, (role, text) in enumerate(cited):
        reply = next((t for r, t in cited[i + 1 :] if r != role), None)
        for part in clauses(text):
            # A question is neither yes nor no. The answer to it decides.
            asked = role == "therapist" and reply and ("?" in text or SAYS_NO.search(reply))
            if asked or is_english(text):
                negative = bool(SAYS_NO.search(reply)) if asked else is_negative(part)
                parts.append((part, negative, asked and negative))
    accepts = re.search(r"\b(?:accept\w*|agree[ds]?|willing|keen|happy to|open to|wants? to|will)\b", note, re.IGNORECASE)
    if accepts and not is_negative(note):
        replies = [t for i, (r, t) in enumerate(cited) if r == "client" and i and cited[i - 1][0] == "therapist" and "?" in cited[i - 1][1]]
        if replies and all(SAYS_NO.search(t) and not AGREE.search(NEGATIVE.sub(" ", t)) for t in replies):
            return "The client said no to this question. Check whether it was turned down."
    for part in clauses(note):
        wanted = content(part)
        scores = [(len(wanted & content(text)), negative) for text, negative, _ in parts]
        top = max((score for score, _ in scores), default=0)
        turned_down = any(no and wanted & content(text) for text, _, no in parts)
        if top < 2 and not (top == 1 and (len(wanted) <= 2 or turned_down)):
            continue
        if all(negative != is_negative(part) for score, negative in scores if score == top):
            return reason
    return None


# ---------------------------------------------------- who the line is about
RELATIVE = re.compile(
    r"\b(?:mother|father|mum|mom|mummy|dad|papa|parents?|brother|sister|son|daughter|husband|wife|partner|uncle|aunt|"
    r"cousin|friend|boyfriend|girlfriend|flatmate|roommate|colleague|boss|manager|neighbou?r|grand\w+|niece|nephew|baby|"
    r"child|kids?|children|stepdad|stepfather|stepmother|in-law|mate|da|teacher|appa|amma|maa|pitaji|bhai|bhaiya|behen|behan|didi|beta|bete|beti|pati|patni|"
    r"dost|saheli|chacha|mama|nani|dadi|nana|dada|saas|sasur|bhabhi)\b"
    r"|माँ|मां|मम्मी|पिता|पापा|भाई|बहन|बेटा|बेटे|बेटी|पति|पत्नी|दोस्त|सहेली|चाचा|मामा|दादी|नानी|दादा|नाना|सास|ससुर|भाभी|दीदी",
    re.IGNORECASE,
)
FIRST_PERSON = re.compile(
    r"\b(?:I|I['’]\w+|me|we|us|myself|main|mai|mujhe|maine|humne|hum)\b|मैं|मुझे|मैंने|हम", re.IGNORECASE
)
THIRD_START = re.compile(
    r"^(?:(?:and|well|yeah|oh|also|even|actually|sometimes|then)\s+)*(?:he|she|they|his|her|their|him|my|our|woh|vo|वो|वह|उस|मेरे|मेरी|मेरा)\b",
    re.IGNORECASE,
)
ABOUT_CLIENT = re.compile(r"^(?:the |that the )?(?:client|patient|he|she|they)\b", re.IGNORECASE)


def person_problem(note, evidence):
    if not ABOUT_CLIENT.match(note) or RELATIVE.search(note):
        return None
    reason = "The cited words are about someone else, not the client."
    score, matches = best_clauses(note, evidence)
    if score:
        for match in matches:
            main = re.split(r"\b(?:when|since|as|that|कि|ki)\b", match, flags=re.IGNORECASE)[0]
            other = THIRD_START.search(main) and (
                RELATIVE.search(main) or re.match(r"^(?:\w+ )?(?:he|she|they|woh?|वो|वह)\b", main, re.IGNORECASE)
            )
            if not other or FIRST_PERSON.search(main):
                return None
        return reason
    if is_english(evidence):
        return None
    # Without shared words to lean on, only judge short lines about a relative.
    first = clauses(evidence)[:2]
    if len(words(evidence)) <= 20 and any(
        RELATIVE.search(c) and not FIRST_PERSON.search(c) for c in first
    ):
        return reason
    return None


TO_THERAPIST = re.compile(r"\b(?:you|your|we|together|aap|aapne|aapka|aapki|hum|humne)\b|आप|हम", re.IGNORECASE)


def speaker_problem(note, section, cited):
    """cited is a list of (role, text)."""
    found = {role for role, _ in cited}
    if len(found) != 1 or None in found:
        return None
    subject = re.match(r"^the (client|patient|therapist|clinician|counsell?or|psychologist)\b", note, re.IGNORECASE)
    if not subject:
        return None
    is_client = subject[1].lower() in {"client", "patient"}
    evidence = " ".join(text for _, text in cited)
    if is_client and found == {"therapist"}:
        return "Only the therapist speaks in the cited lines. Check who said this."
    if not is_client and found == {"client"} and not TO_THERAPIST.search(evidence):
        return "Only the client speaks in the cited lines. Check who said this."
    return None


# --------------------------------------------------------------- past or now
PAST_SOURCE = re.compile(
    r"\bbefore (?:that |it |this |then )*(?:was|I was)|\bBefore \w+ I was\b|\bused to\b|\bback then\b|\byears? ago\b|\bmonths? ago\b|\blast year\b|\bin (?:19|20)\d\d\b|\bwhen I was\b|\bany ?more\b|\bnot (?:on|since)\b.*\bnow\b|"
    r"\bpehle\b[^.?!]*\b(?:tha|thi|the)\b|\b(?:karta|karti|jaata|jaati|jata|jati|peeta|peeti|hota|hoti) (?:tha|thi)\b|पहले[^।]*(?:था|थी|थे)|(?:था|थी|थे)(?:\s|$|।|,)",
    re.IGNORECASE,
)
PAST_NOTE = re.compile(
    r"\b(?:was|were|had|did|used to|previous\w*|past|former\w*|earlier|ago|last|once|before|since|no longer|childhood|history|\w{2,}ed|went|lost|felt|took|kept|left|slept|gave|told|said|got|came|made|began|stopped|spent)\b",
    re.IGNORECASE,
)
REPORT_VERB = re.compile(r"\b(?:reported|described|stated|said|mentioned|shared|explained|noted|expressed)\b", re.IGNORECASE)


def timing_problem(note, evidence):
    rest = REPORT_VERB.sub("", note)
    if PAST_NOTE.search(rest) or NEGATIVE.search(rest) or re.search(r"\b(?:will|would|plans?|intends?)\b", rest):
        return None
    score, matches = best_clauses(note, evidence)
    if score:
        # "I used to run, you know. Three times a week." The sentence before counts.
        sentences = [x for x in re.split(r"(?<=[.?!।;])\s+", evidence) if x]
        around = {m: " ".join(" ".join(sentences[max(0, i - 1) : i + 1]) for i, x in enumerate(sentences) if m in x) for m in matches}
        still = re.compile(r"\b(?:now|still|these days|nowadays|every day|abhi|ab)\b|अब|अभी", re.IGNORECASE)
        hit = all(
            (PAST_SOURCE.search(around[m]) and not still.search(m))
            or (re.search(r"\b(?:was|were|had)\b", m, re.IGNORECASE) and re.search(r"\b(?:is|are|currently)\b", note))
            for m in matches
        )
    elif is_english(evidence):
        hit = False
    else:
        hit = PAST_SOURCE.search(evidence) and len(words(evidence)) <= 60
    return "The source describes the past. Check whether this is still true." if hit else None


# --------------------------------------------------------------- corrections
CORRECTION = re.compile(
    r"\b(?:tell a lie|sorry|(?:no|nahi|nahin),? (?:no|nahi|nahin|sorry|wait)|sorry,? (?:no|not|I mean|\w+,? not|twice|once|\w+ (?:times|days|weeks))|no,? sorry|sorry,? (?=\w+[.,])|sorry,? \w+ (?:nahi|nahin)|I mean(?:t)?|"
    r"no,? wait|wait,? no|scratch that|correction|let me correct|or rather|matlab|make that)\b|मेरा मतलब|मतलब|बल्कि|(?:नहीं|नही),? (?:नहीं|नही)|, (?:no|nahi|nahin|नहीं),",
    re.IGNORECASE,
)
DISOWNED = re.compile(r"\b(?:not|nahi|nahin)\s+([^.,;?!]{3,40})|([^\s.,;?!]+) (?:nahi|nahin|नहीं)[,.]", re.IGNORECASE)


def correction_problem(note, evidence):
    hindi = not is_english(evidence)
    for match in CORRECTION.finditer(evidence):
        # The corrected value comes straight after the cue.
        before, after = evidence[: match.start()], evidence[match.start() :][:70]
        # "four times. Sorry, twice, not four": what follows "not" is disowned too.
        settled = DISOWNED.sub(" ", after)
        old = set(numbers(before, hindi)) - set(numbers(settled, hindi))
        replaced = set(numbers(settled, hindi)) - set(numbers(before, hindi))
        if (replaced and set(numbers(note)) & old) or (
            days(settled) and days(note) & (days(before) - days(settled))
        ):
            return "The speaker corrected themself here. Check that this uses the final version."
    return None


# ---------------------------------------------- things the model likes to add
TECHNIQUES = {
    r"[\w-]+(?: focused)?(?: family| couples?)? therapy(?! (?:session|appointment|homework))|(?:\w+ )?(?:protocol|modality)": r"therapy|protocol",
    r"CBT|cognitive[- ]behaviou?ral\w*|cognitive (?:restructuring|reframing|defusion)|thought (?:records?|challenging|stopping)": r"CBT|cognitive|thought (?:record|diary|challeng)",
    r"DBT|dialectical\w*|distress tolerance|opposite action": r"DBT|dialectical|distress|opposite",
    r"EMDR|eye movement\w*|bilateral stimulation": r"EMDR|eye movement|tapping",
    r"exposure(?: therapy| hierarchy| exercise)?|systematic desensiti[sz]ation|flooding": r"exposure|expos|desensit",
    r"mindfulness\w*|meditation|body scan": r"mindful|meditat|body scan|dhyaan|dhyan|ध्यान",
    r"motivational interviewing|psychoeducation|psychoanaly\w*|psychodynamic\w*|transference": r"motivational|psychoed|psychoanal|psychodyn|transfer",
    r"gottman|schema therapy|gestalt|empty[- ]chair|role[- ]?play\w*|hypno\w*|inner child|narrative therapy|solution[- ]focused|acceptance and commitment|ACT therapy|internal family systems|IFS|art therapy|play therapy|family systems|somatic\w*|EFT|biofeedback|sand ?tray": r"gottman|schema|gestalt|chair|role[- ]?play|pretend|hypno|inner child|narrative|solution|acceptance|IFS|art therapy|play therapy|systems|somatic|EFT|biofeedback|sand",
    r"progressive muscle relaxation|guided imagery|visuali[sz]ation|grounding|5-4-3-2-1|behaviou?ral activation|sleep hygiene|journal(?:l?ing)? (?:exercise|technique)|worry time|socratic\w*": r"muscle|tense|imagine|picture|imagery|visuali|ground|five things|activation|sleep hygiene|journal|diary|worry|socratic",
}
DIAGNOSES = {
    r"depressi(?:on|ve)|depressed|postnatal|dysthymi\w*": r"depress|postnatal|अवसाद|डिप्रेशन",
    r"OCD|obsessive[- ]compulsive\w*": r"OCD|obsessive",
    r"PTSD|post[- ]?traumatic\w*": r"PTSD|post[- ]?traumatic",
    r"anxiety disorder|social (?:anxiety|phobia)|agoraphobi\w*|panic disorder|GAD|phobia": r"disorder|social anxiety|phobi|agoraphob|GAD",
    r"bipolar\w*|mania|manic|psychosis|psychotic|schizo\w*|delusion\w*|paranoi\w*": r"bipolar|mani[ac]|psycho[st]|schizo|delusion|paranoi",
    r"ADHD|autis\w*|borderline\w*|narcissis\w*|personality disorder|dementia|insomnia|anorexi\w*|bulimi\w*|eating disorder|addict\w*|alcoholi\w*|dependen(?:ce|cy)|substance (?:use|abuse)|adjustment disorder|burnout|complicated grief|prolonged grief": r"ADHD|autis|borderline|narciss|personality|dementia|insomnia|anorex|bulimi|eating disorder|addict|alcoholi|dependen|substance|adjustment|burn(?:ed|t)?[- ]?out|complicated|prolonged",
    r"\w+ disorder": r"disorder",
    r"meets? (?:the )?criteria|clinical(?:ly)? \w+|symptoms of|signs of|relaps\w*": r"criteria|clinical|symptom|relaps",
    r"(?:low|high|moderate|no|at|increased|elevated|acute|imminent) risk|risk (?:level|of (?:suicide|harm|self))|suicidal\w*": r"risk|suicid",
}
CLAIMED = re.compile(r"\b(?:diagnos\w*|told|history|previous\w*|past|reported (?:having|that|a|being)|said|asked|worr\w*|wonder\w*|fears?|afraid|mentioned)\b", re.IGNORECASE)


def added_problem(note, evidence):
    for pattern, support in TECHNIQUES.items():
        if re.search(rf"\b(?:{pattern})\b", note, re.IGNORECASE) and not re.search(support, evidence, re.IGNORECASE):
            return "This names a therapy method that the cited lines do not mention.", False
    for pattern, support in DIAGNOSES.items():
        found = re.search(rf"\b(?:{pattern})\b", note, re.IGNORECASE)
        if not found:
            continue
        if not re.search(support, evidence, re.IGNORECASE):
            return "This states a diagnosis or risk that nobody mentioned in the cited lines.", True
        if not CLAIMED.search(note) and not re.search(r"\bdepressed\b", found[0], re.IGNORECASE):
            return "This states a diagnosis as fact. Check what the client actually said.", True
    return None


FEELINGS = {
    r"angry|anger|furious|resent\w*|annoyed|irritat\w*|frustrat\w*": r"ang(?:ry|er)|furious|mad\b|resent|annoy|irritat|frustrat|cross|pissed|livid|rage|fed up|temper|shout|yell|snap|guss|chid|गुस्स|चिढ़|नाराज़|नाराज",
    r"guilt\w*|ashamed|shame": r"guilt|asham|shame|my fault|blame|bad about|sharm|thief|chor|शर्म|गलती|दोष",
    r"lonely|loneliness|isolated|isolation": r"lone|isolat|alone|nobody|no one|no friends|by myself|akel|अकेल",
    r"hopeless\w*|worthless\w*|despair\w*": r"hopeless|worthless|no point|pointless|useless|despair|give up|koi matlab|umeed|उम्मीद|बेकार",
    r"jealous\w*|envious|envy": r"jealous|env(?:y|ious)|jal(?:an|ta|ti)|जल",
    r"betray\w*|humiliat\w*|embarrass\w*": r"betray|humiliat|embarrass|laughed|taun|insult|beizzat|sharm|शर्म|बेइज्ज|behind my back|lied",
    r"suspicious|distrust\w*|mistrust\w*": r"suspic|trust|bharosa|शक|भरोसा",
}  # fmt: skip
CAUSE = re.compile(r"\b(?:because(?: of)?|due to|owing to|as a result of|in order to|out of|for refusing|for failing)\b(.+)", re.IGNORECASE)


CHANGE = re.compile(r"\b(?:improv\w*|worsen\w*|decreas\w*|increas\w*|deteriorat\w*)\b", re.IGNORECASE)
CHANGE_SOURCE = re.compile(
    r"\b(?:improv\w*|better|best|worse\w*|decreas\w*|increas\w*|more|less|fewer|reduc\w*|longer|shorter|earlier|later|used to|"
    r"now|chang\w*|gone|down|up|eas\w*|back|again|before|still|last|behtar|sudhar|kam|zyada|pehle|ab|badh\w*)\b"
    r"|बेहतर|सुधार|बढ़|कम|ज़्यादा|ज्यादा|पहले|अब",
    re.IGNORECASE,
)


def invented_problem(note, evidence):
    if CHANGE.search(note) and not CHANGE_SOURCE.search(evidence):
        return "This describes a change. The cited lines do not say anything changed."
    for pattern, support in FEELINGS.items():
        if re.search(rf"\b(?:{pattern})\b", note, re.IGNORECASE):
            if not re.search(support, evidence, re.IGNORECASE):
                return "This names a feeling that is not in the cited lines."
            if is_english(evidence) and not NEGATIVE.search(note):
                parts = [c for c in clauses(evidence) if re.search(support, c, re.IGNORECASE)]
                if parts and all(NEGATIVE.search(c) for c in parts):
                    return "The source says the opposite about this feeling."
    if not is_english(evidence):
        if CAUSE.search(note) and not re.search(r"kyunki|kyonki|isliye|wajah|because|so\b|se\b|क्योंकि|इसलिए|वजह|कारण|से\b", evidence, re.IGNORECASE):
            return "The reason given here is not in the cited lines."
        return None
    source = content(evidence)
    cause = CAUSE.search(note)
    if cause:
        wanted = content(cause[1])
        if wanted and len(wanted & source) * 2 < len(wanted):
            return "The reason given here is not in the cited lines."
    return None


# ------------------------------------------------------------ agreed plans
AGREE = re.compile(
    r"\b(?:I['’]?ll|we['’]?ll|I (?:will|can|could) (?:do|try|manage|give)|I (?:will|shall|am going to|plan to|have decided|promise)|I['’]m (?:going to|gonna)|gonna|we (?:will|agree\w*|decided)|"
    r"I['’]d (?:like|love) (?:that|to)|I like that|I would|yes|yeah|yep|yup|okay|ok|sure|agreed?|deal|done|definitely|of course|absolutely|please do|go for it|go ahead|sounds (?:good|fine|right)|"
    r"works for me|\w+ works|\w+ suits me|that I can do|that['’]?s (?:fine|doable|reasonable)|fair enough|set on|booked|I['’]ve (?:planned|arranged|decided)|let['’]s|happy to|will do|can do|I suppose (?:so|I could)|all right|alright|perfect|"
    r"haan|haa|ha ji|ji|theek|thik|pakka|zaroor|zarur|bilkul|chalega|chalo|\w+(?:unga|ungi|oonga|oongi|enge|dunga|dungi)|kar(?:te|enge) hain|sakta hoon|sakti hoon|theek rahega)\b"
    r"|हाँ|हां|ठीक|ज़रूर|जरूर|पक्का|बिल्कुल|चलेगा|सहमत|तय|(?:ूँगा|ूंगा|ूँगी|ूंगी|उँगा|ऊँगा|ऊँगी|ऊंगी|ेंगे)(?=\s|$|।|,|\.)|सकता हूँ|सकती हूँ",
    re.IGNORECASE,
)
THERAPIST_ACTION = re.compile(r"\b(?:I['’]?ll|I will|I can|let me|main .*(?:unga|ungi)|we['’]?ll|see you|it is|booked|done|next (?:time|week|session)|let['’]s)\b", re.IGNORECASE)
UNDECIDED = re.compile(
    r"\b(?:maybe|perhaps|might|not sure|I don['’]t know|think about it|let me think|see how|we['’]ll see|I['’]d (?:have|need) to (?:think|check|ask)|I['’]ll (?:think|see)|"
    r"possibly|undecided|not decided|haven['’]t decided|decide (?:after|later|next)|on second thoughts?|leave it|(?:want|wanted|hope|wish)(?:ed)? to|shayad|soch(?:ta|ti|na|unga|ungi|ke|kar|enge)?|dekh(?:te|ta|ti|unga|ungi|enge)|pata nahi)\b|शायद|सोच|देखते|देखूँ|पता नहीं(?! (?:है|था|चला))",
    re.IGNORECASE,
)


def plan_problem(note, cited):
    client = [text for role, text in cited if role != "therapist"]
    therapist = [text for role, text in cited if role == "therapist"]
    refused = bool(NEGATIVE.search(note))
    unclear = "It is not clear that this was agreed. Check for a proposal, a refusal or a pending decision."
    if not client:
        # Only the therapist is cited: a promise by the therapist is fine, an idea is not.
        text = " ".join(therapist)
        if re.match(r"^the (?:client|patient)\b", note, re.IGNORECASE) or text.rstrip().endswith("?") or not THERAPIST_ACTION.search(text):
            return unclear
        return None
    reply = " ".join(client)
    parts = clauses(reply)
    yes = [c for c in parts if AGREE.search(c) and not (NEGATIVE.search(c) and not re.search(r"\bno problem\b", c, re.I))]
    if UNDECIDED.search(reply) and not any(
        re.search(r"\b(?:yes|definitely|agreed|pakka|done|deal)\b|I['’]?ll (?!think|see)|I will|हाँ|\w+(?:unga|ungi)\b", c, re.I) and not UNDECIDED.search(c) for c in parts
    ):
        return unclear
    settled = numbers(reply, not is_english(reply))
    claimed = {n for n in numbers(note) if n != 1}
    if therapist and claimed and set(settled) - {1} and not claimed & set(settled) and SAYS_NO.search(reply) is None:
        if re.search(r"\b(?:lot|much|less|more like|instead|could do|rather|zyada|kam)\b|ज़्यादा|कम", reply, re.IGNORECASE):
            return "The client answered with a different amount. Check which one was agreed."
    if refused:
        return None if NEGATIVE.search(reply) or yes else unclear
    if not yes and not (therapist and THERAPIST_ACTION.search(" ".join(therapist)) and not SAYS_NO.search(reply)):
        return unclear
    if NEGATIVE.search(reply) and is_english(reply):
        # "No diary. I'll put my phone away": keep the phone, never the diary.
        wanted = content(note)
        offered = content(" ".join(therapist)) - set().union(*(content(c) for c in yes)) if yes else set()
        turned_down = set().union(*(content(c) for c in parts if NEGATIVE.search(c)), offered)
        accepted = set().union(*(content(c) for c in yes)) if yes else set()
        # "No, not this week" often refuses something named in a line nobody cited.
        cited_words = content(" ".join(text for _, text in cited))
        unnamed = any(SAYS_NO.search(c) for c in client) and wanted - cited_words
        if wanted & (turned_down - accepted) or not wanted & accepted or unnamed:
            return "The client turned something down here. Check which part was a refusal and which was agreed."
    return None


# --------------------------------------------------------------- the verdict
PLACEHOLDER = re.compile(
    r"^(?:none\b|not (?:reported|discussed|stated|mentioned)\b|n/?a\.?$|(?:there (?:is|are|was|were) )?no (?:explicit|further|agreed|evidence|information|goals|follow.up|risk))",
    re.IGNORECASE,
)


def find_problem(note, section, cited):
    """Return (reason, may_be_used). cited is [(role, line text)] in order."""
    said = [(role, strip_label(re.sub(r"^\[\d+:\d+\]\s*", "", text))) for role, text in cited]
    for role, text in cited:
        name = label_of(text)
        if role and name and name[0].isupper():
            note = re.sub(rf"^(?:Mrs?\.? |Ms\.? )?{re.escape(name)}(?=['’\s])", f"The {role}", note)
    evidence = " ".join(text if re.search(r"[.?!।]$", text) else text + "." for _, text in said)
    someone_else = person_problem(note, evidence)
    if someone_else:
        return someone_else, True
    added = added_problem(note, evidence)
    if added:
        reason, conclusion = added
        return reason, not conclusion
    checks = [
        number_problem(note, evidence),
        day_problem(note, evidence),
        correction_problem(note, evidence),
        speaker_problem(note, section, said),
        plan_problem(note, said) if section == "plan" else None,
        polarity_problem(note, said),
        timing_problem(note, evidence),
        invented_problem(note, evidence),
    ]
    reason = next((r for r in checks if r), None)
    return (reason, True) if reason else (None, True)
