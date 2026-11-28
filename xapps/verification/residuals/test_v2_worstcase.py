#!/usr/bin/env python3
import unittest
import run_D50PH_v2_worstcase as W
import ho_fusion_v2 as V

EV = {1: [(1, 3, 2)],              # 可定位於 2
      2: [(5, 2, 4)],              # 事件在窗 5
      3: [(6, 2, 7)],              # 事件在窗 6（k+1）
      4: []}                       # 從未換手


class T(unittest.TestCase):
    def test_causal(self):
        self.assertEqual(W.cand_causal(EV[1], 5), frozenset({2}))
        self.assertEqual(W.cand_causal(EV[2], 5), frozenset({2, 4}))
        self.assertEqual(W.cand_causal(EV[3], 5), V.ALL)           # 看不到 k+1
        self.assertEqual(W.scope_of("oracle", EV, 3, 5), frozenset({2, 7}))
        self.assertEqual(W.scope_of("oracle", EV, 1, 5), frozenset())

    def test_choose(self):
        ok = [1, 2, 3, 4]
        self.assertEqual(W.choose("fixed", ok, 2, EV, 5, 2), (1, 2))
        self.assertEqual(W.choose("oracle", ok, 1, EV, 5, 2), (4,))     # 全部節點
        self.assertEqual(W.choose("oracle", [1, 2, 3], 2, EV, 5, 2), (2, 3))   # {4} ∪ {7}
        self.assertIsNone(W.choose("oracle", [1], 2, EV, 5, 2))


if __name__ == "__main__":
    unittest.main()
