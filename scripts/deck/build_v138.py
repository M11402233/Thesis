"""v1.37 → v1.38（2026-12-13）：第 57 頁（融合 v2.1）圖換成逐 seed 配對差圖（scripts/deck/figs_v138.py；數據同
data/results/phase2/d50ph_v21_compare，產圖腳本內建 min/max/pooled 與 summary.json 之斷言）。講稿補一句。原檔不改。"""
import os
from pptx import Presentation
from PIL import Image

D = os.path.expanduser("~/Downloads/")
SRC, DST = D + "Cindy_Thesis_v1.37.pptx", D + "Cindy_Thesis_v1.38.pptx"
assert not os.path.exists(DST), "拒絕覆寫 " + DST
FIG = os.path.expanduser("~/oran-zt-kpm-verification/data/results/phase2/deck_figs_v138/paired_v2_v21.png")
p = Presentation(SRC)
s = p.slides[56]
assert "Fusion v2.1" in "".join(x.text_frame.text for x in s.shapes if x.has_text_frame)
pic = [x for x in s.shapes if x.shape_type == 13]
assert len(pic) == 1
pic = pic[0]
w0, h0 = Image.open(FIG).size
L, T, W, H = 548640, 1400000, 11091672, 3480000        # 標題下緣至結果卡片上緣之可用區（原圖為近正方形，新圖為寬圖）
sc = min(W / w0, H / h0)
nw, nh = int(w0 * sc), int(h0 * sc)
new = s.shapes.add_picture(FIG, L + (W - nw) // 2, T + (H - nh) // 2, nw, nh)
pic._element.addprevious(new._element)
pic._element.getparent().remove(pic._element)
print("old pic", W, H, "new", nw, nh)


def add_note(old_end, extra):
    for q in s.notes_slide.notes_text_frame.paragraphs:
        t = "".join(r.text for r in q.runs)
        if t.endswith(old_end):
            q.runs[0].text = t + extra
            for r in q.runs[1:]:
                r._r.getparent().remove(r._r)
            return
    raise SystemExit("note not found: " + old_end)


add_note("not from a stronger algorithm alone.",
         " The figure is paired by seed: on the left each line is one seed at one deleted UE; on the right each dot is the v2 minus v2.1 loss for one seed, for one to four deleted UEs. All 32 dots are above zero, so v2.1 is lower on 8 of 8 seeds at every deletion count.")
add_note("不只是演算法變強。",
         " 這張圖是逐 seed 配對：左邊每條線是一個 seed 在刪 1 個 UE 時從 v2 到 v2.1；右邊每個點是一個 seed 的 v2 減 v2.1 損失，刪 1 到 4 個 UE 各一組。32 個點全在 0 之上，所以每個刪除數下 v2.1 都在 8／8 個 seed 較低。")
p.save(DST)
print("wrote", DST)
