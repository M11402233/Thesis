"""v1.39 → v1.40（2026-12-13）：簡報之貢獻定位對齊期刊稿（OJCOMS draft v1：From Detection to Decision…）。原檔不改。
使用者：簡報與期刊稿只差在「針不針對貢獻」，核心貢獻相同；簡報之 C-ZT 主軸保留。
- 第 15 頁：RQ1–RQ4（Catch／Decide／Admit／Adapt）→ Q1–Q3（Detect／Combine／Cost），3 張卡片重排
- 第 16 頁：C1–C4 → 期刊稿四項貢獻（評估流程；欄位參照驗證；防禦組合；固定與學習型攻擊者下之成本）；卡片圖示依內容對調
- 第 73 頁：「For Discussion」（主軸未定）→「Main Claim and Limits」（期刊稿已定之立場）
- 第 71、72 頁：狀態列更新（E30 v2 完成、E38 完成、final seeds 收集中）；移除「主軸決定前不做新實驗」
- 第 2 頁議程第 5 項；第 48 頁（整頁 pending 之設計表）隱藏；RQ3 → Q3 之稱呼（第 25、29、37、40、43、52、61、62 頁）
數字全部取自期刊稿 main.tex（number_check_20261211.md 已逐項對來源）。第 15、16 頁之卡片文字為新寫。"""
import copy
import os
from pptx import Presentation

D = os.path.expanduser("~/Downloads/")
SRC, DST = D + "Cindy_Thesis_v1.39.pptx", D + "Cindy_Thesis_v1.40.pptx"
assert not os.path.exists(DST), "拒絕覆寫 " + DST
p = Presentation(SRC)
S = lambda i: p.slides[i - 1]
E = 9144


# ---------------------------------------------------------------- helpers
def paras(s):
    def walk(shapes):
        for x in shapes:
            if x.shape_type == 6:
                yield from walk(x.shapes); continue
            if x.has_text_frame:
                yield from x.text_frame.paragraphs
            if getattr(x, "has_table", False) and x.has_table:
                for r in x.table.rows:
                    for c in r.cells:
                        yield from c.text_frame.paragraphs
    yield from walk(s.shapes)


def _rep(ps, tag, old, new):
    hit = [q for q in ps if old in "".join(r.text for r in q.runs)]
    assert len(hit) == 1, (tag, old, len(hit))
    q = hit[0]
    r = [r for r in q.runs if old in r.text]
    if r:
        r[0].text = r[0].text.replace(old, new)
        return
    txt = "".join(r.text for r in q.runs).replace(old, new)
    for r in q.runs[1:]:
        r._r.getparent().remove(r._r)
    q.runs[0].text = txt


rep = lambda i, old, new: _rep(list(paras(S(i))), i, old, new)
note = lambda i, old, new: _rep(list(S(i).notes_slide.notes_text_frame.paragraphs), f"note {i}", old, new)


def set_para(q, txt):
    for r in q.runs[1:]:
        r._r.getparent().remove(r._r)
    q.runs[0].text = txt


def shape(s, sid):
    m = [x for x in s.shapes if x.shape_id == sid]
    assert len(m) == 1, sid
    return m[0]


def set_text(s, sid, txt, size=None):
    sh = shape(s, sid)
    ps = sh.text_frame.paragraphs
    for q in ps[1:]:
        q._p.getparent().remove(q._p)
    set_para(ps[0], txt)
    if size:
        ps[0].runs[0].font.size = size


def set_notes(i, texts):
    tf = S(i).notes_slide.notes_text_frame
    ps = tf.paragraphs
    for q in ps[1:]:
        q._p.getparent().remove(q._p)
    base = copy.deepcopy(ps[0]._p)
    set_para(ps[0], texts[0])
    last = ps[0]._p
    for t in texts[1:]:
        n = copy.deepcopy(base)
        last.addnext(n)
        last = n
    for q in tf.paragraphs[1:]:
        set_para(q, "")
    for q, t in zip(tf.paragraphs, texts):
        set_para(q, t)


def shift(s, ids, dx):
    for sid in ids:
        sh = shape(s, sid)
        sh.left = sh.left + int(dx * E)


def rng(a, b):
    return list(range(a, b + 1))


