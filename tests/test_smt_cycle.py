import os, sys, unittest
from datetime import datetime
from ict_blocks.smt_cycle import smt_cycles, smt_state_at, _cycle, ET

T = lambda y, mo, d, h, mi=0: int(datetime(y, mo, d, h, mi, tzinfo=ET).timestamp())
T0 = T(2026, 11, 3, 9, 50)   # 10m cycles: 09:50-10:00 previous, 10:00-10:10 current
FLAT = (100, 101, 99, 100)


def bars(prev, cur, t0=T0):
    """prev/cur: lists of (o,h,l,c); prev placed from t0, cur from t0+10m (10m cycles)."""
    rows = [FLAT] * (10 - len(prev)) + list(prev) if len(prev) < 10 else list(prev)
    rows += list(cur)
    return [(t0 + 60 * i,) + r for i, r in enumerate(rows)]


def run(a_cur, b_cur, a_prev=(), b_prev=(), length=10):
    return smt_cycles(bars(a_prev, a_cur), bars(b_prev, b_cur), length, names=("NQ", "ES"), tick=0.25)


class Smt(unittest.TestCase):
    def test_bear(self):
        r = run([FLAT, (100, 102, 99, 101)], [FLAT, FLAT])
        self.assertEqual([(x["kind"], x["swept"], x["time"]) for x in r], [("bear", "NQ", T0 + 660)])
        x = r[0]
        self.assertEqual(x["swing1"]["NQ"][1], 101); self.assertEqual(x["swing1"]["ES"][1], 101)
        self.assertEqual(x["swing2"]["NQ"], (T0 + 660, 102)); self.assertEqual(x["swing2"]["ES"][1], 101)
        self.assertEqual((x["cycle_start"], x["cycle_end"]), (T0 + 600, T0 + 1200))

    def test_bull(self):
        r = run([FLAT, FLAT], [FLAT, (100, 100.5, 98, 99)])
        self.assertEqual([(x["kind"], x["swept"]) for x in r], [("bull", "ES")])
        self.assertEqual(r[0]["swing2"]["ES"][1], 98)

    def test_equal_touch_is_unswept(self):
        r = run([(100, 102, 99, 101)], [(100, 101, 99, 100)])   # ES touches 101 exactly
        self.assertEqual([(x["kind"], x["swept"]) for x in r], [("bear", "NQ")])
        r = run([(100, 101, 99, 100)], [(100, 101, 99, 100)])   # both equal: nothing
        self.assertEqual(r, [])

    def test_both_same_bar_no_smt(self):
        r = run([(100, 102, 99, 101), FLAT, (100, 103, 99, 100)], [(100, 102, 99, 101), FLAT, FLAT])
        self.assertEqual([x for x in r if x["kind"] == "bear"], [])  # later NQ-only bar does not count

    def test_first_bar(self):
        r = run([(100, 102, 99, 101)], [FLAT])
        self.assertEqual(r[0]["time"], T0 + 600)

    def test_double_trigger_kept(self):
        r = run([(100, 102, 99.5, 100)], [(100, 100.5, 98, 100)])  # NQ sweeps high, ES sweeps low, same bar
        self.assertEqual(sorted((x["kind"], x["swept"], x["time"]) for x in r),
                         [("bear", "NQ", T0 + 600), ("bull", "ES", T0 + 600)])

    def test_first_per_cycle(self):
        r = run([FLAT, (100, 102, 99, 101), (100, 103, 99, 101)], [FLAT, FLAT, FLAT])
        self.assertEqual(len([x for x in r if x["kind"] == "bear"]), 1)
        self.assertEqual(r[0]["time"], T0 + 660)

    def test_swing2_other_market_is_extreme_up_to_bar(self):
        r = run([FLAT, FLAT, (100, 102, 99, 101)], [(100, 100.75, 99, 100), (100, 100.5, 99, 100), (100, 100.5, 99, 100)])
        self.assertEqual(r[0]["swing2"]["ES"], (T0 + 600, 100.75))

    def test_alignment(self):
        c = lambda t, L: tuple(int(v) for v in _cycle(t, L)[1:])
        self.assertEqual(c(T(2026, 11, 2, 9, 37), 10), (T(2026, 11, 2, 9, 30), T(2026, 11, 2, 9, 40)))
        self.assertEqual(c(T(2026, 11, 2, 9, 37), 15), (T(2026, 11, 2, 9, 30), T(2026, 11, 2, 9, 45)))
        self.assertEqual(c(T(2026, 11, 2, 9, 37), 30), (T(2026, 11, 2, 9, 30), T(2026, 11, 2, 10)))
        self.assertEqual(c(T(2026, 11, 2, 9, 37), 60), (T(2026, 11, 2, 9), T(2026, 11, 2, 10)))
        self.assertEqual(c(T(2026, 11, 2, 9, 37), 90), (T(2026, 11, 2, 8, 30), T(2026, 11, 2, 10)))
        self.assertEqual(c(T(2026, 11, 2, 0, 30), 90), (T(2026, 11, 1, 23, 30), T(2026, 11, 2, 1)))
        self.assertEqual(c(T(2026, 11, 2, 9, 37), 240), (T(2026, 11, 2, 6), T(2026, 11, 2, 10)))
        self.assertEqual(c(T(2026, 11, 2, 19), 240), (T(2026, 11, 2, 18), T(2026, 11, 2, 22)))
        self.assertEqual(c(T(2026, 11, 2, 9, 37), "1d"), (T(2026, 11, 1, 18), T(2026, 11, 2, 17)))
        self.assertEqual(c(T(2026, 11, 2, 19), "1d"), (T(2026, 11, 2, 18), T(2026, 11, 3, 17)))
        with self.assertRaises(ValueError):
            _cycle(T(2026, 11, 2, 9), 7)

    def test_daily_uses_previous_session(self):
        a = [(T(2026, 11, 2, 10), 100, 101, 99, 100), (T(2026, 11, 2, 19), 100, 102, 99, 100)]
        b = [(T(2026, 11, 2, 10), 100, 101, 99, 100), (T(2026, 11, 2, 19), 100, 100, 99, 100)]
        r = smt_cycles(a, b, "1d", names=("NQ", "ES"))
        self.assertEqual([(x["kind"], x["swept"]) for x in r], [("bear", "NQ")])


