"""v1.29 → v1.30（2026-12-08）：修過時內容（第 14、17、43、44、45、50、51、52、64、68、69 頁；服務時間改 D-50PH、新 seed 已讀、E33 已完成、
不檢查之誘導率改 50.4 % 與 RQ3 頁一致、第 64 頁註明分母），並於第 66 頁後加「攻擊者能力範圍」一頁。原檔不改。
數字：data/results/phase2/m2_d50ph/M2_d50ph.json、e33s2_capability/capability_report.json、d50ph_RQ3_v3/RQ3_common.json（圖 scripts/deck/figs_v130.py）。"""
import copy, os
from pptx import Presentation
from pptx.util import Pt
from PIL import Image
D = os.path.expanduser("~/Downloads/"); p = Presentation(D + "Cindy_Thesis_v1.29.pptx"); base = p.slides[56]
S = lambda i: p.slides[i - 1]
def paras(s):
    for x in s.shapes:
        if x.has_text_frame:
            yield from x.text_frame.paragraphs
        if x.has_table:
            for r in x.table.rows:
                for c in r.cells:
                    yield from c.text_frame.paragraphs
def rep(i, old, new):
    """第 i 頁：old 須恰在一個 run 內出現一次（保留該 run 之格式）"""
    hit = [r for q in paras(S(i)) for r in q.runs if old in r.text]
    assert len(hit) == 1, (i, old, len(hit))
    assert hit[0].text.count(old) == 1, (i, old)
    hit[0].text = hit[0].text.replace(old, new)
def cell(i, old, new):
    """整個 run 等於 old 才換（表格短字，如 running／pending）；第 i 頁須恰有一個"""
    hit = [r for q in paras(S(i)) for r in q.runs if r.text == old]
    assert len(hit) == 1, (i, old, len(hit)); hit[0].text = new
def cells_after(i, key, vals):
    """表格中 key 所在列之後續各格依序改寫（key 為該列第一格之全文）"""
    for x in S(i).shapes:
        if x.has_table:
            for r in x.table.rows:
                c = list(r.cells)
                if c[0].text_frame.text == key:
                    for k, v in enumerate(vals, 1):
                        q = c[k].text_frame.paragraphs[0]; q.runs[0].text = v
                        for rr in q.runs[1:]: rr._r.getparent().remove(rr._r)
                        for xx in c[k].text_frame.paragraphs[1:]: xx._p.getparent().remove(xx._p)
                    return
    raise AssertionError((i, key))
def note_rep(i, pairs):
    tf = S(i).notes_slide.notes_text_frame; t = tf.text
    for o, n in pairs:
        assert t.count(o) == 1, (i, o); t = t.replace(o, n)
    tf.text = t

# 14 設計要求 R4
rep(14, "replay P99 1.16–1.42 ms (30-UE runs; D-50PH pending)", "replay P99 ≤ 19 ms (D-50PH)")
cell(14, "≤ 1.42 ms (30 UE)", "P99 ≤ 19 ms (D-50PH)")
note_rep(14, [("in replay on the 30-UE runs, the P99 per window was 1.16 to 1.42 milliseconds for P1 to P3, at most about 0.14 percent of the window; the D-50PH measurement is pending.",
               "in offline replay on D-50PH the P99 per window is 6.9 to 7.2 milliseconds for verification and admission, and 18.7 to 18.9 milliseconds with the learned detector added — about 2 percent of the window. That is above the 10-millisecond figure often quoted for the near-RT loop; we decide once per second, so we do not claim that bound."),
              ("30 UE 回放時 P1 到 P3 每窗的 P99 是 1.16 到 1.42 毫秒，最多約占一秒的 0.14%；D-50PH 尚未量測。",
               "D-50PH 離線回放時，驗證加准入每窗 P99 是 6.9 到 7.2 毫秒，加上學習型偵測端是 18.7 到 18.9 毫秒，約占一秒的 2%。這高於近即時迴圈常引用的 10 毫秒；我們每秒判一次，不宣稱達到 10 毫秒。")])