# ---------------------------------------------------------------- 第 15 頁：研究問題
s = S(15)
set_text(s, 23036, "Follow one report: how to detect falsification, how to combine defenses, what each decision costs")
# 刪除第 4 張卡片（RQ4）與其圖示
for sid in rng(23056, 23061) + rng(23084, 23094):
    el = shape(s, sid)._element
    el.getparent().remove(el)
W3 = 390
c1 = rng(23038, 23043) + rng(23062, 23068)
c2 = rng(23044, 23049) + rng(23069, 23078)
c3 = rng(23050, 23055) + rng(23079, 23083)
shift(s, c2, 471.5 - 367)
shift(s, c3, 883 - 674)
for card, acc, txt, pill in ((23038, 23039, None, 23041), (23044, 23045, None, 23047), (23050, 23051, None, 23053)):
    shape(s, card).width = W3 * E
    shift(s, [pill], 97)
for body in (23042, 23048, 23054, 23043, 23049, 23055):
    shape(s, body).width = shape(s, body).width + 97 * E
for sid, t in ((23040, "Q1"), (23046, "Q2"), (23052, "Q3"), (23041, "Detect"), (23047, "Combine"), (23053, "Cost")):
    set_text(s, sid, t)
set_text(s, 23042, "Which evidence detects in-range KPM falsification — and what does each reference fail to see?")
set_text(s, 23048, "How can rule-based, statistical and learned defenses be combined so that none masks or loosens another?")
set_text(s, 23054, "What does each admission decision cost — in wrong steering and in normal reports excluded — against fixed and learning attackers?")
for sid, t in ((23043, "false alarms and detection on clean and attacked data; identity, peer and handover checks; blind spots"),
               (23049, "severity order, localization, rule shield; external detectors placed inside the pipeline"),
               (23055, "lure rate, regret, excluded normal reports, PRB share; static, updated and learned defenses; external detectors")):
    q = shape(s, sid).text_frame.paragraphs[0]
    assert len(q.runs) == 2
    q.runs[1].text = t
set_text(s, 23095, "Q1 → Q2 → Q3 follow one report from detection to decision  ·  the four-xApp pipeline (C-ZT) is the instrument  ·  token check: unit-tested only (OAuth integration planned on OAI)")
set_notes(15, [
    "【English】",
    "Three research questions, and they follow one report from detection to the steering decision.",
    "Q1, detect: which evidence detects in-range KPM falsification, and what does each reference fail to see? The identity, peer and handover checks answer this, including their blind spots.",
    "Q2, combine: how can rule-based, statistical and learned defenses be combined so that none masks or loosens another? That is the severity order, localization and the rule shield, and also where external detectors are placed inside the pipeline.",
    "Q3, cost: what does each admission decision cost, in wrong steering and in normal reports excluded, against fixed and against learning attackers? The learning attacker is therefore part of Q3, not a separate topic.",
    "The four-xApp pipeline, which I call C-ZT, is the instrument that lets me ask all three on the same windows. The token check is unit-tested only; I plan to integrate it on OAI.",
    "【中文】",
    "三個研究問題，沿著同一份報告從偵測走到 steering 決策。",
    "Q1 偵測：哪些證據抓得到範圍內的 KPM 偽造，各種參照又看不到什麼？人數／身分、鄰居、移動三種檢查回答這題，包含它們的盲點。",
    "Q2 組合：規則式、統計式、學習式的防禦怎麼組合，才不會彼此遮蔽或放寬？答案是嚴重度序、定位和規則護盾，也包括把外部偵測器放進管線裡。",
    "Q3 成本：每個准入決策的代價是什麼——導引錯誤和被排除的正常報告——面對固定攻擊者與學習型攻擊者時各是多少？所以學習型攻擊者屬於 Q3，不是另一個題目。",
    "四個 xApp 的管線，我稱為 C-ZT，是讓三個問題都能在同一批窗上回答的工具。token 檢查只做過單元測試，預計在 OAI 上整合。",
])

