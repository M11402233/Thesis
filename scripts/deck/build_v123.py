#!/usr/bin/env python3
"""v1.23 = v1.22 ＋ 審閱意見（2026-11-29）：威脅範圍、名單處置 v2.1、D2 定義、門檻雙向有界、30 UE 殘留、
實作層級（虛線）、舊數字、hold 措辭、58/59 標題、44/55 講稿、偵測端版本表、結論頁、Analysis 重排、
Thank You 後全部隱藏、Poisson 改名、KPI Poisoning 生成方式、第 24 頁表格、第 55–56 頁字級。
usage: build_v123.py v1.22.pptx out.pptx add_slide.py   （out 已存在即拒絕）"""
import os, re, shutil, subprocess, sys, tempfile, zipfile
from xml.sax.saxutils import escape as esc
src, out, ADD = sys.argv[1:4]
if os.path.exists(out):
    sys.exit(f"拒絕覆寫 {out}")
D = tempfile.mkdtemp(); P = D + "/ppt/"
zin = zipfile.ZipFile(src); zin.extractall(D); order = zin.namelist()
rd = lambda f: open(P + f, encoding="utf-8").read()
wr = lambda f, x: open(P + f, "w", encoding="utf-8").write(x)

def forms(s):
    a = esc(s)
    return [a, a.replace("'", "&apos;"), a.replace('"', "&quot;"), a.replace("'", "&apos;").replace('"', "&quot;")]

def T(f, pairs):
    """<a:t> 整段文字替換；old 須恰好出現 n 次（預設 1）"""
    f = "slides/" + f + ".xml"; x = rd(f)
    for p in pairs:
        old, new, n = (p + (1,))[:3]
        for o in forms(old):
            if x.count("<a:t>" + o + "</a:t>") == n:
                x = x.replace("<a:t>" + o + "</a:t>", "<a:t>" + esc(new) + "</a:t>"); break
        else:
            raise AssertionError((f, old[:70]))
    wr(f, x)

def notes_of(slide):
    m = re.search(r'Target="../notesSlides/([^"]+)"', rd("slides/_rels/" + slide + ".xml.rels"))
    return "notesSlides/" + m.group(1)

def N(slide, pairs):
    """講稿內句子替換（同一 run 內）"""
    f = notes_of(slide); x = rd(f)
    for old, new in pairs:
        for o in forms(old):
            if x.count(o) == 1:
                x = x.replace(o, esc(new)); break
        else:                                            # 跨 run：整段改寫為單一 run
            import html
            hit = []
            for m in re.finditer(r"<a:p>.*?</a:p>", x, re.S):
                txt = "".join(html.unescape(t) for t in re.findall(r"<a:t>([^<]*)</a:t>", m.group(0)))
                if txt.count(old) == 1:
                    hit.append((m, txt))
            assert len(hit) == 1, (f, old[:70], len(hit))
            m, txt = hit[0]; seg = m.group(0)
            ppr = re.search(r"<a:pPr.*?(?:/>|</a:pPr>)", seg, re.S)
            rpr = re.search(r"<a:rPr[^>]*/>|<a:rPr[^>]*>.*?</a:rPr>", seg, re.S)
            np_ = "<a:p>" + (ppr.group(0) if ppr else "") + "<a:r>" + (rpr.group(0) if rpr else "") + "<a:t>" + esc(txt.replace(old, new)) + "</a:t></a:r></a:p>"
            x = x[:m.start()] + np_ + x[m.end():]
    wr(f, x)

def set_notes(slide, en, zh):
    f = notes_of(slide); x = rd(f)
    para = lambda t: "<a:p><a:endParaRPr/></a:p>" if t == "" else "<a:p><a:r><a:t>" + esc(t) + "</a:t></a:r></a:p>"
    body = "".join(para(t) for t in ["【English】"] + en + ["", "【中文】"] + zh)
    i = x.index('<p:ph type="body"'); a = x.index("<p:txBody>", i); b = x.index("</p:txBody>", a)
    seg = x[a:b]; m = re.search(r"<a:lstStyle/>|</a:lstStyle>", seg)
    k = a + m.end()
    wr(f, x[:k] + body + x[b:])

def dash(slide, text):
    """含 text 之 <p:sp> 外框改虛線"""
    f = "slides/" + slide + ".xml"; x = rd(f)
    i = x.index("<a:t>" + esc(text) + "</a:t>"); a = x.rindex("<p:sp>", 0, i)
    s0 = x.index("<p:spPr>", a); s1 = x.index("</p:spPr>", s0)
    sp = x[s0:s1]; assert "<a:ln" in sp and "prstDash" not in sp, (slide, text)
    sp2 = re.sub(r"(<a:ln[^>]*>.*?</a:solidFill>)", r'\1<a:prstDash val="dash"/>', sp, count=1, flags=re.S)
    assert sp2 != sp; wr(f, x[:s0] + sp2 + x[s1:])

def clone(src_slide, src_notes):
    o = subprocess.run([sys.executable, ADD, D, src_slide + ".xml", "--after", src_slide + ".xml"],
                       capture_output=True, text=True, check=True).stdout
    new = re.search(r"(slide\d+)\.xml", o.split("Created")[-1]).group(1)
    k = max(int(m) for m in re.findall(r"notesSlide(\d+)\.xml", " ".join(os.listdir(P + "notesSlides")))) + 1
    nf = f"notesSlide{k}.xml"
    shutil.copy(P + "notesSlides/" + src_notes, P + "notesSlides/" + nf)
    wr("notesSlides/_rels/" + nf + ".rels", rd("notesSlides/_rels/" + src_notes + ".rels").replace(f"slides/{src_slide}.xml", f"slides/{new}.xml"))
    ct = open(D + "/[Content_Types].xml", encoding="utf-8").read().replace("</Types>",
         f'<Override PartName="/ppt/notesSlides/{nf}" ContentType="application/vnd.openxmlformats-officedocument.presentationml.notesSlide+xml"/></Types>')
    open(D + "/[Content_Types].xml", "w", encoding="utf-8").write(ct)
    r = re.sub(r'<Relationship Id="\w+" Type="[^"]*notesSlide" Target="[^"]+"/>', "", rd(f"slides/_rels/{new}.xml.rels"))
    wr(f"slides/_rels/{new}.xml.rels", r.replace("</Relationships>",
       f'<Relationship Id="rId990" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/notesSlide" Target="../notesSlides/{nf}"/></Relationships>'))
    order.extend(["ppt/slides/" + new + ".xml", f"ppt/slides/_rels/{new}.xml.rels", "ppt/notesSlides/" + nf, "ppt/notesSlides/_rels/" + nf + ".rels"])
    return new

