"""Unit and Streamlit AppTest suite for NRL Betting + SuperCoach NRL app."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import nrl_supercoach_engine as eng  # noqa: E402


class TestNRLBettingEngine(unittest.TestCase):
    def test_tenth_kelly_caps_and_zero_on_no_edge(self):
        # Moderate +EV: odds=2.20, p=50% -> EV=+10%, full Kelly=8.33%, 0.10x = 0.833% ($8.33 on $1000)
        res = eng.calculate_bet_metrics(2.20, 50.0, bankroll=1000.0, kelly_fraction=0.10, max_bet_pct=2.0)
        self.assertTrue(res["valid"])
        self.assertTrue(res["is_plus_ev"])
        self.assertAlmostEqual(res["ev_pct"], 10.0, places=1)
        self.assertAlmostEqual(res["rec_stake"], 8.33, places=2)
        self.assertFalse(res["capped"])

        # Huge edge capped by % cap ($20) and optional dollar cap ($15)
        big = eng.calculate_bet_metrics(4.0, 75.0, bankroll=1000.0, kelly_fraction=0.10, max_bet_pct=2.0, max_bet_dollar=15.0)
        self.assertTrue(big["capped"])
        self.assertAlmostEqual(big["rec_stake"], 15.0, places=2)

        # Negative EV -> $0.00
        neg = eng.calculate_bet_metrics(1.80, 45.0, bankroll=1000.0)
        self.assertFalse(neg["is_plus_ev"])
        self.assertEqual(neg["rec_stake"], 0.0)

    def test_invalid_and_division_by_zero_inputs(self):
        for bad_odds, bad_prob in ((1.0, 50.0), (0.0, 50.0), (-2.0, 50.0), (2.0, 0.0), (2.0, 100.0), (float("nan"), 50.0)):
            res = eng.calculate_bet_metrics(bad_odds, bad_prob, bankroll=1000.0)
            self.assertFalse(res["valid"])
            self.assertEqual(res["rec_stake"], 0.0)

    def test_settlement_and_slate_summary(self):
        bets = [
            {"stake": 20.0, "odds": 2.50, "status": "Won", "ev_pct": 8.0},
            {"stake": 10.0, "odds": 2.00, "status": "Lost", "ev_pct": 4.0},
            {"stake": 15.0, "odds": 1.90, "status": "Void", "ev_pct": 2.0},
            {"stake": 12.0, "odds": 3.00, "status": "Pending", "ev_pct": 6.0},
        ]
        s = eng.summarize_bets(bets)
        self.assertAlmostEqual(s["realized_pnl"], 20.0, places=2)  # +30 - 10
        self.assertAlmostEqual(s["pending_exposure"], 12.0, places=2)
        self.assertAlmostEqual(s["hit_rate_pct"], 50.0, places=1)


class TestSuperCoachAndPersistence(unittest.TestCase):
    def test_squad_summary_captain_and_vc_bye_fallback(self):
        # Round 1: Cleary (C, 88) playing -> +88 captain bonus
        r1 = eng.summarize_squad(eng.SAMPLE_SC_SQUAD, current_round=1)
        self.assertEqual(r1["bye_count"], 0)
        self.assertAlmostEqual(r1["captain_bonus"], 88.0, places=1)
        self.assertGreater(r1["cap_remaining"], 0)

        # Round 15: Cleary (C) on bye (12,15), Haas (VC, 78) NOT on bye (12,18) -> VC steps in!
        r15 = eng.summarize_squad(eng.SAMPLE_SC_SQUAD, current_round=15)
        self.assertGreater(r15["bye_count"], 0)
        self.assertAlmostEqual(r15["captain_bonus"], 78.0, places=1)
        self.assertIn("VC", r15["captain_note"])

    def test_trade_evaluator_and_json_roundtrip(self):
        tr = eng.evaluate_trade({"price": 600000, "projected": 55, "breakeven": 60}, 750000, 75, 40, cap_remaining=200000)
        self.assertTrue(tr["cap_legal"])
        self.assertEqual(tr["new_cap_remaining"], 50000)
        self.assertAlmostEqual(tr["points_delta"], 20.0, places=1)

        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "state.json"
            st = eng.default_workspace_state()
            st["settings"]["bankroll"] = 2500.0
            eng.save_workspace_state(st, path=p)
            loaded = eng.load_workspace_state(path=p)
            self.assertEqual(loaded["settings"]["bankroll"], 2500.0)


class TestStreamlitAppSmoke(unittest.TestCase):
    def test_apex_file_utility_renders_without_exception(self):
        from streamlit.testing.v1 import AppTest

        at = AppTest.from_file(str(ROOT / "apex_file_utility.py"), default_timeout=20).run()
        self.assertFalse(at.exception, f"Streamlit AppTest raised: {at.exception}")
        self.assertGreaterEqual(len(at.tabs), 2)


if __name__ == "__main__":
    unittest.main()