# 17 狀態頁
cell(17, "E30 pilots, E31–E33 stage 1 done (dev.); stage 2 passed all checks, formal run started Dec 3", "E30 pilots, E31–E33 done (dev.); E33 stage 2 also on new seeds 4208–4215 and 12 UEs")
cell(17, "running", "done")
cell(17, "verification and DRL measured separately, then summed", "D-50PH replay, one core: P99 6.9–7.2 ms verification; 18.7–18.9 ms with the learned detector (resource-evaluation xApp not measured)")
cell(17, "seeds 4208–4215 being collected; read only after the methods are frozen", "seeds 4208–4215 read once for E33 stage 2; E32 rule baseline on them not run")
pend = [r for q in paras(S(17)) for r in q.runs if r.text == "pending"]; assert len(pend) == 2
pend[0].text, pend[1].text = "done · offline", "done · E33"
cell(17, "dev. = development seeds 4200–4207 · pending = not yet run on D-50PH · service time: measured on 30-UE runs, D-50PH pending",
     "dev. = development seeds 4200–4207 · service time = offline computation only (no transport, decoding or RIC load)")
# 43 學習攻擊者
cell(43, "50.8 %", "50.4 %")
rep(43, "(seed range 46–56 %; D-50PH dev., offline). Learned attacker: running",
    "(seeds 46–56 %; D-50PH dev., common windows, offline). Learned attacker vs D0: 22.2 % — its multiplier is bounded (p. 67)")
note_rep(43, [("How often that lure wins without verification is still to be measured on D-50PH; the earlier 30-UE number is withdrawn.",
               "Without verification, a scripted drift of 1 percent per second lures 50.4 percent of windows on D-50PH. The learned attacker reaches 22.2 percent against the rule D0: lower, because its multiplier is bounded to 0.5–1.5; within the same bounds it beats every scripted attack (page 67)."),
              ("沒有驗證時誘導成功的比例，D-50PH 上還沒有量；30 UE 的舊數字已撤回。",
               "沒有驗證時，每秒 1% 的腳本漂移在 D-50PH 上誘導 50.4% 的窗。學習攻擊者對規則 D0 是 22.2%，比較低是因為它的倍率限制在 0.5 到 1.5；在同一範圍內它勝過所有腳本攻擊（第 67 頁）。")])
# 44 三階段
cell(44, "Stage 3: pending (the earlier 30-UE runs are archived)", "Stage 3: 12-UE transfer done (E33, descriptive); users on / off pending")
note_rep(44, [("This stage is pending; the earlier 30-UE runs are archived.", "The 12-UE transfer is done (E33 stage 2, descriptive only); runs with users switching on and off are pending. The earlier 30-UE runs are archived."),
              ("這一階段尚未開始，先前的 30 UE 模擬已封存。", "12 UE 的轉移已完成（E33 第二階段，只作描述）；使用者開關的模擬尚未開始。先前的 30 UE 模擬已封存。")])
# 45 PSRO
rep(45, "— group 1 running", "— E30 paused; E33 used six rounds")
note_rep(45, [("The first formal group on D-50PH is running.", "The first formal E30 group ended degenerate and the queue is paused; the adaptive test, E33 stage 2, used six rounds.")])
# 50 環境
cell(50, "PSRO — F / T / TL groups; group 1 (TL) running", "PSRO — E30 queue paused; E33 stage 2 done")
note_rep(50, [("The first formal group, TL, is running.", "The first formal group, TL, ended degenerate; the E30 queue is paused, and the adaptive test E33 ran on this machine.")])
# 51 資料集
cell(51, "8 (+4 held back)", "8 (+8 new seeds)")
rep(51, "seeds 4208–4211 are collected only after the design is frozen, for one final check", "seeds 4208–4215 were collected after the design was frozen and read once (E33 stage 2)")
note_rep(51, [("Four more seeds of D-50PH are collected only after the design is frozen, for one final check.", "Eight more seeds of D-50PH, 4208 to 4215, were collected after the design was frozen and read once in the adaptive test."),
              ("D-50PH 另外 4 個 seed 要等設計凍結後才收，只做一次最終確認。", "D-50PH 另外 8 個 seed（4208–4215）在設計凍結後才收，已在適應性測試中讀取一次。")])
