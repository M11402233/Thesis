#!/usr/bin/env python3
"""v1.21 = v1.20 ＋ v2.1 比較結果與訓練啟動（2026-11-29）。只改第 55 頁（slide101）與第 59 頁（slide106）及其講稿。
usage: build_v121.py v1.20.pptx f4c.png out.pptx   （out 已存在即拒絕）"""
import sys, os, re, zipfile
src, fig, out = sys.argv[1:4]
if os.path.exists(out):
    sys.exit(f"拒絕覆寫 {out}")
zin = zipfile.ZipFile(src)
F = {n: zin.read(n) for n in zin.namelist()}
order = zin.namelist()

def rep(name, pairs):
    s = F[name].decode("utf-8")
    for a, b in pairs:
        assert s.count(a) == 1, (name, a[:60], s.count(a))
        s = s.replace(a, b)
    F[name] = s.encode("utf-8")

def run_xml(s, text):
    """回傳含 text 之整個 <a:r>…</a:r>"""
    i = s.index(f"<a:t>{text}</a:t>")
    return s[s.rindex("<a:r>", 0, i):s.index("</a:r>", i) + 6]

def runs(tpl, parts):
    rpr = re.search(r"<a:rPr.*?</a:rPr>", tpl).group(0)
    red = rpr.replace('b="0"', 'b="1"').replace('val="16202E"', 'val="C62828"')
    return "".join(f"<a:r>{red if hot else rpr}<a:t>{t}</a:t></a:r>" for t, hot in parts)

# ---- 第 59 頁 ----
S = "ppt/slides/slide106.xml"
s = F[S].decode("utf-8")
r_del, r_red, r_tail = (run_xml(s, t) for t in ("Deletion of 1 UE, persistent: 12.2 % with the fixed script; ", "37.2 %",
    " when targets are chosen from field-wide handover history (a stronger information condition); the own-history attacker (main case) is being computed"))
r_gap = run_xml(s, "Open gap: UEs with no handover yet have no trusted attribution → all nodes held. v2.1 adds the initial attribution from the anchor (development comparison, running)")
r_foot = run_xml(s, "Assumes handover control records are not tampered (attacker = E2 KPM assembly point). v2 was designed after seeing v1 results")
pic7 = s[s.rindex("<p:pic>", 0, s.index('name="Picture 7"')):s.index("</p:pic>", s.index('name="Picture 7"')) + 8]
pic6 = s[s.rindex("<p:pic>", 0, s.index('name="Picture 6"')):s.index("</p:pic>", s.index('name="Picture 6"')) + 8]
H = 2596164
from PIL import Image
w, h = Image.open(fig).size
W8 = round(H * w / h)
pic8 = (pic7.replace('id="8" name="Picture 7" descr="f4b_deletion_targets.png"', 'id="3099" name="Picture 8" descr="f4c_v2_vs_v21.png"')
        .replace('r:embed="rId4"', 'r:embed="rId5"').replace('<a:off x="6570067" y="1371600"/><a:ext cx="3430242"', f'<a:off x="8417426" y="1371600"/><a:ext cx="{W8}"'))
