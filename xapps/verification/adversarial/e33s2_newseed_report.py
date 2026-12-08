#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""e33s2_newseed.py report 之包裝：逐 seed 取 rows 時（E2.report），暫時略過其「必須 8 個 seed」之判定段；
正式判定仍由 e33s2_newseed.report 以原 L.verdict 計算。不改任何凍結檔。參數同 e33s2_newseed.py report。"""
import e33s2_newseed as NS

_report, _verdict = NS.E2.report, NS.L.verdict


def rows_only(a):
    NS.L.verdict = lambda per, margin: {"verdict": "n/a (rows only)", "L_better_seeds": None, "R_not_worse_seeds": None,
                                        "no_arm_below_D0": None}
    try:
        _report(a)
    finally:
        NS.L.verdict = _verdict


NS.E2.report = rows_only
NS.main()
