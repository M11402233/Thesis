#!/usr/bin/env python3
"""v1.24 = v1.23 ＋ (1) hold／定位措辭依實作更正（defense_spec_v2 §11 第 3 點、ho_fusion_v2.py）；
(2) 第 5／11／12／19 頁分工；(3) P2、P3 時序圖改為決策表與准入對應表（原時序圖移備用），第 28 頁拿掉 IF／LSTM；
(4) 結果頁圖放大、下方只留結論／條件／限制；(5) 融合頁拆成 v2 與 v2.1 兩頁。
usage: build_v124.py v1.23.pptx out.pptx add_slide.py"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from deck_helpers import Deck
src, out, ADD = sys.argv[1:4]
if os.path.exists(out):
    sys.exit(f"拒絕覆寫 {out}")
d = Deck(src, ADD)

# ---------- 新頁（先複製） ----------
P2T = d.clone("slide108")      # 版本表樣式
P3T = d.clone("slide108")
FUSB = d.clone("slide106")

# ---------- (1) hold 與定位之措辭（依實作） ----------
HOLD_EN = ("If it cannot, the candidate nodes are put on hold: the decision is published one window later. In this version no new evidence can arrive "
           "within that window, so every hold ends as not admitted — recorded as insufficient evidence, not as a violation.")
HOLD_ZH = "找不到就把候選節點暫停（hold），判定晚一窗發布；現行版本在這一窗內不會有新證據可以解除，所以每個 hold 最後都是不准入，但記為「證據不足」，不是「違規」。"
d.N("slide31", [("If located, only that node is handled; if not, the candidate nodes are put on hold until the evidence arrives or the hold times out.",
                 "If located, only that node is not admitted. " + HOLD_EN),
                ("找得到就只處理那個節點；找不到就把候選節點暫停准入（hold），等證據或逾時。", "找得到就只有那個節點不准入；" + HOLD_ZH)])
d.T("slide35", [("rejected / low-trust", "not admitted"), ("↑ 1st only", "—"),
                ("Fresh decision each window (only r_C kept). Unlocated C_i / D2 anomaly → hold: admission paused until located or explained; not admitted after 1 window. Rejected ≠ proof of malice.",
                 "Fresh decision each window (only r_C kept). Unlocated C_i / D2 anomaly → hold: published 1 window late, then not admitted (evidence: insufficient). Rejected ≠ proof of malice.")])
d.N("slide35", [("rejected on the second window in a row, low-trust on the first.", "not admitted from the first window — suspicious at first, confirmed from the second window in a row."),
                ("admission is paused while P2 waits for evidence, released if the edit is located or explained, and not admitted if one window passes.",
                 "the decision is published one window later; in this version no new evidence can arrive within that window, so a hold always ends as not admitted."),
                ("連續第二個窗 rejected，第一個窗 low-trust。", "第一個窗就不准入，先記為可疑，連續第二個窗起記為確認違規。"),
                ("等待證據期間暫停准入，能定位或被解釋就解除，一窗內釐清不了才不准入。", "判定晚一窗發布；現行版本在這一窗內不會有新證據可以解除，所以 hold 最後都是不准入。")])

# ---------- (2) 第 5／11／12／19 頁分工 ----------
d.T("slide11", [("These assessed controls do not establish KPM measurement truthfulness.", "So “No gap” is a verdict on protection in transit — not on what the report says.")])
d.set_notes("slide11",
  ["This slide is only about what O-RAN's “No gap” means.",
   "The WG11 zero-trust study checks every interface against CISA's five pillars. For data on E2 it asks two questions — is access controlled, and is it encrypted in transit? Both answers are yes because IPsec is in place, so the verdict is “No gap”. That is correct for the questions it asks.",
   "But it is a verdict on protection, not on content. IPsec authenticates the node, not the value, so a compromised node's falsified report is still perfectly protected. Even hardware-rooted attestation only proves that the node's configuration is unchanged — including which KPMs it measures — not that the values it reports are true [25].",
   "What such a falsified value looks like comes next; the exact clauses are in Related Work."],
  ["這頁只講 O-RAN 的「No gap」是什麼意思。",
   "WG11 的零信任研究用 CISA 五大支柱逐一檢查介面。對 E2 上的資料，它問兩個問題：存取有沒有管控？傳輸有沒有加密？因為有 IPsec，兩個答案都是有，所以判定「沒有缺口」。對它問的問題，這個答案是對的。",
   "但這是對「保護」的判定，不是對「內容」的判定。IPsec 認證的是節點，不是數值，所以被攻陷節點送出的假報告一樣被完整保護。即使用硬體信任根做組態證明，證明的也只是節點設定沒被改，包括它量哪些 KPM，而不是它報的數值是真的 [25]。",
   "假值長什麼樣子在下一頁；條文依據放在相關研究。"])
d.T("slide12", [("The Threat Is Named, but Truthfulness Is Not Checked", "A Falsified Report That Passes: In Range, Still False"),
                ("Gap: a false value that stays within the valid range", "The lure: report 25 % less delay — still in range, still passes")])
d.set_notes("slide12",
  ["Here is what such a falsified report looks like.",
   "The real delay is 20 milliseconds; the compromised node reports 15 — a quarter lower, which is exactly the lure that pulls traffic toward it. Both values sit inside the valid range, so the range check passes both. It's like a speed camera that only checks you're under the limit, not whether the mileage you report is real.",
   "The three boxes on the left only say who guards what: the threat model guards the wire, the controls guard the range, and 3GPP's closest study assumes an honest reporter. The exact clauses come in Related Work.",
   "So the gap in one line: a false value that stays in range."],
  ["這頁示範一筆會通過的假報告長什麼樣子。",
   "真實延遲 20 毫秒，被攻陷的節點回報 15 毫秒，少了四分之一，這正是把流量騙過來的誘餌。兩個值都在合法範圍內，範圍檢查兩個都放行。就像測速照相只看你有沒有超速，不管你報的里程數是不是真的。",
   "左邊三個框只說明誰在守什麼：威脅模型守線路、控制要求守範圍、3GPP 最接近的研究假設回報者誠實。條文細節放在相關研究。",
   "所以缺口一句話：一個落在合法範圍內的假值。"])

# ---------- (3) 密度：P2 決策表、P3 准入對應表、第 28 頁 ----------
d.T(P2T, [("Detector Versions: What Each One Learns", "P2 Assess: Decision Table (Fusion v2.1)"),
          ("Attribution: T − Rule = threshold control · TL − T = learned labels · TL⁺ − TL = the observation bundle as a whole (not credited to dynamic thresholds).",
           "Precedence top → bottom, as in fusion v2.1. A hold cannot be released in this version (Δ_H = 1 window, no later evidence): it ends as not admitted, with its reason kept."),
          ("T / TL checkpoints are kept only if clean false rejection on the training seeds ≤ the rule (D0). Group 1 = TL with the old observations.",
           "T / TL move τ_S, τ_H within bounds and the floor is recomputed; TL labels ≥ floor. Vetoes, abstain and hold stay rule-decided. Not admitted ≠ proof of malice.")])
d.fill_table(P2T, ["Evidence for node j in window t", "Outcome", "Note"], [
    ["token invalid or out of scope (R1_AUTHZ)", "rejected", "logical layer, unit-tested"],
    ["C_i edit located to j (an extra ID it reported, or a missing ID attributed to it)", "not admitted", "suspicious → confirmed from the 2nd window"],
    ["S_i violated + strong D1 on the same node", "rejected", "not claimed independent"],
    ["C_i edit not locatable, or a cell change with no HO event (D2)", "hold → not admitted, 1 window late", "evidence: insufficient, not a violation"],
    ["S_i alone, or D1 alone / on another node", "low-trust", "T / TL may raise"],
    ["fewer than 2 peers (S_i unavailable)", "abstain", "never trusted"],
    ["none of the above", "trusted", "T / TL may raise"]])
d.set_notes(P2T,
  ["Procedure 2, Assess, as a decision table instead of a sequence chart; the sequence chart is in the backup.",
   "Each row is one kind of evidence for one node in one window, and the first row that matches decides. A bad token is rejected. A population edit that can be located to this node means it is not admitted from the first window — suspicious at first, confirmed from the second window in a row. The peer check together with strong D1 on the same node is rejected; I do not claim the two are independent.",
   "If a population edit cannot be located, or a cell change has no handover event to explain it, the nodes in scope are put on hold. The decision is published one window later, and in this version no new evidence can arrive within that window, so a hold always ends as not admitted — recorded as insufficient evidence, not as a violation. This is what replaced the field-wide veto of version one.",
   "Weaker cases are low-trust, fewer than two peers is abstain — never trusted — and if nothing fires the report is trusted, which only means no counterexample was found.",
   "In T and TL, the thresholds of the peer and dwell checks move within fixed bounds and the table is recomputed at those thresholds; in TL the policy may only pick that outcome or a stricter one. The vetoes, abstain and hold are not touched."],
  ["程序二 Assess 改用決策表呈現；時序圖放在備用頁。",
   "每一列是某節點在某個窗的一種證據，由上往下第一個符合的列決定。token 不合法：rejected。人數竄改能定位到這個節點：第一個窗就不准入，先記為可疑，連續第二個窗起記為確認違規。同儕檢查違反加上同節點的強 D1：rejected，我不宣稱兩者獨立。",
   "人數竄改定位不到，或換 cell 卻沒有換手事件可以解釋：範圍內的節點 hold。判定晚一窗發布；現行版本在這一窗內不會有新證據，所以 hold 最後都是不准入，但記為「證據不足」，不是「違規」。這就是取代 v1 整場否決的做法。",
   "較弱的情況是 low-trust；peer 少於兩個是 abstain，絕不當成可信；都沒觸發才是 trusted，意思只是沒找到反例。",
   "T 和 TL 會在固定區間內調整同儕與停留門檻，表格依新門檻重算；TL 只能選該結果或更嚴。硬性否決、abstain 和 hold 都不動。"])

d.T(P3T, [("Detector Versions: What Each One Learns", "P3 Enforce: From Decision to Admitted View"),
          ("Attribution: T − Rule = threshold control · TL − T = learned labels · TL⁺ − TL = the observation bundle as a whole (not credited to dynamic thresholds).",
           "Original reports never change. The RC xApp reads only the admitted view; resource evaluation reads admitted KPM + PRB → usable input, PRB visibility (RQ3, pending on D-50PH)."),
          ("T / TL checkpoints are kept only if clean false rejection on the training seeds ≤ the rule (D0). Group 1 = TL with the old observations.",
           "Game: one window = one round. For t + 1, gNB k sees its own verdict (O-full) or only the steering result (O-outcome); a refused token also leaks the verdict.")])
d.fill_table(P3T, ["Decision from P2", "strict (main)", "restrict_annotated"], [
    ["trusted", "admit", "admit"],
    ["low-trust", "exclude", "admit + tag"],
    ["rejected / not admitted", "exclude", "exclude"],
    ["abstain", "not admitted (fail-closed)", "not admitted (fail-closed)"],
    ["hold (fusion v2.1)", "not admitted, 1 window late", "not admitted, 1 window late"],
    ["rejected 3 windows in a row", "revoke request: token revoked ≤ 5 windows later (random), 30-window cooldown", "same (experiment settings)"]])
d.set_notes(P3T,
  ["Procedure 3, Enforce, as a mapping from P2's decision to the admitted view; the sequence chart is in the backup.",
   "Trusted is admitted under both policies. Low-trust is excluded under strict, which is the main policy, or admitted with a tag under restrict-annotated. Rejected and not-admitted reports are excluded. Abstain is not admitted — fail-closed. A hold is published one window late and is not admitted.",
   "Optional: a node rejected three windows in a row triggers a revocation request; the token is revoked after a random delay of up to five windows, followed by a thirty-window cooldown. These are experiment settings, and the token layer is unit-tested only.",
   "The original report is never changed; P3 only decides what enters the admitted view. The RC xApp reads only that view, and resource evaluation turns the admitted KPM and PRB into usable input and PRB visibility — RQ3, still pending on D-50PH.",
   "For the game, one window is one round: what gNB k can see for the next window is its own verdict under O-full, or only the steering result under O-outcome; a refused token also leaks the verdict."],
  ["程序三 Enforce 改用對應表：P2 的判定如何變成准入視圖；時序圖放在備用頁。",
   "trusted 在兩種政策下都准入。low-trust 在主政策 strict 下排除，在 restrict_annotated 下准入但加註記。rejected 與不准入者排除。abstain 不准入，也就是 fail-closed。hold 晚一窗發布，不准入。",
   "選擇性步驟：節點連續三個窗 rejected 就送出撤銷請求；token 在最多五個窗的隨機延遲後撤銷，之後冷卻三十個窗。這些是實驗設定，token 這一層只做過單元測試。",
   "原始報告永遠不改，P3 只決定哪些資料進入准入視圖。RC xApp 只讀這個視圖；資源評估把准入的 KPM 與 PRB 算成可用輸入與 PRB 能見度，也就是 RQ3，D-50PH 上尚未做。",
   "賽局中一個窗是一回合：gNB k 在下一個窗能看到的是 O-full 下自己的判定，或 O-outcome 下只有 steering 結果；token 被拒本身也會洩漏判定。"])

d.del_shape_with_text("slide27", "IF"); d.del_shape_with_text("slide27", "LSTM")
d.T("slide27", [(" solid = runs in the trace-replay prototype (four xApps as logical modules in one process; DB and Resource Termination in-process) · dashed = proposed, unit-tested only (OAuth server) · IF / LSTM = comparison baselines, not on the P1 path",
                 " solid = runs in the trace-replay prototype (four xApps as logical modules in one process; DB and Resource Termination in-process) · dashed = proposed, unit-tested only (OAuth server)")])
d.N("slide27", [("; IF and LSTM are comparison baselines, not steps of P1.", ". Comparison baselines such as IF and LSTM are not drawn, because they are not steps of P1."),
                ("；IF 和 LSTM 是比較用的基線，不是 P1 的必經步驟。", "。IF、LSTM 等比較基線不畫在圖上，因為它們不是 P1 的步驟。")])

# ---------- (4) 結果頁：圖放大＋結論／條件／限制 ----------
Y, H, BY, BH = 1325880, 3474720, 4937760, 1371600
def results(s, key, conc, cond, lim):
    d.layout_pics(s, Y, H)
    d.move_box(s, 4150644, BY, BH)
    d.set_bullets(s, key, [[("Result: ", "b")] + conc, [("Condition: ", "b"), (cond, "")], [("Limit: ", "b"), (lim, "")]], sz=1300)
results("slide103", "8 runs", [("trusted 92.5 % of clean node-windows (15,532 / 16,799); rejected 0, abstain 0", "r"), ("; all 7.5 % low-trust come from the peer check alone", "")],
        "fusion v1, frozen thresholds; 8 runs × 300 s, 50 UEs, handover on (6,521–8,493 handover events per run); seeds 4200–4207 are development data",
        "D1 has almost no baseline at 50 UEs (not evaluable); the K4 window-boundary deviation is accepted, not fixed")
results("slide104", "Clean alarm rate", [("lowering the delay lowers the alarm rate: lift −0.016 to −0.051", "r"), ("; raising adds +0.03 to +0.08, and upward drift at 2 %/s separates peers from own history (0.35 vs 0.01)", "")],
        "peer check as frozen: τ_S = 4, cell value = median over UEs, clean alarm rate 0.079 (0.062–0.102), scale estimated leaving the test seed out",
        "a negative result under these settings — no cause claimed; lift = attack − clean alarm rate, not a detection rate")
results("slide105", "10 detectors", [("lowering: the supervised model trained on these attacks leads — ×0.6: +0.56 over the linear peer check, +0.47 over the lower-side one (8 / 8 seeds)", "r"), ("; raising: the raise-trained LSTM leads (×1.5: +0.08)", "")],
        "10 detectors, leave-one-seed-out; ranked only inside a prespecified 0.5–2 % clean-alarm band (6 methods) — near, not equal, false alarms",
        "the supervised model is a known-attack-type comparison, not an upper bound; S_i as frozen (7.9 %), range check and CUSUM are outside the band, not ranked")

# ---------- (5) 融合頁拆成兩頁 ----------
d.del_pics("slide106", keep={0, 1})
d.T("slide106", [("Fusion v2 / v2.1: Locate List Edits Instead of Vetoing the Field", "Fusion v2: Locate List Edits Instead of Vetoing the Field")])
results("slide106", "v1: one node", [("v1 loses 100 % of the other nodes' clean-admitted reports; v2 cuts fabrication collateral to 0 %", "r"), ("; deleting 1 UE still costs 12.2 % (fixed script), 36.2 % (own history, main case), 37.2 % (field-wide history)", "")],
        "handover control records trusted (attacker = E2 KPM assembly point); unlocated edits → hold, published 1 window late and not admitted",
        "v2 was designed after seeing v1 results; seeds 4200–4207 are development data")
d.del_pics(FUSB, keep={2})
d.T(FUSB, [("Fusion v2 / v2.1: Locate List Edits Instead of Vetoing the Field", "Fusion v2.1: Initial Attribution Lowers the Loss, Not to Zero")])
results(FUSB, "v1: one node", [("own-history case 36.2 % → 24.5 %, lower in 8 / 8 seeds", "r"), ("; windows with all six other nodes unusable 15.9 % → 0.07 %", "")],
        "v2.1 adds new trusted information — the anchor's initial attribution (Δ_A = 0, frozen); old seeds, assuming no invalidation after the 3 s prefix",
        "about a quarter is still lost, mostly to hold timeouts — improved, not solved; 4 held-back seeds will confirm")
d.set_notes("slide106",
  ["The population check has a side effect I had to fix. In v1, if one node edits its UE list, the whole field fails the count, so every other node's report is thrown away as well — 100 percent collateral loss, the grey bars. The attacked node itself is never admitted, in v1 or v2.",
   "v2 uses the handover records to locate which node broke the count. If it can locate it, only that node is not admitted. " + HOLD_EN + " For fabricated UEs the collateral drops to zero.",
   "Deletion is harder, and it depends on what the attacker knows — the right-hand chart. With a fixed victim script the loss is 12 percent. With the handover history of the whole field, 37 percent, which is a stronger information condition. Our main attacker only knows its own node's history, and it still reaches 36 percent.",
   "Two caveats: this assumes the handover records themselves are not tampered, which matches our threat scope — the attacker edits KPM reports at the E2 assembly point. And v2 was designed after seeing v1, which I disclose."],
  ["人口檢查有一個副作用必須處理。v1 中只要一個節點改了自己的 UE 名單，整個場域的計數就不符，其他節點的回報也一併不採用，灰色長條就是 100% 的連帶損失。被攻擊的節點本身在 v1、v2 都不會被准入。",
   "v2 用換手紀錄找出是哪個節點造成不符。找得到就只有那個節點不准入；" + HOLD_ZH + "捏造 UE 時連帶損失降到 0%。",
   "刪除比較難，而且取決於攻擊者知道多少，就是右邊這張圖。固定受害者腳本的連帶損失 12%；用全場換手歷史挑目標，37%，這是比較強的資訊條件；主攻擊者只知道自己節點的歷史，也達到 36%。",
   "兩個前提：假設換手紀錄本身沒有被竄改，這和威脅範圍一致，攻擊者是在 E2 KPM 報表組裝點竄改回報；另外 v2 是看過 v1 結果後才設計的，須揭露。"])
d.set_notes(FUSB,
  ["Part of the deletion loss comes from UEs that have not handed over yet, so they have no trusted attribution and cannot be located.",
   "v2.1 adds new trusted information: the initial attachment recorded at the anchor. So the gain comes from that information together with the locating rule, not from a stronger algorithm alone.",
   "For the main, own-history attacker the loss drops from 36.2 to 24.5 percent, lower in all eight seeds, and windows where all six other nodes are unusable almost disappear, from 15.9 percent to 0.07 percent.",
   "About a quarter is still lost, mostly to hold timeouts — an improvement, not a solution. v2.1 with no extra delay is now the frozen version. These numbers come from the old seeds and assume the initial attribution is not invalidated after the first three seconds; the four held-back seeds will check that."],
  ["刪除造成的損失，一部分來自還沒換手過的 UE：它們沒有可信歸屬，所以定位不到。",
   "v2.1 新增了可信資訊——錨點記錄的初次連線。所以改善來自這項資訊加上定位規則，不只是演算法變強。",
   "主攻擊者（只知道自己歷史）的連帶損失由 36.2% 降到 24.5%，8 個 seed 都下降；其他 6 台全部不能用的攻擊窗也幾乎消失，由 15.9% 降到 0.07%。",
   "但仍有約四分之一損失，大多是 hold 逾時，所以是改善、不是解決。v2.1（不加延遲）已定為凍結版本。這些數字來自舊 seed，並假設初始歸屬在前 3 秒之後不會失效；4 個保留 seed 會再確認。"])


# ---------- 版面微調 ----------
import re
def cols(sl, ws, sz=None):
    x = d.rd(f"slides/{sl}.xml"); g = re.findall(r'<a:gridCol w="\d+"', x); assert len(g) == len(ws)
    for o, w in zip(g, ws):
        x = x.replace(o, f'<a:gridCol w="{w}"', 1)
    if sz:
        t0, t1 = x.index("<a:tbl>"), x.index("</a:tbl>"); x = x[:t0] + re.sub(r'sz="1300"', f'sz="{sz}"', x[t0:t1]) + x[t1:]
    x = x.replace('y="4133088"', 'y="5440000"').replace('y="4023360"', 'y="5330000"')     # 註腳框移到表格下方
    d.wr(f"slides/{sl}.xml", x)
cols(P2T, [5300000, 3000000, 2791672], sz="1200")
cols(P3T, [2700000, 4700000, 3691672], sz="1200")
x = d.rd("slides/slide18.xml"); t0, t1 = x.index("<a:tbl>"), x.index("</a:tbl>")
tb = x[t0:t1].replace('sz="2000"', 'sz="1700"').replace('sz="1800"', 'sz="1550"').replace('sz="1700"', 'sz="1500"')
tb = tb.replace('<a:tr h="1234440"', '<a:tr h="1000000"').replace('<a:tr h="1143000"', '<a:tr h="1000000"')
d.wr("slides/slide18.xml", x[:t0] + tb + x[t1:])

# ---------- 頁序 ----------
_, _, _, cur = d.current_order()
ty = cur.index("slide69")
main, back = cur[:ty + 1], cur[ty + 1:]
for f in (P2T, P3T, FUSB):
    main.remove(f)
main[main.index("slide35")] = P2T; main[main.index("slide36")] = P3T
main.insert(main.index("slide106") + 1, FUSB)
back = ["slide35", "slide36"] + back
d.reorder(main + back, hide=["slide35", "slide36"])
print("main", len(main), "backup", len(back), "new", P2T, P3T, FUSB)
d.save(out); print("wrote", out)