# ---------------------------------------------------------------- 第 16 頁：貢獻
s = S(16)
# 圖示對調：卡 1 ← 卡 2 圖示；卡 2 ← 卡 1；卡 3 ← 卡 4；卡 4 ← 卡 3
a1, a2, a3, a4 = rng(23095, 23101), rng(23102, 23110), rng(23111, 23116), rng(23117, 23123)
shift(s, a2, -307); shift(s, a1, +307); shift(s, a4, -307); shift(s, a3, +307)
B = 11 * 12700
for tag, ttl, body, pill, ids in (
    ("→ Q1–3", "Detection-to-decision process",
     "Follow each report from verification through four trust states and per-window admission to the steering decision, and measure every defense — external detectors included — on the same windows.",
     "the instrument: C-ZT pipeline", (23070, 23071, 23072, 23073)),
    ("→ Q1", "Field-referenced verification",
     "UE identities vs the core's connected-UE list, same-second peers, handover events. Identity check flagged every tested list attack with no violation in 2,400 clean windows; blind spots stated.",
     "dev. + held-out · blind spots stated", (23077, 23078, 23079, 23080)),
    ("→ Q2", "Defense composition",
     "Severity order, localization, rule shield. A field-wide veto becomes a per-node decision: 0.11 % of other nodes' normal reports excluded (records ≤ 1 window late). Shield: 0 counterexamples in 333,847,917 checks.",
     "held-out · one-window premise", (23084, 23085, 23086, 23087)),
    ("→ Q3", "Cost under adaptive attackers",
     "Lure rate, regret and excluded reports against fixed and learning attackers. Co-training: lure 20.5 → 12.4–12.9 %; clean-cost limits met on 0/8 (learned) and 4/8 (rule) seeds; no learned advantage.",
     "held-out · final seeds pending", (23091, 23092, 23093, 23094)),
):
    set_text(s, ids[0], tag)
    set_text(s, ids[1], ttl)
    set_text(s, ids[2], body, B)
    set_text(s, ids[3], pill)
set_text(s, 23124, "The pipeline is the instrument; the contribution is what following reports from detection to decision reveals. Negative results are reported as such.")
set_notes(16, [
    "【English】",
    "Four contributions, the same four as in the paper, each with an honest validation level.",
    "One: a detection-to-decision evaluation process. I follow each report through verification, four trust states and per-window admission to the steering decision, and I measure every defense, external detectors included, on the same windows, with the seed as the statistical unit.",
    "Two, for Q1: field-referenced verification. The identity check flagged every tested list attack with no violation in 2,400 clean windows, and the peer check caught upward drift that a node's own history absorbs. Downward delay and re-listing a served UE are the stated blind spots.",
    "Three, for Q2: defense composition. A severity order, localization, and a rule shield. Localization turns a field-wide veto into a per-node decision with 0.11 percent of other nodes' normal reports excluded, given trusted records at most one window late.",
    "Four, for Q3: cost under adaptive attackers. Co-training with reinforcement-learning attackers lowered the held-out lure rate from 20.5 to 12.4–12.9 percent, but neither updated defense met both clean-cost limits on all seeds, and the learned policy showed no advantage over the updated rule. These numbers are on the held-out seeds I have read; the final seeds are still being collected.",
    "PSRO, attacker–defender reinforcement learning and a false-alarm cost are not new; the contribution is what the end-to-end accounting shows.",
    "【中文】",
    "四項貢獻，和期刊稿是同一組，各自標明驗證程度。",
    "一：偵測到決策的評估流程。每一份報告從驗證、四種信任狀態、逐窗准入，一路追到 steering 決策；所有防禦，包括外部偵測器，都在同一批窗上量，以 seed 為統計單位。",
    "二，對應 Q1：以欄位參照驗證。身分檢查抓到所有測試過的名單攻擊，2,400 個乾淨窗沒有違反；peer 檢查抓到節點自己歷史會吸收的向上漂移。向下延遲和重列已服務過的 UE 是明講的盲點。",
    "三，對應 Q2：防禦組合。嚴重度序、定位、規則護盾。定位把全場否決變成逐節點決策，在可信紀錄最多晚一窗的前提下，只排除其他節點 0.11% 的正常報告。",
    "四，對應 Q3：面對適應性攻擊者的成本。和強化學習攻擊者共同訓練，held-out 誘導率從 20.5% 降到 12.4–12.9%，但兩種更新後的防禦都沒有在全部 seed 滿足乾淨成本上限，學習式也沒有勝過更新後的規則。這些是我已讀過的 held-out seed 上的數字，最終 seed 還在收集。",
    "PSRO、攻防雙方用強化學習、含誤報成本的 reward，本身都不是新的；貢獻在於端到端的帳讓人看到什麼。",
])

