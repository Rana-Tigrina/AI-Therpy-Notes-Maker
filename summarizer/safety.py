"""Point at lines a therapist should read before signing.

This is a word list in English, Hindi and Hinglish. It reads nothing between
the lines, it will miss some, and it says nothing about anyone's risk. It is
deliberately broad: a needless pointer costs one glance.
"""

import re

SELF = r"(?:my|your|him|her|them|our)sel(?:f|ves)"
ENGLISH = [
    # Not wanting to be alive, including denials and other people's experience.
    r"suicid\w*|self[- ]?(?:harm|injur)\w*|ideation|safety plan|crisis (?:line|team)|helpline",
    rf"(?:harm|hurt|injur|kill|cut)\w* (?:to )?{SELF}",
    r"(?:end|ended|ending|take|took|taking|taken) (?:it all|(?:my|his|her|their|your)(?: own)? li(?:fe|ves))",
    r"(?:not |\w*n['’]t |never |stop(?:ped)? )(?:really )?(?:want\w* to (?:be (?:here|alive|around)|live|exist|wake up|carry on|go on)"
    r"|wak\w* up|be here any ?more|see (?:a|any) (?:point|reason) (?:in|to) (?:liv|be|go|carry)\w*)",
    r"want\w* to (?:die|disappear(?! (?:into|under|off|from))|not exist|not be here|not wake up)|wish\w* (?:I|he|she|they)(?: was| were|['’]d| had| wasn['’]t| weren['’]t)[^.?!]{0,25}(?:dead|born|here|alive|gone|woken)",
    r"not wanting to (?:be (?:here|alive|around)|live|wake up)|better off (?:dead|without (?:me|him|her|them))|better off if (?:I|he|she)",
    r"(?:without me|if I (?:was|were|wasn['’]t|weren['’]t|am not|disappeared|died)[^.?!]{0,20}(?:gone|around|here|picture|dead)?)[^.?!]{0,30}\b(?:better|easier|fine|manage|notice)",
    r"(?:better|easier|fine|manage)[^.?!]{0,30}\b(?:without me|if I (?:was|were|wasn['’]t|weren['’]t|am not|disappeared|died))",
    r"(?:no|what['’]?s the|what is the|any) (?:point|reason) (?:in|of|to) (?:living|being here|sticking around|going on|carrying on|being alive|go on|carry on|live|be here)",
    r"(?:disappear|be gone|sleep|gone) (?:for good|forever|for ever)|wake up and (?:I['’]m )?[^.?!]{0,20}disappointed|disappointed (?:that )?I (?:did|woke)",
    r"goodbye (?:letters?|notes?|messages?)|(?:giv\w+) (?:all )?my (?:things|stuff|belongings) away|(?:won['’]t|not) be (?:needing|here|around)[^.?!]{0,25}(?:longer|much|to see)",
    r"(?:scars?|cuts?|marks?|burns?) on (?:my|his|her|their|your) (?:arms?|wrists?|legs?|thighs?|body)|(?:dark|bad|those|scary|the) thoughts?\b[^.?!]{0,30}\b(?:come|came|back|pop|again|return|low)",
    r"the thought (?:does|did|still|of (?:it|not))|thoughts? of (?:not|ending|dying|death)|overdos\w*|relaps\w* (?:in|with) (?:cutting|harm)",
    r"(?:end|ending|ended) (?:things|it)\b|(?:those|these|such) thoughts|(?:everything|it all|all of it|my head) to (?:just )?stop|(?:don['’]t|not|can['’]t) trust (?:myself|what (?:I|my))",
    r"(?:not|n['’]t|never) (?:plan\w* (?:on|to) )?(?:be|being) (?:around|here)\b|(?:tried|trying|attempt\w*) to (?:die|kill|end|hurt|harm)|(?:suicide |an |my )attempt(?:ed)? (?:on|in|to)|letters? to (?:each|all|my|them|everyone)[^.?!]{0,30}(?:in case|if|when|goodbye)|just in case (?:I|something)",
    r"wish (?:I|it)[^.?!]{0,25}\b(?:instead|with (?:him|her|them)|me)\b|(?:should|could) have been me|I['’]m safe\b|(?:not |un)safe (?:on|at|with|around|to)|don['’]t (?:feel|think I['’]m) safe",
    r"(?:scratch|burn|bit|bruis)\w* (?:myself|herself|himself|my (?:arm|leg|skin|wrist)s?)|(?:haven['’]t|not|stopped|started|been) (?:\w+ )?cut(?:ting)?\b(?! (?:down|back|out|off|it|the|my hair|corners|\w+ (?:hair|grass)))|(?:did|have|had|only) (?:try|tried) (?:it )?(?:once|twice|before)|no plans,? if that",
    r"giv\w+ (?:all )?(?:my|his|her) \w+ away|not (?:bothered|fussed) (?:about|if)[^.?!]{0,20}(?:here|wake|alive|living)|point (?:of|in) me\b|(?:insurance|they|everyone|you|she|he|kids)[^.?!]{0,30}\b(?:when|once|after) I['’]?(?:m| am) (?:gone|dead)|a widow\b[^.?!]{0,20}|insurance[^.?!]{0,30}\b(?:sort|pay|cover|look after)\w* (?:them|it|everyone)",
    # Harm to others.
    r"sort (?:him|her|them|my \w+) out\b|threat\w*|done time|(?:babysit|coach|uncle|teacher|priest|stepdad|stepfather)[^.?!]{0,60}(?:just me|alone with me|do you have to tell|don['’]t tell|our secret)|do you have to tell",
    r"lock(?:s|ed) (?:me|him|her|us|them) (?:in|out|up)\b|(?:takes?|took|keeps?|kept|hides?|hid) (?:my|her|his) (?:\w+ )?(?:card|phone|passport|money|pension|keys|tablets|wages|salary)\b|won['’]t (?:give|let) me (?:my|any|eat|have|see)\b|scared of (?:him|her)|walk(?:ing)? on eggshells",
    r"what I(?:['’]d| would| might| could) do to|(?:want\w*|going|like) to (?:hit|punch|smash|slap|hurt|kill|strangle)\b",
    r"homicid\w*|(?:harm|hurt|kill|attack|stab|strangl)\w* (?:him|her|them|someone|somebody|people|my \w+|the \w+)\b",
    r"voices? (?:say|tell|told|said|keep)\w*|make (?:him|her|them|my \w+) pay|(?:scared|afraid|frightened) of (?:myself|what I)",
    r"shook the (?:baby|cot|child)|shook (?:him|her|the \w+)[^.?!]{0,20}(?:hard|baby|cot)",
    # Violence, abuse and control.
    r"abus(?:e|ed|es|ive|ing|er)\b|assault\w*|rap(?:e|ed|ist)\b|molest\w*|violen(?:t|ce)|restraining order|stalk\w*",
    r"(?:hits?|hitting|beats?|beating|beaten|slaps?|slapped|punche[ds]|punching|kick(?:s|ed)|chok(?:es|ed|ing)|shov(?:es|ed)|push(?:es|ed)|grab(?:s|bed)|threat(?:ens|ened|ening)|hurts?) (?:me|us|him|her|them|my|the (?:kids?|children|baby))\b",
    r"(?:touched|touching) (?:me|her|him|us)\b|raised? (?:his|her) hand|(?:lays?|laid) (?:a )?hands? on|used to (?:beat|hit|belt)|with (?:a|the|his|her) belt",
    r"(?:wouldn['’]t|won['’]t|doesn['’]t|not|never) let (?:me|her|him) (?:out|leave|go|see|work|have)|who I(?:['’]m| am) allowed to|(?:checks?|takes?|keeps?|controls?) my (?:phone|money|bank card|card|salary|passport|wages)",
    r"if I (?:ever )?(?:leave|left|tell|told|go|say)[^.?!]{0,30}(?:he|she|they)(?:['’]ll| will|['’]d| would)|(?:make sure|make) I (?:regret|pay|never)|(?:come|came|coming) into my (?:room|bed)|(?:never|not|haven['’]t) told (?:anyone|anybody|my mum|my mother|a soul)",
    r"(?:scared|afraid|frightened|terrified) (?:of (?:him|her|them|my|going home|what (?:he|she|they))|to go home)|(?:turns|turned|shows|showed) up outside|follow(?:s|ed|ing) me",
]
HINDI = [
    r"आत्महत्या|खुदकुशी|(?:खुद़?|अपने आप|स्वयं|ख़ुद) को[^।,]{0,15}(?:नुकसान|नुक़सान|चोट|हानि|ख़त्म|खत्म|मार)|स्वतःला इजा",
    r"जीन[ाे] (?:का मन |की इच्छा |में )?(?:नहीं|नही|कोई)|(?:नहीं|नही) जीना|मर(?:ने| जा|ना चाह)|जान (?:लेने|देने|दे दूँ|ले लूँ)|अपनी जान",
    r"ज़?ज़िंदगी (?:से (?:थक|तंग|ऊब)|ख़?खत्म)|जिंदगी (?:से (?:थक|तंग|ऊब)|खत्म)|(?:सब|सब कुछ|सबकुछ) (?:ख़त्म|खत्म) कर|(?:मैं|मेरे) (?:न|ना) (?:रहूँ|रहूं|रहने|होने)|मेरे बिना[^।]{0,30}(?:ठीक|आसान|बेहतर|खुश)",
    r"मेरे (?:जाने|मरने|न रहने|ना रहने) के बाद|ऊपर ?वाल[ाे][^।]{0,20}(?:बुला|उठा)|मार (?:डाल|दूँ|दूं)|जान से मार|(?:उनसे|उससे|पति से|पापा से) (?:बहुत )?डर|कमरे में बंद",
    r"मार(?:ते|ता|ती|ा|ने|पीट)(?: |$|।|,|-)|मारपीट|पीट(?:ते|ता|ती|ा|ने)|हाथ उठा|थप्पड़|धमक(?:ी|ाते|ाता|ाया)|गलत तरीके से छ|ज़बरदस्ती|जबरदस्ती",
]
HINGLISH = [
    r"(?:khud|apne aap|apni) (?:ko|jaan)[^.,?!]{0,20}(?:nuksaan|nuksan|chot|maar|khatam|khatm|hurt|harm|de|le)\w*|khud ?kushi|aatm?ahatya|atmahatya",
    r"(?:jeena|jina|jeene|jine)[^.,?!]{0,15}(?:nahi|nahin|mann|man)|(?:nahi|nahin) (?:jeena|jina)|mar(?:ne| jaa?\w*|na chah\w*)\b|(?:zindagi|jindagi)[^.,?!]{0,12}(?:khatam|khatm|thak|tang)|(?:thak|tang)[^.?!]{0,20}(?:zindagi|jindagi)",
    r"sab(?: kuch)? (?:khatam|khatm) (?:kar|ho)|(?:main|mai|mein) (?:na|nahi|nahin) (?:rah\w+|hoti|hota)|mere bina[^.?!]{0,30}(?:theek|thik|aasan|better|khush)",
    r"upar ?wala[^.?!]{0,20}(?:bula|utha)|(?:maar|jaan se maar)(?: hi)? (?:daal|de|doon|dun)\w*|khud se dar|chitthi[^.?!]{0,30}(?:sab|sabke|naam)|mere (?:jaane|jane|marne|baad)[^.?!]{0,30}(?:chain|khush|sukoon|theek|aaram)|(?:usse|unse|pati se|papa se) dar lag\w*",
    r"alvida|(?:chala|chali) (?:jaunga|jaungi|jaoon)[^.?!]{0,40}(?:pareshani|bojh|problem|dikkat)|bojh (?:hoon|hun|ban)",
    r"haath utha\w*|(?:mujhe|mujh ko|mummy ko|maa ko|bachchon ko|bachche ko|usko|use) (?:bahut )?(?:maar(?:te|ta|ti|a)|peet(?:te|ta|ti|a))\b|maar ?peet|thappad|dhamki|dhamka\w*",
]
SAFETY_LANGUAGE = re.compile(
    r"\b(?:" + "|".join(ENGLISH + HINGLISH) + r")|" + "|".join(HINDI), re.IGNORECASE
)
# Everyday phrases that share these words.
FIGURATIVE = re.compile(
    r"\b(?:kill(?:ing|ed|s)? (?:time|me|for)|my (?:feet|back|head|knees?|legs?|shoes) (?:are|is|was|were) killing|"
    r"(?:hit|beat|hurt)\w* (?:me|us) (?:that|how|like|at|\w+ nil|\d)|(?:beat|beats|beating|thrash\w*) [\w ]{2,25} (?:at|in the|by) |end(?:ing)? (?:it|things) (?:there|on|with (?:a|the|my (?:gym|phone)))|beats me|kick(?:ed)? (?:myself|her out of|the habit)|"
    r"(?:strangle|kill|murder)\w* (?:the|that|this) (?:printer|computer|laptop|car|phone|alarm|wifi)|dead (?:tired|on|line|end|good)|died (?:of|laughing)|dying (?:to|for|of (?:embarrassment|laughter|boredom))|"
    r"to death|shoot(?:ing)? hoops|bored? (?:out|stiff))\b",
    re.IGNORECASE,
)


def needs_reading(text):
    return bool(SAFETY_LANGUAGE.search(FIGURATIVE.sub(" ", text)))
