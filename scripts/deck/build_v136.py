"""v1.35 → v1.36（2026-12-10）：一致性修正、第 68 頁加圖、進度頁整併、新增討論頁。原檔不改。
1. 與程式或其他頁不一致之文字（逐處見 FIX 清單；C_i 改為比 UE 身分集合、token 不在重放與賽局內、E19 → E30／E33 等）。
2. 第 68 頁（E34 漂移）加逐 seed 圖：scripts/deck/figs_v136.py。
3. 刪第 17 頁與第 72–76 頁之進度內容，於第 71 頁後改為兩頁（現況、待辦）＋一頁討論。
頁碼引用依刪頁後之編號更新。數字來源：各結果文件（見頁內 Condition）。"""
import copy, os
from pptx import Presentation
from PIL import Image

D = os.path.expanduser("~/Downloads/")
p = Presentation(D + "Cindy_Thesis_v1.35.pptx")
S = lambda i: p.slides[i - 1]
F = os.path.expanduser("~/oran-zt-kpm-verification/data/results/phase2/deck_figs_v136/")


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
    assert len(hit) == 1, (i, old, len(hit))
    hit[0].text = hit[0].text.replace(old, new)


def rep_para(i, old, new):
    """跨 run 之替換：整段併入第一個 run（沿用其格式）"""
    hit = [q for q in paras(S(i)) if old in "".join(r.text for r in q.runs)]
    assert len(hit) == 1, (i, old, len(hit))
    q = hit[0]; txt = "".join(r.text for r in q.runs).replace(old, new)
    for r in q.runs[1:]:
        r._r.getparent().remove(r._r)
    q.runs[0].text = txt


def setc(c, txt):
    ps = c.text_frame.paragraphs
    for q in ps[1:]:
        q._p.getparent().remove(q._p)
    rs = ps[0].runs
    for r in rs[1:]:
        r._r.getparent().remove(r._r)
    rs[0].text = txt


# ------------------------------------------------------------------ 1. 一致性修正（舊頁碼）
rep_para(8, "Without verification, the attacker’s cell is chosen in [pending] of opportunities — to be measured on D-50PH",
    "Without verification, the attacker’s cell is chosen in 50.4 % of opportunities (drift 1 %/s, D-50PH dev.)")
rep(15, "RQ4: the same pipeline under a learning attacker (Part 3-D) — results pending", "RQ4: the same pipeline under a learning attacker (Part 3-D) — dev. and new-seed results in Analysis")
rep(16, "D0 done · dev.; others pending", "D0 and simple rules done · dev. (E34)")
rep(16, "dev. runs done · adaptive test pending", "adaptive test done · no RL advantage found")
rep(30, "a learned policy moves thresholds within bounds (planned)", "a learned policy moves thresholds within bounds (tested offline)")
rep_para(30, "Prototype: trace replay, no live E2 yet", "Prototype: trace replay; real OAI E2 reports read offline (interface check only)")
rep(31, "P3: Zero-Trust Authorization Before Any Check", "Zero-Trust Authorization Before Any Check")
# C_i：程式（verify_ci_ref, mode=set）比 UE 身分集合與錨點名單，不是比人數
rep(32, "Check 1 · Population C_i: Does the Head Count Add Up?", "Check 1 · Population C_i: Do the UE IDs Match?")
rep_para(32, "registered UE population N_known (read-only trust anchor)", "the LTE anchor's UE list (read-only trust anchor)")
rep_para(32, "union of all cells' UE IDs (anchor lists anchor-only UEs); |U| vs N_known", "union U of the mmWave cells' UE IDs vs the anchor list (count only = ablation)")
rep_para(32, "union of reported IDs → |U|", "union of reported IDs → U")
rep_para(32, "compare |U| with N_known", "compare U with the anchor list")
rep(32, "swap k real IDs for k fake ones and the count still adds up", "re-listing real UEs the node recently lost is not caught (E35)")
rep(36, "|UE-ID union, all cells + LTE anchor| = N_known ?", "mmWave UE-ID union = anchor list ?")
rep(36, " Phase 2: the anchor list becomes the reference set.", "")
rep(35, "Game (E19)", "Game (E30 / E33)")
rep(38, "revoke request: token revoked ≤ 5 windows later (random), 30-window cooldown", "revoke request (planned): token revoked ≤ 5 windows later, 30-window cooldown")
rep(38, "same (experiment settings)", "same — not in the replay or the game")
rep(38, "; a refused token also leaks the verdict", "; a refused token would also leak the verdict (planned)")
rep(39, "DRL escalates a node that keeps creeping", "DRL may escalate a node that keeps creeping (aim; result p. 63)")
rep(41, "(+0.56 lift)", "(+0.56 over the linear peer check)")
rep(42, "T / TL checkpoints are kept only if clean false rejection on the training seeds ≤ the rule (D0).",
    "T / TL checkpoints are kept only if both clean costs (false rejection, not trusted) on the selection seeds ≤ the rule (D0).")