# =============== 新頁（先複製，再改原頁） ===============
VER = clone("slide107", notes_of("slide107").split("/")[1])     # 偵測端版本表
CON = clone("slide96", notes_of("slide96").split("/")[1])       # 結論
x = rd(f"slides/{VER}.xml")                                      # 去掉時程頁之醒目格
t0, t1 = x.index("<a:tbl>"), x.index("</a:tbl>")
x = x[:t0] + x[t0:t1].replace("FFF6DA", "FFFFFF").replace("C0392B", "16202E") + x[t1:]
wr(f"slides/{VER}.xml", x)
T(VER, [("Expected Results Timeline (estimates, Nov 29)", "Detector Versions: What Each One Learns"),
        ("Result", "Version"), ("What it needs", "What it learns"), ("Expected", "Thresholds"),
        ("PSRO group 1", "Rule (D0)"), ("TL, O-full, train seed 0, fusion v2.1; running since Nov 29 18:40; round 1 took 24 min", "nothing — the rule table decides"),
        ("Nov 30, early morning (24 h cap: 18:40)", "frozen (τ_S = 4, τ_H = 2 / 3)"),
        ("Main PSRO set", "F"), ("F / T / TL × O-full / O-outcome × 3 training seeds = 18 groups; each batch starts after my go-ahead", "labels at or above the rule floor (learned — not the rule baseline)"),
        ("≈ 5–8 days of compute after go-ahead", "frozen"),
        ("Observation bundle", "T"), ("T⁺ / TL⁺ groups on top (30 groups in total)", "when to tighten or loosen; label = the rules at the chosen τ"),
        ("≈ 8–13 days in total", "τ_S ∈ [2, 6], τ_H ∈ [2, 4]; one step per s"),
        ("Rule vs Rule + DRL", "TL"), ("criteria J1–J7 from the trained pools; unseen-attack test (J5), J6 and the exploration check are not coded yet", "thresholds + labels at or above the floor recomputed at the chosen τ"),
        ("pending", "as T"),
        ("D-S12 transfer", "T⁺ / TL⁺"), ("train on 50 UEs → frozen test on 12 UEs (data collected and accepted)", "as T / TL, plus signed log residual, own delay level, 10-window history"),
        ("pending · after design freeze", "as T"),
        ("Final check", "Never learned"), ("collect held-back seeds 4208–4211 (≈ 3 days), then one run of the frozen design", "C_i, D2 and token vetoes; peer median, scale s, N_known"),
        ("pending · after freeze (+ ≈ 3 days)", "fixed"),
        ("Estimates come from group 1's first round (≈ 6–10 h per group) and assume later groups run as fast; analysis and writing time not included.",
         "Attribution: T − Rule = threshold control · TL − T = learned labels · TL⁺ − TL = the observation bundle as a whole (not credited to dynamic thresholds)."),
        ("No Rule vs Rule + DRL result exists yet; the D-50PH numbers on pp. 57–60 are development results on seeds 4200–4207.",
         "T / TL checkpoints are kept only if clean false rejection on the training seeds ≤ the rule (D0). Group 1 = TL with the old observations.")])
set_notes(VER,
  ["This table separates versions that are easy to mix up. The rule version, D0, learns nothing.",
   "F is already learned: it keeps the frozen thresholds but picks labels at or above the rule outcome. So F is not the pure rule baseline.",
   "T learns only the thresholds of the peer check and the dwell test — up or down, inside bounds fixed in advance, at most one step per second — and the label is whatever the rules give at those thresholds. TL learns both the thresholds and the labels, and its labels never go below the rule outcome recomputed at its own thresholds.",
   "T-plus and TL-plus learn the same way but see more: a signed log residual, the node's own delay level and ten windows of history.",
   "So in the comparison, T minus the rule is the effect of threshold control, TL minus T the effect of learned labels, and TL-plus minus TL the effect of the new observations as one bundle — I do not credit that to dynamic thresholds.",
   "The bottom row never learns: the hard vetoes and the references. And a T or TL checkpoint whose clean false rejection on the training seeds is above the rule's is not kept. The first formal group is TL with the old observations."],
  ["這張表把容易混在一起的版本分開。規則版 D0 什麼都不學。",
   "F 已經是學習版：門檻維持凍結值，但判定由策略在規則結果之上選，所以 F 不是純規則基準。",
   "T 只學同儕檢查和停留檢定的門檻：可以調高也可以調低，但只在事先固定的區間內、每秒最多一格；判定就是規則在這組門檻下的結果。TL 門檻和判定都學，而判定不會低於「以它自己選的門檻重算的規則結果」。",
   "T⁺／TL⁺ 的學法一樣，只是多看一些資訊：有正負號的對數殘差、自身延遲水準、10 個窗的歷史。",
   "所以比較時，T 減規則是動態門檻的效果，TL 減 T 是學習判定的效果，TL⁺ 減 TL 是這整組新觀測的效果——不能算成動態門檻的功勞。",
   "最下面一列永遠不學：硬性否決和參照。另外，T 或 TL 的存檔只要在訓練 seed 上的乾淨誤拒率高於規則版，就不採用。第一組正式訓練是 TL、舊觀測。"])

T(CON, [("Correction: The Delay Field Was a Running Mean", "What We Have So Far — and What Is Still Open"),
        ("Found 2026-11-13: ", "Clean data (D-50PH): "), ("ns-3's E2 RLC counters are never reset", "92.5 % of node-windows trusted (fusion v1)"),
        (" — each 1 s report carries a running mean since t = 0, and the cell field is the cell of the last packet", "; 50 UEs with handovers, seeds 4200–4207 are development data"),
        ("Fixed for the peer check (phase 1): ", "List edits: "), ("interval delay rebuilt from consecutive cumulative values", "own-history collateral loss 36.2 % → 24.5 % (v2.1)"),
        (", checked against exact sums in a bypass run — 0 verdict flips in 1,979 node-windows", " — locating plus new trusted anchor information; improved, not solved"),
        ("Effect: ", "Delay lowering: "), ("clean false alarms rose to ≈ 0.10", "the frozen peer check does not react"),
        ("; the peer advantage now starts at ≈ 1 %/s drift; ×1.2–1.5 steps are weak for both references",
         "; in a prespecified 0.5–2 % band a model trained on these attacks does best — a cue exists, not yet shown for our learner"),
        ("Phase 2: ", "Open: "), ("population, peer check and fusion re-run on D-50PH (pp. 57–60); admission, RQ3 and the game", "the game (PSRO group 1 running), admission / RQ3, service time, 4 held-back seeds"),
        (" — pending", ". Not admitting a report ≠ a UE outage or lost PRB: we measure admission and proxy decisions")])
set_notes(CON,
  ["To close the analysis, what the new data supports so far — and what it does not yet.",
   "On clean D-50PH, with fifty UEs and handovers, the handover-aware fusion trusts 92.5 percent of node-windows. These seeds were used during design, so they are development results.",
   "For list edits, the consistency and locating rules work: instead of vetoing the whole field, v2.1 locates the edit, and the collateral loss for the main attacker drops from 36.2 to 24.5 percent. Part of that gain comes from new trusted information — the initial attribution at the anchor — so it is the rule plus the information, not a stronger algorithm alone. About a quarter is still lost.",
   "For delay lowering, the frozen peer check does not react. Inside a prespecified false-alarm band, a model trained on these very attacks does best, so a usable cue exists; whether our learner can use it is exactly what the game has to show, and it has not shown it yet.",
   "Still open: the game, admission and RQ3, the service time, and the four held-back seeds. And one boundary on all of it: what I measure is whether a report is admitted, how much data stays usable, and offline proxy decisions. A report that is not admitted is not a UE losing its connection, and not a measured loss of throughput or PRB."],
  ["分析的最後，整理新資料目前能支持什麼、還不能支持什麼。",
   "乾淨的 D-50PH（50 UE、有換手）上，支援換手的融合把 92.5% 的節點窗判為 trusted。這些 seed 在設計時用過，所以是開發結果。",
   "名單竄改這部分，一致性與定位規則有效：v2.1 不再整場否決，而是定位竄改，主攻擊者造成的連帶損失由 36.2% 降到 24.5%。其中一部分來自新增的可信資訊——錨點的初始歸屬——所以是規則加上新資訊的效果，不只是演算法變強；而且仍有約四分之一損失。",
   "調低延遲這部分，凍結的同儕檢查沒有反應。在事先指定的誤報區間內，用這些攻擊訓練的模型最好，表示資料裡有可用的線索；我們的學習端能不能用到，正是賽局要回答的，目前還沒有證據。",
   "還沒完成的有：賽局、准入與 RQ3、服務時間，以及 4 個保留 seed。另外有一個界線：我量到的是報告有沒有被准入、還剩多少可用資料、以及離線代理決策。報告不准入不等於 UE 斷線，也不是量到的吞吐量或 PRB 損失。"])

# =============== 1. 威脅範圍（6、7、27、86） ===============
T("slide6", [("So in this work, an attacker may physically take over one edge node",
              "So here, an attacker may falsify one edge node's E2 KPM reports"),
             ("the DU can be compromised", "its KPM reports can be falsified")])
N("slide6", [("So in this work, someone physically taking over one edge node is in scope.",
              "So in this work, someone taking over one edge node is in scope — but what it controls is where the KPM report is assembled for E2. RRC and X2 control procedures, such as handovers, stay outside its control; trusting those control events is a research assumption."),
             ("所以在這個研究裡，我把「有人實體拿下一個邊緣節點」納入威脅模型。",
              "所以在這個研究裡，我把「有人拿下一個邊緣節點」納入威脅模型，但它能控制的是組裝 E2 KPM 報表的地方；RRC、X2 這些控制程序（例如換手）不在它的控制範圍內，相信這些控制事件是研究假設。")])