def bars15(prev, cur, start):
    """prev: 15 bars of the previous 15m cycle, cur: bars of the current one, from start (ET), one per minute."""
    return [(start + 60 * i,) + r for i, r in enumerate(list(prev) + list(cur))]


class SmtStateAtExamples(unittest.TestCase):
    """Synthetic 15m-cycle examples: previous cycle 15 bars, current cycle checked part-way."""

    def st(self, a, b, check):
        return smt_state_at(a, b, check, 15, names=("NQ", "ES"), tick=0.25)

    def test_low_side_other_market_swept_first_then_both_took(self):
        s = T(2026, 11, 3, 10, 0)                       # previous cycle 10:00-10:15, current 10:15-10:30
        prev_a = [FLAT] * 7 + [(100, 101, 98, 99)] + [FLAT] * 7      # A previous-cycle low 98
        prev_b = [FLAT] * 9 + [(100, 101, 98.5, 99)] + [FLAT] * 5    # B previous-cycle low 98.5
        cur_a = [FLAT] * 4 + [(100, 101, 97.5, 99)] + [FLAT] * 3     # A takes 98 on the 5th bar (10:19)
        cur_b = [FLAT] + [(100, 101, 98, 99)] + [FLAT] * 6           # B takes 98.5 on the 2nd bar (10:16)
        a = bars15(prev_a, cur_a, s); b = bars15(prev_b, cur_b, s)
        r = self.st(a, b, s + 15 * 60 + 9 * 60)                     # checked at 10:24
        lo, hi = r["low"], r["high"]
        self.assertEqual(lo["level"], {"NQ": 98, "ES": 98.5})
        self.assertEqual(lo["first_break"], {"NQ": s + 19 * 60, "ES": s + 16 * 60})
        self.assertEqual((lo["state"], lo["swept"], lo["held"]), ("both", None, None))
        self.assertEqual(hi["state"], "neither")
        self.assertEqual((r["cycle_start"], r["cycle_end"]), (s + 15 * 60, s + 30 * 60))
        # one bar after B fired (10:16), before A broke: a valid bullish SMT, B swept, A held
        lo16 = self.st(a, b, s + 16 * 60)["low"]
        self.assertEqual((lo16["state"], lo16["swept"], lo16["held"]), ("valid", "ES", "NQ"))

    def test_high_side_valid_by_one_bar(self):
        s = T(2026, 11, 3, 9, 45)                       # previous cycle 09:45-10:00, current 10:00-10:15
        prev_a = [FLAT] * 5 + [(100, 102, 99, 101)] + [FLAT] * 9     # A previous-cycle high 102
        prev_b = [FLAT] * 6 + [(100, 101.5, 99, 101)] + [FLAT] * 8   # B previous-cycle high 101.5
        cur_a = [FLAT] * 5 + [(100, 102.5, 99, 101)] + [FLAT]         # A takes 102 on the 6th bar (10:05)
        cur_b = [FLAT] * 6 + [(100, 101.75, 99, 101)]               # B takes 101.5 on the 7th bar (10:06)
        a = bars15(prev_a, cur_a, s); b = bars15(prev_b, cur_b, s)
        r = self.st(a, b, s + 20 * 60)                               # checked at 10:05
        lo, hi = r["low"], r["high"]
        self.assertEqual(lo["state"], "neither")
        self.assertEqual(hi["level"], {"NQ": 102, "ES": 101.5})
        self.assertEqual((hi["state"], hi["swept"], hi["held"]), ("valid", "NQ", "ES"))
        self.assertEqual(hi["first_break"], {"NQ": s + 20 * 60, "ES": None})
        # B takes its level on the next bar: checked one bar later, both took
        hi6 = self.st(a, b, s + 21 * 60)["high"]
        self.assertEqual((hi6["state"], hi6["first_break"]["ES"]), ("both", s + 21 * 60))


    def test_equal_is_not_a_break(self):
        a = bars([], [(100, 101, 99, 100)]); b = bars([], [(100, 100.5, 99, 100)])   # NQ equals 101, ES below
        r = smt_state_at(a, b, T0 + 600, 10, names=("NQ", "ES"), tick=0.25)
        self.assertEqual(r["high"]["state"], "neither"); self.assertEqual(r["low"]["state"], "neither")
        a = bars([], [(100, 101.25, 99, 100)])
        self.assertEqual(smt_state_at(a, b, T0 + 600, 10, names=("NQ", "ES"), tick=0.25)["high"]["state"], "valid")

    def test_break_after_check_bar_does_not_count(self):
        a = bars([], [FLAT, FLAT, (100, 100.5, 98, 99)]); b = bars([], [FLAT, (100, 100.5, 98, 99), FLAT])
        r = smt_state_at(a, b, T0 + 660, 10, names=("NQ", "ES"), tick=0.25)["low"]
        self.assertEqual((r["state"], r["swept"], r["held"]), ("valid", "ES", "NQ"))
        r = smt_state_at(a, b, T0 + 720, 10, names=("NQ", "ES"), tick=0.25)["low"]
        self.assertEqual(r["state"], "both")

    def test_same_bar_both_and_first_bar(self):
        a = bars([], [(100, 102, 99, 100)]); b = bars([], [(100, 102, 99, 100)])
        self.assertEqual(smt_state_at(a, b, T0 + 600, 10, names=("NQ", "ES"))["high"]["state"], "both")

    def test_no_prior_cycle_gap(self):
        t = T(2026, 11, 3, 18, 0)                       # 18:00 reopen; 17:00-18:00 has no bars
        a = [(T(2026, 11, 3, 16, 59), 100, 101, 99, 100), (t, 100, 103, 97, 100), (t + 60, 100, 104, 96, 100)]
        b = [(T(2026, 11, 3, 16, 59), 100, 101, 99, 100), (t, 100, 100, 100, 100), (t + 60, 100, 100, 100, 100)]
        r = smt_state_at(a, b, t + 60, 15, names=("NQ", "ES"), tick=0.25)
        self.assertEqual((r["low"]["state"], r["high"]["state"]), ("no_prior", "no_prior"))
        self.assertIsNone(r["low"]["level"])

    def test_bars_missing_in_one_market_are_ignored(self):
        a = bars([], [FLAT, (100, 100.5, 98, 99)]); b = bars([], [FLAT])          # ES has no 10:01 bar
        self.assertEqual(smt_state_at(a, b, T0 + 660, 10, names=("NQ", "ES"))["low"]["state"], "neither")

    def test_agrees_with_smt_cycles_first_event(self):
        a = bars([], [FLAT, (100, 102, 99, 101), FLAT]); b = bars([], [FLAT, FLAT, FLAT])
        ev = smt_cycles(a, b, 10, names=("NQ", "ES"), tick=0.25)
        r = smt_state_at(a, b, T0 + 720, 10, names=("NQ", "ES"), tick=0.25)["high"]
        self.assertEqual((ev[0]["kind"], ev[0]["swept"], ev[0]["time"]), ("bear", r["swept"], r["first_break"]["NQ"]))


if __name__ == "__main__":
    unittest.main()