rep(S, [
    ("<a:t>Fusion v2: Locate List Edits Instead of Vetoing the Field</a:t>", "<a:t>Fusion v2 / v2.1: Locate List Edits Instead of Vetoing the Field</a:t>"),
    (pic6, pic6.replace('<a:off x="2188643" y="1371600"/>', '<a:off x="548640" y="1371600"/>')),
    (pic7, pic7.replace('<a:off x="6570067" y="1371600"/>', '<a:off x="4867184" y="1371600"/>') + pic8),
    (r_del + r_red + r_tail, runs(r_del, [("Deletion of 1 UE, persistent (v2): 12.2 % fixed script; 37.2 % with field-wide history (stronger information); ", 0),
                                          ("36.2 %", 1), (" with its own node's history only (main case)", 0)])),
    (r_gap, runs(r_gap, [("v2.1 adds the initial attribution recorded at the anchor (Δ_A = 0, now frozen): own-history case 36.2 % → ", 0), ("24.5 %", 1),
                         (", lower in 8/8 seeds; windows with all six other nodes unusable 15.9 % → 0.07 %. About a quarter is still lost, mostly to hold timeouts — improved, not solved", 0)])),
    (r_foot, runs(r_foot, [("Assumes handover control records are not tampered (attacker = E2 KPM assembly point); v2 and v2.1 were designed after seeing v1 results. v2.1: old seeds, assuming no invalidation after the 3 s prefix; 4 new seeds will confirm", 0)])),
])
assert 8417426 + W8 <= 11640312, W8
rep("ppt/slides/_rels/slide106.xml.rels", [('<Relationship Id="rId90"', '<Relationship Id="rId5" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="../media/image_f4c_v121.png"/><Relationship Id="rId90"')])
F["ppt/media/image_f4c_v121.png"] = open(fig, "rb").read(); order.append("ppt/media/image_f4c_v121.png")
rep("ppt/notesSlides/notesSlide107.xml", [
    ("Deletion is harder. With a fixed victim script, the loss is 12 percent. But an attacker that picks its victims well does better: using the handover history of the whole field, 37 percent. That is a stronger information condition than our main attacker, who only knows its own node's history; that case is being computed now.",
     "Deletion is harder. With a fixed victim script, the loss is 12 percent. An attacker that picks its victims well does better: with the handover history of the whole field, 37 percent, which is a stronger information condition. Our main attacker only knows its own node's history, and it still reaches 36 percent."),
    ("Part of the remaining loss comes from UEs that have not handed over yet, so they have no trusted attribution. v2.1 adds the initial attachment recorded at the anchor; that comparison is running.",
     "Part of that loss comes from UEs that have not handed over yet, so they have no trusted attribution. v2.1 adds the initial attachment recorded at the anchor, shown in the right-hand chart. For the own-history attacker the loss drops from 36 to 24.5 percent, lower in all eight seeds, and windows where all six other nodes are unusable almost disappear, from 16 percent to 0.07 percent. About a quarter is still lost, mostly to hold timeouts, so this is an improvement, not a solution. v2.1 with no extra delay is now the frozen version. These v2.1 numbers come from the old seeds and assume the initial attribution is not invalidated after the first three seconds; the four new seeds will check that."),
    ("刪除比較難。用固定的受害者腳本，連帶損失 12%；但會挑目標的攻擊者效果更好：用全場的換手歷史挑，連帶損失 37%。這是比主攻擊者更強的資訊條件，主攻擊者只知道自己節點的歷史，這個情況正在計算。",
     "刪除比較難。用固定的受害者腳本，連帶損失 12%；會挑目標的攻擊者效果更好：用全場的換手歷史挑，連帶損失 37%，這是比較強的資訊條件。主攻擊者只知道自己節點的歷史，也達到 36%。"),
    ("剩下的損失一部分來自還沒換手過的 UE，它們沒有可信歸屬。v2.1 補上錨點記錄的初次連線，這個比較正在跑。",
     "這些損失一部分來自還沒換手過的 UE，它們沒有可信歸屬。v2.1 補上錨點記錄的初次連線，就是右邊這張圖。主攻擊者情況下，連帶損失由 36% 降到 24.5%，8 個 seed 都下降；其他 6 台全部不能用的攻擊窗也幾乎消失，由 16% 降到 0.07%。但仍有約四分之一損失，大多是 hold 逾時，所以是改善、不是解決。v2.1（不加延遲）已定為凍結版本。這些 v2.1 數字來自舊 seed，並假設初始歸屬在前 3 秒之後不會失效；4 個新 seed 會再確認。"),
])
# ---- 第 55 頁 ----
rep("ppt/slides/slide101.xml", [
    ("<a:t>v2 done · v2.1 comparison running</a:t>", "<a:t>v2.1 (Δ_A = 0) chosen and frozen · own-history loss 36.2 → 24.5 %</a:t>"),
    ("<a:t>checks pass (3 fusion versions) · trial runs</a:t>", "<a:t>checks pass on v2.1 · speed-up bit-identical · 4 trial runs pass</a:t>"),
    ("<a:t>after the fusion version is chosen</a:t>", "<a:t>group 1 (TL, O-full, seed 0) running since Nov 29 · 24 h cap</a:t>"),
    ("no dates are given for training.", "no completion dates are given for training."),
])
DONE = "E6F4EA"                                           # 已完成格之底色（同 D-50PH data 列）
# 「進行中」之標示（黃底紅字）由賽局列移到訓練列；賽局列改為已完成之樣式（綠底）
S = "ppt/slides/slide101.xml"; s = F[S].decode("utf-8")
def cell(t):
    i = s.index(f"<a:t>{t}</a:t>"); return s[s.rindex("<a:tc>", 0, i):s.index("</a:tc>", i) + 7]
