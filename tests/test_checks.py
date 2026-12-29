"""What the checks must catch, what they must let through, and how often."""

import io
import json
import unittest
from datetime import UTC, datetime, timedelta

from docx import Document

from app import create_app
from config.config import WorkflowError
from example import scripted_draft
from measure_checks import DATA, score
from summarizer.docgen import document
from summarizer.safety import needs_reading
from summarizer.speakers import roles
from summarizer.summarizer import draft, review_cues, transcript_lines, validate


def check(note, *lines, section="concerns", refs=None):
    numbered = transcript_lines("\n".join(lines))
    refs = refs or list(numbered)
    entry = {"section": section, "lines": refs, "note": note}
    return next(validate({"items": [entry]}, numbered))


class Model:
    """Returns each prepared answer once, in order."""

    def __init__(self, *answers, size=len):
        self.answers = iter(answers)
        self.sent = []
        self.count = size

    def generate(self, system, text, schema):
        self.sent.append(text)
        answer = next(self.answers)
        return {"items": answer} if isinstance(answer, list) else answer


class TestOneBadSentence(unittest.TestCase):
    def test_a_bad_sentence_does_not_lose_the_others(self):
        text = "Client: I walked three times.\nClient: Sleep is better.\nClient: I will call my sister."
        items = draft(
            text,
            Model(
                [
                    {"section": "progress", "lines": [1], "note": "The client walked 5 times."},
                    {"section": "progress", "lines": [2], "note": "Sleep is better."},
                    {"section": "plan", "lines": [3], "note": "The client will call their sister."},
                ]
            ),
        )
        self.assertEqual([bool(i["note"]) for i in items], [False, True, True])
        self.assertIn("number", items[0]["warning"])
        self.assertEqual(items[0]["suggestion"], "The client walked 5 times.")

    def test_a_failed_excerpt_is_reported_and_the_rest_is_kept(self):
        text = "\n".join(f"Client: Sentence number {i} about sleep." for i in range(400))
        good = [{"section": "concerns", "lines": [1], "note": "Talked about sleep."}]
        skipped = []
        model = Model(good, *[{"bad": 1}] * 40)
        items = draft(text, model, skipped=skipped)
        self.assertEqual(len(items), 1)
        self.assertTrue(skipped)
        self.assertEqual(skipped[-1][1], 400)

    def test_small_talk_is_an_answer_not_a_failure(self):
        model = Model([])
        with self.assertRaises(WorkflowError):
            draft("Client: Hello.", model)
        self.assertEqual(len(model.sent), 1)


class TestSupport(unittest.TestCase):
    def assertHeld(self, note, *lines, **options):
        self.assertFalse(check(note, *lines, **options)["note"], note)

    def assertKept(self, note, *lines, **options):
        self.assertEqual(check(note, *lines, **options)["note"], note)

    def test_numbers_in_words_digits_and_hindi(self):
        self.assertKept("The client walked 3 times.", "Client: I walked three times.")
        self.assertKept("The client walked 5 times.", "Client: मैं ५ बार चला।")
        self.assertKept("The client walked five times.", "Client: मैं पाँच बार चला।")
        self.assertKept("The score was 142.", "Client: I got one forty-two.")
        self.assertHeld("The client walked 4 times.", "Client: I walked three times.")
        self.assertHeld("It lasted six weeks.", "Client: It lasted six days.")

    def test_a_dropped_not(self):
        source = "Client: I have not been sleeping well since March."
        self.assertHeld("The client has been sleeping well since March.", source)
        self.assertKept("The client has not been sleeping well since March.", source)

    def test_question_and_answer(self):
        lines = ("Therapist: Would you show me the drawings?", "Client: Nah. It's private.")
        self.assertHeld("The client agreed to show the drawings.", *lines, section="response")
        self.assertKept("The client declined to show the drawings.", *lines, section="response")

    def test_plan_keeps_the_agreed_part_only(self):
        lines = (
            "Therapist: Would you keep a sleep diary?",
            "Client: No, not a diary. I'll put my phone away before bed.",
        )
        self.assertKept("The client will put their phone away before bed.", *lines, section="plan")
        self.assertHeld("The client will keep a sleep diary.", *lines, section="plan")
        self.assertHeld("The client will join a class.", "Client: Maybe a class. I'll think about it.", section="plan")

    def test_who_and_about_whom(self):
        self.assertHeld("The client has panic attacks.", "Client: My sister. She's been having panic attacks.")
        self.assertHeld("The client feels nobody listens.", "Therapist: So nobody listens to you.")
        self.assertHeld("The client drinks every night.", "Client: I used to drink every night, last year.")

    def test_corrected_value(self):
        source = "Client: I went four times. Sorry, twice, not four."
        self.assertHeld("The client went four times.", source)
        self.assertKept("The client went twice.", source)

    def test_methods_and_diagnoses_need_a_source(self):
        self.assertHeld("The therapist used EMDR.", "Therapist: Could you drive past it again?")
        invented = check("The client has obsessive-compulsive disorder.", "Client: I do sums all night.")
        self.assertFalse(invented["note"])
        self.assertNotIn("suggestion", invented)
        self.assertKept(
            "The client reported being diagnosed with anxiety disorder in the past.",
            "Client: I was diagnosed with an anxiety disorder years ago.",
        )

    def test_long_speech_keeps_its_speaker(self):
        speech = "[01:02] Client: " + "I kept thinking about the move. " * 20 + "I signed the lease."
        lines = transcript_lines(speech)
        self.assertGreater(len(lines), 1)
        self.assertTrue(all(t.startswith("[01:02] Client: ") for t in lines.values()))
        self.assertEqual(set(roles(lines).values()), {"client"})

    def test_speaker_names_and_initials(self):
        def said(*lines):
            return list(roles(transcript_lines("\n".join(lines))).values())

        self.assertEqual(
            said("Dr Rao: Hi.", "Asha: Hi.", "Dr Rao: So?", "Asha: Fine."),
            ["therapist", "client"] * 2,
        )
        self.assertEqual(said("T: Hi.", "C: Hi."), ["therapist", "client"])
        self.assertEqual(said("C: Hi.", "P: Hi."), ["therapist", "client"])
        # Two names and no clue: say so instead of guessing.
        self.assertEqual(said("Asha: Hi.", "Meena: Hi.", "Asha: So?", "Meena: Ok."), [None] * 4)
        self.assertEqual(said("Remember one thing: rest."), [None])

    def test_names_do_not_reach_the_model(self):
        model = Model([{"section": "concerns", "lines": [2], "note": "Tired."}])
        draft("Dr Rao: How are you?\nAsha: Tired.\nDr Rao: Why?\nAsha: Work.", model)
        self.assertNotIn("Asha", model.sent[0])
        self.assertIn("Client: Tired.", model.sent[0])


