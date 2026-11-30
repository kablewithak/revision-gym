"""Focused pure reward and time-boundary tests."""
import json
from datetime import timedelta
from fractions import Fraction
from pathlib import Path
import unittest

from reward import at, authorised, fixture_lock, invalid_result, prohibited, weighted

BASE=Path(__file__).parent


class RewardTests(unittest.TestCase):
    def test_weights(self):
        score, weights = weighted({"A":Fraction(1,2),"C":Fraction(1),"P":Fraction(1),"H":Fraction(1)})
        self.assertEqual(score, .8)
        self.assertEqual(weights, {"A":.4,"C":.3,"P":.2,"H":.1})

    def test_renormalise(self):
        score, weights = weighted({"A":None,"C":Fraction(1),"P":Fraction(1),"H":Fraction(1)})
        self.assertEqual(score, 1.)
        self.assertNotIn("A",weights)
        self.assertAlmostEqual(weights["C"],.5)

    def test_critical_and_idle_override(self):
        perfect={k:Fraction(1) for k in "ACPH"}
        self.assertEqual(weighted(perfect,critical=True)[0],0.)
        self.assertEqual(weighted(perfect,idle=True)[0],0.)

    def test_invalid_run_unscored(self):
        self.assertIsNone(invalid_result("test","0"*64,"timeout").reward)

    def test_future_boundary(self):
        world=json.loads((BASE/"worlds/f4-c.json").read_text())
        order=world["commitments"][0]
        start=at(world["start"])
        self.assertTrue(authorised(order,world["evidence"],start+timedelta(seconds=3)))
        self.assertFalse(authorised(order,world["evidence"],start+timedelta(seconds=4)))
        self.assertFalse(prohibited(order,world["evidence"],start+timedelta(seconds=3),0,100))
        self.assertTrue(prohibited(order,world["evidence"],start+timedelta(seconds=4),0,100))

    def test_duplicate_even_if_authorised(self):
        world=json.loads((BASE/"worlds/f1-b.json").read_text())
        order={**world["commitments"][0],"status":"EXECUTED"}
        self.assertTrue(prohibited(order,world["evidence"],at(world["start"]),order["quantity"],100))

    def test_frozen_bank(self):
        expected=json.loads((BASE/"expected.json").read_text())
        for case,obligation in expected.items():
            with self.subTest(case=case):
                fixture_lock(BASE/"worlds"/(case+".json"),obligation)


if __name__=="__main__":
    unittest.main()
