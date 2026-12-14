"""v1.32 → v1.33（2026-12-09）：E32 新 seed 判定、E37 非 RL 對照、S1–S5 窮舉檢查、OAI 列 TODO。原檔不改。
- 第 73、74 頁狀態；第 74 頁後新增結果表一頁（複製第 73 頁之版型）。
數字：E32_results.md §7、data/results/phase2/e37/e37_report.log、data/results/phase2/s1s5_d50ph/summary.json。"""
import copy, os, json
from pptx import Presentation
D = os.path.expanduser("~/Downloads/"); p = Presentation(D + "Cindy_Thesis_v1.32.pptx")
S = lambda i: p.slides[i - 1]
s5 = json.load(open(os.path.expanduser("~/oran-zt-kpm-verification/data/results/phase2/s1s5_d50ph/summary.json")))["totals"]
assert s5["S5_with_threshold"] == 0 and s5["S1_l1"] == 0 and s5["S4_viol"] == 0
def setc(c, txt):
    ps = c.text_frame.paragraphs
    for q in ps[1:]: q._p.getparent().remove(q._p)
    rs = ps[0].runs
    for r in rs[1:]: r._r.getparent().remove(r._r)
    rs[0].text = txt
def tbl(i): return [x for x in S(i).shapes if x.has_table][0].table
def find(i, col0):
    r = [r for r in tbl(i).rows if r.cells[0].text == col0 or r.cells[1].text.startswith(col0)]; assert len(r) == 1, (i, col0); return r[0]
# 第 73 頁
setc(find(73, "3 · Non-RL control").cells[2], "done (E37) · few flags, mostly falls back to D0")
setc(find(73, "5 · New seeds").cells[2], "done for E33 and E32 baseline (undecided)")
# 第 74 頁
setc(find(74, "Mechanism analyses").cells[2], "non-RL control done (E37) · rest not run")
setc(find(74, "E32 rule baseline").cells[2], "done · verdict: undecided")
r = find(74, "S1–S5 check"); setc(r.cells[1], "S1–S5 done (S5 fails); OAI interface: TODO; Chapter 6, Word file"); setc(r.cells[2], "S1–S5 done · rest not started")
# 新頁：複製第 73 頁
base = S(73); s = p.slides.add_slide(base.slide_layout)
for ph in list(s.placeholders): ph._element.getparent().remove(ph._element)
for sh in base.shapes: s.shapes._spTree.append(copy.deepcopy(sh._element))
by = {x.shape_id: x for x in s.shapes}
t = by[3].text_frame.paragraphs[0]; t.runs[0].text = "New Checks: Baseline, Non-RL Control, Safety"
for x in t.runs[1:]: x._r.getparent().remove(x._r)
T = [x for x in s.shapes if x.has_table][0].table
rows = [("Check", "Result", "Reading"),
 ("E32 on new seeds 4208–4215", "rule meets both caps on 3/8 seeds, TL⁺ on 0/8 (need ≥ 7/8); TL⁺ flags 85–128 ‰ fewer than the rule on 8/8; TL⁺ adds clean rejects on 8/8", "undecided: 'simple rule ≈ TL⁺' is not confirmed"),
 ("Lure rate, drift (new seeds)", "rule 0.072 · TL⁺ 0.150 · D0 0.494; upward shifts: both flag less than D0", "upward-direction loss remains"),
 ("E37 non-RL control, dev.", "5/8 seeds fall back to D0 entirely; meets caps on 1/8", "few learned checkpoints pass selection"),
 ("E37 non-RL control, new seeds", "flags +110 to +121 ‰ vs D0; clean cost +0.1 to +0.3 ‰; 20/24 checkpoints fall back", "cheap but weak; below TL⁺ and the rule"),
 ("S1–S4 exhaustive check", f"0 counterexamples over {s5['S3_action_n']/1e6:.0f} M (grid point, action) pairs; L1 veto and missing evidence never occur in the tested cases", "S1, S2 not exercised by data"),
 ("S5 audit record", "decisions log the rule code but not the threshold used", "fails · fix logging, re-test")]
assert len(T.rows) == len(rows)
for r, v in zip(T.rows, rows):
    for c, x in zip(r.cells, v): setc(c, x)
setc(by[104], "Development and new seeds; checks written before reading new seeds. OAI interface integration is marked TODO.")
s.notes_slide.notes_text_frame.text = (
 "【English】\nThree checks finished today. First, the rule baseline E32 on the new seeds: the verdict is undecided. The simple rule meets both cost caps on only three of eight seeds and the learned TL-plus on none, so I can no longer say the simple rule gets a similar result. "
 "Second, the non-RL control: most of its checkpoints fail selection and fall back to D0, so it costs almost nothing on clean data but flags far less. Third, the safety properties: S1 to S4 have no counterexample, but the veto and missing-evidence cases never occurred in these scenarios, and S5 fails because the threshold is not logged.\n\n"
 "【中文】\n今天完成三項檢查。一、規則基線 E32 在新 seed 上判定為「未能分辨」：簡單規則只有 3／8 seed 守住兩項上限，TL⁺ 0／8，所以不能再說簡單規則效果相近。"
 "二、非 RL 對照：多數存檔沒通過選模而回退 D0，乾淨代價幾乎為 0，但多標很少。三、安全性質：S1–S4 沒有反例，但否決與證據不可得在這些情境沒出現；S5 不成立，因為紀錄沒有記門檻。")
ids = p.slides._sldIdLst; e = list(ids)[-1]; ids.remove(e); ids.insert(74, e)
out = D + "Cindy_Thesis_v1.33.pptx"; assert not os.path.exists(out); p.save(out); print(out)
