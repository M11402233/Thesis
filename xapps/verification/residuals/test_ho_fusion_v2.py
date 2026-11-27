#!/usr/bin/env python3
"""test_ho_fusion_v2.py — 防禦規格 v2 §10 之單元測試"""
import unittest
import ho_fusion_v2 as V


class T(unittest.TestCase):
    def test_attribute(self):
        e = [(3, 2, 4)]
        self.assertEqual(V.attribute(e, 6), (4, frozenset({4})))          # 已等滿、無 k/k+1 事件
        self.assertEqual(V.attribute(e, 4), (4, frozenset({4})))          # 事件在 k−1
        self.assertEqual(V.attribute(e, 3), (None, frozenset({2, 4})))    # 事件在 k
        self.assertEqual(V.attribute(e, 2), (None, frozenset({2, 4})))    # 事件在 k+1
        self.assertEqual(V.attribute(e, 1), (None, V.ALL))                # 首次換手前
        self.assertEqual(V.attribute([], 5), (None, V.ALL))
        self.assertEqual(V.attribute([(1, 5, 2), (4, 2, 4)], 4), (None, frozenset({2, 4})))
        self.assertEqual(V.attribute([(1, 5, 7), (4, 2, 4)], 4), (None, frozenset({2, 4, 7})))

    def test_ci_scope(self):
        ev = {1: [(1, 3, 2)], 2: [(5, 3, 6)]}
        mm = {2: {9001}, 3: set()}
        loc, held, d = V.ci_scope(mm, {1, 2}, ev, 5)
        self.assertEqual(loc, {2})                     # 9001 多報定位 2；UE 1 少報定位 2
        self.assertEqual(held, {3, 6})                 # UE 2 換手中 → 候選
        loc, held, _ = V.ci_scope({2: {1}}, {1}, ev, 5)
        self.assertEqual((loc, held), (set(), set()))
        loc, held, _ = V.ci_scope({}, {7}, {}, 5)
        self.assertEqual(held, set(V.ALL))

    def test_d2_scope(self):
        tp = [{"imsi": 1, "from": 2, "to": 5}]
        self.assertEqual(V.d2_scope(tp, {1}, {1}), {2, 5})
        self.assertEqual(V.d2_scope(tp, set(), {1}), set(V.ALL))


if __name__ == "__main__":
    unittest.main()