class TestSafetyLines(unittest.TestCase):
    def test_everyday_wording(self):
        for line in (
            "I don't want to be here any more.",
            "I'm not thinking of ending my life.",
            "He grabbed me and wouldn't let me out.",
            "Khud ko nuksaan pahunchane ka khayal ab nahi aata.",
            "मैं जीना नहीं चाहती।",
        ):
            self.assertTrue(needs_reading(line), line)
        for line in ("My feet are killing me.", "I'm dying for a coffee.", "I hit traffic."):
            self.assertFalse(needs_reading(line), line)

    def test_lines_are_shown_without_any_model(self):
        client = create_app(False).test_client()
        data = {"text": "Client: I slept.\nClient: I don't want to be here any more."}
        self.assertEqual(client.post("/api/cues", json=data).status_code, 403)
        reply = client.post("/api/cues", json=data, headers={"X-Session-Consent": "confirmed"})
        self.assertEqual(reply.json["cues"]["safety"], [2])
        self.assertEqual(len(reply.json["lines"]), 2)

    def test_a_line_already_quoted_in_the_note_is_still_listed(self):
        lines = transcript_lines("Client: I'm not thinking of ending my life.")
        entry = {"section": "safety", "lines": [1], "note": "Denied such thoughts."}
        items = list(validate({"items": [entry]}, lines))
        self.assertTrue(items[0]["note"])
        self.assertEqual(review_cues(lines, items)["safety"], [1])

    def test_a_safety_line_is_only_ever_quoted(self):
        kept = check("The client is at low risk.", "Client: I'm not thinking of ending my life.")
        self.assertEqual(kept["note"], "“Client: I'm not thinking of ending my life.”")


class TestDemo(unittest.TestCase):
    def test_four_planted_mistakes_are_held_and_five_right_sentences_pass(self):
        result = scripted_draft()
        held = [i["suggestion"] for i in result["items"] if not i["note"]]
        self.assertEqual(
            held,
            [
                "The client has been off sick with depression.",
                "The client tried the breathing exercise four times.",
                "The therapist used CBT to challenge negative thoughts.",
                "The client will keep a sleep diary this week.",
            ],
        )
        self.assertEqual(sum(bool(i["note"]) for i in result["items"]), 5)
        self.assertEqual(result["cues"]["safety"], [8])


class TestDocument(unittest.TestCase):
    def test_file_date_is_today(self):
        file = document({"reviewed": True, "notes": {"plan": "Rest"}})
        made = Document(io.BytesIO(file.getvalue())).core_properties.created
        now = datetime.now(UTC).replace(tzinfo=None)
        self.assertLess(abs(now - made.replace(tzinfo=None)), timedelta(minutes=5))


class TestMeasured(unittest.TestCase):
    """Fail if a change makes the published scores worse."""

    def test_unseen_set(self):
        result, _ = score(json.loads((DATA / "unseen.json").read_text("utf-8")))
        self.assertGreaterEqual(result["ok", "in_note"], 87)
        self.assertLessEqual(result["wrong", "in_note"], 22)
        self.assertGreaterEqual(result["safety", "yes", True], 32)
        self.assertLessEqual(result["safety", "no", True], 2)


if __name__ == "__main__":
    unittest.main()
