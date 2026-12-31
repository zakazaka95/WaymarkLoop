import copy
import itertools
import json
import unittest
from local_demo import A, B, C, CONTRACT, UserError, args_for, example, load, replay, ROOT


class WaymarkLoopTests(unittest.TestCase):
    def setUp(self):
        self.ex = copy.deepcopy(example)
        self.c, self.msg, self.ai, self.m = load(self.ex["contract"], "items")
        self.ai.first = self.ex["labels"]
        self.data = self.ex["inputs"]

    def state(self):
        return getattr(self.c, self.ex["view"])(0)

    def step(self, n):
        step = self.ex["steps"][n]
        self.msg.sender_address = {"owner": A, "peer": B, "guest": C}[step["actor"]]
        return getattr(self.c, step["method"])(*args_for(step, self.state() if n else {}, self.ex))

    def test_six_junction_full_prompt_and_longest_dead_end(self):
        nodes = {"J" + str(i): {"LEFT": "J" + str(i),
                  "RIGHT": "GOAL" if i == 5 else "J" + str(i+1), "cost": i+1} for i in range(6)}
        self.data["floor"] = {"destination": '"' * 80, "nodes": nodes, "entrances": ["J0"]}
        self.data["signs"] = {k: '"' * 259 + str(i) for i, k in enumerate(nodes)}
        self.ai.first = {k: "BOTH" for k in nodes}
        self.step(0)
        result = self.step(1)
        self.assertEqual(result["order"]["cost"], 21)
        self.assertEqual(result["order"]["max_turns"], 6)
        self.assertEqual(json.loads(self.ai.prompts[0].split("\nROWS=")[1])["J5"]["sign"],
                         self.data["signs"]["J5"])

    def test_reproducible_walkthrough(self):
        proof = replay()
        saved = json.loads((ROOT / "evidence/local-demo.json").read_text("utf-8"))
        self.assertEqual(self.m.encode(proof), self.m.encode(saved))

    def test_malformed_and_missing_ballots_never_commit(self):
        for n in range(1):
            self.step(n)
        before = self.state()
        for value in ({}, dict(self.ex["labels"], extra="OTHER"), [], "{}", '{"a":2,"a":3}',
                      {k: False for k in self.ex["labels"]}, {k: "invented" for k in self.ex["labels"]}):
            self.ai.first = value
            with self.assertRaises(UserError):
                self.step(1)
            self.assertEqual(self.state(), before)

    def test_validator_rebuilds_labels_and_commitment(self):
        for n in range(1):
            self.step(n)
        before = self.state()
        self.ai.second = dict(self.ai.first)
        self.ai.second["J1"] = "RIGHT"
        with self.assertRaises(AssertionError):
            self.step(1)
        self.ai.second = None
        for field in ("binding", "prompt_sha256", "prompt_bytes"):
            self.ai.mutate = lambda r: {**r, field: "altered"}
            with self.assertRaises(AssertionError):
                self.step(1)
        self.assertEqual(self.state(), before)

    def test_complete_prompt_or_reject_before_model_call(self):
        with self.assertRaises(UserError):
            self.m.ballot("x", "", {"r": "x" * 12288}, ["A"])
        self.assertEqual(self.ai.prompts, [])
        self.assertRaises(UserError, self.m.text, "é" * 6, 10)
        self.assertRaises(UserError, self.m.decode, '{"x":{"a":1,"a":2}}')

    def test_shortest_looking_route_can_hide_loop(self):
        self.step(0)
        report = self.step(1)
        pin = self.state()["order_hash"]
        self.assertEqual(report["order"]["cost"], 2)
        self.assertEqual(self.c.follow(0, pin, '{"J1":"RIGHT"}'), {"kind": "REACHES", "max_turns": 3})
        self.assertEqual(self.c.follow(0, pin, "{}")["kind"], "LOOP")
        self.assertNotIn('"cost"', self.ai.prompts[0])
        self.assertNotIn("GOAL", self.ai.prompts[0])

    def test_wrong_operator_changed_order_and_repeat(self):
        self.step(0)
        self.assertRaises(UserError, self.c.survey, 0, self.state()["map_hash"], "{}")
        self.msg.sender_address = B
        self.assertRaises(UserError, self.c.survey, 0, "stale", json.dumps(self.data["signs"]))
        self.step(1)
        pin = self.state()["order_hash"]
        self.assertRaises(UserError, self.c.commission, 0, pin)
        self.msg.sender_address = A
        self.assertRaises(UserError, self.c.commission, 0, "old")
        self.step(2)
        self.assertRaises(UserError, self.c.commission, 0, pin)

    def test_no_exit_even_with_edits(self):
        self.data["floor"]["nodes"]["J0"]["LEFT"] = "J1"
        self.data["floor"]["nodes"]["J2"]["RIGHT"] = "J1"
        self.step(0)
        self.assertEqual(self.step(1)["decision"], "IMPOSSIBLE")
        self.assertRaises(UserError, self.step, 2)

    def test_unknown_is_a_stop_even_if_turns_lead_to_goal(self):
        self.ai.first["J0"] = "UNCLEAR"
        self.ai.second = dict(self.ai.first, J0="NO_SIGN")
        self.step(0)
        report = self.step(1)
        self.assertEqual(report["before"]["kind"], "STOP")
        self.assertEqual(report["order"]["edits"], {"J0": "LEFT"})

    def test_malformed_map_and_missing_signs(self):
        self.data["floor"]["nodes"]["J1"]["LEFT"] = "J5"
        self.assertRaises(UserError, self.step, 0)
        self.data["floor"]["nodes"]["J1"]["LEFT"] = "J0"
        self.step(0)
        self.data["signs"].pop("J2")
        self.assertRaises(UserError, self.step, 1)
        self.assertFalse(self.ai.prompts)

    def test_unreachable_broken_branch_needs_no_work(self):
        self.ai.first["J0"] = "LEFT"
        self.ai.first["J2"] = "UNCLEAR"
        self.step(0)
        self.assertEqual(self.step(1)["decision"], "CLEAR")
        self.assertRaises(UserError, self.step, 2)

    def test_enumerate_all_small_maps_against_finite_walks(self):
        # Independent oracle. After two turns any surviving path has failed the bound.
        for edges in itertools.product(["J0", "J1", "GOAL"], repeat=4):
            nodes = {k: dict(LEFT=edges[i*2], RIGHT=edges[i*2+1], cost=i+1)
                     for i, k in enumerate(["J0", "J1"])}
            plan = dict(nodes=nodes, entrances=["J0"])
            for a, b in itertools.product(["LEFT", "RIGHT", "BOTH", "UNCLEAR"], repeat=2):
                labels = dict(J0=a, J1=b)
                feasible = []
                for x, y in itertools.product(["", "LEFT", "RIGHT"], repeat=2):
                    overwrite = dict(J0=x, J1=y)
                    frontier = {"J0"}
                    for _ in range(2):
                        after = set()
                        for k in frontier:
                            if k in ("GOAL", "STUCK"):
                                after.add(k)
                            else:
                                label = overwrite[k] or labels[k]
                                if label == "UNCLEAR":
                                    after.add("STUCK")
                                for side in ["LEFT", "RIGHT"]:
                                    if label in (side, "BOTH"):
                                        after.add(nodes[k][side])
                        frontier = after
                    if frontier == {"GOAL"}:
                        feasible.append(int(bool(x)) + 2 * bool(y))
                order = self.m.cheapest(plan, labels)["order"]
                self.assertEqual(None if order is None else order["cost"], min(feasible, default=None))


if __name__ == "__main__":
    unittest.main()
