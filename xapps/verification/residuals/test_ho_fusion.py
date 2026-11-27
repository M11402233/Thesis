#!/usr/bin/env python3
"""test_ho_fusion.py — ho_fusion 之人工構造單元測試（規格 v1 §5.3）。python3 test_ho_fusion.py"""
import unittest
import ho_fusion as H

S = 10**9
T = [(k + 1) * S + 800_000 for k in range(6)]          # T_0..T_5


def ev(t_s, i, a, b):
    t = int(t_s * S)
    return (t, i, a, b, H.align(t, T))


class TestHO(unittest.TestCase):
    def test_align(self):
        self.assertEqual(H.align(0, T), 0)
        self.assertEqual(H.align(T[0], T), 0)               # 等於 T_0 → 窗 0（右閉）
        self.assertEqual(H.align(T[0] + 1, T), 1)
        self.assertEqual(H.align(T[5] + 1, T), 6)            # 末窗之後

    def test_serving(self):
        self.assertEqual(H.serving_of({2: 3}), (2, "primary"))
        self.assertEqual(H.serving_of({2: 9, 3: 7}), (2, "leaving"))
        self.assertEqual(H.serving_of({2: 6}), (2, "primary"))
        self.assertEqual(H.serving_of({2: 3, 3: 9}), (2, "primary"))
        self.assertEqual(H.serving_of({3: 7})[0], None)
        self.assertEqual(H.serving_of({2: 3, 3: 3})[0], None)
        self.assertEqual(H.serving_of({2: 5})[0], None)

    def test_pairing(self):
        ho, un = H.pair_events([(1, 7, 2, 3), (5, 7, 3, 2), (6, 8, 2, 4)], [(2, 7, 3), (7, 7, 2)])
        self.assertEqual(ho, [(2, 7, 2, 3), (7, 7, 3, 2)]); self.assertEqual(un, 1)
        with self.assertRaises(H.SpecStop):
            H.pair_events([(5, 7, 2, 3)], [(4, 7, 3)])       # End 早於 Start
        with self.assertRaises(H.SpecStop):
            H.pair_events([(1, 7, 1, 3)], [(2, 7, 3)])       # 非 mmWave

    def serv(self, seq):
        return {k: {7: c} for k, c in enumerate(seq)}

    def test_single(self):
        r = H.d2_eval(self.serv([2, 3, 3]), [ev(1.5, 7, 2, 3)], 3)
        self.assertEqual(r[1]["verdict"], "normal"); self.assertFalse(r[1]["pending"])

    def test_teleport(self):
        r = H.d2_eval(self.serv([2, 3, 3]), [], 3)
        self.assertEqual(r[1]["verdict"], "violated"); self.assertTrue(r[1]["pending"]); self.assertEqual(r[1]["final_at"], 2)

    def test_boundary_next_window(self):
        # 事件於 T_1 之後（對齊窗 2），轉移在 k = 1 → 需等 T_2，定案 normal
        r = H.d2_eval(self.serv([2, 3, 3]), [ev(2.5, 7, 2, 3)], 3)
        self.assertEqual(r[1]["verdict"], "normal"); self.assertTrue(r[1]["pending"])
        same = H.d2_eval(self.serv([2, 3, 3]), [ev(2.5, 7, 2, 3)], 3, allowed_fn=lambda k: ({k}, {k}))
        self.assertEqual(same[1]["verdict"], "violated")

    def test_prev_window(self):
        r = H.d2_eval(self.serv([2, 2, 3]), [ev(1.5, 7, 2, 3)], 3)   # 事件對齊窗 1，轉移 k = 2
        self.assertEqual(r[2]["verdict"], "normal"); self.assertFalse(r[2]["pending"])

    def test_chain(self):
        r = H.d2_eval(self.serv([2, 4]), [ev(1.2, 7, 2, 3), ev(1.4, 7, 3, 4)], 2)
        self.assertEqual(r[1]["verdict"], "normal"); self.assertEqual(r[1]["chain_only"], 1)

    def test_chain_wrong_order(self):
        r = H.d2_eval(self.serv([2, 4]), [ev(1.2, 7, 3, 4), ev(1.4, 7, 2, 3)], 2)
        self.assertEqual(r[1]["verdict"], "violated")

    def test_pingpong(self):
        # 2→3→2→3 於同窗：最短為單一事件
        evs = [ev(1.1, 7, 2, 3), ev(1.2, 7, 3, 2), ev(1.3, 7, 2, 3)]
        r = H.d2_eval(self.serv([2, 3]), evs, 2)
        self.assertEqual(r[1]["verdict"], "normal"); self.assertEqual(r[1]["chain_only"], 0)

    def test_reuse(self):
        # 單一事件不得解釋兩個轉移：2→3（k=1）、3→2（k=2）、2→3（k=3）只有一筆 2→3 事件與一筆 3→2
        evs = [ev(1.5, 7, 2, 3), ev(2.5, 7, 3, 2)]
        r = H.d2_eval(self.serv([2, 3, 2, 3]), evs, 4)
        self.assertEqual([r[k]["verdict"] for k in (1, 2, 3)], ["normal", "normal", "violated"])

    def test_undefined(self):
        r = H.d2_eval(self.serv([2, None, 3]), [], 3)
        self.assertEqual(r[1]["n_noneval"], 1); self.assertEqual(r[2]["n_noneval"], 1)
        self.assertEqual(r[1]["verdict"], "normal"); self.assertEqual(r[2]["verdict"], "normal")

    def test_k0_and_last(self):
        r = H.d2_eval(self.serv([2, 3]), [ev(2.5, 7, 2, 3)], 2)      # 末窗 k = 1；事件對齊窗 2（模擬結束前）
        self.assertEqual(r[0]["verdict"], "n/a"); self.assertEqual(r[1]["verdict"], "normal")

    def test_d1(self):
        serv = {k: {7: 2} for k in range(6)}
        serv[3] = {7: None}
        mmrx = {0: {7}, 1: set(), 2: set(), 3: set(), 4: set(), 5: {7}}
        runs, binds, evs = H.d1_track(serv, mmrx, 6)
        self.assertEqual(runs[2], {7: 2}); self.assertEqual(binds[1], {7: 2})
        self.assertEqual(runs[3], {}); self.assertEqual(runs[4], {7: 1})
        self.assertEqual(binds[4], {7: None})                    # 缺席段前一窗未定義
        self.assertEqual(evs, {7: [1]})                          # 被未定義中斷之段不計
        self.assertEqual(H.d1_baseline({7: [1] * 7}), {})
        self.assertEqual(H.d1_baseline({7: [2] * 8}), {7: (2.0, 1.0)})


if __name__ == "__main__":
    unittest.main()
