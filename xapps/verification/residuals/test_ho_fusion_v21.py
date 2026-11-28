#!/usr/bin/env python3
"""test_ho_fusion_v21.py — 防禦規格 v2 §13.4 之單元測試"""
import unittest
import ho_fusion_v2 as V
import ho_fusion_v21 as W

T = [1_000_800_000 + k * 1_000_000_000 for k in range(10)]
LISTS = {k: {1, 2, 3} for k in range(10)}


class T21(unittest.TestCase):
    def test_attribute_matches_v2_without_init(self):
        for e in ([], [(3, 2, 4)], [(1, 5, 2), (4, 2, 4)], [(6, 2, 7)]):
            for k in range(8):
                self.assertEqual(W.attribute_v21(e, k, None), V.attribute(e, k))

    def test_attribute_with_init(self):
        self.assertEqual(W.attribute_v21([], 5, 3), (3, frozenset({3})))                 # 從未換手 → 定位初始歸屬
        self.assertEqual(W.attribute_v21([(6, 3, 7)], 5, 3), (None, frozenset({3, 7})))  # k+1 有事件 → 候選含初始歸屬
        self.assertEqual(W.attribute_v21([(3, 2, 4)], 6, 9), (4, frozenset({4})))       # 有過去事件 → 不用初始歸屬

    def test_timeline_establish_and_mismatch(self):
        a = [(10_000_000, "CMD_CONNECT", 1, 5, 1), (40_000_000, "UE_INIT_ACCESS", 1, 5, 7),
             (10_000_000, "CMD_CONNECT", 2, 4, 1), (40_000_000, "UE_INIT_ACCESS", 2, 6, 8)]
        tl, st = W.init_timeline(a, T, LISTS)
        self.assertEqual(tl[1][:3], [5, 5, 5])
        self.assertEqual(tl[2][:3], [None, None, None])
        self.assertEqual(st["init_cmd_mismatch"], 1)
        tl1, _ = W.init_timeline(a, T, LISTS, dA=1)
        self.assertEqual(tl1[1][:3], [None, 5, 5])

    def test_timeline_invalidate(self):
        a = [(10, "CMD_CONNECT", 1, 5, 1), (40, "UE_INIT_ACCESS", 1, 5, 7),
             (2_500_000_000, "CMD_SWITCH", 1, 0, 7), (2_600_000_000, "CMD_SWITCH", 1, 1, 7)]
        tl, _ = W.init_timeline(a, T, LISTS)
        self.assertEqual(tl[1][:5], [5, 5, None, None, None])                             # 切回 mmWave 不恢復
        lists = dict(LISTS); lists[1] = {2, 3}
        tl2, st = W.init_timeline(a[:2], T, lists)
        self.assertEqual(tl2[1][:3], [5, None, None])                                      # 錨點名單不含 → 失效
        self.assertEqual(st["invalidated_absent_from_anchor"], 1)

    def test_parse_drops_imsi0(self):
        import tempfile, os
        p = os.path.join(tempfile.mkdtemp(), "a.txt")
        open(p, "w").write("% h\n38000000\tUE_REMOVED\t0\t31\t0\n40\tUE_INIT_ACCESS\t3\t2\t6\n")
        self.assertEqual(W.parse_anchor(p), [(40, "UE_INIT_ACCESS", 3, 2, 6)])


if __name__ == "__main__":
    unittest.main()