# ---------------------------------------------------------------- 第 73 頁：主軸與限制
s = S(73)
rep(73, "For Discussion", "Main Claim and Limits")
tbl = [sh for sh in s.shapes if getattr(sh, "has_table", False) and sh.has_table][0].table
rows = [
    ("Question", "Position (as in the paper)"),
    ("Main claim", "Neither the most secure detector nor a framework to adopt: the pipeline is the instrument; the contribution is what following reports from detection to decision reveals"),
    ("Role of DRL", "Attacker generator and co-training partner: held-out lure 20.5 → 12.4–12.9 %, but no advantage over the updated rule; part of the drop is the attacker backing off"),
    ("Headline metric", "Lure rate, regret, excluded normal reports and PRB share on the same windows; clean-cost limits decide acceptability (learned 0/8, rule 4/8 seeds)"),
    ("External baselines", "Done: X-L, X-A, X-R re-implemented from the papers' descriptions (no public code) and run in the same pipeline"),
    ("Gaps", "Stated as limits: event timing unmeasured, re-listed UEs, downward delay; E43 (density) and E44 (recovery) done, E45 (collusion) running"),
]
cols = len(tbl.columns)
assert cols == 3, cols
hdr, body_rows = rows[0], rows[1:]
cells = [[c for c in r.cells] for r in tbl.rows]
set_para(cells[0][1].text_frame.paragraphs[0], hdr[0])
set_para(cells[0][2].text_frame.paragraphs[0], hdr[1])
for k, (a, b) in enumerate(body_rows, start=1):
    set_para(cells[k][1].text_frame.paragraphs[0], a)
    set_para(cells[k][2].text_frame.paragraphs[0], b)
rep(73, "Development and new-seed results as on pp. 55–70; nothing here is a confirmatory claim yet.",
    "Development and held-out results as on pp. 55–70; seeds 4216–4223 will confirm only the claims frozen before they are read.")
set_notes(73, [
    "【English】",
    "This page states the main claim and what I treat as limits; it replaces the open questions I had before.",
    "The main claim is not that this is the most secure detector, and not that the framework should be adopted as it is. The pipeline is the instrument; the contribution is what following reports from detection to decision reveals.",
    "Reinforcement learning is useful as the attacker generator and as a co-training partner. It lowered the held-out lure rate, but showed no advantage over the updated rule, and part of the drop comes from the attacker backing off.",
    "I report lure rate, regret, excluded normal reports and PRB share on the same windows, and the clean-cost limits decide whether a defense is acceptable. The external baselines are done. What is not covered is stated as a limit: event timing, re-listed UEs, downward delay; density and recovery are measured, collusion is running.",
    "【中文】",
    "這頁寫主軸，以及我當作限制的部分；取代之前列的未決問題。",
    "主軸不是「這是最安全的偵測器」，也不是「框架應該照樣採用」。管線是工具；貢獻是沿著報告從偵測追到決策所看到的東西。",
    "強化學習的用處是當攻擊者產生器與共同訓練的對手。它降低了 held-out 誘導率，但沒有勝過更新後的規則，而且降幅有一部分是攻擊者收手。",
    "我在同一批窗上報誘導率、regret、被排除的正常報告和 PRB 能見度，以乾淨成本上限決定防禦能不能接受。外部基線已完成。沒涵蓋的部分明寫成限制：事件時序、重列的 UE、向下延遲；密度與恢復已量測，共謀還在跑。",
])

# ---------------------------------------------------------------- 第 71、72 頁：狀態
rep(71, "Where the Work Stands (Dec 10)", "Where the Work Stands (Dec 13)")
rep(71, "Decisions (RQ3, E34)", "Decisions (Q3, E34)")
rep(71, "E38 running · E30 v2 queued", "E30 v2 done (18/18) · E38 done")
rep(72, "after the meeting", "after seeds 4216–4223")
rep(72, "running · write-up pending", "done (exploratory) · reported in the paper")
rep(72, "Chapter 1 contributions (after the main claim); Chapter 6; figures; Word file",
    "Journal draft v1 written; thesis Chapter 1 follows the same contributions; Chapter 6; figures")
rep(72, "No new experiments beyond E30 v2 and E38 until the main claim is decided.",
    "Main claim decided (p. 73). Since Dec 10: E39–E42 done (external detectors, deployment order, anchor-free check); E43–E45 (density, recovery, collusion) in progress.")
