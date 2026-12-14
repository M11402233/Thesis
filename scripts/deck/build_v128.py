"""v1.27 → v1.28：更新第 17、37、43、65、66、67 頁之過時狀態；第 66 頁後加 TODO／時程頁。原檔不改。
數字：第 43 頁取自 data/results/phase2/d50ph_RQ3_v3（C_none、v21、當秒；正文 4.12.4a 為同窗口徑）。"""
import copy, os
from pptx import Presentation
from pptx.util import Pt, Emu
from pptx.dml.color import RGBColor
D = os.path.expanduser("~/Downloads/"); p = Presentation(D + "Cindy_Thesis_v1.27.pptx")
S = lambda i: p.slides[i - 1]
def one(tf, t):
    q = tf.paragraphs[0]; q.runs[0].text = t
    for r in q.runs[1:]: r._r.getparent().remove(r._r)
    for x in tf.paragraphs[1:]: x._p.getparent().remove(x._p)
    return q.runs[0]
def sub(slide, old, new):
    """整格／整框文字精確替換（含表格）；須恰好一處"""
    hits = []
    for sh in slide.shapes:
        tfs = [c.text_frame for r in sh.table.rows for c in r.cells] if sh.has_table else [sh.text_frame] if sh.has_text_frame else []
        hits += [t for t in tfs if t.text == old]
    assert len(hits) == 1, (old, len(hits)); one(hits[0], new)
def part(slide, old, new):
    """在含 old 之文字框內替換；段落合併為該段首個 run 之樣式"""
    n = 0
    for sh in slide.shapes:
        if not sh.has_text_frame: continue
        for q in sh.text_frame.paragraphs:
            t = "".join(r.text for r in q.runs)
            if old in t:
                n += 1; i = next(k for k, r in enumerate(q.runs) if r.text.strip())
                hit = [r for r in q.runs if old in r.text]
                if len(hit) == 1: hit[0].text = hit[0].text.replace(old, new)
                else:
                    q.runs[0].text = t.replace(old, new)
                    for r in q.runs[1:]: r._r.getparent().remove(r._r)
    assert n == 1, (old, n)
def note(slide, en, zh):
    slide.notes_slide.notes_text_frame.text = "【English】\n" + en + "\n\n【中文】\n" + zh
def cell(slide, r, c, t):
    one([x for x in slide.shapes if x.has_table][0].table.cell(r, c).text_frame, t)
# 17
s = S(17)
sub(s, "D0: replayed on D-50PH (8 development seeds); rules and TL⁺ in the same replay: pending", "D0, three simple rules and TL⁺ in one replay (E34), D-50PH, 8 development seeds, offline")
sub(s, "D0 done · dev.", "done · dev.")
sub(s, "E30 pilot groups and E31–E33 stage 1 done on development seeds; stage 2 checks running", "E30 pilots, E31–E33 stage 1 done (dev.); stage 2 passed all checks, formal run started Dec 3")
sub(s, "partial · dev.", "running")
# 37
part(S(37), "(RQ3, pending on D-50PH)", "(RQ3: development results on D-50PH, offline)")
# 43
s = S(43); sub(s, "[pending]", "50.8 %")
sub(s, "how often the lure wins without verification — to be measured on D-50PH (RQ3)", "of windows lured without verification: scripted drift 1 %/s (seed range 46–56 %; D-50PH dev., offline). Learned attacker: running")
for sh in s.shapes:
    if sh.has_text_frame and sh.text_frame.text.startswith("of windows lured"):
        for r in sh.text_frame.paragraphs[0].runs: r.font.size = Pt(13)
# 65
s = S(65); t = [x for x in s.shapes if x.has_table][0].table
assert t.cell(6, 0).text_frame.text == "E33 stage 2", t.cell(6, 0).text_frame.text
cell(s, 6, 2, "all checks passed · formal run started Dec 3")
cell(s, 3, 2, "no material drop in lure rate (D0 only; rules in E34)")
part(s, "Four fewer-handover pilots are running; no expansion planned.", "Four fewer-handover pilots finished their first check; no expansion planned.")
note(s, "Status on 3 December. Stage 2 passed its checks and the formal run has started. Everything here is a development result on seeds 4200 to 4207.",
     "12/03 的狀態。第二階段檢查全部通過，正式實驗已啟動。這頁全部是 4200–4207 的開發結果。換手較少組只完成第一步檢查，不擴充。")
# 66
s = S(66)
t = [x for x in s.shapes if x.has_table][0].table
assert t.cell(4, 0).text_frame.text.startswith("4"), t.cell(4, 0).text_frame.text
cell(s, 4, 2, "checks passed · formal run started Dec 3")
# 67
s = S(67)
part(s, "Open: same-scale comparison, adaptive test, new seeds", "Same-scale comparison: done on development seeds (E34) — simple rules help under strong attack, fewer lures is not always a better decision. Open: adaptive test (running), new seeds")
# TODO／時程頁：以第 65 頁為底
base = S(65); n = p.slides.add_slide(base.slide_layout)
for ph in list(n.placeholders): ph._element.getparent().remove(ph._element)
for sh in base.shapes: n.shapes._spTree.append(copy.deepcopy(sh._element))
for sh in n.shapes:
    if sh.has_text_frame and sh.text_frame.text.startswith("Where the Work"): one(sh.text_frame, "To-Do and Timeline (Dec 3)")
    if sh.has_text_frame and sh.text_frame.text.startswith("Reading:"):
        r = one(sh.text_frame, "Dates are rough estimates from a small timing run; they may slip. New seeds 4208–4215 are read only after the methods are frozen. Items without a date wait for the results above them.")
tab = [x for x in n.shapes if x.has_table][0].table
rows = [("When (estimate)", "What", "State"),
        ("Dec 3 – about 6", "E33 stage 2: six attacker–defender rounds, then exploiters and the dev. evaluation", "running · evaluation starts only after a report"),
        ("about Dec 5", "Collect the new seeds 4208–4215", "running · not read"),
        ("now", "Thesis text: fusion v2.1 rules, numbers already available (C_i, S_i, C3, fusion)", "in progress"),
        ("after stage 2", "Mechanism analyses: peer-check limit, E33 relapse, cost of locating edits; one non-RL control", "approved · not run"),
        ("then", "Freeze the methods; read the new seeds once", "not started"),
        ("no date yet", "Low-density set (D-S12), service time, S1–S5 check, OAI interface, Chapter 6, Word file", "not started")]
assert len(tab.rows) == len(rows), len(tab.rows)
for i, row in enumerate(rows):
    for j, v in enumerate(row): one(tab.cell(i, j).text_frame, v)
note(n, "This is the to-do list and a rough timeline. The formal run started on 3 December and should take about two to three and a half days. Dates are rough estimates.",
     "待辦與粗略時程。正式實驗 12/03 啟動，整套粗估 2 到 3.5 天，訓練跑完會先回報，才接最後評估。日期是由小型試跑推的估計，可能延後。沒寫日期的要等上面的結果。新 seed 要方法凍結後才讀一次。")
ids = p.slides._sldIdLst; e = list(ids)[-1]; ids.remove(e); ids.insert(66, e)
out = D + "Cindy_Thesis_v1.28.pptx"; assert not os.path.exists(out); p.save(out); print(out)
for i in (17, 37, 43, 65, 66, 67, 68):
    print(i, [x.text_frame.text[:60] for x in p.slides[i - 1].shapes if x.has_text_frame][1])
