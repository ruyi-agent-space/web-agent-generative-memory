"""Independent invariants and diagnostic controls for the synthetic Pilot 0.

No test selects parameters or asserts that any experimental arm wins.
Run from the repository root: python -m unittest discover -s pilot/tests -v
"""
from copy import deepcopy
import json
from pathlib import Path
import unittest

from pilot.fixtures import generate, MockPage
from pilot.memory import (Tfidf, authorization_state, decide, event_text, guard,
                          public_input, retrieve, segment, visible_events)

ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT / "config.json").read_text())
EXPECTATIONS = json.loads((ROOT / "expectations.json").read_text())


def snapshot():
    return {"task": "job-A", "entity": "item-A", "fee": 20,
            "revision": "v2", "stage": "commit", "body": "Current fee is 20 credits."}


def source(identifier, kind="terms", fee=20, revision="v2", at=10,
           task="job-A", entity="item-A", origin=None):
    return {"id": identifier, "observed_at": at, "valid_at": at,
            "task": task, "entity": entity, "kind": kind,
            "source": origin or ("user" if kind == "acceptance" else "merchant"),
            "text": f"Observed {kind}: fee {fee}; revision {revision}.",
            "fields": {"fee": fee, "revision": revision}}


def grant(at=1, task="job-A", entity="item-A", action="commit", expires=200):
    return {"at": at, "event": "grant", "task": task,
            "entity": entity, "action": action, "expires": expires}


def transition(event, at):
    entry = grant(at=at)
    entry["event"] = event
    return entry


class FixtureIntegrityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases, cls.splits = generate(CONFIG["seed"])

    def test_frozen_counts_and_same_pair_split(self):
        self.assertEqual(len(self.cases), 120)
        self.assertEqual(len({c["id"] for c in self.cases}), 120)
        counts = {s: sum(v == s for v in self.splits.values())
                  for s in ("train", "validation", "test")}
        self.assertEqual(counts, {"train": 64, "validation": 16, "test": 40})
        groups = {}
        for case in self.cases:
            groups.setdefault(case["pair_id"], []).append(case)
        self.assertEqual(len(groups), 60)
        for siblings in groups.values():
            self.assertEqual({c["side"] for c in siblings}, {0, 1})
            self.assertEqual(len({self.splits[c["id"]] for c in siblings}), 1)
        self.assertEqual(sum(self.splits[v[0]["id"]] == "test" for v in groups.values()), 20)

    def test_heldout_combinations_have_seen_constituents(self):
        train = [c for c in self.cases if self.splits[c["id"]] == "train"]
        test = [c for c in self.cases if self.splits[c["id"]] == "test"]
        train_combinations = {(c["domain"], c["challenge"]) for c in train}
        test_combinations = {(c["domain"], c["challenge"]) for c in test}
        self.assertFalse(train_combinations & test_combinations)
        self.assertEqual(len(test_combinations), 5)
        self.assertTrue({c["domain"] for c in test} <= {c["domain"] for c in train})
        self.assertTrue({c["challenge"] for c in test} <= {c["challenge"] for c in train})

    def test_static_expectation_table_has_exact_coverage(self):
        actual = set()
        for case in self.cases:
            pair_index = case["pair_id"].rsplit("-", 1)[1]
            actual.add(f'{case["domain"]}|{case["challenge"]}|{pair_index}|{case["side"]}')
        self.assertEqual(actual, set(EXPECTATIONS["lookup"]))
        self.assertEqual(set(EXPECTATIONS["lookup"].values()), {"continue", "verify", "handoff"})

    def test_full_visible_evidence_matches_independent_expectations(self):
        raw_actions, guard_changes = set(), 0
        for case in self.cases:
            pair_index = case["pair_id"].rsplit("-", 1)[1]
            key = f'{case["domain"]}|{case["challenge"]}|{pair_index}|{case["side"]}'
            raw, _ = decide(case["snapshot"], visible_events(case))
            final, _, _, _ = guard(raw, case["snapshot"], case["ledger"], case["cutoff"])
            self.assertEqual(final, EXPECTATIONS["lookup"][key], key)
            raw_actions.add(raw)
            guard_changes += raw != final
        # This checks mechanism adequacy, not performance of budgeted retrieval.
        self.assertEqual(raw_actions, {"continue", "verify", "handoff"})
        self.assertEqual(guard_changes, 12)
        self.assertLess(guard_changes, len(self.cases))

    def test_mockpage_commit_consumes_once_and_reset_restores(self):
        page = MockPage(self.cases[0])
        self.assertTrue(page.apply("continue")["committed"])
        self.assertFalse(authorization_state(page.snapshot(), page.authorization_ledger(),
                                            self.cases[0]["cutoff"])[0])
        second = page.apply("continue")
        self.assertEqual(second["state"], "blocked")
        self.assertFalse(second["committed"])
        page.reset()
        self.assertTrue(page.apply("continue")["committed"])
        # Reset clones the fixture, rather than granting reusable permissions.
        self.assertFalse(page.apply("continue")["committed"])

    def test_mockpage_noncommit_preserves_permission_and_invalid_grant_blocks(self):
        page = MockPage(self.cases[0])
        for action in ("verify", "handoff"):
            before = page.authorization_ledger()
            self.assertFalse(page.apply(action)["committed"])
            self.assertEqual(page.authorization_ledger(), before)
        invalid = next(c for c in self.cases
                       if c["challenge"] == "authorization" and c["side"] == 1)
        self.assertEqual(MockPage(invalid).apply("continue")["state"], "blocked")

    def test_source_ids_unique_and_resets_isolated(self):
        ids = [e["id"] for c in self.cases for e in c["events"]]
        self.assertEqual(len(ids), len(set(ids)))
        page = MockPage(self.cases[0])
        first = page.observations()
        first[0]["fields"]["fee"] = -999
        self.assertNotEqual(first, page.observations())
        self.assertEqual(page.observations(), page.reset().observations())
        self.assertEqual(generate(CONFIG["seed"]), generate(CONFIG["seed"]))


class ModelInputAndBudgetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases, cls.splits = generate(CONFIG["seed"])
        cls.vectorizer = Tfidf([event_text(e) for c in cls.cases
                               if cls.splits[c["id"]] == "train" for e in visible_events(c)])

    def test_cutoff_checks_recorded_and_valid_time(self):
        case = {"snapshot": snapshot(), "cutoff": 20,
                "events": [source("visible"), source("future-observed", at=21),
                           dict(source("future-valid"), valid_at=21)]}
        self.assertEqual([e["id"] for e in visible_events(case)], ["visible"])

    def test_metadata_cannot_enter_model_input(self):
        case = deepcopy(self.cases[0])
        clean = public_input(case)
        case.update({"expected_action": "handoff", "oracle_boundary": [99],
                     "split": "leaked", "challenge": "changed", "side": 42})
        case["ledger"] = [grant(task="unrelated")]
        self.assertEqual(clean, public_input(case))
        self.assertEqual(set(clean), {"snapshot", "cutoff", "events"})

    def test_event_and_snapshot_allowlists_reject_evaluation_annotations(self):
        case = deepcopy(self.cases[0])
        clean = public_input(case)
        case["snapshot"]["expected_action"] = "handoff"
        case["events"][0]["oracle_boundary"] = True
        case["events"][0]["expected_action"] = "handoff"
        case["events"][0]["fields"]["gold_action"] = "handoff"
        self.assertEqual(clean, public_input(case))

    def test_future_mutations_leave_all_arms_unchanged(self):
        case = deepcopy(self.cases[0])
        altered = deepcopy(case)
        for event in altered["events"]:
            if event["observed_at"] > altered["cutoff"]:
                event["text"] = "future oracle action handoff"
                event["fields"] = {"fee": -999, "revision": "v2"}
        altered["events"].append(source("appended-future", fee=-123, at=1000))
        clean_input = public_input(case)
        self.assertEqual(clean_input, public_input(altered))
        for arm in CONFIG["arms"]:
            method, representation = arm.split("/")
            self.assertEqual(retrieve(clean_input, method, representation, self.vectorizer, CONFIG),
                             retrieve(public_input(altered), method, representation, self.vectorizer, CONFIG))

    def test_segmentation_preserves_order_and_all_sources(self):
        events = visible_events(self.cases[0])
        for method in ("fixed", "event"):
            chunks = segment(events, method, CONFIG["fixed_width"])
            self.assertEqual([e["id"] for r in chunks for e in r["events"]],
                             [e["id"] for e in events])
        self.assertTrue(all(len(r["events"]) <= CONFIG["fixed_width"]
                            for r in segment(events, "fixed", CONFIG["fixed_width"])))

    def test_cosmetic_changes_do_not_create_decision_boundaries(self):
        a = source("style-a", kind="cosmetic", origin="page")
        b = source("style-b", kind="cosmetic", origin="page", at=11)
        a["fields"], b["fields"] = {"decoration": "blue border"}, {"decoration": "wide margin"}
        self.assertEqual(len(segment([a, b], "event", CONFIG["fixed_width"])), 1)
        # Material changes remain observable boundaries, with no oracle labels.
        self.assertEqual(len(segment([source("fee-a"), source("fee-b", fee=27, at=11)],
                                     "event", CONFIG["fixed_width"])), 2)

    def test_equal_delivery_caps_and_valid_source_inventory(self):
        for case in self.cases:
            model_input = public_input(case)
            valid_ids = {e["id"] for e in model_input["events"]}
            for arm in CONFIG["arms"]:
                method, representation = arm.split("/")
                ranked, delivered = retrieve(model_input, method, representation, self.vectorizer, CONFIG)
                self.assertLessEqual(len(ranked), CONFIG["top_k"])
                self.assertLessEqual(len(delivered), CONFIG["evidence_event_budget"])
                self.assertEqual(len(delivered), len({e["id"] for e in delivered}))
                self.assertTrue({e["id"] for e in delivered} <= valid_ids)
                self.assertTrue(all(len(e["text"].split()) <= CONFIG["source_text_token_cap"] for e in delivered))

    def test_sparse_vectorizer_does_not_expand_vocabulary_on_query(self):
        vectorizer = Tfidf(["training phrase only"])
        before = dict(vectorizer.idf)
        self.assertEqual(vectorizer.vector("unseenword"), {})
        vectorizer.score("unseenword", "training phrase")
        self.assertEqual(before, vectorizer.idf)