cg, ct = cell("checks pass on v2.1 · speed-up bit-identical · 4 trial runs pass"), cell("group 1 (TL, O-full, seed 0) running since Nov 29 · 24 h cap")
HOT, PLAIN = ('sz="1050" b="1" dirty="0"><a:solidFill><a:srgbClr val="C0392B"/>', 'sz="1050" dirty="0"><a:solidFill><a:srgbClr val="16202E"/>')
assert HOT in cg and PLAIN in ct and '<a:srgbClr val="FFF6DA"/></a:solidFill></a:tcPr>' in cg and '<a:srgbClr val="FFFFFF"/></a:solidFill></a:tcPr>' in ct
rep(S, [(cg, cg.replace(HOT, PLAIN).replace('<a:srgbClr val="FFF6DA"/></a:solidFill></a:tcPr>', f'<a:srgbClr val="{DONE}"/></a:solidFill></a:tcPr>')),
        (ct, ct.replace(PLAIN, HOT).replace('<a:srgbClr val="FFFFFF"/></a:solidFill></a:tcPr>', '<a:srgbClr val="FFF6DA"/></a:solidFill></a:tcPr>'))])
rep("ppt/notesSlides/notesSlide102.xml", [
    ("Fusion v2 removes most of the collateral loss from list edits; v2.1, which adds the initial attribution, is being compared now.",
     "Fusion v2 removes most of the collateral loss from list edits; v2.1, which adds the initial attribution, lowers it further and is now the frozen version."),
    ("The game has been ported to the new data with the new observation bundle; all checks pass for the three fusion versions, and short trial runs are going. Full training starts after we choose the fusion version. The 12-UE control finished and passed acceptance.",
     "The game has been ported to the new data with the new observation bundle. All checks pass on v2.1, the speed-up gives bit-identical results, and the four short trial runs passed. The first formal PSRO group started on 29 November with a 24-hour cap; there are no results yet. The 12-UE control finished and passed acceptance."),
    ("融合 v2 消除了名單攻擊大部分的連帶損失；v2.1 補上初始歸屬，正在比較。", "融合 v2 消除了名單攻擊大部分的連帶損失；v2.1 補上初始歸屬，進一步降低損失，已定為凍結版本。"),
    ("賽局已接到新資料並換上新觀測組，三個融合版本的檢查全部通過，短試訓進行中；選定融合版本後才開始正式訓練。12 UE 對照組已跑完並通過驗收。",
     "賽局已接到新資料並換上新觀測組。v2.1 的檢查全部通過，加速版與原版結果逐位相同，四組短試訓也通過。第一組正式 PSRO 已於 11 月 29 日啟動，上限 24 小時，還沒有結果。12 UE 對照組已跑完並通過驗收。"),
])
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    for n in order:
        z.writestr(zin.getinfo(n) if n in zin.namelist() else n, F[n])
print("wrote", out)
