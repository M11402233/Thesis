"""v1.24 → v1.25：只改描述（決策保護與可用性之主線、RQ3／E31–E33 開發結果、後續工作）。數字取自 RQ3_D50PH_results.md §E、E31／E32 report.json、E33 §14。"""
import os
from pptx import Presentation
D = os.path.expanduser("~/Downloads/"); p = Presentation(D + "Cindy_Thesis_v1.24.pptx")
S = lambda n: p.slides[n - 1]
def put(par, t):
    assert par.runs; par.runs[0].text = t
    for r in par.runs[1:]: r._r.getparent().remove(r._r)
def T(n, old, new):
    hit = [q for x in S(n).shapes if x.has_text_frame for q in x.text_frame.paragraphs if "".join(r.text for r in q.runs) == old]
    assert len(hit) == 1, (n, old, len(hit)); put(hit[0], new)
def P(n, sid, i, new):
    put([x for x in S(n).shapes if x.shape_id == sid][0].text_frame.paragraphs[i], new)
def R(n, rows):
    t = [x for x in S(n).shapes if x.has_table][0].table
    assert len(t.rows) == len(rows) + 1, (n, len(t.rows))
    for r, vals in zip(list(t.rows)[1:], rows):
        for c, v in zip(r.cells, vals): put(c.text_frame.paragraphs[0], v)
def N(n, en, zh):
    S(n).notes_slide.notes_text_frame.text = "【English】\n" + en + "\n\n【中文】\n" + zh
T(15, "After untrusted reports are held back, how much usable input is left, and what does each policy cost?", "When does verification protect the decision, and what does it cost in usable input?")
T(16, "Measure what admission costs: how much usable input and PRB visibility remain under each policy, every window.", "Measure whether verification reduces wrong steering, and what it costs in usable input and clean decisions.")
T(16, "D-50PH · pending", "D0 done · dev.; others pending")
T(16, "A learning attacker probes the checks; a DRL policy that moves thresholds within bounds, never relaxing hard vetoes, is trained against it in PSRO rounds.", "A learning attacker probes each defense. Simple rules, one non-RL learner and bounded DRL are compared under the same limits.")
T(16, "D-50PH · PSRO running · pending", "dev. runs done · adaptive test pending")
T(17, "not yet run on D-50PH", "D0: replayed on D-50PH (8 development seeds); rules and TL⁺ in the same replay: pending")
T(17, "D-50PH, fusion v2.1: first PSRO group running since Nov 29 (the 30-UE runs are archived)", "E30 pilot groups and E31–E33 stage 1 done on development seeds; stage 2 checks running")
T(17, "Stage 3 data (more variability)", "New-seed confirmation")
T(17, "held-back seeds 4208–4211, collected after the design freeze", "seeds 4208–4215 being collected; read only after the methods are frozen")
c = [x for x in S(17).shapes if x.has_text_frame and x.text_frame.text in ("pending", "running")]
st = sorted(c, key=lambda x: x.top)
put(st[0].text_frame.paragraphs[0], "D0 done · dev.")
put([x for x in c if x.text_frame.text == "running"][0].text_frame.paragraphs[0], "partial · dev.")
T(46, "Results on D-50PH: pending — the first PSRO group started Nov 29. The earlier 30-UE run did not meet the primary criterion (archived)",
  "Two exploiters: one pays for being caught (stealth cost), one only counts successful lures over all fixed windows; no stronger attack found = not found by this search")
P(46, 26077, 0, "Must-have: one non-RL learner with the same inputs, labels, actions and limits. Q4 oracle: a reference, not a bound")
T(48, "Metrics: detection gain ΔDR (falsified (node, s) judged low-trust or rejected, minus the same (node, s) on clean data) and attacker gain (lured / repelled steering) with regret — attacking less often lowers detections but also lowers harm.",
  "Metrics: lure rate over all fixed windows (no decision = not lured) beside lure rate when decided and decision availability; regret; clean cost. Attack size (fixed-step), drift and clean data are separate charts — no single worth-it threshold.") 
