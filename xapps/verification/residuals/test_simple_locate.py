#!/usr/bin/env python3
import unittest
import simple_locate as S
import ho_fusion_v21 as W21


class T(unittest.TestCase):
    def test_attr(self):
        self.assertEqual(S.attribute_last([], 5, None), (None, S.ALL))
        self.assertEqual(S.attribute_last([], 5, 3), (3, frozenset({3})))
        self.assertEqual(S.attribute_last([(6, 3, 7)], 5, 3), (3, frozenset({3})))      # k+1 事件不看
        self.assertEqual(S.attribute_last([(5, 3, 7)], 5, 3), (7, frozenset({7})))      # 當窗事件：取目的
        self.assertEqual(S.attribute_last([(2, 3, 4), (4, 4, 6)], 5, 9), (6, frozenset({6})))

    def test_lag(self):
        self.assertEqual(S.attribute_last([(5, 3, 7)], 5, 3, lag=1), (3, frozenset({3})))   # 當窗事件於 lag1 不可用
        self.assertEqual(S.attribute_last([(4, 3, 7)], 5, None, lag=1), (7, frozenset({7})))

    def test_scope(self):
        mm = {2: {1}, 3: {2, 99}}
        loc, held, d = S.ci_scope_last(mm, {1, 2, 5, 6}, {5: [(1, 2, 4)]}, 3, {6: [None, None, None, 8]})
        self.assertEqual(loc, {3, 4, 8}); self.assertEqual(held, set())
        loc, held, _ = S.ci_scope_last({2: {1}}, {1, 7}, {}, 3, {})
        self.assertEqual(loc, set()); self.assertEqual(held, S.ALL)

    def test_patch_restored(self):
        f = W21.ci_scope_v21
        try:
            S.run_seed_last(None, 1, {}, {})
        except Exception:
            pass
        self.assertIs(W21.ci_scope_v21, f)


if __name__ == "__main__":
    unittest.main()