# 52 量測修正
rep(52, "admission, RQ3 and the game", "admission, RQ3 (E34) and the game (E33)")
cell(52, " — pending", " — done on development seeds")
note_rep(52, [("admission, RQ3 and the game are pending.", "admission, RQ3 and the game are now done on development seeds (later pages).")])
# 64 E34：分母
rep(64, "medians include seeds over the clean limits.", "medians include seeds over the clean limits; lure rate here counts all evaluation windows, so no check gives 43.5 % instead of 50.4 % on decision windows (RQ3 page).")
# 68 後續步驟
cells_after(68, "4 · Adaptive test", ["own exploiter per defense, cross-play, fixed search budget", "done · dev., new seeds, 12 UE"])
cells_after(68, "5 · New seeds", ["4208–4215, frozen methods, read once", "done for E33 · E32 baseline not run"])
note_rep(68, [("Nothing here is a result yet; approval is needed before each run.", "Items 1, 4 and 5 are done; items 2 and 3 wait for approval."),
              ("這頁都還不是結果，每一步執行前要先確認。", "第 1、4、5 項已完成；第 2、3 項等確認後才跑。")])
# 69 待辦
cells_after(69, "Dec 3 – 8", ["E33 stage 2, new seeds 4208–4215, 12-UE transfer, reward sensitivity, service time on D-50PH, attacker-bounds check", "done"])
cells_after(69, "no date yet", ["S1–S5 check, OAI interface, Chapter 6, Word file", "not started"])

# 新頁：攻擊者能力範圍（放在第 66 頁之後）
def one(tf, t):
    q = tf.paragraphs[0]; q.runs[0].text = t
    for r in q.runs[1:]: r._r.getparent().remove(r._r)
    for x in tf.paragraphs[1:]: x._p.getparent().remove(x._p)
    return q.runs[0]
s = p.slides.add_slide(base.slide_layout)
for ph in list(s.placeholders): ph._element.getparent().remove(ph._element)
for sh in base.shapes:
    if sh.shape_type != 13: s.shapes._spTree.append(copy.deepcopy(sh._element))
by = {x.shape_id: x for x in s.shapes}
one(by[3].text_frame, "DRL vs Scripted Attacks Within the Same Bounds")
r = one(by[3031].text_frame, "Result: within the same bounds (multiplier 0.5–1.5, change ≤ 0.05 per window) the DRL exploiter lures more than every scripted attack on 8/8 seeds against D0, L and R (D0: 22.2 vs 18.4 %). Unbounded scripted drift (down to ×0.05) still lures 50.7 % against D0, but only 5.2 % against R. Condition: dev. seeds, scripted attacks replayed under DRL's limits, decision-opportunity windows. Limit: post-hoc analysis; not the strongest possible attack.")
r.font.bold = False; r.font.size = Pt(14)
s.notes_slide.notes_text_frame.text = ("【English】\nWhy is the learned attacker weaker than the scripted drift against D0? Because it is allowed less: its multiplier stays between 0.5 and 1.5 and changes at most 0.05 per window, while the scripted drift goes down to 0.05. Replaying the scripted attacks under the same limits, the learned exploiter beats every one of them on all eight seeds, against all three defenders. Without the limits, the big drift still wins against D0, but it is easy to catch once the defender updates: against the rules it lures only 5 percent. An exploiter without the detection penalty gives the same result against D0, so the penalty is not the reason. This is a post-hoc analysis on development seeds."
    "\n\n【中文】\n為什麼對 D0 時學習攻擊者比腳本漂移弱？因為它被允許改的幅度比較小：倍率限制在 0.5 到 1.5、每窗最多變 0.05，腳本漂移可以降到 0.05。把腳本攻擊限制在同一範圍重放後，學習攻擊者在 8 個 seed、三種防禦下都勝過每一種腳本。不限範圍時，大幅漂移對 D0 仍然最強，但防禦更新後很容易被抓到，對規則版只剩 5%。不計偵測懲罰的版本對 D0 結果相同，所以原因不是懲罰。這是事後分析，只用開發 seed。")
fig = "data/results/phase2/deck_figs_v130/s3_attacker_bounds.png"; H = 3300000
w, h = Image.open(fig).size; W = int(H * w / h)
if W > 11091672: W = 11091672; H = int(W * h / w)
s.shapes.add_picture(fig, (p.slide_width - W) // 2, 1325880, W, H)
ids = p.slides._sldIdLst; e = list(ids)[-1]; ids.remove(e); ids.insert(66, e)
out = D + "Cindy_Thesis_v1.30.pptx"; assert not os.path.exists(out); p.save(out); print(out)
for i in (14, 17, 43, 51, 64, 66, 67, 68, 69, 70, 71): print(i, [x.text_frame.text[:60] for x in p.slides[i - 1].shapes if x.has_text_frame][:3])