T(60, "Where the Rebuild Stands (Nov 29)", "Where the Work Stands (Dec 3)")
R(60, [
 ["D-50PH data", "50 UEs, handover on: 8 development seeds × 301 s", "done · K4 known deviation accepted"],
 ["Fusion v2.1", "locate list edits; initial attribution at the anchor", "frozen · own-history loss 36.2 → 24.5 %"],
 ["RQ3, rule D0", "same-window replay: step ×0.6 / ×0.8, drift 1 / 2 %/s", "no material drop in lure rate"],
 ["E31 / E32", "TL⁺ vs simple rules, downward drift, development seeds", "both caps and more flags: TL⁺ 5/8, R-down 7/8"],
 ["E33 stage 1", "adapting after an attack changes (four settings)", "rule not slower in 2; undecided in 2"],
 ["E33 stage 2", "adaptive attackers vs L, R, D0 (six rounds)", "checks running · formal run not started"]])
P(60, 104, 0, "Reading: extra information improves detection, and simple rules get it too; an extra benefit of RL is not confirmed yet.")
P(60, 104, 1, "All numbers are development results on seeds 4200–4207; designs were made after seeing earlier results. Four fewer-handover pilots are running; no expansion planned.")
T(61, "Expected Results Timeline (estimates, Nov 29)", "Next Steps: Decision Protection and Availability")
R(61, [
 ["1 · Same-scale RQ3", "D0, three simple rules and TL⁺ in one replay, plus three references", "spec drafted · awaiting approval"],
 ["2 · Why it fails", "existing logs: peer-check limit, E33 relapse, cost of locating edits", "spec drafted · awaiting approval"],
 ["3 · Non-RL control", "one model, chosen before results; same inputs, labels, actions, limits", "cost to be measured first"],
 ["4 · Adaptive test", "own exploiter per defense, cross-play, fixed search budget", "after check and timing"],
 ["5 · New seeds", "4208–4215, frozen methods, read once", "after freeze"],
 ["Not now", "fewer-handover set; new attack sets; model ranking", "stop at pilot results"]])
P(61, 104, 0, "Three references: exclude known-falsified reports; use true values; exclude at random, matched per window. None is called an upper bound.")
P(61, 104, 1, "Scope: the attacker reacts to the defense, but steering never changes the recorded network — not a closed radio-control loop.")
P(62, 3031, 2, "Detection: the frozen peer check does not react to lowering; extra inputs help under drift, and simple rules get it too (E31 / E32, dev.)")
P(62, 3031, 3, "Decisions: D0 barely lowers the lure rate. A lower clean-exclusion count does not guarantee good decisions: thin evidence so far, to be tested. Open: same-scale comparison, adaptive test, new seeds")
N(60, "This page shows where the work stands. On the development seeds, the rule D0 does not materially lower the lure rate in the replay. Extra inputs improve detection under drift; simple rules get that as well, so I do not claim an extra benefit of reinforcement learning. Stage 1 of E33: the rule was not slower in two settings and two were undecided. Stage 2 has only run checks.",
  "這頁是目前進度。開發 seed 上，規則版 D0 在重放中沒有實質降低誘導率。增加資訊能改善漂移下的偵測，但簡單規則也做得到，所以不主張強化學習有額外好處。E33 第一階段：兩種設定規則不較慢，另兩種無法分辨。第二階段目前只在跑檢查。")
N(61, "The next steps follow one question: when does verification protect the decision, and what does it cost? Attack size, drift and clean data are three separate charts, because drift mixes size with time. Nothing here is a result yet; approval is needed before each run.",
  "後續工作圍繞一個問題：驗證何時保護決策、代價是多少？攻擊幅度、漂移、無攻擊分成三張圖，因為漂移把幅度和時間混在一起。這頁都還不是結果，每一步執行前要先確認。")
N(62, "What the data supports so far. Admission counts and decision quality are different: one limits how many reports are dropped, the other which ones matter. The averages that suggest a cost on clean data come mainly from one seed that also broke the limits, so I treat this as a hypothesis. A report not admitted is not a UE outage.",
  "目前資料支持什麼。准入數量和決策品質不同：一個限制丟掉幾份報告，一個看丟的是哪些。乾淨資料上看似變差的平均，主要來自一個同時超出上限的 seed，所以只當待檢驗的假說。報告不准入不等於 UE 斷線。")
for n, sid in ((48, 110), (46, 26077), (62, 3031)):
    for q in [x for x in S(n).shapes if x.shape_id == sid][0].text_frame.paragraphs:
        if len(q.runs) == 1: q.runs[0].font.bold = False
out = D + "Cindy_Thesis_v1.25.pptx"; assert not os.path.exists(out); p.save(out); print(out)