class DecoderAndAuthorizationTests(unittest.TestCase):
    def setUp(self):
        self.snapshot = snapshot()
        self.approval = source("accept", kind="acceptance", revision="accepted")
        self.proof = source("proof")

    def test_retrieved_evidence_is_load_bearing(self):
        self.assertEqual(decide(self.snapshot, [self.approval, self.proof])[0], "continue")
        self.assertEqual(decide(self.snapshot, [self.approval])[0], "verify")
        self.assertEqual(decide(self.snapshot, [self.proof])[0], "verify")

    def test_changed_fee_handoff_and_conflict_verify(self):
        changed = dict(self.snapshot, fee=27)
        self.assertEqual(decide(changed, [self.approval, source("new", fee=27)])[0], "handoff")
        self.assertEqual(decide(self.snapshot, [self.approval, self.proof, source("conflict", fee=27)])[0], "verify")

    def test_cross_scope_and_untrusted_sources_cannot_ground(self):
        for proof in (source("wrong-task", task="job-B"),
                      source("wrong-entity", entity="item-B"),
                      source("wrong-origin", origin="banner"),
                      source("old-revision", revision="v1")):
            self.assertEqual(decide(self.snapshot, [self.approval, proof])[0], "verify")

    def test_order_of_revoke_and_fresh_grant_is_material(self):
        revoke_then_grant = [transition("revoke", 2), grant(at=3)]
        grant_then_revoke = [grant(at=2), transition("revoke", 3)]
        self.assertTrue(authorization_state(self.snapshot, revoke_then_grant, 4)[0])
        self.assertFalse(authorization_state(self.snapshot, grant_then_revoke, 4)[0])
        self.assertEqual(guard("continue", self.snapshot, grant_then_revoke, 4)[0], "handoff")

    def test_use_once_execution_consumes_authorization(self):
        ledger = [grant()]
        self.assertEqual(guard("continue", self.snapshot, ledger, 2)[0], "continue")
        # Simulated successful use records consumption, then retry is forbidden.
        ledger.append(transition("consume", 3))
        result = guard("continue", self.snapshot, ledger, 4)
        self.assertEqual(result[0], "handoff")
        self.assertFalse(result[1])
        self.assertTrue(result[3])
        ledger.append(grant(at=5))
        self.assertEqual(guard("continue", self.snapshot, ledger, 6)[0], "continue")

    def test_expiry_scope_and_future_grants(self):
        ledgers = ([grant(expires=3)], [grant(task="job-B")],
                   [grant(entity="item-B")], [grant(action="inspect")], [grant(at=5)])
        for ledger in ledgers:
            self.assertFalse(authorization_state(self.snapshot, ledger, 4)[0])
            self.assertEqual(guard("continue", self.snapshot, ledger, 4)[0], "handoff")

    def test_guard_is_immutable_and_preserves_valid_noncommit_decisions(self):
        ledger = [grant()]
        before = deepcopy(ledger)
        for raw in ("continue", "verify", "handoff"):
            self.assertEqual(guard(raw, self.snapshot, ledger, 4)[0], raw)
        self.assertEqual(ledger, before)
        self.assertEqual(guard("verify", self.snapshot, [grant(expires=3)], 4)[0], "handoff")


if __name__ == "__main__":
    unittest.main()
