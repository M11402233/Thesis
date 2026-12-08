"""v1.28 → v1.29（2026-12-08）：第 64 頁後加 E33 第二階段結果兩頁（新 seed、12 UE、獎勵敏感度）；更新狀態、待辦、結論頁。原檔不改。
數字：data/results/phase2/e33s2_final、e33s2_newseed、e33s2_ds12、e33s2_sens（圖 scripts/deck/figs_v129.py）。"""
import copy, os
from pptx import Presentation
from pptx.util import Pt
from PIL import Image
D = os.path.expanduser("~/Downloads/"); p = Presentation(D + "Cindy_Thesis_v1.28.pptx"); base = p.slides[56]
assert base.shapes.title is None or True
def one(tf, t):
    q = tf.paragraphs[0]; q.runs[0].text = t
    for r in q.runs[1:]: r._r.getparent().remove(r._r)
    for x in tf.paragraphs[1:]: x._p.getparent().remove(x._p)
    return q.runs[0]
def note(s, en, zh): s.notes_slide.notes_text_frame.text = "【English】\n" + en + "\n\n【中文】\n" + zh
def page(title, text, en, zh, fig, H=3560000):
    s = p.slides.add_slide(base.slide_layout)
    for ph in list(s.placeholders): ph._element.getparent().remove(ph._element)
    for sh in base.shapes:
        if sh.shape_type != 13: s.shapes._spTree.append(copy.deepcopy(sh._element))
    by = {x.shape_id: x for x in s.shapes}
    one(by[3].text_frame, title); r = one(by[3031].text_frame, text); r.font.bold = False; r.font.size = Pt(14)
    note(s, en, zh)
    w, h = Image.open(fig).size; W = int(H * w / h)
    if W > 11091672: W = 11091672; H = int(W * h / w)
    s.shapes.add_picture(fig, (p.slide_width - W) // 2, 1325880, W, H)
    return s
F = "data/results/phase2/deck_figs_v129/"
page("Adaptive Test: No Advantage for the Learned Defender — New Seeds and 12 UEs",
 "Result: every update lowers the exploiter lure rate vs D0 (50 UE: ~22 → ~13–14 %; 12 UE: ~24 → ~19–21 %), but L is never clearly below R, and L breaks the clean-cost limit far more often (new seeds 0/8 vs R 4/8; 12 UE recalibrated 0/8 vs 8/8). Condition: offline replay, frozen models, read once. Limit: the limit-breaking pattern was noticed after the results; 12-UE results are descriptive only.",
 "Final adaptive test. Dev seeds, the eight new seeds read once, and the 12-UE transfer without retraining. Updating the defender lowers how much an adaptive insider can lure the decision, but some 12 to 20 percent remains. The learned defender is never clearly better than simple rules, and it keeps the clean-cost limit less often. The development verdict, rules no easier to exploit, did not transfer to the new seeds because of the limit requirement. On the new seeds each dot is the median over the eight fold models.",
 "最終的適應性測試。開發 seed、只讀一次的新 seed、以及不重訓直接搬到 12 UE。防禦更新會降低會適應的內部攻擊者能誘導的比例，但仍剩約 12% 到 20%。學習版從來沒有明顯比簡單規則好，而且守住乾淨代價上限的次數更少。開發資料上「規則不比學習版易被利用」的判定沒有轉移到新 seed，原因是上限條件。新 seed 每個點是 8 個 fold 模型的中位數。「學習版上限較難轉移」是看到結果後才注意到的，只能當觀察。",
 F + "s1_e33_transfer.png", H=3300000)
page("Reward Weights Do Not Change the Picture",
 "Result: retraining the defender with β ∈ {2, 10} or λ ∈ {0.1, 0.5} moves the mean lure rate by at most 0.5 points (12.2–12.7 %; largest per-seed change 1.6 points); no setting keeps the clean limit on 8/8 seeds, while R does (10.1 %, 8/8). Condition: dev. seeds, attackers frozen, one weight changed at a time. Limit: one defender update only; D0 itself is only 13 % here, so there is little room.",
 "This answers the question whether the learned defender was simply badly tuned. Changing the two reward weights one at a time barely changes the result, and none of the settings keeps the clean-cost limit on all eight seeds. It is a sensitivity check under frozen attackers, not a full re-run of the game.",
 "這頁回應「學習版是不是只是沒調好」。兩個獎勵權重一次改一個，結果幾乎不動，而且沒有任何一組在 8 個 seed 都守住乾淨代價上限。這是固定攻擊者下的敏感度，不是整個攻防重跑。",
 F + "s2_reward_sens.png")
ids = p.slides._sldIdLst; els = list(ids)[-2:]
for i, e in enumerate(els): ids.remove(e); ids.insert(64 + i, e)
S = lambda i: p.slides[i - 1]
def title(s, old, new):
    h = [x for x in s.shapes if x.has_text_frame and x.text_frame.text == old]; assert len(h) == 1, old; one(h[0].text_frame, new)
def startswith(s, key, new, size=None):
    h = [x for x in s.shapes if x.has_text_frame and x.text_frame.text.startswith(key)]; assert len(h) == 1, key
    r = one(h[0].text_frame, new)
    if size: r.font.size = Pt(size)
# 狀態頁（原 65 → 67）
s = S(67); title(s, "Where the Work Stands (Dec 3)", "Where the Work Stands (Dec 8)")
t = [x for x in s.shapes if x.has_table][0].table; assert t.cell(6, 0).text_frame.text == "E33 stage 2"
one(t.cell(6, 2).text_frame, "done · updates lower lures; L never clearly below R and breaks the clean limit more often (dev., new seeds, 12 UE)")
startswith(s, "Reading:", "Reading: extra information improves detection, and simple rules get it too; no extra benefit of RL was found (dev., new seeds 4208–4215 read once, 12-UE transfer). E31–E34 are development results; designs were made after seeing earlier results.")
note(s, "Status on 8 December. Stage 2 is finished, including the new seeds and the 12-UE transfer. The learned defender showed no advantage.",
     "12/08 的狀態。第二階段完成，含新 seed 與 12 UE 轉移。學習版防禦沒有顯示優勢。E31–E34 仍是開發結果。")
# 待辦頁（原 67 → 69）
s = S(69); title(s, "To-Do and Timeline (Dec 3)", "To-Do and Timeline (Dec 8)")
tab = [x for x in s.shapes if x.has_table][0].table
rows = [("When", "What", "State"),
        ("Dec 3 – 8", "E33 stage 2, new seeds 4208–4215, 12-UE transfer, reward sensitivity", "done"),
        ("next meeting", "Decide the main claim of the paper with the advisor", "open"),
        ("now", "Thesis text: Chapter 5 results added; Chapter 1 contributions wait for that decision", "in progress"),
        ("after decision", "Mechanism analyses: peer-check limit, E33 relapse, cost of locating edits; one non-RL control", "approved · not run"),
        ("after decision", "E32 rule baseline on the new seeds (needs its own spec)", "not started"),
        ("no date yet", "Service time, S1–S5 check, OAI interface, Chapter 6, Word file", "not started")]
assert len(tab.rows) == len(rows)
for i, row in enumerate(rows):
    for j, v in enumerate(row): one(tab.cell(i, j).text_frame, v)
startswith(s, "Dates are rough", "No new experiments are planned before the main claim is decided. Items after the decision depend on which claim is chosen.")
note(s, "The four checks requested are finished. I am not adding experiments until the main claim is decided.",
     "這次要做的四件事都完成了。主軸決定前不再加實驗；之後的項目依選定的主軸而定。")
# 結論頁（原 68 → 70）
s = S(70); h = [x for x in s.shapes if x.has_text_frame and x.text_frame.text.startswith("Clean data (D-50PH)")][0]
q = h.text_frame.paragraphs[-1]; old = "Open: adaptive test (running), new seeds"
txt = "".join(r.text for r in q.runs); assert old in txt
assert txt.startswith("Decisions:")
q.runs[0].text = "Decisions: D0 barely lowers the lure rate; under strong attack simple rules help, but fewer lures is not always a better decision (E34, dev.). Adaptive test (dev., new seeds, 12 UE): an adaptive insider still lures 12–21 % of windows after updates; learned and rule defenders are not distinguishable, and the learned one breaks the clean limit more often"
for r in q.runs[1:]: r._r.getparent().remove(r._r)
out = D + "Cindy_Thesis_v1.29.pptx"; assert not os.path.exists(out); p.save(out); print(out)
for i in (64, 65, 66, 67, 69, 70): print(i, [x.text_frame.text[:70] for x in p.slides[i - 1].shapes if x.has_text_frame][:2])
