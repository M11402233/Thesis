"""v1.33 → v1.34（2026-12-09）：OAI O-1–O-4 已執行（第 74、75 頁狀態）。原檔不改。
數字：docs/thesis/OAI_O1_O4_results.md。"""
import os
from pptx import Presentation
D = os.path.expanduser("~/Downloads/"); p = Presentation(D + "Cindy_Thesis_v1.33.pptx")
S = lambda i: p.slides[i - 1]
def setc(c, txt):
    ps = c.text_frame.paragraphs
    for q in ps[1:]: q._p.getparent().remove(q._p)
    rs = ps[0].runs
    for r in rs[1:]: r._r.getparent().remove(r._r)
    rs[0].text = txt
def tbl(i): return [x for x in S(i).shapes if x.has_table][0].table
r = [r for r in tbl(74).rows if r.cells[1].text.startswith("S1–S5 done")]; assert len(r) == 1
setc(r[0].cells[1], "S1–S5 and OAI interface (O-1 to O-4) done; Chapter 6, Word file open"); setc(r[0].cells[2], "done · Chapter 6, Word file not started")
new = [x for x in S(75).shapes if x.has_text_frame and x.shape_id == 104][0]
rs = new.text_frame.paragraphs[0].runs; assert len(rs) == 1
new.top += 190000
rs[0].text = "Development and new seeds; checks written before reading new seeds. OAI: 339 real E2 reports handled, but 2 DUs and 1 UE give abstain only; learned-side time is an inference lower bound."
T = tbl(75); rows = list(T.rows); assert rows[-1].cells[0].text == "S5 audit record"
import copy
tr = copy.deepcopy(rows[-1]._tr); rows[-1]._tr.addnext(tr)
nr = list(T.rows)[-1]
for c, x in zip(nr.cells, ("OAI (O-1–O-4)", "339/339 real reports handled; rule P99 0.14 ms, learned inference P99 2.3 ms", "all abstain; synthetic input")): setc(c, x)
p.slides[74].notes_slide.notes_text_frame.text += "\n\n【OAI】\nReal E2 reports from OAI plus FlexRIC reach the pipeline input: 339 of 339 received, missing reports treated as unknown, missing fields and the uint32 underflow handled as defined. With two DUs and one UE the S_i evidence is never available, so every decision is abstain; this shows handling and timing, not detection. 中文：真實 E2 報告 339／339 送入；缺報視為未知、缺欄位與下溢值依定義處理。只有 2 個 DU、1 個 UE，S_i 證據恆不可得，全部 abstain，只能說明處理與耗時，不是偵測。"
out = D + "Cindy_Thesis_v1.34.pptx"; assert not os.path.exists(out); p.save(out); print(out)
