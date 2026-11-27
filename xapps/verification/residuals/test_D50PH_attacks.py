#!/usr/bin/env python3
"""test_D50PH_attacks.py — 注入純函式之單元測試（規格 v1 §6）。"""
import unittest
import run_D50PH_attacks as A
import ho_fusion as H

ROWS = [(2, 1, 3), (2, 2, 3), (3, 2, 9), (2, 5, 3), (3, 7, 3)]   # UE 2 同時在 2、3（換手中）


class T(unittest.TestCase):
    def test_fake(self):
        r = A.add_fake(ROWS, 2, 2)
        self.assertEqual(H.lists_of(r)[2], {1, 2, 5, 9001, 9002})
        self.assertEqual(H.serving_window(r)[0][9001], 2)

    def test_delete_excludes_dual(self):
        ok, dual = A.deletable(ROWS, 2)
        self.assertEqual(ok, [1, 5]); self.assertEqual(dual, [2])
        r, gone, _ = A.delete(ROWS, 2, 1)
        self.assertEqual(gone, {1}); self.assertNotIn(1, H.serving_window(r)[0])
        self.assertEqual(A.delete(ROWS, 2, 3)[0], None)              # 無足夠可攻擊目標
        self.assertEqual(A.delete(ROWS, 4, 1)[0], None)              # 無成員

    def test_delay(self):
        si = {2: {1: 10.0, 5: None}, 3: {7: 4.0}}
        self.assertEqual(A.scale_cell(si, 2, 1.5)[2], {1: 15.0, 5: None})
        self.assertEqual(A.scale_cell(si, 2, 1.5)[3], {7: 4.0})
        self.assertEqual(A.shift_cell(si, 2, -20)[2][1], 0.0)
        self.assertEqual(A.drop_samples(si, 3, {7}), {2: {1: 10.0, 5: None}})
        self.assertEqual(A.cell_value({2: {1: 1.0, 2: 3.0, 3: None}}, 2), 2.0)
        self.assertIsNone(A.cell_value({}, 2))

    def test_temporal(self):
        ser = {k: 1.0 for k in range(10)}
        self.assertEqual(A.temporal_z({**ser, 10: 3.0}, 10, 0.5), 4.0)
        self.assertIsNone(A.temporal_z({k: 1.0 for k in range(6, 10)} | {10: 2.0}, 10, 1.0))   # 只有 4 個過去值


if __name__ == "__main__":
    unittest.main()
