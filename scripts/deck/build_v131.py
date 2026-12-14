"""v1.30 → v1.31（2026-12-09）：外部審稿第二批＋使用者決定。原檔不改。
- 第 24 頁：C_i 改「比 UE 身分集合」，只比人數為對照；k-for-k 換掉 ID 會被抓到；研究對象改稱。
- 研究對象改稱「KPM-tampering node（可竄改 KPM 回報的節點）」：第 13、26、27、28、34、38、39、43、44 頁（引用標準之頁不改）。
- 第 56、57 頁：前提與 E35 指引；第 65 頁：分母、合格 fold 與超標幅度；第 67 頁：挑選方式一致、幅度與速度不可分開歸因。
- 新增三頁：第 28 頁後「可信輸入之來源」、第 57 頁後 E35、第 60 頁後 E36（圖 scripts/deck/figs_v131.py）。
數字：E35_results.md、E36_results.md、e33s2_newseed/newseed_per_seed_table.json、e33_denominators.json。"""
import copy, os
from pptx import Presentation
from pptx.util import Pt
from PIL import Image
D = os.path.expanduser("~/Downloads/"); p = Presentation(D + "Cindy_Thesis_v1.30.pptx")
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

# ---------------------------------------------------------------- 第 24 頁
cell(24, "UE-count check", "UE-list check")
cell(24, "✓ |union| vs N_known", "✓ UE IDs vs anchor list (count only = ablation)")
cell(24, "ID ±k, offset, drift, relocation, k-for-k", "ID ±k, k-for-k swap (caught by IDs, not by count), offset, drift, relocation")
cell(24, "one authenticated E2 node", "one node that can tamper with its KPM (authenticated)")
note_rep(24, [("The three rows near the bottom — device count, field register, movement — are checks only this work performs.",
               "The three rows near the bottom — the UE list, list edits, movement — are checks only this work performs. The list check compares UE identities with the anchor's list, not just the head count: swapping k fake UEs for k real ones keeps the count but changes the list, so it is caught. Knowing that the list is wrong is not the same as knowing which node reported it wrong; locating the node is what fusion v2.1 adds."),
              ("下面三列，裝置數、場域名冊、移動轉移，是只有這個研究在做的檢查。",
               "下面三列，UE 名單、名單竄改、移動轉移，是只有這個研究在做的檢查。名單檢查比的是 UE 身分集合，不只是人數：拿 k 個假 UE 換掉 k 個真 UE，人數不變但名單變了，所以會被抓到。知道名單有錯，不等於知道是哪台基地台報錯；找出是哪台，是融合 v2.1 增加的部分。")])
# ---------------------------------------------------------------- 研究對象改稱
cell(13, "Compromised gNB", "KPM-tampering gNB")
cell(13, "The attacker is an insider: its credentials are valid and its values stay in range.", "The attacker is a node that can tamper with its KPM reports: its credentials are valid and its values stay in range.")
cell(26, "One compromised node", "One KPM-tampering node")
cell(27, "One compromised node", "One KPM-tampering node")
cell(28, "gNB k (compromised)", "gNB k (can tamper KPM)")
cell(28, "Compromised", "Can tamper KPM")
cell(34, "(compromised)", "(can tamper KPM)")
cell(38, "one compromised DU adapts to what it sees", "one KPM-tampering DU adapts to what it sees")
cell(39, "compromised gNB · PPO", "KPM-tampering gNB · PPO")
rep(39, "one compromised gNB per run", "one KPM-tampering gNB per run")
cell(43, "gNB k (compromised)", "gNB k (can tamper KPM)")
cell(44, "D-50PH traces · one gNB compromised", "D-50PH traces · one KPM-tampering gNB")
note_rep(26, [("One of them is compromised and falsifies its own reports.", "One of them can tamper with its KPM reports and falsifies them — I call it a KPM-tampering node."),
              ("其中一個被攻陷的節點會偽造自己的報告", "其中一個可竄改 KPM 回報的節點會偽造自己的報告")])
note_rep(28, [("and one of them, gNB k, is compromised — it holds valid credentials", "and one of them, gNB k, can tamper with its KPM reports — it holds valid credentials")])
# ---------------------------------------------------------------- 第 56、57 頁
rep(56, "handover control records trusted (attacker = E2 KPM assembly point)", "handover records trusted — not delivered over E2 today, read from ns-3 traces (premises: p. 29)")
by57 = {x.shape_id: x for x in S(57).shapes}
card3(by57[3031], "own-history case 36.2 % → 24.5 %, lower in 8 / 8 seeds",
      "; windows with all six other nodes unusable 15.9 % → 0.07 %",
      "v2.1 adds new trusted information — the anchor's initial attribution (Δ_A = 0, frozen); the gain comes from that information and its use together",
      "about a quarter is still lost, mostly to hold timeouts; not yet checked on held-back seeds; a simple rule with the same records: next page")