T("slide7", [("one edge node", "one node's KPM reporting"),
             ("Scope: one compromised node; the RIC and other nodes are honest",
              "Scope: one node's KPM reports; control events, RIC, other nodes trusted")])
N("slide7", [("I keep the scope narrow: one compromised node; the RIC and the other nodes are honest.",
              "I keep the scope narrow: the attacker controls where one node assembles its E2 KPM reports. Its RRC and X2 control procedures — handovers, for example — are outside its control; trusting those control events is a research assumption, not something I prove. The RIC and the other nodes are honest."),
             ("我的範圍刻意很窄：只有一個節點被攻陷，RIC 和其他節點是誠實的。",
              "我的範圍刻意很窄：攻擊者控制的是一個節點組裝 E2 KPM 報表的地方；RRC、X2 這些控制程序（例如換手）不在它的控制範圍內，相信這些控制事件是研究假設，不是我證明的。RIC 和其他節點是誠實的。")])
T("slide26", [
              ("bounds the attacker’s control", "edits own KPM only"),
              ("N_known = 30", "N_known")])
N("slide26", [("What limits the attacker is reach: it can only edit its own reports.",
               "What limits the attacker is reach: it can only edit its own KPM reports at the E2 assembly point. RRC and X2 control events, such as handovers, are trusted — that is an assumption."),
              ("第一，攻擊者控制一個 E2 節點，", "第一，攻擊者控制一個 E2 節點組裝 KPM 報表的地方，"),
              ("它只能改自己節點的報告。", "它只能改自己節點的 KPM 報告；RRC、X2 控制事件（例如換手）視為可信，這是假設。"),
              ("三個 xApp 目前是邏輯上的模組，評估用 trace replay 在整合原型上執行，live E2 訂閱和三個獨立部署還沒有完成。",
               "四個 xApp 目前是邏輯上的模組，評估用 trace replay 在整合原型上執行，live E2 訂閱和四個獨立部署還沒有完成。UE 數 N_known 是一般參數；實驗設定在分析章節：50 UE 為主資料、12 UE 為對照。")])
T("slide77", [("Controls one edge node. Legitimate identity, full ability to edit its own reports. White-box knowledge of the verification rules.",
               "Controls where one edge node assembles its E2 KPM reports: legitimate identity, can edit its own KPM reports, knows the rules. RRC / X2 control procedures stay outside its control (assumption)."),
              ("Control the anchor node · control uncompromised nodes · alter the physical world",
               "Control the anchor node · forge RRC / X2 control events · control uncompromised nodes · alter the physical world")])
N("slide77", [("控制一個邊緣節點，身分合法，可以任意編輯自己的上報", "控制一個邊緣節點組裝 E2 KPM 報表的地方，身分合法，可以任意編輯自己的 KPM 上報；RRC、X2 控制程序不在它控制範圍內，這是研究假設"),
              ("他做不到的事：控制錨點節點", "他做不到的事：控制錨點節點、偽造 RRC／X2 控制事件")])

# =============== 2. 名單處置 v2.1（24、31、35、36） ===============
x = rd("slides/slide23.xml")
x = x.replace("<a:t>×1.2–1.5 scaling</a:t>", "<a:t>mean / cov. ×1.2–1.5</a:t>", 1)    # 第一次出現 = KPI Poisoning 欄
wr("slides/slide23.xml", x)
T("slide23", [("Registered-UE register", "List edits (C_i)"),
              ("logged only: names a candidate cell; not used in the decision", "v2.1: locate → that node; else hold (v1: field veto)"),
              ("✓ D2 rule / D1 dwell", "✓ D2 (HO event) / D1 dwell"),
              ("benign / poisoned", "tag; may discard"),
              ("not compared here", "—", 2), ("closed-loop: simulated network + OSC RIC", "closed loop, OSC RIC"),
              ("offline trace replay · proxy steering", "trace replay · proxy steering")])
x = rd("slides/slide23.xml")
t0, t1 = x.index("<a:tbl>"), x.index("</a:tbl>")
x = x[:t0] + x[t0:t1].replace('sz="1400"', 'sz="1050"').replace('sz="1500"', 'sz="1100"').replace('<a:tr h="768188"', '<a:tr h="560000"').replace('<a:tr h="549598"', '<a:tr h="420000"').replace('<a:tr h="355339"', '<a:tr h="330000"') + x[t1:]
wr("slides/slide23.xml", x)
N("slide23", [("【v1.11 修訂】名冊比對（未註冊 ID）目前只記錄候選 cell，不進入判定；新增「評估設定」列，列出 Rogue Cell 之閉環強項與本研究之離線重放。",
               "【v1.23】名單竄改之處置：v1 為整場否決；v2.1 以換手事件與錨點初始歸屬定位，定位到就只處理該節點，定位不到則候選節點暫停准入（hold），解除或逾時。KPI Poisoning 的幅度是把每台 UE KPI 之多變量常態分布的平均與共變異數放大 1.2–1.5 倍再產生，不是逐筆乘倍；其輸出為 benign／poisoned 標記，並提到可丟棄報告。「評估設定」列：Rogue Cell 為閉環，本研究為離線重放。")])
T("slide31", [("violated / not, field-wide → all nodes that window; unregistered IDs: log only",
               "violated / not; P2 locates it (v2.1): extra ID → its cell; missing ID → its trusted cell, else hold the candidates"),
              ("Blind spot: swap k real IDs for k fake ones and the count still adds up · Cost: a violation also excludes honest nodes",
               "Blind spot: swap k real IDs for k fake ones and the count still adds up · Cost: unlocated deletions hold honest nodes (v1 vetoed the whole field)")])
N("slide31", [("交給 P2 的是「違反或沒違反」，而且是整個場域層級；多出來的未登記 ID 可以指向是哪個 cell 回報的。",
               "交給 P2 的是「違反或沒違反」。第一版 v1 是整個場域一起否決；現在的 v2.1 會先定位：多出來的 ID 直接指向回報它的 cell；少掉的 ID 用換手事件和錨點的初始歸屬找它應該在哪個 cell。找得到就只處理那個節點；找不到就把候選節點暫停准入（hold），等證據或逾時。結果在分析章節的融合 v2.1 頁。"),
              ("The output is simply violated or not, for the whole field; unregistered IDs point to the cell that reported them.",
               "The output is violated or not. Version one then vetoed the whole field. In v2.1, P2 first locates the edit: an extra ID points to the cell that reported it; a missing ID is traced, through handover events and the anchor's initial attribution, to the cell that should have reported it. If located, only that node is handled; if not, the candidate nodes are put on hold until the evidence arrives or the hold times out. The results are on the fusion v2.1 slide in the analysis."),
              ("C_i 違反施加於當窗所有節點，攻擊者可藉此使誠實節點一併被排除——此為未量化之代價。",
               "v1 之 C_i 違反施加於當窗所有節點；v2.1 改為定位後處置，剩餘之連帶損失已於 D-50PH 量化（融合 v2.1 頁）。")])
T("slide102", [("load N_known = 30, UE IDs, frozen baselines", "load N_known, UE IDs, frozen baselines"),
               ("≠  →  C violated · r_C + 1", "≠  →  C violated · r_C + 1 · P2 locates it"),
               ("a UE of j skips the anchor?", "a UE's cell change has no arrived HO event?")])
N("slide102", [("If not, the window is violated and the persistence counter goes up.",
                "If not, the window is violated and the persistence counter goes up; which node it points to is worked out in P2 by locating the edit, not by vetoing the whole field."),
               ("the D2 transition rule,", "the D2 check that every cell change is explained by a handover event that has arrived,"),
               ("不相等就判違反，持續計數加一。", "不相等就判違反，持續計數加一；指向哪個節點由 P2 定位，不再整場否決。"),
               ("D2 轉移規則", "D2 檢查（每次換 cell 都要有已到達的換手事件可以解釋）")])
