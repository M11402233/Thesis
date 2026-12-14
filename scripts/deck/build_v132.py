"""v1.31 → v1.32（2026-12-09）：E35 v2（新 seed、等一窗規則、多報）與 E36-L；狀態頁同步。原檔不改。
- 第 59 頁換圖與結論；第 63 頁後新增 E36-L 頁；第 71–74 頁狀態。
數字：E35_results.md、E36L_results.md（圖 scripts/deck/figs_v132.py）。"""
import copy, os
from pptx import Presentation
from pptx.util import Pt
from PIL import Image
D = os.path.expanduser("~/Downloads/"); p = Presentation(D + "Cindy_Thesis_v1.31.pptx")
S = lambda i: p.slides[i - 1]
base = S(56)
def paras(s):
    for x in s.shapes:
        if x.has_text_frame:
            yield from x.text_frame.paragraphs
        if x.has_table:
            for r in x.table.rows:
                for c in r.cells:
                    yield from c.text_frame.paragraphs
def rep(i, old, new):
    hit = [r for q in paras(S(i)) for r in q.runs if old in r.text]
    assert len(hit) == 1, (i, old, len(hit)); assert hit[0].text.count(old) == 1, (i, old)
    hit[0].text = hit[0].text.replace(old, new)
def cell(i, old, new):
    hit = [r for q in paras(S(i)) for r in q.runs if r.text == old]
    assert len(hit) == 1, (i, old, len(hit)); hit[0].text = new
def note_rep(i, pairs):
    tf = S(i).notes_slide.notes_text_frame; t = tf.text
    for o, n in pairs:
        assert t.count(o) == 1, (i, o); t = t.replace(o, n)
    tf.text = t
def card3(shape, res_b, res, cond, lim):
    """Result／Condition／Limit 三段（格式取自第 56 頁之卡片）"""
    ps = shape.text_frame.paragraphs; assert len(ps) == 3
    r0 = ps[0].runs; assert len(r0) == 3
    r0[1].text, r0[2].text = res_b, res
    for q, t in ((ps[1], cond), (ps[2], lim)):
        assert len(q.runs) == 2; q.runs[1].text = t