note_rep(57, [("the four held-back seeds will check that.", "this has not been checked on held-back seeds yet. The next page asks whether a simple rule with the same records would do as well.")])
# ---------------------------------------------------------------- 第 65 頁
by65 = {x.shape_id: x for x in S(65).shapes}
q = by65[3031].text_frame.paragraphs; assert len(q) == 1 and len(q[0].runs) == 1
q[0].runs[0].text = ("Result: updates lower the lure rate vs D0 (new seeds: 20.5 → L 12.4 %, R 12.9 %), but L keeps the clean-cost limit on 0/8 new seeds, R on 4/8; "
                     "failing L folds mostly exceed it by 0–13 ‰, the worst by +124 ‰ clean rejections. "
                     "Condition: lure rate on decision-opportunity windows shared by all arms (all windows: 10.7–17.6 %; decisions ~100 % available); per seed = median of 8 fold models; read once. "
                     "Limit: the seed is the unit, not the 24 models per seed; 12-UE results are descriptive.")
note_rep(65, [("On the new seeds each dot is the median over the eight fold models.",
               "On the new seeds each dot is the median over the eight fold models. Lower average luring is not enough: on the new seeds L never keeps the clean-cost limit on enough folds. In most failing folds the excess is small, up to 13 extra clean rejections per thousand, but the worst fold rejects 124 more per thousand. The lure rate counts only windows where the attacker's cell is not already the best and all three defenders decide; over all windows the same ranking holds.")])
# ---------------------------------------------------------------- 第 67 頁
rep(67, "Condition: dev. seeds, scripted attacks replayed under DRL's limits, decision-opportunity windows.",
    "Condition: dev. seeds; the best script and the best exploiter are both picked per seed; opportunity windows.")
rep(67, "Limit: post-hoc analysis; not the strongest possible attack.", "Limit: post-hoc; range and speed were limited together, so their effects cannot be separated; not the strongest possible attack.")