T("slide35", [("[C_i violated]  2nd window in a row / 1st window", "[C_i located to j]  2nd window / 1st window"),
              ("[D2 violated]", "[D2: change not explained]"),
              (" final state = more severe of (rule floor r, DRL choice). It may raise trusted / low-trust, never relax; rejected and abstain stay rule-decided.",
               " T / TL move τ_S, τ_H within bounds; the floor r is recomputed at those τ and TL labels ≥ r. Hard vetoes, abstain and hold stay rule-decided."),
              ("Every window is decided from scratch; only the violation history r_C is kept. Rejected = this report is not used — not proof that the node is malicious.",
               "Fresh decision each window (only r_C kept). Unlocated C_i / D2 anomaly → hold: admission paused until located or explained; not admitted after 1 window. Rejected ≠ proof of malice.")])
# 第 3 條之結果由 rejected 改為 hold（第 3 條為第 2 個 rejected 文字）
x = rd("slides/slide35.xml"); o = "<a:t>rejected</a:t>"
idx = [m.start() for m in re.finditer(re.escape(o), x)]
j = x.index("<a:t>[D2: change not explained]</a:t>"); k = min(i for i in idx if i > j)
x = x[:k] + "<a:t>hold (source + target)</a:t>" + x[k + len(o):]; wr("slides/slide35.xml", x)
N("slide35", [("Rule 2, the population check: rejected on the second window in a row, low-trust on the first. Rule 3, a D2 violation, rejected.",
               "Rule 2, the population check, now applies to the node the edit is located to: rejected on the second window in a row, low-trust on the first. Rule 3, a cell change that no arrived handover event explains, puts its source and target on hold. Whenever an anomaly cannot be located, the nodes in scope are put on hold: admission is paused while P2 waits for evidence, released if the edit is located or explained, and not admitted if one window passes. Hold is a use decision, not a trust state and not a proven violation. This replaces the field-wide veto of version one."),
              ("The green box is where the game enters: the learned detector may escalate a low-trust or trusted floor, over windows, but never relax it. Rejected rows cannot go higher, and abstain stays a rule decision.",
               "The green box is where the game enters. In T and TL the learned policy first moves the peer and dwell thresholds within bounds fixed in advance — up or down, one step per second — and the rule floor is recomputed at those thresholds; in TL it then picks the floor or a stricter label. The hard vetoes, abstain and hold are not touched, and a checkpoint whose clean false rejection exceeds the rule's is not kept."),
              ("第 2 條人數檢查：連續第二個窗 rejected，第一個窗 low-trust。第 3 條 D2 違反：rejected。",
               "第 2 條人數檢查，現在作用在定位到的節點：連續第二個窗 rejected，第一個窗 low-trust。第 3 條，換 cell 卻沒有已到達的換手事件可以解釋：來源與目的節點暫停准入（hold）。任何定位不到的異常，範圍內的節點都先 hold：等待證據期間暫停准入，能定位或被解釋就解除，一窗內釐清不了才不准入。hold 是使用決策，不是信任狀態，也不代表已證實違規。這取代 v1 的整場否決。"),
              ("綠色框是賽局進來的位置：學習型偵測端可以跨窗把 low-trust 或 trusted 的下限升級，但不能放寬；已經 rejected 的無法再升，abstain 仍由規則決定。",
               "綠色框是賽局進來的位置。T 和 TL 先在事先固定的區間內調同儕與停留門檻（可升可降、每秒一格），規則下限依新門檻重算；TL 再在下限或更嚴之間選判定。硬性否決、abstain 和 hold 都不動；乾淨誤拒率高於規則版的存檔不採用。")])

# =============== 3. D2（33、35、40、78） ===============
T("slide33", [("anchor", "HO event"), ("✓ via an anchor window", "✓ explained by a HO event"), ("✗ skips the anchor", "✗ no event explains it"),
              ("Asks: does a cell change skip the anchor?", "Asks: is each cell change explained by an arrived handover event?"),
              ("Reference: handover events (D-50PH); 1 s may miss an anchor visit", "Reference: control-plane HO events (trusted; ≤ 1 window late)"),
              ("Used in Procedure B: D2 may reject on its own; D1 alone gives low-trust; it needs S_i to reach rejected",
               "Used in Procedure B: an unexplained D2 change → hold; D1 alone gives low-trust and needs S_i to reach rejected")])
N("slide33", [("D2 是規則：換 cell 時有沒有跳過錨點的窗？在我們實驗的拓樸裡，NR 之間的移動會經過錨點，所以這是場域特定的規則，不是 5G 通用的移動定律。它交給 P2 的是「違反或沒違反」。",
               "D2 是規則：每一次 serving cell 改變，有沒有一筆已經到達的換手控制事件可以解釋？控制端參與換手，不代表報表上一定會出現一秒的 LTE 過渡，所以我不再用「有沒有經過錨點窗」。換手事件可能晚一個窗才到，所以會等一個窗。它交給 P2 的是「違反或沒違反」。"),
              ("這兩種證據在判定時的份量不同：D2 可以單獨拒絕，D1 不行。",
               "這兩種證據在判定時的份量不同：解釋不了的 D2 改變會讓相關節點暫停准入（hold），D1 單獨不能拒絕。"),
              ("D2 is a rule: does a cell change skip the anchor window? In our evaluated topology, NR-to-NR moves pass through the anchor — so this is a rule of that topology, not a general 5G law. It returns violated or not.",
               "D2 is a rule: is every serving-cell change explained by a handover control event that has arrived? The control plane takes part in a handover, but that does not mean the reports must show a one-second LTE transit, so I no longer ask whether the change passed through the anchor. An event may arrive one window late, so D2 waits one window. It returns violated or not."),
              ("They carry different weight later: D2 can reject on its own, D1 cannot.",
               "They carry different weight later: an unexplained D2 change puts the nodes involved on hold by itself; D1 alone cannot reject."),
              ("【v1.11 修訂】D2 改稱情境特定之轉移一致性檢查：30 UE 資料無合法換手，偵測屬設計必然；D-50PH 改用換手事件；1 秒取樣可能漏掉短暫之錨點過渡。",
               "【v1.23】D2 定義：歸屬變化須有已到達之換手控制事件可解釋（D-50PH，Δ_E = 1 窗）；舊版「須經錨點窗」為 30 UE 情境之規則，已不使用。換手事件之真實性與完整性為假設。")])
T("slide39", [("no anchor skip", "every change explained"), ("must pass the anchor", "change ↔ HO event"),
              ("today: one fixed threshold", "T / TL: τ_S moves in [2, 6]"), ("today: fixed thresholds", "T / TL: τ_H moves in [2, 4]"),
              ("E9b: 0.42 clean false alarms (target 0.11) · E9c: a harmless field-wide +10 % shift alarms on 0.70 of windows (peer reference 0.10)",
               "C3 on D-50PH (0.5–2 % band): trained on lowering it wins on lowering (+0.56 lift); raise-trained it wins only on raising — it needs attack samples and their direction")])
N("slide39", [("a UE cannot skip the anchor", "a cell change has a handover event or not"),
              ("Today they use fixed thresholds, so an attacker can sit just below them. That is where a learned decision may help.",
               "With fixed thresholds an attacker can sit just below them. That is where learning may help: in T and TL the thresholds move both ways within fixed bounds, and in TL the labels are learned too."),
              ("And why not a simple classifier: after the measurement correction it alarms on 42 percent of clean windows, and a harmless field-wide ten-percent shift pushes that to 70 percent, while the peer reference stays near 0.10.",
               "And why not just a classifier? On D-50PH, compared inside the same 0.5 to 2 percent clean-alarm band, a supervised model trained on the lowering attacks is best on lowering, and an LSTM trained the prior-work way on raised delays is best on raising. So a classifier can win — but only for the attack types and the direction it was trained on."),
              ("UE 能不能跳過錨點", "換 cell 有沒有換手事件可以解釋"),
              ("鄰居檢查和停留檢查是程度性的，現在用固定門檻，攻擊者可以剛好待在門檻下面，這才是學習決策可能幫上忙的地方。",
               "鄰居檢查和停留檢查是程度性的，固定門檻下攻擊者可以剛好待在門檻下面，這才是學習可能幫上忙的地方：T 和 TL 在固定區間內雙向調門檻，TL 另外學判定。"),
              ("至於為什麼不用分類器：量測語意修正後，它在乾淨資料的誤報率是 0.42；全場域一起良性上升 10% 時升到 0.70，鄰居參照則在 0.10 左右。",
               "至於為什麼不直接用分類器：D-50PH 上在相同的 0.5%–2% 乾淨誤報區間比較，用調低攻擊訓練的監督式模型在調低方向最好，以前作方式只用調高訓練的 LSTM 在調高方向最好。所以分類器可以贏，但只限它訓練過的攻擊型態和方向。")])