rep(44, "(p. 67)", "(p. 70)")
rep(44, "+ token", "+ token (planned)")
rep(46, "E30 paused; E33 used six rounds", "E30 redone as v2 (queued); E33 used six rounds")
rep(47, "Must-have: one non-RL learner with the same inputs, labels, actions and limits.", "Must-have: one non-RL learner with the same inputs, labels, actions and limits (done, E37). B2, B3: not yet run on D-50PH.")
rep(48, "Learning (E19)", "Learning (E30 / E33)")
rep(49, "same clean false-rejection rate reported for both.", "same clean false-rejection rate reported for both. Results so far: pp. 61–70; cells below not yet filled.")
rep(51, "Attempted, not completed (§4.0.6)", "OAI reports read offline (interface check, §5.11)")
rep(51, "the FlexRIC attempt; the same stack now runs on B", "the OAI + FlexRIC interface check (O-1–O-4)")
rep(51, "E2SubscriptionSource", "OAISource (offline)")
rep(51, "PSRO — E30 queue paused; E33 stage 2 done", "PSRO — E30 v2 queued; E33 stage 2 done")
rep(57, "(premises: p. 29)", "(premises: p. 28)")
rep(58, "not yet checked on held-back seeds", "new seeds 4208–4215: 25.9 %")