rep(72, "before data arrive (~Dec 12–13)", "after seeds 4216–4223 arrive (~Dec 17)")

# ---------------------------------------------------------------- 第 2 頁：議程
rep(2, "Plan · Decisions", "Claim · Next Steps")
rep(2, "One joint paper, decisions made and open", "Main claim, contributions, what remains")
note(2, "Fourth, the analysis of the rule-based baseline on one 30-UE dataset. Finally, the plan — one joint paper — with the decisions made and what is still open.",
     "Fourth, the analysis on one 50-UE dataset with handovers. Finally, the main claim and contributions, and what remains.")
note(2, "第四部分是規則版基線在同一組 30 UE 資料上的分析。最後是計畫：合併成一篇論文，以及已決定和還沒決定的事。",
     "第四部分是在同一組 50 UE、含換手的資料上的分析。最後是主軸與貢獻，以及還剩下的事。")

# ---------------------------------------------------------------- 第 48 頁：整頁 pending 之設計表 → 隱藏（結果在第 61–70 頁）
S(48)._element.set("show", "0")

# ---------------------------------------------------------------- RQ → Q 之稱呼
note(25, "The four xApps and RQ1 to RQ3 together cover this whole use case.", "The four xApps and Q1 to Q3 together cover this whole use case.")
note(25, "四個 xApp 和 RQ1 到 RQ3，涵蓋了這整個使用情境。", "四個 xApp 和 Q1 到 Q3，涵蓋了這整個使用情境。")
note(29, "It answers RQ3.", "It answers Q3.")
note(29, "它回答 RQ3。", "它回答 Q3。")
rep(37, "(RQ3: development results on D-50PH, offline)", "(Q3: development results on D-50PH, offline)")
note(37, "— RQ3, still pending on D-50PH.", "— Q3; the development results on D-50PH are on pp. 61–67.")
note(37, "也就是 RQ3，D-50PH 上尚未做。", "也就是 Q3；D-50PH 上的開發結果在第 61–67 頁。")
rep(40, "C3 on D-50PH", "Same-condition comparison on D-50PH")
note(43, "RQ4 寫成「對適應性延遲竄改之穩健性」。", "Q3 之學習型攻擊者部分寫成「對適應性延遲竄改之穩健性」。")
rep(52, "RQ3 (E34)", "Q3 (E34)")
note(52, "admission, mobility, fusion, admission, RQ3 and the game", "admission, mobility, fusion, admission, Q3 and the game") if False else None
for _old, _new in (("population, mobility, fusion, admission, RQ3 and the game", "population, mobility, fusion, admission, Q3 and the game"),
                   ("admission, RQ3 and the game are now done", "admission, Q3 and the game are now done"),
                   ("人數、移動、融合、准入、RQ3 和賽局", "人數、移動、融合、准入、Q3 和賽局"),
                   ("准入、RQ3 和賽局尚待完成", "准入、Q3 和賽局尚待完成")):
    _hit = [q for q in S(52).notes_slide.notes_text_frame.paragraphs if _old in "".join(r.text for r in q.runs)]
    assert _hit, _old
    for _q in _hit:
        _rep([_q], "note 52", _old, _new)
rep(52, "population, mobility, fusion, admission, RQ3 and the game", "population, mobility, fusion, admission, Q3 and the game") if False else None
rep(61, "RQ3: The Rule Barely Lowers the Lure Rate", "Q3: The Rule Barely Lowers the Lure Rate")
rep(62, "match the RQ3 replay", "match the Q3 replay")
rep(62, "counted after the RQ3 result", "counted after the Q3 result")

# ---------------------------------------------------------------- 檢查
import re
bad = []
for i, sl in enumerate(p.slides, 1):
    if sl._element.get("show") == "0":
        continue
    ts = ["".join(r.text for r in q.runs) for q in paras(sl)]
    if sl.has_notes_slide:
        ts += ["".join(r.text for r in q.runs) for q in sl.notes_slide.notes_text_frame.paragraphs]
    for t in ts:
        if re.search(r"\bRQ\s?\d|pending\b|待定", t):
            bad.append((i, t[:100]))
print("可見頁殘留（RQ／pending）：")
for b in bad:
    print("  ", b)
p.save(DST)
print("wrote", DST)