T("slide28", [(" load trust anchors from DB — N_known = 30, registered UE IDs, frozen baselines", " load trust anchors from DB — N_known, registered UE IDs, frozen baselines"),
              ("        if a UE of j teleports (D2 rule):  D2_j = violated", "        if a UE of j changes cell with no arrived HO event:  D2_j = violated")])

# =============== 4. 門檻雙向有界（14、15、16、38、41、47） ===============
T("slide14", [("Added after WUT:  R6 least privilege — every report and request is authorized against its scope  ·  R7 a learned component may tighten a rule outcome, never relax it",
               "Added after WUT:  R6 least privilege — every report and request is authorized against its scope  ·  R7 learned thresholds stay in fixed bounds; hard vetoes are never relaxed")])
N("slide14", [("R7: a learned component may make a decision stricter than the rules, never more permissive — that keeps the fail-closed principle of R3 when learning enters.",
               "R7 has two layers. A learned component may move the graded thresholds both ways, but only within bounds fixed in advance, and its clean false-rejection rate may not exceed the rules'. What it can never do is relax a hard veto — population, D2, token — or label below the rule outcome at its own thresholds. That keeps the fail-closed principle of R3 when learning enters."),
              ("R7：學習元件只能讓判定比規則更嚴，不能更寬鬆，這樣學習加入後仍保有 R3 的 fail-closed 原則。",
               "R7 分兩層：學習元件可以雙向調整程度性的門檻，但只在事先固定的區間內，而且乾淨誤拒率不能高於規則版；它不能做的是放寬硬性否決（人數、D2、token），也不能讓判定低於「它自己選的門檻下的規則結果」。這樣學習加入後仍保有 R3 的 fail-closed 原則。")])
T("slide15", [(" — and can a policy that may only tighten the rules move the boundary?", " — and can a learned policy with bounded thresholds move the boundary?")])
N("slide15", [("and whether a policy that may only tighten the rules can move that boundary.",
               "and whether a learned policy — thresholds moved within fixed bounds, hard vetoes untouched — can move that boundary."),
              ("一個只能讓規則更嚴的學習決策，能不能把邊界往前推？", "一個只能在固定區間內調門檻、不能放寬硬性否決的學習決策，能不能把邊界往前推？")])
T("slide16", [("A learning attacker probes the checks; a DRL policy that can only tighten rule outcomes is trained against it in PSRO rounds.",
               "A learning attacker probes the checks; a DRL policy that moves thresholds within bounds, never relaxing hard vetoes, is trained against it in PSRO rounds."),
              ("only ↑", "bounded ↕"), ("D-50PH · first results pp. 57–60", "D-50PH · first results (Analysis)")])
N("slide16", [("— first results on D-50PH, pages 57 to 60.", "— first results on D-50PH in the Analysis part."),
              ("and a policy that may only tighten the rules is trained against it.", "and a policy that adjusts thresholds within bounds, without relaxing the hard vetoes, is trained against it."),
              ("and under a rule floor.", "and under bounded thresholds with a recomputed rule floor."),
              ("D-50PH 第一批結果在第 57–60 頁。", "D-50PH 第一批結果在分析章節。"),
              ("再訓練一個只能讓規則更嚴的決策來對抗它。", "再訓練一個在限定區間內調門檻、不能放寬硬性否決的決策來對抗它。"),
              ("而且受規則下限約束。", "而且門檻有界、判定不低於重算後的規則下限。"),
              ("【v1.11 修訂】C4 依 eval_final：事先登錄之主判準（同乾淨誤拒下之 rejected 偵測率）未達成；非 trusted 偵測率之事後比較亦不成立（橫軸更正後不可比較，§13）。攻擊範圍只限延遲竄改。",
               "【v1.23】30 UE 之 eval_final（主判準未達成）已封存、論文不引用；D-50PH 之 C4 結果待 PSRO。學習型攻擊者之範圍只限延遲竄改。")])
T("slide29", [("The most severe matching rule decides; a learned policy may only tighten it (planned)", "The most severe matching rule decides; a learned policy moves thresholds within bounds (planned)")])
T("slide37", [("DRL inside P2 — only stricter than the rules", "DRL inside P2 — bounded thresholds, hard vetoes fixed")])
N("slide37", [("a learning detector inside P2 that may only be stricter than the rules,", "a learning detector inside P2 that moves thresholds within fixed bounds and never relaxes a hard veto,"),
              ("P2 裡只能比規則更嚴的學習偵測端", "P2 裡在固定區間內調門檻、不能放寬硬性否決的學習偵測端")])
T("slide40", [("The Rule Floor: The Policy May Only Escalate", "The Rule Floor Under T / TL: Bounded Thresholds"),
              ("Escalate only", "Floor recomputed"), ("never ↓", "never below floor"),
              ("cannot relax a rule", "τ moves both ways, in bounds"), ("floor = the rule table’s outcome", "floor = rule table at the chosen τ")])
set_notes("slide40",
  ["This is how the learned policy is kept safe, in two layers.",
   "First, the hard vetoes — population, D2 and token. If one fires, the rules decide and the policy is not asked.",
   "Second, the graded evidence. In T and TL the policy chooses the peer and dwell thresholds — both ways, but only inside bounds fixed in advance and at most one step per second — and the rule table is recomputed at those thresholds. That recomputed outcome is the floor. In TL the policy then picks the floor or a stricter label, never below it; in MaskablePPO this is an action mask. So the thresholds may loosen within their bounds, but the hard vetoes and the floor at the chosen thresholds cannot be relaxed. A checkpoint whose clean false rejection on the training seeds is above the rule's is not kept.",
   "On the right is what the policy sees: the recent windows of evidence and its own past actions. It is not given the peer median or the scale — those stay references.",
   "What it is for: a node whose residual creeps up window after window, which a one-window rule cannot see. The ablation with a floor of hard vetoes only shows what the rule floor buys."],
  ["這頁說明學習決策怎麼保持安全，分兩層。",
   "第一層是硬性否決：人數、D2、token。觸發就由規則決定，不問策略。",
   "第二層是程度性證據。T 和 TL 先選同儕與停留門檻——可升可降，但只在事先固定的區間內、每秒最多一格——規則表依這組門檻重算，得到的結果就是下限。TL 再在下限或更嚴之間選判定，不能低於下限；在 MaskablePPO 裡就是 action mask。所以門檻可以在區間內放寬，但硬性否決和「所選門檻下的下限」都不能放寬。訓練 seed 上乾淨誤拒率高於規則版的存檔不採用。",
   "右邊是策略看得到的：最近幾窗的證據和自己過去的決策；看不到 peer 中位數和尺度，那些維持為參照。",
   "用途是抓一窗一窗慢慢爬的節點，這是單窗規則看不到的。下限只有硬性否決的消融版本，用來量出規則下限的價值。"])
T("slide98", [("irregular rows × 10 random seeds on 56 sequences. Rule + DRL may only escalate above the rule floor.",
               "irregular rows × 10 random seeds on 56 sequences. Rule + DRL: thresholds within bounds, labels ≥ the rule floor at those thresholds.")])
N("slide98", [("DRL may only escalate above the rule floor.", "DRL moves the thresholds within fixed bounds and labels at or above the rule outcome at those thresholds; its clean false rejection is reported next to the rule's."),
              ("DRL 只能在規則之上更嚴。", "DRL 在固定區間內調門檻，判定不低於該門檻下的規則結果；兩者的乾淨誤拒率並列報告。")])