# ---------------------------------------------------------------- 新頁
def new_slide(title, fig, res_b, res, cond, lim, notes, after, H=3474720):
    s = p.slides.add_slide(base.slide_layout)
    for ph in list(s.placeholders):
        ph._element.getparent().remove(ph._element)
    for sh in base.shapes:
        if sh.shape_type != 13:
            s.shapes._spTree.append(copy.deepcopy(sh._element))
    by = {x.shape_id: x for x in s.shapes}
    t = by[3].text_frame.paragraphs[0]; t.runs[0].text = title
    for r in t.runs[1:]: r._r.getparent().remove(r._r)
    card3(by[3031], res_b, res, cond, lim)
    s.notes_slide.notes_text_frame.text = notes
    w, h = Image.open(fig).size; W = int(H * w / h)
    if W > 11091672: W = 11091672; H = int(W * h / w)
    s.shapes.add_picture(fig, (p.slide_width - W) // 2, 1325880, W, H)
    return s, after
F = "data/results/phase2/deck_figs_v131/"
news = [
 new_slide("Trusted Inputs: Who Produces Them, Who Receives Them", F + "trust_inputs.png",
   "only the KPM reports travel over E2 and are verified", "; the anchor list, handover events and initial attachment are trusted inputs that E2 does not deliver today",
   "threat scope = one node's KPM assembly point; that node's control events are assumed untampered; here all inputs are read from ns-3 traces",
   "locating the node (fusion v2.1) rests on these premises; their delivery path and timing were not measured",
   "【English】\nBefore the results, here is where every input comes from. Only the KPM reports travel over E2, and only they are verified — that is also where attacks are injected. Three other inputs are trusted by assumption: the anchor's UE list, the handover events and, for v2.1, the initial attachment. Today's E2 does not deliver them to an xApp; in this work they are read straight from the simulator traces. So when I say a node is located, it is located under these premises — the anchor receiving an event is not the same as the xApp receiving it.\n\n"
   "【中文】\n在看結果之前，先說清楚每項輸入從哪裡來。只有 KPM 報告經 E2 傳到 RIC，也只有它被驗證，攻擊也只注入這一項。另外三項是假設可信的：錨點的 UE 名單、換手事件，以及 v2.1 用的初始連線歸屬。現有 E2 不會把它們送到 xApp；本研究是直接讀模擬器的輸出。所以「定位到某節點」是在這些前提下成立——錨點收到事件，不等於 xApp 收到事件。", 28),
 new_slide("Same Records, Simple Rule: It Depends on When Events Arrive", F + "locate_e35.png",
   "events in the same window: a simple rule leaves 0.1 % collateral and always locates the attacker",
   "; events possibly one window late: it loses 14.1 % but lets the attacker through in 76 % of attack windows — v2.1: 24.5 %, never",
   "dev. seeds; delete 1–4 UEs, own-history attacker; the same trusted records for all; clean data: identical admission",
   "post-hoc (E35); event timing is an unmeasured premise; one simple rule only",
   "【English】\nA reviewer asked whether v2.1 helps because of its design or because it knows more. So I gave a simple rule the same trusted records: blame the cell of the UE's latest record. If handover events reach the verifier in the same window, that rule is almost perfect — 0.1 percent collateral, attacker always located; v2.1's waiting adds nothing. If events may arrive one window late, which is what v2.1 assumes, the simple rule loses less but lets the attacker through in three quarters of attack windows and blames honest nodes; v2.1 never lets it through. So v2.1's value depends on event timing, which today's E2 does not give us. Post-hoc, development seeds.\n\n"
   "【中文】\n審稿問：v2.1 有效是因為設計，還是因為它多知道了資訊？所以我讓一個簡單規則用同樣的可信紀錄：把 UE 歸給它最近一筆紀錄的 cell。如果換手事件同一窗就到，這個規則幾乎完美：連帶損失 0.1%，攻擊者每次都被定位；v2.1 的等待沒有額外好處。如果事件可能晚一窗才到（這是 v2.1 的假設），簡單規則損失較少，但四分之三的攻擊窗會放過攻擊者，還會誤指正常節點；v2.1 從不放過。所以 v2.1 值不值得，取決於事件到達時間，而這是現有 E2 沒有提供的。事後分析，開發 seed。", 57),
 new_slide("Why D0 Barely Helps: Attacks Are Rarely Flagged", F + "chain_e36.png",
   "of the windows lured with no check, only 2.3–2.9 % have the attacker's report flagged",
   "; all flagged ones lose admission, but only 3–31 windows move the decision elsewhere. Lowering the delay makes the attacker look cleaner: flagged 3.6–7.6 % vs 11.2 % on clean data",
   "dev. seeds, fusion v2.1, rule D0, same-second decision; lure rates match the RQ3 replay seed by seed",
   "D0 and these four attacks only; counted after the RQ3 result (E36)",
   "【English】\nWhy does the rule barely lower the lure rate? I followed the chain window by window: lured with no check, then flagged, then not admitted, then the decision moves. The chain breaks at the first step. In the lured windows, the attacker's report is flagged only about 3 percent of the time; everything flagged is excluded, but most of those windows simply have no decision that second. Lowering the delay even makes the attacker look cleaner than on clean data. This is about the rule D0 and these four attacks only.\n\n"
   "【中文】\n為什麼規則版幾乎沒降低誘導？我逐窗追這條鏈：沒有檢查時被誘導、攻擊報告被標記、失去准入、決策改到別處。鏈在第一步就斷了：被誘導的窗裡，攻擊者的報告只有約 3% 被標記；被標記的全部被排除，但多數那一秒就沒有決策。調低延遲甚至讓攻擊者比乾淨時更不容易被標記。這只代表規則 D0 和這四種攻擊。", 60),
]
ids = p.slides._sldIdLst
# 新頁依建立順序位於最後三頁；由後往前插回，前面之頁碼不受影響
tail = list(ids)[-3:]
for e in tail:
    ids.remove(e)
for e, (_, after) in sorted(zip(tail, news), key=lambda x: -x[1][1]):
    ids.insert(after, e)
out = D + "Cindy_Thesis_v1.31.pptx"; assert not os.path.exists(out); p.save(out); print(out)
for i in range(1, len(p.slides) + 1):
    s = p.slides[i - 1]
    t = [x.text_frame.text for x in s.shapes if x.has_text_frame and x.shape_id == 3]
    if i in (24, 28, 29, 57, 58, 59, 62, 63, 68, 70): print(i, t[:1])
