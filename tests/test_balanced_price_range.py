import unittest

from ict_blocks.balanced_price_range import balanced_price_ranges as bpr
from ict_blocks.fair_value_gap import fair_value_gaps


def C(rows, t0=0, step=60):
    """rows: (open, high, low, close) -> (time, open, high, low, close)."""
    # (time, high, low, close): no open, so FVG zones are the wick-only core zones
    return [(t0 + step * i, h, l, c) for i, (o, h, l, c) in enumerate(rows)]


# Bearish FVG on candles 0-2: candle 0 low 110, candle 2 high 105 -> zone 105..110.
BEAR_FIRST = [
    (112, 113, 110, 111),
    (110, 110.5, 104, 104.5),
    (104.5, 105, 100, 101),
]
# Then a bullish FVG on candles 3-5: candle 3 high 103, candle 5 low 106 -> zone 103..106.
# Later FVG candle 1 = index 3, which is after the earlier FVG's candle 3 (index 2).
BULL_LATER = [
    (101, 103, 100.5, 102.5),
    (103, 107, 102.5, 106.5),
    (107, 108.5, 106, 108),
]
BASE = BEAR_FIRST + BULL_LATER          # overlap 105..106, BPR exists at index 5
INSIDE = (107, 107.5, 105.5, 106.5)     # stays inside/above, closes inside the zone? close 106.5 > top 106 -> invalidates above
QUIET = (106.2, 106.4, 105.6, 106.0)    # inside the zone 105..106, touches nothing outside


def mirror(rows, axis=210):
    return [(axis - o, axis - l, axis - h, axis - c) for o, h, l, c in rows]