# =============== 5. 30 UE 殘留（34、49） ===============
T("slide34", [("N_known = 30 · UE IDs · frozen baselines", "N_known · UE IDs · frozen baselines")])
N("slide34", [("In the 30-UE data this never happened: zero counterexamples in 2,400 windows.", "This is one reason a lost report matters; on D-50PH its effect is part of the clean baseline in the analysis."),
              ("30 UE 資料中沒有發生過：2,400 個窗零反例。", "這是報告遺失會有影響的原因之一；它在 D-50PH 上的效果包含在分析章節的乾淨基線裡。"),
              ("完整的 if/else 在第 28 頁。", "完整的 if/else 在附錄。")])
T("slide46", [("Machine A — single VM · Ubuntu 22.04 · Xeon Silver 4110, 4 vCPU — D-30 collection and rule-based verification (Chapter 4)",
               "Machine A — single VM · Xeon Silver 4110, 4 vCPU — first 30-UE runs (archived) and the FlexRIC attempt; the same stack now runs on B"),
              ("ns-3.38 (ns-O-RAN) · scenario-three · configuration 1", "ns-3.38 (ns-O-RAN, patched) · scenario-three · configuration 1 · handover on"),
              ("D-30", "D-50PH"), ("8 seeds × 300 s", "8 seeds × 300 s · 50 UEs (main)"), ("(2,400 windows) · 30 UEs", "D-S12: 12 UEs (control)"),
              ("D-30 copy (read-only)", "D-50PH (read-only)"),
              ("Machine B — i7-14700 · CPU only · PyTorch 2.5.1+cpu — game (E19)", "Machine B — i7-14700 · CPU only — data, replay, game (E30)"),
              ("PSRO — 6 runs, each trained separately", "PSRO — F / T / TL groups; group 1 (TL) running"),
              ("each run: own process and seed · ≤ 6 rounds", "each group: one view × one training seed · ≤ 12 rounds"),
              ("then A-BR: 48 attacker best responses (8 per run) → final eval", "then evaluation on test seeds and unseen (E29) attacks"),
              ("replays D-30 through the rule-based verification (severity order) = the detector's floor", "replays D-50PH through fusion v2.1 (severity order) = the detector's floor"),
              ("Cross-machine check (before training)", "Checks before training (fusion v2.1)"),
              ("✓ G1–G4, S1–S2: same numbers as Machine A", "✓ G-0…G-5, C-1, C-6…C-9 pass"),
              ("✓ V1: RQ3 reproduced — 2.236 % / 46.209 % / 8.292 %; clean false rejections 159 / 15,534", "✓ round 0 = independent reference (G4)"),
              ("✓ E12 and E14 reproduced", "✓ mutation test: 7 injected defects caught"),
              ("✓ V2: payoff tables of the 6 runs bit-identical on re-evaluation", "✓ speed-up bit-identical · interrupted run resumes identically"),
              ("↩ results copied back to A (1,135 files, sha256-checked)", "↩ results copied to A, sha256-checked"),
              ("30-UE setup · D-50PH now runs on Machine B", "D-50PH main · D-S12 control")])
set_notes("slide46",
  ["The bench is two machines.",
   "Machine A, the Xeon VM, produced the first 30-UE runs, which are archived and not used in the thesis, and it is where I tried a live FlexRIC connection: E2 Setup succeeded, but the RIC Indication path never completed — that is the dashed path. All data in the thesis come from offline E2 file logging.",
   "The same stack — ns-O-RAN, that is ns-3.38 with the mmWave and O-RAN modules, patched for per-cell counters and handovers, with seven gNBs and one LTE anchor — now runs on Machine B. It produced D-50PH, eight seeds of 300 seconds with fifty UEs, which is the main data, and D-S12 with twelve UEs as the control. The UE count is a parameter of the method; these two sets are the experimental settings.",
   "Machine B also runs the verification replay and the game. The game replays D-50PH through the frozen fusion v2.1. Before any formal training, the environment checks, the round-zero comparison against an independent reference and a mutation test with seven injected defects all passed, the faster code gives bit-identical results, and an interrupted run resumes identically. The first formal group, TL, is running.",
   "No machine simulates RIC concurrency load; timing is measured separately."],
  ["測試環境有兩台機器。",
   "A 機（Xeon 虛擬機）產生了最早的 30 UE 資料，已封存、論文不使用；我也在 A 機試過連 FlexRIC：E2 Setup 成功，但 RIC Indication 路徑沒有走通，就是圖上的虛線。論文的資料全部來自離線的 E2 file logging。",
   "同一套環境——ns-O-RAN，也就是 ns-3.38 加 mmWave 與 O-RAN 模組，並修改為每 cell 計數與支援換手，模擬七個 gNB 和一個 LTE 錨點——現在在 B 機執行，產生 D-50PH（八個 seed、每個 300 秒、50 UE，主資料）和 D-S12（12 UE，對照）。UE 數是方法的一般參數，這兩組是實驗設定。",
   "B 機也跑驗證回放和賽局。賽局用凍結的融合 v2.1 回放 D-50PH。正式訓練前，環境檢查、第 0 輪與獨立對照的比對、注入 7 個缺陷的突變測試都通過，加速版結果逐位相同，中斷後續跑也與不中斷相同。第一組正式訓練（TL）正在跑。",
   "兩台都沒有模擬 RIC 的併發負載；運算時間另外量測。"])

# =============== 6. 實作層級（28、30、34、36、37） ===============
dash("slide27", "Authorization Server")
for s in ("slide34", "slide35", "slide36"):
    dash(s, "AuthZ")
dash("slide30", "AuthZ Server")
T("slide27", [("P1 Detection, every aligned 1 s window:", "Implementation level:"),
              (" (1) receive KPM + token → (2) check token scope and expiry → (3) align to one window (no report → n/a) → (4) compute C_i population · S_i peers · H_i transitions → (5) evidence + availability to P2, raw records to DB. Start-up: load trust anchors once. Workflow: after the P1 sequence · pseudo-code: backup",
               " solid = runs in the trace-replay prototype (four xApps as logical modules in one process; DB and Resource Termination in-process) · dashed = proposed, unit-tested only (OAuth server) · IF / LSTM = comparison baselines, not on the P1 path")])
N("slide27", [("It is emulated at the logical layer.", "It is emulated at the logical layer and unit-tested only — that is why it is drawn dashed. The solid parts run in the trace-replay prototype, as logical modules in one process, not as separately deployed xApps on a live RIC; IF and LSTM are comparison baselines, not steps of P1."),
              ("這一層是邏輯層模擬。", "這一層是邏輯層模擬，只做過單元測試，所以畫成虛線。實線部分在 trace replay 原型中執行，是同一個行程裡的邏輯模組，不是 live RIC 上分別部署的 xApp；IF 和 LSTM 是比較用的基線，不是 P1 的必經步驟。")])
T("slide30", [("Logical-layer emulation — no claim that O-RAN mandates OAuth on E2.", "Logical-layer emulation, unit-tested only (not in the replay pipeline) — no claim that O-RAN mandates OAuth on E2.")])

# =============== 7. 舊數字（42）與文獻（21、46、50） ===============
T("slide41", [("Almost every", "[pending]"),
              ("steering decision is lured by scripted attacks when nothing is verified (RQ3)", "how often the lure wins without verification — to be measured on D-50PH (RQ3)"),
              ("fixed scaling [13] · optimised perturbation [14]", "magnitude after [13] · optimised perturbation [14]")])
N("slide41", [("With nothing verified, scripted versions win almost every steering decision.", "How often that lure wins without verification is still to be measured on D-50PH; the earlier 30-UE number is withdrawn."),
              ("完全沒有驗證時，腳本式攻擊幾乎贏走每一次 steering 決策。", "沒有驗證時誘導成功的比例，D-50PH 上還沒有量；30 UE 的舊數字已撤回。")])
T("slide20", [("Inject KPIs scaled ×1.2–1.5 (emulator, 50 UEs, 3 gNBs)", "Amplify each UE's KPI mean and covariance ×1.2–1.5, then replace its KPIs (emulator, 50 UEs, 3 sites)"),
              ("Says \"poisoned\" — not what to do next", "Tags reports benign / poisoned (discarding is one option) — no localisation, admission or cost evaluation")])
