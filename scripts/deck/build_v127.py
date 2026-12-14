"""v1.26 → v1.27：第 62 頁後加 E34 兩頁（開發結果）；更新後續步驟頁之狀態。原檔不改。"""
import copy, os
from pptx import Presentation
from pptx.util import Pt
from pptx.dml.color import RGBColor
from PIL import Image
D = os.path.expanduser("~/Downloads/"); p = Presentation(D + "Cindy_Thesis_v1.26.pptx"); base = p.slides[56]
def one(tf, t):
    q = tf.paragraphs[0]; q.runs[0].text = t
    for r in q.runs[1:]: r._r.getparent().remove(r._r)
    for x in tf.paragraphs[1:]: x._p.getparent().remove(x._p)
    return q.runs[0]
def page(title, text, en, zh):
    s = p.slides.add_slide(base.slide_layout)
    for ph in list(s.placeholders): ph._element.getparent().remove(ph._element)
    for sh in base.shapes:
        if sh.shape_type != 13: s.shapes._spTree.append(copy.deepcopy(sh._element))
    by = {x.shape_id: x for x in s.shapes}
    one(by[3].text_frame, title); r = one(by[3031].text_frame, text); r.font.bold = False; r.font.size = Pt(14)
    s.notes_slide.notes_text_frame.text = "【English】\n" + en + "\n\n【中文】\n" + zh
    return s
a = page("Development Result: Fewer Lures Is Not Always a Better Decision",
 "Result: at ×0.6 most seeds see fewer lures but no lower delay regret (R-down 7/8, R-two 8/8, TL⁺ 7/8); at ×0.9–0.7 even excluding exactly the falsified report costs more than no check (8/8; ×0.6: 7/8; ×0.5: 1/8). Condition: development seeds, proxy decision (lowest reported delay). Limit: weak-attack regret is below 0.2 ms; down-weighting not tested.",
 "Development results only. A lower lure rate does not imply a lower decision loss here. With a weak attack, removing the compromised cell for the whole attack period loses more than being lured. This holds for this proxy decision; I have not tested other responses such as down-weighting.",
 "僅開發結果。在這裡，誘導率下降不代表決策損失下降。弱攻擊時，整段攻擊期間拿掉被攻陷的基地台，損失比被騙還大。只在這個代理決策下成立，降低權重等其他做法沒有測。")
f = "data/results/phase2/e34_decision_v1/e34_step_v2.png"; w, h = Image.open(f).size
H = 3560000; W = int(H * w / h); assert W <= 11091672; a.shapes.add_picture(f, (p.slide_width - W) // 2, 1325880, W, H)
b = page("Development Result: Under Strong Attack, Simple Rules Help; D0 Does Not",
 "Result: drift 1 %/s — regret 2.72 ms with no check or D0, 0.26 (R-down), 0.27 (R-two), 0.57 (TL⁺). Condition: development seeds, offline replay, post-hoc design. Limit: late drift reaches ×0.05 (extreme); detectors were trained or tuned on downward drift; medians include seeds over the clean limits.",
 "With a strong attack the simple rules cut both the lure rate and the delay regret; the original rule does not. The clean-limit column belongs next to these numbers.",
 "強攻擊下，簡單規則同時降低誘導率和延遲損失，原規則沒有。上限通過數要和這些數字一起看。")
rows = [("Drift 1 %/s (dev. median)", "Lure rate, all windows", "Delay regret", "Seeds within clean limits"),
        ("No check", "43.5 %", "2.72 ms", "—"), ("Rule D0", "41.9 %", "2.72 ms", "8/8"), ("R-down (primary rule)", "5.6 %", "0.26 ms", "7/8"),
        ("R-two", "6.2 %", "0.27 ms", "8/8"), ("TL⁺", "5.8 %", "0.57 ms", "6/8 per train seed")]
t = b.shapes.add_table(len(rows), 4, 548640, 1371600, 11091672, 2926080).table
for i, row in enumerate(rows):
    for j, v in enumerate(row):
        c = t.cell(i, j); c.text = v; r = c.text_frame.paragraphs[0].runs[0]; r.font.size = Pt(16)
ids = p.slides._sldIdLst; els = list(ids)[-2:]
for i, e in enumerate(els): ids.remove(e); ids.insert(62 + i, e)
# 後續步驟頁之狀態
tb = [x for x in p.slides[65].shapes if x.has_table][0].table
for i, v in ((1, "done · dev. results (E34)"), (2, "approved · not run yet"), (3, "approved · not run yet"), (4, "checks running · formal run not started")):
    one(tb.cell(i, 2).text_frame, v)
out = D + "Cindy_Thesis_v1.27.pptx"; assert not os.path.exists(out); p.save(out); print(out)
for i in (62, 63, 64, 66): print(i + 0, [x.text_frame.text[:70] for x in p.slides[i - 1].shapes if x.has_text_frame][:2])