# ------------------------------------------------------------------ 2. 第 68 頁加圖
s68 = S(68)
tb = [x for x in s68.shapes if x.has_table][0]          # 表之數字全在圖中（中位數）與 Result 文字，改以圖取代
tb._element.getparent().remove(tb._element)
img = F + "e34_drift_seeds.png"; w, h = Image.open(img).size
H = 3500000; W = int(H * w / h)
if W > 11091672: W = 11091672; H = int(W * h / w)
s68.shapes.add_picture(img, (p.slide_width - W) // 2, 1325880, W, H)

# ------------------------------------------------------------------ 3. 新進度頁（以第 73 頁之表格版型複製）
base = S(73)


def table_slide(title, rows, foot, notes, widths=None, foot_top=None):
    s = p.slides.add_slide(base.slide_layout)
    for ph in list(s.placeholders):
        ph._element.getparent().remove(ph._element)
    for sh in base.shapes:
        s.shapes._spTree.append(copy.deepcopy(sh._element))
    by = {x.shape_id: x for x in s.shapes}
    t = by[3].text_frame.paragraphs[0]; t.runs[0].text = title
    for r in t.runs[1:]:
        r._r.getparent().remove(r._r)
    T = [x for x in s.shapes if x.has_table][0].table
    trs = list(T.rows)
    while len(T.rows) < len(rows):
        T._tbl.append(copy.deepcopy(trs[-1]._tr))
    while len(T.rows) > len(rows):
        T._tbl.remove(list(T.rows)[-1]._tr)
    for r, v in zip(T.rows, rows):
        for c, x in zip(r.cells, v):
            setc(c, x)
    setc(by[104], foot)
    if widths:
        for col, wd in zip(T.columns, widths):
            col.width = wd
    if foot_top:
        for k, hh in ((102, 620000), (103, 620000), (104, 480000)):
            by[k].top = foot_top + (60000 if k == 104 else 0); by[k].height = hh
    s.notes_slide.notes_text_frame.text = notes
    return s


new = []
new.append(table_slide("Where the Work Stands (Dec 10)", [
    ("Item", "Evidence so far", "Status"),
    ("Data", "D-50PH: 8 dev. seeds; new seeds 4208–4215 read once; 4216–4223 collecting (final check); D-S12: 12 UEs", "done · collecting"),
    ("Checks · fusion", "fusion v2.1 own-history loss 36.2 → 24.5 % (new seeds 25.9 %); a simple rule waiting one window: 0.11 % (E35)", "done"),
    ("Decisions (RQ3, E34)", "D0 barely lowers lures (50.4 → 50.1 %); simple rules and TL⁺ help under strong drift; weak attacks: fewer lures ≠ lower regret", "done · dev."),
    ("Adaptive test (E33)", "new seeds: lure D0 20.5 → L 12.4 %, R 12.9 %; clean limit kept by L 0/8, R 4/8; L's drop = attacker backs off (E36-L)", "done"),
    ("Baselines", "E32 rule vs TL⁺ on new seeds: undecided (3/8 vs 0/8); E37 non-RL: few flags, mostly falls back to D0", "done"),
    ("Safety S1–S5", "S1–S4: 0 counterexamples (veto, missing evidence not exercised); S5 fails: threshold not logged", "done · S5 fix open"),
    ("Time · OAI", "replay P99 6.9–7.2 ms, 18.7–18.9 with learned detector; OAI: 339/339 real reports handled, all abstain (2 DUs, 1 UE)", "done · interface only"),
    ("Token (OAuth)", "logic-layer emulation, unit-tested; not in the replay or the game", "partial"),
    ("E30 v2 · E38", "redone co-evolution run (18 groups, two clean-cost multipliers); wider attacker range (E38)", "E38 running · E30 v2 queued"),
], "dev. = seeds 4200–4207; E31–E37 designed after earlier results. Service time = offline computation only (no transport, decoding or RIC load).",
    "【English】\nThis page replaces the old status pages. Data: development seeds, four new seeds read once, and a final set still being collected. The main messages: v2.1 lowers collateral loss but a simple rule waiting one window does better under the same records; the rule D0 barely protects decisions; learned and simple-rule updates both lower the lure rate, but on new seeds the learned one never kept the clean limit, and its gain comes from the attacker backing off. Safety checks and OAI are done with the limits shown.\n\n【中文】\n這頁取代舊的進度頁。重點：v2.1 降低連帶損失，但同樣紀錄下等一窗的簡單規則更好；規則 D0 幾乎不保護決策；學習版和簡單規則更新都降低誘導，但新 seed 上學習版沒有守住乾淨上限，降幅來自攻擊者收手。安全性質與 OAI 已完成，限制如表。", foot_top=5800000))
new.append(table_slide("Open Items and Next Steps", [
    ("Item", "What remains", "When"),
    ("E30 v2 final check", "evaluation script frozen before seeds 4216–4223 are read; pass = ≥ 6/8 seeds within both caps and more flags than D0", "before data arrive (~Dec 12–13)"),
    ("E38 · decision loss · CIs", "wider attacker range; per-seed differences with CIs; delay regret under adaptive attacks", "running · write-up pending"),
    ("Known gaps", "S5 logging fix; scenarios that trigger S1/S2; re-listed real UEs (claim blind spot); upward-direction loss; event timing unmeasured", "fix or state as limits"),
    ("Writing", "Chapter 1 contributions (after the main claim); Chapter 6; figures; Word file", "after the meeting"),
    ("Not now", "fewer-handover set (pilot only); new attack sets; model ranking", "—"),
], "No new experiments beyond E30 v2 and E38 until the main claim is decided.",
    "【English】\nWhat is left. The E30 v2 final check must have its evaluation script frozen before the new seeds arrive. E38 and the per-seed intervals are running or written up next. Known gaps are either fixed or stated as limits. Writing follows the decision on the main claim.\n\n【中文】\n剩下的事：E30 v2 的最終評估腳本要在新 seed 到之前凍結；E38 與逐 seed 信賴區間在跑或待寫；已知缺口修正或寫成限制；寫作等主軸決定後進行。"))
new.append(table_slide("For Discussion", [
    ("#", "Question", "What the data say"),
    ("1", "Main claim: protect decisions at low clean cost, or detect more?", "results support the first; extra detection by RL over simple rules is not shown"),
    ("2", "How to present the DRL part", "lower average lure, but clean limit kept on 0/8 new seeds; gain = attacker backs off"),
    ("3", "Headline metric: clean-cost limit or average lure rate?", "they disagree for L vs R; the choice changes the ranking"),
    ("4", "Which external baseline to add", "only a supervised LSTM vs scripted attacks so far"),
    ("5", "Fix or state as limits", "S5 logging, claim blind spot, upward-direction loss, unmeasured event timing"),
], "Development and new-seed results as on pp. 55–70; nothing here is a confirmatory claim yet.",
    "【English】\nFive points I would like your view on: the main claim, how to present DRL given the new-seed results, which metric is the headline, which external baseline to add, and which known gaps to fix versus state as limits.\n\n【中文】\n想請老師給意見的五點：主軸、DRL 結果怎麼呈現、主指標用哪個、補哪個外部基線、哪些缺口要修或寫成限制。", widths=[640080, 5029200, 5422392]))

# 移到第 71 頁之後；刪除第 17、72–76 頁
ids = p.slides._sldIdLst
lst = list(ids)
for k, e in enumerate(lst[-3:]):
    ids.remove(e); ids.insert(71 + k, e)
lst = list(ids)
drop = [lst[16]] + lst[74:79]      # 舊第 17 頁、舊第 72–76 頁（新頁插入後位於 75–79）
titles = []
for e in drop:
    rid = e.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id")
    sl = p.part.related_part(rid).slide
    titles.append([x.text_frame.text for x in sl.shapes if x.has_text_frame and x.shape_id == 3][0])
assert titles == ["Validation Status: What Each Claim Rests On", "Where the Work Stands (Dec 9)", "Next Steps: Decision Protection and Availability",
                  "To-Do and Timeline (Dec 9)", "New Checks: Baseline, Non-RL Control, Safety", "What We Have So Far — and What Is Still Open"], titles
for e in drop:
    rid = e.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id")
    ids.remove(e); p.part.drop_rel(rid)

out = D + "Cindy_Thesis_v1.36.pptx"; assert not os.path.exists(out); p.save(out); print(out)
for i in (28, 57, 62, 63, 67, 70, 71, 72, 73, 74):
    print(i, [x.text_frame.text[:60] for x in S(i).shapes if x.has_text_frame and x.shape_id == 3])