N("slide20", [("How: they inject KPIs scaled by 1.2 to 1.5 in an emulator and train an LSTM on each UE's normal KPI pattern; detection lands between 62 and 99 percent.",
               "How: in an emulator, they fit a multivariate normal to each selected UE's KPIs, amplify its mean and covariance by 1.2 to 1.5, and replace the real KPIs with the amplified values; an LSTM learns each UE's normal pattern, and detection lands between 62 and 99 percent. My delay attacks multiply single values, so I only borrow their magnitude range, not their generation method."),
              ("And the output just says \"poisoned\" — not what to do next.",
               "And the output is a tag — benign or poisoned — before the data reaches the xApps; they mention discarding poisoned reports as one policy. What is not there is locating the source, deciding admission, and measuring what that costs — that is my gap."),
              ("做法是在模擬器裡把 KPI 放大 1.2 到 1.5 倍注入，再用 LSTM 學每台 UE 正常的 KPI 模式，偵測率 62% 到 99%。",
               "做法是在模擬器裡對每台選中的 UE 擬合 KPI 的多變量常態分布，把平均和共變異數放大 1.2 到 1.5 倍，再用放大後的值取代原本的 KPI；用 LSTM 學每台 UE 正常的 KPI 模式，偵測率 62% 到 99%。我的延遲攻擊是逐筆乘倍，所以只參考它的幅度，不是相同的生成方法。"),
              ("而且它只說「被毒化了」，沒說接下來怎麼處理。",
               "而且它的輸出是在資料交給 xApp 前標記 benign 或 poisoned，並提到可以丟棄被毒化的報告；它沒有做的是定位來源、決定准入、量化這樣做的代價，這才是我的缺口。")])
T("slide97", [("as a Poisson process (on 10 s, off 20 s)", "on ≥ 3 s + geometric (mean 10 s), off mean 20 s"),
              ("fixed scaling [13]", "magnitude range from [13]"),
              ("The attacker changes only the delay field of its own KPM report; the field (ns-O-RAN trace) is not changed — offline injection. Settings: p. 49.",
               "The attacker changes only the delay field of its own KPM report; the field (ns-O-RAN trace) is not changed — offline injection. Settings: Analysis part.")])
N("slide97", [("burst starts follow a Poisson process, with bursts of about 10 seconds and gaps of about 20 seconds",
               "each burst lasts at least 3 seconds plus a geometric extra — about 10 seconds on average — and each gap about 20 seconds, drawn the same way; this is a discrete-time on/off schedule, not a Poisson process"),
              ("The exact settings are on page 49.", "The exact settings are in the Analysis part. The step sizes take their range from KPI Poisoning [13], not its generation method."),
              ("每段攻擊的起點是 Poisson 過程，平均攻 10 秒、停 20 秒", "每段攻擊至少 3 秒、再加幾何分布的長度，平均攻 10 秒、停 20 秒；這是離散時間的開關排程，不是 Poisson 過程"),
              ("詳細設定在第 49 頁。", "詳細設定在分析章節。階躍的幅度範圍參考 KPI Poisoning [13]，不是相同的生成方法。")])
T("slide99", [("nodes arrive (Poisson)", "nodes arrive (geometric gaps)"),
              ("on 3 + geometric (mean 10 s), off 3 + geometric (mean 20 s): burst starts form a Poisson process",
               "on 3 + geometric (mean 10 s), off 3 + geometric (mean 20 s): a discrete-time on / off schedule")])
N("slide99", [("compromised nodes arrive as a Poisson process — the gold ticks —", "compromised nodes arrive with geometric gaps — the gold ticks —"),
              ("被攻陷的節點依 Poisson 過程陸續出現", "被攻陷的節點以幾何分布的間隔陸續出現")])

# =============== 8. 結果頁（58、59、60）與狀態頁（44、45、54、55、56） ===============
T("slide45", [("First results on D-50PH: 50 UEs with handovers (30-UE pages kept for reference)", "First results on D-50PH: 50 UEs with handovers (30-UE pages moved to backup)")])
T("slide104", [("Peer Check on D-50PH: Lowering Raises No Alarm", "Lowering Delay Does Not Increase Alarms")])
T("slide105", [("Same False-Alarm Comparison (C3) on D-50PH", "Comparison Within a Prespecified False-Alarm Band")])
N("slide105", [("Same data, same attacks, and — the condition the committee will check — the same false-alarm level.",
                "Same data, same attacks, and the condition the committee will check: a false-alarm band fixed in advance, 0.5 to 2 percent. Near, not identical — methods inside the band still differ in their clean alarm rate."),
               ("同資料、同攻擊，而且是口試委員一定會檢查的條件：相同誤報水準。",
                "同資料、同攻擊，而且是口試委員一定會檢查的條件：事先指定的誤報區間 0.5% 到 2%。是接近，不是完全相同，區間內各方法的乾淨誤報仍有差異。")])
T("slide106", [("v2 locates the edit from handover records and holds what it cannot locate (a delayed reject). Fabrication: collateral ",
                "v2 locates the edit from handover records; unlocated → hold (admission paused, not a verdict). Fabrication: collateral "),
               ("v2.1 adds the initial attribution recorded at the anchor (Δ_A = 0, now frozen): own-history case 36.2 % → ",
                "v2.1 adds trusted anchor information (initial attribution; Δ_A = 0, frozen): own-history case 36.2 % → ")])
N("slide106", [("if not, the candidates are held, which in practice is a reject one window later.",
                "if not, the candidates are put on hold: their admission is paused while we wait for evidence. A hold is released if the edit is located or explained; if one window passes without that, the report is not admitted. It is not a proven violation, and it does not always end in rejection."),
               ("v2.1 adds the initial attachment recorded at the anchor, shown in the right-hand chart.",
                "v2.1 adds new trusted information: the initial attachment recorded at the anchor, shown in the right-hand chart. So the gain comes from that information together with the locating rule, not from a stronger algorithm alone."),
               ("找不到就把候選節點暫停（hold），實際上等於晚一窗拒絕。",
                "找不到就把候選節點暫停准入（hold），等待釐清：能定位或被解釋就解除，一窗內釐清不了才不准入。hold 不代表已經證實違規，也不一定最後會被拒絕。"),
               ("v2.1 補上錨點記錄的初次連線，就是右邊這張圖。",
                "v2.1 新增了可信資訊——錨點記錄的初次連線，就是右邊這張圖；所以改善來自這項資訊加上定位規則，不只是演算法變強。")])
T("slide43", [("stop when NashConv ≤ 5 % of round 1, else at 12 rounds (E30) — D-50PH runs pending", "stop when NashConv ≤ 5 % of round 1, else at 12 rounds (E30) — group 1 running"),
              ("What we claim", "What we ask"),
              ("an equilibrium of the restricted game (general-sum: two payoff tables) — not a global guarantee; outside the pool: a new attacker best response vs the final mix",
               "does a new attack work? does the updated detector recover? at what cost? — NashConv is only the stop rule, not proof of success"),
              ("Round 0 = Chapter 4 (D0 rules vs A0 scripted) · spec E19 v2 confirmed before any training run (Nov 8–9)",
               "Round 0 = D0 rules vs A0 scripted · E30 spec frozen before any formal run (Nov 19–20) · fusion v2.1 frozen Nov 29")])
