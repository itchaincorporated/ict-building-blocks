import os, sys, unittest
from ict_blocks.order_block_2022 import order_blocks_2022 as ob


def K(rows):  # rows of (open, high, low, close); time = index
    return [(i, o, h, l, c) for i, (o, h, l, c) in enumerate(rows)]


def base():
    # candles 0-1: down run, zone bodies [10, 20], first open (ref) 20. Candle 1's high is 25 on purpose
    # so no gap can start at the run itself. Candles 2-4: up move; bull gap c1=2 (high 18), c3=4 (low 22).
    return [(20, 21, 14, 15), (15, 25, 9, 10),
            (10, 18, 10, 17),     # 2: close 17 < ref 20, no flip yet
            (17, 24, 17, 23),     # 3: close 23 > ref 20 -> flip
            (23, 30, 22, 29)]     # 4: gap candle 3, closes above the zone


def bulls(r):
    return [x for x in r if x["kind"] == "bull"]


class T(unittest.TestCase):
    def test_bull_basic(self):
        r = ob(K(base()))
        b = bulls(r)
        self.assertEqual(len(b), 1)
        b = b[0]
        self.assertEqual((b["run_start"], b["run_end"], b["top"], b["bottom"], b["mean_threshold"], b["ref_open"]),
                         (0, 1, 20, 10, 15, 20))
        self.assertEqual((b["flip_index"], b["gap_candle1_index"], b["gap_candle3_index"], b["confirm_index"]), (3, 2, 4, 4))

    def test_flip_needs_close_not_wick(self):
        rows = base()
        rows[3] = (17, 24, 17, 19.5)   # wicks above ref 20 but closes below it
        rows[4] = (19.5, 30, 22, 29)   # first close above 20
        b = bulls(ob(K(rows)))
        self.assertEqual(b[0]["flip_index"], 4)

    def test_doji_ends_run(self):
        rows = K([(20, 21, 14, 15), (15, 16, 15, 15), (15, 16, 9, 10),
                  (10, 18, 10, 17), (17, 24, 17, 23), (23, 30, 22, 29)])
        self.assertEqual({(x["run_start"], x["run_end"]) for x in bulls(ob(rows))}, {(0, 0), (2, 2)})

    def test_single_candle_run_counts(self):
        rows = K([(5, 6, 4, 5.5), (20, 21, 9, 10), (10, 18, 10, 21), (21, 24, 21, 23), (23, 30, 22, 29)])
        self.assertEqual([(x["run_start"], x["run_end"]) for x in bulls(ob(rows))], [(1, 1)])

    def test_gap_candle1_must_touch_zone(self):
        rows = base()
        rows[2] = (22, 25, 21, 24)     # low 21 is above zone top 20: no touch
        rows[3] = (24, 30, 24, 29)
        rows[4] = (29, 40, 30, 39)     # gap c1=2 (high 25) c3=4 (low 30)
        self.assertEqual(bulls(ob(K(rows))), [])

    def test_gap_candle1_exact_edge_touch_counts(self):
        rows = base()
        rows[2] = (20, 21, 20, 21)     # low == zone top 20
        rows[3] = (21, 25, 21, 24)
        rows[4] = (24, 30, 22, 29)     # gap c1=2 (high 21), c3=4 (low 22)
        self.assertEqual(len(bulls(ob(K(rows)))), 1)

    def test_gap_candle3_must_close_beyond_zone(self):
        rows = base()
        rows[0] = (30, 31, 14, 15)     # zone top becomes 30; candle 3 closes 29, not above it
        self.assertEqual(bulls(ob(K(rows))), [])

    def test_distance_cap(self):
        mid = [(i, 10 + i * 0.1, 10.5 + i * 0.1, 10 + i * 0.1, 10.3 + i * 0.1) for i in range(2, 37)]
        tail = [(37, 15, 18, 15, 17), (38, 17, 24, 17, 23), (39, 23, 30, 22, 29)]
        seq = K(base()[:2])[:2] + mid + tail
        self.assertEqual([x for x in bulls(ob(seq, max_distance=30)) if x["run_start"] == 0], [])
        self.assertEqual(len([x for x in bulls(ob(seq, max_distance=60)) if x["run_start"] == 0]), 1)

    def test_bear_mirror(self):
        rows = K([(10, 16, 9, 15), (15, 21, 14, 20),               # up run 0-1: zone [10, 20], ref open 10
                  (20, 20, 12, 13), (13, 13, 8, 9), (9, 9, 2, 3)])  # flip at 3 (close 9 < 10)
        b = [x for x in ob(rows) if x["kind"] == "bear"]
        self.assertEqual(len(b), 1)
        b = b[0]
        self.assertEqual((b["top"], b["bottom"], b["mean_threshold"], b["ref_open"], b["flip_index"]), (20, 10, 15, 10, 3))

    def test_runs_sharing_one_gap_are_each_a_block(self):
        rows = K([(20, 21, 14, 15), (15, 22, 15, 21), (21, 21, 12, 13),
                  (13, 19, 13, 18), (18, 26, 18, 25), (25, 33, 24, 32)])
        r = bulls(ob(rows))
        self.assertEqual({(x["run_start"], x["run_end"]) for x in r}, {(0, 0), (2, 2)})
        self.assertEqual({x["gap_candle1_index"] for x in r}, {3})

    def test_no_fvg_no_block(self):
        rows = K([(20, 21, 14, 15), (15, 16, 9, 10), (10, 21, 10, 21), (21, 22, 11, 21), (21, 22, 11, 21)])
        self.assertEqual(ob(rows), [])

    def test_time_gap_blocks_fvg_with_step(self):
        rows = [(i if i < 3 else 1000 + i,) + r[1:] for i, r in enumerate(K(base()))]
        self.assertEqual(bulls(ob(rows, step=1)), [])

    def test_dict_input(self):
        d = [dict(time=t, open=o, high=h, low=l, close=c) for t, o, h, l, c in K(base())]
        self.assertEqual(len(bulls(ob(d))), 1)


    def test_candle2_close_beyond_candle3_back_inside(self):
        rows = base()
        rows[3] = (17, 26, 17, 24)    # candle 2 closes 24, above zone top 20 (also the flip)
        rows[4] = (24, 25, 22, 19)    # candle 3 low 22 > candle 1 high 18 (gap), closes 19 back inside
        b = bulls(ob(K(rows)))
        self.assertEqual(len(b), 1)
        self.assertEqual((b[0]["gap_candle3_index"], b[0]["confirm_index"]), (4, 4))

    def test_neither_candle2_nor_candle3_close_beyond(self):
        rows = base()
        rows[3] = (17, 26, 17, 19.5)  # candle 2 closes inside
        rows[4] = (19.5, 25, 22, 19)  # candle 3 closes inside
        self.assertEqual(bulls(ob(K(rows))), [])

    def test_bear_candle2_close_beyond(self):
        rows = [(200 - o, 200 - l, 200 - h, 200 - c) for o, h, l, c in base()]
        rows[3] = (183, 183, 174, 176)
        rows[4] = (176, 178, 175, 181)
        r = [x for x in ob(K(rows)) if x["kind"] == "bear"]
        self.assertEqual(len(r), 1)
        self.assertEqual(r[0]["confirm_index"], 4)

if __name__ == "__main__":
    unittest.main()
