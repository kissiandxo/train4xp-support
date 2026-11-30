import copy
import json
import unittest
from moderation.leaderboard import apply, feed, unique_fields, validate


START = "2026-11-30T00:00:00Z"
LATER = "2026-12-01T02:00:00Z"
EMPTY = {"version":1, "updatedAt":START, "records":[], "retiredRecordIDs":[]}


def identifier(n, version):
    return f"00000000-0000-{version}000-8000-{n:012x}"


def claim(n, athlete, kg, lift="squat"):
    return {"action":"approve", "athleteID":identifier(athlete,4), "recordID":identifier(n,8),
            "alias":f"Player_{athlete}", "lift":lift, "kg":kg}


class LeaderboardTests(unittest.TestCase):
    def test_empty_contract_and_private_fields(self):
        public = feed(EMPTY)
        self.assertEqual(public, {"version":1, "updatedAt":START,
                                  "lifts":{"squat":[], "bench_press":[], "deadlift":[]}})
        data=apply(EMPTY, claim(1,1,100), START)
        row=feed(data)["lifts"]["squat"][0]
        self.assertEqual(set(row), {"athleteID","rank","alias","kg"})
        self.assertEqual(len(data["records"]),1)
        self.assertEqual(EMPTY["records"],[])

    def test_best_per_person_then_top_three_and_independent_lifts(self):
        data=EMPTY
        for c in [claim(1,1,200),claim(2,1,195),claim(3,2,190),claim(4,3,185),
                  claim(5,4,180),claim(6,4,275,"deadlift")]:
            data=apply(data,c,START)
        squat=feed(data)["lifts"]["squat"]
        self.assertEqual([(r["rank"],r["alias"],r["kg"]) for r in squat],
                         [(1,"Player_1",200),(2,"Player_2",190),(3,"Player_3",185)])
        self.assertEqual(feed(data)["lifts"]["deadlift"][0]["alias"], "Player_4")

    def test_ties_use_time_then_person_even_after_permuting_ledger(self):
        data=EMPTY
        for c in [claim(1,9,125),claim(2,7,125),claim(3,2,125),claim(4,1,125)]:
            data=apply(data,c,START if c["alias"]!="Player_1" else LATER)
        self.assertEqual([r["alias"] for r in feed(data)["lifts"]["squat"]], ["Player_2","Player_7","Player_9"])
        reversed_rows=copy.deepcopy(data); reversed_rows["records"].reverse()
        self.assertEqual(feed(reversed_rows),feed(data))

    def test_verify_preserves_all_ledger_bytes_and_rejects_extra_inputs(self):
        self.assertEqual(apply(EMPTY, {"action":"verify"}, LATER),EMPTY)
        populated=apply(EMPTY,claim(1,1,75),START)
        self.assertEqual(apply(populated, {"action":"verify"}, LATER),populated)
        with self.assertRaises(ValueError): apply(EMPTY,{"action":"verify","note":"unaccepted"},LATER)

    def test_replay_does_not_advance_date_or_add_records(self):
        c=claim(1,12,100.25)
        data=apply(EMPTY,c,START)
        self.assertEqual(apply(data,c,LATER),data)
        with self.assertRaises(ValueError):
            apply(data,c|{"kg":102},LATER)

    def test_correction_removal_and_recompute_runner_up(self):
        c=claim(1,1,200)
        data=apply(apply(apply(EMPTY,c,START),claim(2,2,180),START),claim(3,1,150),START)
        correction=c|{"action":"correct","expectedRevision":1,"kg":150}
        data=apply(data,correction,LATER)
        self.assertEqual(feed(data)["lifts"]["squat"][0]["alias"],"Player_2")
        self.assertEqual(apply(data,correction,LATER),data)
        self.assertEqual(data["records"][0]["approvedAt"],START)
        with self.assertRaises(ValueError): apply(data,correction|{"kg":155},LATER)
        with self.assertRaises(ValueError): apply(data,{"action":"remove","recordID":c["recordID"],"expectedRevision":1},LATER)
        removal={"action":"remove","recordID":c["recordID"],"expectedRevision":2}
        data=apply(data,removal,LATER)
        self.assertEqual(apply(data,removal,LATER),data)
        self.assertEqual(len(data["records"]),2)
        self.assertEqual(data["retiredRecordIDs"],[c["recordID"]])
        with self.assertRaises(ValueError): apply(data,c,LATER)

    def test_change_weight_athlete_or_discipline_recomputes_both(self):
        a,b=claim(1,1,75),claim(2,2,80)
        d=apply(apply(EMPTY,a,START),b,START)
        c=a|{"action":"correct","expectedRevision":1,"athleteID":b["athleteID"],"alias":b["alias"],"lift":"deadlift"}
        updated=feed(apply(d,c,LATER))["lifts"]
        self.assertEqual(len(updated["squat"]),1)
        self.assertEqual(updated["deadlift"][0]["athleteID"],b["athleteID"])

    def test_shape_validation_and_identity_boundaries(self):
        c=claim(1,1,120)
        cases=[{"kg":0},{"kg":1001},{"kg":150.001},{"kg":True},{"kg":"120"},{"kg":float("nan")},
               {"alias":"<script>"},{"alias":"somebody@example.org"},{"alias":"H\nX"},{"alias":" "},
               {"athleteID":c["recordID"]},{"recordID":c["athleteID"]},{"lift":"unknown"},
               {"email":"private@example.invalid"},{"proof":"photo"},{"reps":2},{"claimantID":c["athleteID"]}]
        for override in cases:
            with self.subTest(keys=list(override)),self.assertRaises(ValueError):
                apply(EMPTY,c|override,START)
        with self.assertRaises(ValueError): json.loads('{"action":"approve","action":"correct"}',object_pairs_hook=unique_fields)

    def test_tampered_public_ledger_detected(self):
        data=apply(EMPTY,claim(1,1,180),START)
        for edit in [lambda d:d["records"][0].update(contact="private"),
                     lambda d:d["retiredRecordIDs"].append(d["records"][0]["recordID"]),
                     lambda d:d["records"].append(d["records"][0])]:
            broken=copy.deepcopy(data); edit(broken)
            with self.assertRaises(ValueError): validate(broken)