set_notes("slide43",
  ["Two learners trained one after the other can chase each other in circles — the detector learns the new attack and forgets the old one. So training follows PSRO, the policy-space response oracle.",
   "Each side keeps a pool. Round zero is the rule baseline against the scripted attacks. In each round we play every detector against every attacker, solve the payoff table for a mix of each pool, train one new best response with PPO against the other side's mix, and add it to its pool.",
   "We stop when NashConv falls to five percent of its round-one value, or after twelve rounds. But NashConv is only the stopping rule and a side indicator. Since the November 19 meeting, the main questions are three: does a new attacker strategy actually work against the current detector; after the detector updates, does it recover; and at what cost — clean false rejections and delay. A small NashConv does not show that training succeeded, or that unseen attacks are covered.",
   "Each best response trains for at most 300,000 steps and keeps the best checkpoint on the training seeds — a rule set after a learning-curve test and marked post hoc. The first formal group on D-50PH is running. PSRO itself is not my contribution; it was already used with a false-alarm cost for false-data detection [22]."],
  ["兩個學習者如果只是輪流訓練，可能會互相追著跑：偵測端學會新攻擊，卻忘了舊的。所以訓練用 PSRO。",
   "雙方各有一個策略池。第 0 輪是規則版基線對上腳本攻擊。每一輪讓所有偵測端和所有攻擊者兩兩對打，填出報酬表，解出每個池子的混合，再用 PPO 對另一方的混合訓練一個新的最佳回應，加進池子。",
   "NashConv 降到第 1 輪的 5% 以下就停，最多 12 輪。但 NashConv 只是停止規則和輔助指標。11 月 19 日會議之後，主要問題是三個：新的攻擊策略對目前的偵測端是否真的有效；偵測端更新之後能不能恢復；代價是多少——乾淨誤拒和延遲。NashConv 小，不代表訓練成功，也不代表沒見過的攻擊都防得住。",
   "每個最佳回應至多訓練 30 萬步，以訓練 seed 驗證並保留最佳存檔，這是看過學習曲線後才定的，標為事後修正。D-50PH 上第一組正式訓練正在跑。PSRO 本身不是我的貢獻，已有人用在含誤報成本的假資料偵測 [22]。"])
T("slide44", [("Success = all three", "What we ask (E30)"),
              ("at the same clean false-rejection rate", "does a new attacker strategy work? (J1)"),
              ("better detection vs delay than B1–B3", "does the updated detector recover it? (J2, J3; forgetting J7)"),
              ("no extra alarms under a benign field-wide shift (E9c)", "at what cost: clean false rejection ≤ rule, delay, unseen attacks (J5)")])
set_notes("slide44",
  ["What will the learned detector be compared with? The baselines stay: the rule-based L2, the persistence rule, the D1 threshold grid and the supervised classifier. The hand-written Q4 oracle is a reference point for the attacker, not a proven bound.",
   "What counts as success follows the November 19 decision. Not an equilibrium, but three questions. Is a new attacker strategy effective against the current detector? After the detector updates, does it recognise and recover from it — without forgetting the old attacks? And at what cost: its clean false rejection may not exceed the rule's, and I report the delay and the result on attacks that never entered the pool.",
   "If a learned attacker does far better than Q4, I check for leaked information first. The earlier 30-UE run is archived; D-50PH results come after the first group."],
  ["學習偵測端要跟誰比？基準不變：規則版 L2、持續窗規則、D1 門檻格點，以及監督式分類器。手寫的 Q4 oracle 是攻擊者的參考點，不是證明過的上界。",
   "什麼算成功，依 11 月 19 日的決定，不是收斂到均衡，而是三個問題：新的攻擊策略對目前的偵測端有沒有效？偵測端更新後能不能辨識並恢復，而且不忘掉舊攻擊？代價是多少：乾淨誤拒率不能高於規則版，另外報延遲，以及對從沒進過策略池的攻擊的結果。",
   "如果學習攻擊者遠超過 Q4，先查是不是資訊外洩。30 UE 的舊結果已封存；D-50PH 的結果等第一組跑完。"])
T("slide96", [("Correction: The Delay Field Was a Running Mean", "What the Delay Field Measures Now (Corrected Nov 13)"),
              ("population, peer check and fusion re-run on D-50PH (pp. 57–60); admission, RQ3 and the game", "population, peer check and fusion re-run on D-50PH (next pages); admission, RQ3 and the game")])
N("slide96", [("population, peer check and fusion are re-run on pages 57 to 60; admission, RQ3 and the game are pending.", "population, peer check and fusion are re-run in the next pages; admission, RQ3 and the game are pending."),
              ("第二階段會用每 cell 歸屬重收資料，全部重跑。", "第二階段已用每 cell 歸屬重收為 D-50PH：人數、同儕檢查與融合在後面幾頁；准入、RQ3 和賽局尚待完成。")])
T("slide101", [("E30 port, new observation bundle T⁺ / TL⁺, delay-only training pool", "E30 port; T⁺ / TL⁺ bundle built (group 1 uses the old observations); delay-only training pool")])
N("slide101", [("The game has been ported to the new data with the new observation bundle.",
                "The game has been ported to the new data. The new observation bundle, T-plus and TL-plus, is built and checked, but the first formal group uses the old observations; the plus groups come later."),
               ("賽局已接到新資料並換上新觀測組。", "賽局已接到新資料；新觀測組（T⁺／TL⁺）已建好並通過檢查，但第一組正式訓練用的是舊觀測，新觀測組之後才跑。")])
T("slide107", [("No Rule vs Rule + DRL result exists yet; the D-50PH numbers on pp. 57–60 are development results on seeds 4200–4207.",
                "No Rule vs Rule + DRL result exists yet; the D-50PH numbers in the Analysis part are development results on seeds 4200–4207.")])
for f in ("slide101", "slide107"):                     # 表格放大
    x = rd(f"slides/{f}.xml"); t0, t1 = x.index("<a:tbl>"), x.index("</a:tbl>")
    x = x[:t0] + x[t0:t1].replace('sz="1050"', 'sz="1300"') + x[t1:]
    x = x.replace('sz="1100"', 'sz="1300"').replace('sz="1150"', 'sz="1300"')
    assert x.count('y="4133088"') == 1 and x.count('y="4023360"') == 2
    x = x.replace('y="4133088"', 'y="5350000"').replace('y="4023360"', 'y="5240000"')     # 註腳框移到表格下方
    wr(f"slides/{f}.xml", x)
x = rd(f"slides/{VER}.xml"); t0, t1 = x.index("<a:tbl>"), x.index("</a:tbl>")
x = x[:t0] + x[t0:t1].replace('sz="1050"', 'sz="1300"') + x[t1:]
wr(f"slides/{VER}.xml", x.replace('sz="1100"', 'sz="1300"').replace('sz="1150"', 'sz="1300"'))

# =============== 9. 頁序與隱藏 ===============
pres = rd("presentation.xml"); rels = rd("_rels/presentation.xml.rels")
rid2f = {re.search(r'Id="(\w+)"', r).group(1): re.search(r'Target="([^"]+)"', r).group(1).split("/")[-1][:-4]
         for r in re.findall(r"<Relationship [^>]*/>", rels) if "slides/slide" in r}
lst = re.search(r"<p:sldIdLst>(.*?)</p:sldIdLst>", pres, re.S).group(1)
els = re.findall(r"<p:sldId [^>]*/>", lst)
f2el = {rid2f[re.search(r'r:id="(\w+)"', e).group(1)]: e for e in els}
cur = [rid2f[re.search(r'r:id="(\w+)"', e).group(1)] for e in els]
assert VER in cur and CON in cur
idx = lambda a, b: cur[cur.index(a):cur.index(b) + 1]
main = idx("slide1", "slide39") + [VER] + idx("slide40", "slide44") + ["slide97", "slide98",
        "slide45", "slide46", "slide53", "slide96", "slide49", "slide99",
        "slide103", "slide106", "slide104", "slide105", "slide101", "slide107", CON] + idx("slide65", "slide69")
back = ["slide28", "slide100", "slide48"] + idx("slide54", "slide64") + idx("slide70", "slide94")
new = main + back
assert sorted(new) == sorted(cur) and len(new) == len(cur), (set(cur) ^ set(new))
pres = pres.replace(lst, "".join(f2el[f] for f in new)); wr("presentation.xml", pres)
for f in back:
    x = rd(f"slides/{f}.xml")
    if not re.search(r'<p:sld [^>]*show="0"', x):
        wr(f"slides/{f}.xml", x.replace("<p:sld ", '<p:sld show="0" ', 1))
print("main slides:", len(main), " backup (hidden):", len(back), " table:", VER, " conclusion:", CON)

# =============== 打包 ===============
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    seen = set()
    for n in order + [os.path.relpath(os.path.join(r, f), D) for r, _, fs in os.walk(D) for f in fs]:
        if n in seen or not os.path.exists(os.path.join(D, n)):
            continue
        seen.add(n); z.write(os.path.join(D, n), n)
print("wrote", out)
