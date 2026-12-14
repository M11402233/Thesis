# -*- coding: utf-8 -*-
"""E43–E45 共用（規格 docs/thesis/E43_E45_unevaluated_spec.md v1）。只 import 既有程式，不改任何既有檔。
環境 = E41（scripts/e39/e41_order.py）：v2.1 Δ_A=0、last-record 定位、等一窗；held-out 經 e33s2_newseed.patch；
D-S12 經 e33s2_ds12.patch（42xx → 142xx 代號；錨點以代號符號連結，放在本實驗之輸出目錄內）。"""
import os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path[:0] = [os.path.join(ROOT, "scripts", "e39"), os.path.join(ROOT, "xapps", "verification", "adversarial"),
                os.path.join(ROOT, "xapps", "verification", "residuals")]
import e41_order as E41                                     # noqa: E402

E41_JSON = os.path.join(ROOT, "data", "results", "phase2", "e39_external", "E41", "E41.json")
HELD = [str(s) for s in range(4208, 4216)]
DEV = [str(s) for s in range(4200, 4208)]
S12 = {"1" + s: s for s in DEV}                            # 代號 → D-S12 原 seed


def make_anchor(dirpath, ds12=False):
    """合併錨點目錄：開發 seed（→ 原 D-50PH 前綴）＋（ds12 時）D-S12 代號（→ ds12_r12a_prefix）。全為符號連結，內容不變。
    須在載入 game_core_hf 之前設 ZT_HF_ANCHOR = dirpath（held-out 仍經 e33s2_newseed 之原目錄）。"""
    src = os.environ["ZT_HF_ANCHOR"]
    os.makedirs(dirpath)
    for s in DEV:
        os.symlink(os.path.join(src, f"seed{s}_on"), os.path.join(dirpath, f"seed{s}_on"))
    if ds12:
        s12 = os.path.join(ROOT, "data", "ds12_r12a_prefix")
        for a, s in S12.items():
            os.symlink(os.path.join(s12, f"seed{s}_on"), os.path.join(dirpath, f"seed{a}_on"))
    os.environ["ZT_HF_ANCHOR"] = dirpath


def init(ds12=False):
    """E41.winit（held-out 可讀、last-record）；ds12 時再掛 D-S12 代號之原始檔路徑。"""
    E41.winit()
    if ds12:
        import e33s2_ds12 as S
        aux = {a: os.path.join(S.S12_AUX, S.S12_FMT.format(s)) for a, s in S12.items()}
        S.patch(aux, os.environ["ZT_HF_ANCHOR"], None)     # 零調整：估計量 = D-50PH 開發 seed
    return E41._G["P"]._W["G"], E41._G["P"]._W["E"], E41._G["P"]._W["ds"]


def stop(m):
    raise RuntimeError("✗ " + m)