F = "data/results/phase2/deck_figs_v132/"
# ---------------------------------------------------------------- 第 59 頁：E35 v2
rep(59, "Same Records, Simple Rule: It Depends on When Events Arrive", "Same Records, Simple Rule: Waiting One Window Matches v2.1")
s59 = S(59)
pic = [x for x in s59.shapes if x.shape_type == 13]; assert len(pic) == 1
pic[0]._element.getparent().remove(pic[0]._element)
H = 3474720; w, h = Image.open(F + "locate_e35v2.png").size; W = int(H * w / h)
if W > 11091672: W = 11091672; H = int(W * h / w)
s59.shapes.add_picture(F + "locate_e35v2.png", (p.slide_width - W) // 2, 1325880, W, H)
by59 = {x.shape_id: x for x in s59.shapes}
card3(by59[3031], "if a simple rule waits one window when a UE is missing, it matches v2.1's delay and leaves 0.11 % collateral (v2.1: 25.9 %) — the attacker is never admitted",
      "; a rule that never waits loses 14.8 % and admits the attacker in 77.7 % of attack windows",
      "new seeds 4208–4215; delete 1–4 UEs, own-history attacker; same trusted records; clean data: identical admission; adding fake IDs: attacker always located",
      "event timing is an unmeasured premise; v2.1's hold only pays if events can be later than one window; re-listing real UEs the node recently lost is not caught (attacker admitted in ~91 % of windows)")
note_rep(59, [("A reviewer asked whether", "Update on new seeds: A reviewer asked whether")]) if False else None
s59.notes_slide.notes_text_frame.text = (
 "【English】\nA reviewer asked whether v2.1 helps because of its design or because it knows more. I gave a simple rule the same trusted records and re-ran on the four new seeds. "
 "If the rule waits one window whenever a UE is missing, it publishes as late as v2.1 does, and then it is almost perfect: 0.11 percent collateral against 25.9 for v2.1, attacker never admitted. "
 "So under v2.1's own assumption — events at most one window late — its hold adds nothing. A rule that never waits loses 14.8 percent and lets the attacker through in 78 percent of attack windows. "
 "Hold would only pay if events can be later than one window; we have not measured that. Adding fake IDs is caught every time, but listing real UEs the node recently lost is not: the attacker is admitted in about 91 percent of windows. That is a stated limitation.\n\n"
 "【中文】\n審稿問：v2.1 有效是因為設計，還是因為多知道資訊？我讓簡單規則用同樣的可信紀錄，並在新 seed 重做。"
 "如果規則在缺 UE 時等一窗再發布，延後比例和 v2.1 一樣，結果幾乎完美：連帶損失 0.11%，v2.1 是 25.9%，攻擊者從未被准入。"
 "所以在 v2.1 自己的假設下（事件最多晚一窗），hold 沒有額外好處。不等待的規則損失 14.8%，但 78% 的攻擊窗放過攻擊者。"
 "hold 只有在事件可能晚超過一窗時才有價值，這點我們沒量過。加假 ID 每次都抓到；但把節點最近才失去的真實 UE 重新列回名單抓不到，攻擊者約 91% 的窗被准入，這寫成限制。")
# ---------------------------------------------------------------- 狀態頁
rep(71, "(Dec 8)", "(Dec 9)"); rep(73, "(Dec 8)", "(Dec 9)")
cell(72, "existing logs: peer-check limit, E33 relapse, cost of locating edits", "existing logs: lure chain (E36, E36-L) done; peer-check limit, E33 relapse, cost of locating edits open")
tb = [x for x in S(72).shapes if x.has_table][0].table
rs = tb.rows[2].cells[2].text_frame.paragraphs[0].runs; assert len(rs) == 1 and rs[0].text == "approved · not run yet"; rs[0].text = "partly done · rest not run"
cell(73, "Dec 3 – 8", "Dec 3 – 9")
cell(73, "E33 stage 2, new seeds 4208–4215, 12-UE transfer, reward sensitivity, service time on D-50PH, attacker-bounds check", "E33 stage 2, new seeds 4208–4215, 12-UE transfer, reward sensitivity, service time on D-50PH, attacker-bounds check, E35 v2, E36-L")
# ---------------------------------------------------------------- 新頁 E36-L（第 63 頁後）
base = S(56)
s = p.slides.add_slide(base.slide_layout)
for ph in list(s.placeholders): ph._element.getparent().remove(ph._element)
for sh in base.shapes:
    if sh.shape_type != 13: s.shapes._spTree.append(copy.deepcopy(sh._element))
by = {x.shape_id: x for x in s.shapes}
t = by[3].text_frame.paragraphs[0]; t.runs[0].text = "Why L Lowers Lures: The Attacker Backs Off"
for r in t.runs[1:]: r._r.getparent().remove(r._r)
card3(by[3031], "L cuts the windows lured with no check from 22.2 to 12.9 % (dev.; new seeds 20.5 → 12.2 %), but flags the attacker no more often than clean data (5.9 vs 6.0 %)",
      " — the learned attacker shrinks its change, it is not detected; R does both. Against scripted attacks L and R flag two thirds of lured windows",
      "replay of E33 stage 2, learned exploiters against each arm's final policy, opportunity windows; checks C-1 to C-3 passed",
      "post-hoc (E36-L); counterfactual keeps the attacker's actual actions, no re-adaptation; this attacker and delay attacks only")
s.notes_slide.notes_text_frame.text = (
 "【English】\nUpdating the defender lowers the lure rate from about 22 to 13 percent for the learned defender L. Where does the drop come from? I replayed the frozen E33 evaluation and counted, window by window, what would have happened with no check, whether the attacker was flagged, and whether the flag came from the rule floor or the learned layer. "
 "For L the answer is mostly the attacker: it lures in fewer windows, and when it does, it is flagged about as often as on clean data. So I do not write that the learned layer detected the attack. For R both effects exist. Against scripted attacks, which do not adapt, both L and R flag about two thirds of the lured windows and the lure rate falls from 13 to about 5 percent.\n\n"
 "【中文】\n更新後學習版 L 的誘導率從約 22% 降到 13%。降幅從哪裡來？我重放凍結的 E33 評估，逐窗記錄：沒有檢查時會不會被誘導、攻擊者有沒有被標記、標記來自規則下限還是學習層。"
 "對 L，主要是攻擊者自己：它誘導的窗變少，而誘導時被標記的比例和乾淨資料差不多，所以不寫「學習層偵測到攻擊」。R 兩種效果都有。對不會適應的腳本攻擊，L 和 R 都標記約三分之二被誘導的窗，誘導率從 13% 降到約 5%。")
w, h = Image.open(F + "chain_e36l.png").size; H = 3474720; W = int(H * w / h)
if W > 11091672: W = 11091672; H = int(W * h / w)
s.shapes.add_picture(F + "chain_e36l.png", (p.slide_width - W) // 2, 1325880, W, H)
ids = p.slides._sldIdLst; e = list(ids)[-1]; ids.remove(e); ids.insert(63, e)
out = D + "Cindy_Thesis_v1.32.pptx"; assert not os.path.exists(out); p.save(out); print(out)
for i in (59, 63, 64, 72, 73, 74, 75): print(i, [x.text_frame.text for x in S(i).shapes if x.has_text_frame and x.shape_id == 3][:1])
