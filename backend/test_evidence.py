import json
import unittest

from .evidence import checked, evidence_for, prompt


def answer(text, key="1"):
    return json.dumps(dict(evidence=key, lesson=text))


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.facts = dict(played="Be2", mover="white", player="white", phase="Early",
                          classification="Good", white_cp=-15, previous_white_cp=17,
                          board_changes=["The bishop moves from c4 to e2, out of reach of the knight on b6."],
                          comparison=dict(difference="Bb3 leaves the pawn on d5 with 3 defenders instead of 2 after Be2.",
                                          alternative=dict(variation="Bb3 a5 a4 c6 Be3")))
        self.items = evidence_for(self.facts)

    def test_comparison_includes_defender_evidence(self):
        messages, schema = prompt(self.facts, self.items)
        self.assertEqual(schema["properties"]["evidence"]["enum"], ["1"])
        self.assertIn("d5", messages[1]["content"])
        self.assertNotIn("a5", messages[1]["content"])
        self.assertNotIn("white_cp", str(messages))
        tip = checked(answer("Compare Be2 and Bb3 by counting the defenders of d5."), self.items, "Be2")
        self.assertEqual(tip["evidence"]["source"], "Move comparison")

    def test_counts_are_directional(self):
        tip = "Before playing Be2, check if Bb3 keeps three defenders on d5 instead of two."
        self.assertIsNotNone(checked(answer(tip), self.items, "Be2"))
        for bad in (tip.replace("three", "four"), tip.replace("Bb3", "Be2"),
                    tip.replace("d5", "e2"), tip.replace("two", "three")):
            self.assertIsNone(checked(answer(bad), self.items, "Be2"))

    def test_unsupported_claims(self):
        for lesson in (
            "Compare Be2 and Bb3 to defend f7.",
            "Look for Nd5 to defend the pawn.",
            "Check if Be2 leaves d5 undefended.",
            "Use Bb3 to force a fork on d5.",
            "Look at the knight on d5 before playing Be2.",
            "Look at the bishop on c4 and capture the queen.",
            "Check Be2 for a loss of 32 cp.",
            "Compare Be2 and Bb3 before you move. This wins.",
            "Check how Bb3 keeps three defenders.",
            "Consider the overall position carefully.",
            "Be2 is good because it drops fewer than five points.",
        ):
            with self.subTest(lesson):
                self.assertIsNone(checked(answer(lesson), self.items, "Be2"))

    def test_invalid_citations_and_schema(self):
        tip = "Count the defenders of d5 before Be2."
        for raw in ("", "[]", "null", "{}", answer(tip, "2"), answer(tip, 1),
                    answer(None), answer(tip)[:-1], answer(tip) + " trailing"):
            self.assertIsNone(checked(raw, self.items, "Be2"))

    def test_reply_mate_takes_priority(self):
        self.facts.update(played="g4", tactics=[dict(kind="Checkmate", source="Reply",
                          text="The opponent could play Qh4#. The king has no legal reply.")])
        evidence = evidence_for(self.facts)
        self.assertEqual(len(evidence), 1)
        self.assertIn("Reply", evidence[0]["source"])
        self.assertIsNotNone(checked(answer("Before playing g4, look for the possible checkmate Qh4#."), evidence, "g4"))
        self.assertIsNone(checked(answer("Look at Qh4# because your king is in check."), evidence, "g4"))
        self.assertIsNone(checked(answer("Check if Black played Qh4#."), evidence, "g4"))

    def test_shield_and_escape_stay_together(self):
        result = evidence_for(dict(classification="Best", structure=[
            dict(kind="Pawn shield", text="White loses cover on h2."),
            dict(kind="Escape square", text="White gains an escape to h2.")]))
        self.assertEqual(result, [dict(source="King safety", text="White loses cover on h2. White gains an escape to h2.")])

    def test_no_evidence(self):
        self.assertEqual(evidence_for(dict(played="a3", classification="Good")), [])