class BalancedPriceRange(unittest.TestCase):
    def test_bear_then_bull_overlap(self):
        r = bpr(C(BASE))
        self.assertEqual(len(r), 1)
        x = r[0]
        self.assertEqual((x["bottom"], x["top"], x["mid"]), (105, 106, 105.5))
        self.assertEqual((x["first_kind"], x["second_kind"], x["index"]), ("bear", "bull", 5))
        self.assertEqual((x["bear_fvg"]["bottom"], x["bear_fvg"]["top"]), (105, 110))
        self.assertEqual((x["bull_fvg"]["bottom"], x["bull_fvg"]["top"]), (103, 106))
        self.assertEqual(x["state"], "active")

    def test_bull_then_bear_mirror(self):
        r = bpr(C(mirror(BASE)))
        self.assertEqual(len(r), 1)
        x = r[0]
        self.assertEqual((x["bottom"], x["top"]), (210 - 106, 210 - 105))
        self.assertEqual((x["first_kind"], x["second_kind"]), ("bull", "bear"))

    def test_zones_come_from_the_fvg_detector(self):
        gaps = fair_value_gaps(C(BASE))
        x = bpr(C(BASE))[0]
        self.assertIn((x["bull_fvg"]["bottom"], x["bull_fvg"]["top"]), [(g["bottom"], g["top"]) for g in gaps])
        self.assertIn((x["bear_fvg"]["bottom"], x["bear_fvg"]["top"]), [(g["bottom"], g["top"]) for g in gaps])

    def test_same_direction_fvgs_never_form_a_bpr(self):
        rows = [
            (100, 101, 99, 100.5),
            (101, 106, 100.5, 105.5),
            (106, 108, 103, 107),      # bullish FVG 101..103
            (107, 107.5, 104, 105),
            (105, 110, 104.5, 109.5),
            (110, 112, 108, 111),      # bullish FVG 107.5..108
        ]
        kinds = {g["kind"] for g in fair_value_gaps(C(rows))}
        self.assertEqual(kinds, {"bull"})
        self.assertEqual(bpr(C(rows)), [])

    def test_no_overlap_and_touching_edges(self):
        rows = BEAR_FIRST + [
            (101, 102, 100.5, 101.5),
            (101.5, 104, 101, 103.5),
            (103.5, 104.5, 103, 104),   # bullish FVG: candle 3 high? candle 3 low 103 > candle 1 high 102 -> 102..103
        ]
        self.assertEqual(bpr(C(rows)), [])   # 102..103 is below 105..110: no overlap
        touch = BEAR_FIRST + [
            (101, 103, 100.5, 102.5),
            (103, 106, 102.5, 105.5),
            (106, 107, 105, 106.5),     # bullish FVG 103..105, top 105 == bear bottom 105: touch only
        ]
        bulls = [g for g in fair_value_gaps(C(touch)) if g["kind"] == "bull"]
        self.assertEqual([(g["bottom"], g["top"]) for g in bulls], [(103, 105)])
        self.assertEqual(bpr(C(touch)), [])

    def test_one_tick_overlap_counts(self):
        rows = BEAR_FIRST + [
            (101, 103, 100.5, 102.5),
            (103, 106, 102.5, 105.5),
            (106, 107, 105.25, 106.5),  # bullish FVG 103..105.25: overlap 105..105.25
        ]
        r = bpr(C(rows), tick=0.25)
        self.assertEqual([(x["bottom"], x["top"]) for x in r], [(105, 105.25)])

    def test_shared_candle_is_not_a_pair(self):
        # Bullish FVG on candles 1-3 and bearish FVG on candles 2-4 share candles: excluded.
        rows = [
            (100, 101, 99, 100),
            (100, 102, 99.5, 101.5),
            (104, 106, 103, 105),      # bullish FVG candles 0..2: 101..103
            (105, 105.5, 100, 100.5),
            (100, 100.5, 98, 98.5),    # candles 2..4: candle 2 low 103 > candle 4 high 100.5 -> bearish 100.5..103
        ]
        gaps = fair_value_gaps(C(rows))
        self.assertEqual(sorted((g["kind"], g["index"]) for g in gaps), [("bear", 3), ("bull", 1)])
        self.assertEqual(bpr(C(rows)), [])

    def test_max_bars(self):
        pad = [(101, 105, 100, 102)] * 3   # overlapping candles: no new FVG
        rows = BEAR_FIRST + pad + BULL_LATER   # later candle 3 at index 8, earlier candle 3 at index 2: 6 apart
        self.assertEqual([x["index"] for x in bpr(C(rows), max_bars=6)], [8])
        self.assertEqual(bpr(C(rows), max_bars=5), [])
        self.assertEqual([x["index"] for x in bpr(C(rows), max_bars=None)], [8])
        self.assertEqual([x["index"] for x in bpr(C(rows))], [8])   # default 20
        self.assertEqual([x["index"] for x in bpr(C(rows), max_bars=20)], [8])

    def test_invalidation_by_close_outside(self):
        r = bpr(C(BASE + [QUIET, (106, 106.5, 104, 104.75)]))[0]
        self.assertEqual((r["state"], r["invalidated_index"], r["invalidated_side"]), ("invalidated", 7, "below"))
        r = bpr(C(BASE + [QUIET, (106, 107, 105.5, 106.25)]))[0]
        self.assertEqual((r["state"], r["invalidated_index"], r["invalidated_side"]), ("invalidated", 7, "above"))
        # close exactly at an edge, or a wick outside with a close inside: still active
        r = bpr(C(BASE + [(106, 108, 104, 105), (106, 108, 104, 106)]))[0]
        self.assertEqual((r["state"], r["invalidated_index"]), ("active", None))

    def test_first_wick_in(self):
        # the candle right after index 5 stays above the zone; the next one dips into it
        r = bpr(C(BASE + [(107, 107.5, 106.0, 106.0), (106.0, 106.5, 105.75, 105.9)]))[0]
        self.assertEqual(r["first_wick_in"]["index"], 7)

    def test_core_zone_option(self):
        r = bpr(C(BASE), core=True)
        self.assertEqual([(x["bottom"], x["top"]) for x in r], [(105, 106)])

    def test_zero_lookahead(self):
        rows = BASE + [QUIET, (106, 106.5, 104, 104.75), QUIET]
        full = bpr(C(rows))
        for n in range(1, len(rows) + 1):
            part = bpr(C(rows[:n]))
            expect = [x for x in full if x["index"] < n]
            self.assertEqual([(x["index"], x["bottom"], x["top"]) for x in part],
                             [(x["index"], x["bottom"], x["top"]) for x in expect], n)
            for a, b in zip(part, expect):
                if a["invalidated_index"] is not None:
                    self.assertEqual(a["invalidated_index"], b["invalidated_index"])
                else:
                    self.assertTrue(b["invalidated_index"] is None or b["invalidated_index"] >= n)


if __name__ == "__main__":
    unittest.main()
