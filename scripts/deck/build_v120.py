# v1.20（2026-11-29）：由 v1.19 改。
#  - 新增 4 頁 D-50PH 結果（圖由 scripts/deck/figs_v120.py 自既有腳本輸出產生），置於第 55 頁（狀態）之後；
#  - 第 48 頁（Part 4 副標）、第 52 頁（資料集）、第 55 頁（狀態）改為 D-50PH 現況；
#  - 30 UE 結果頁加「30-UE · archived」標籤（不刪頁、不改數字）。
# 用法：python3 build_v120.py <unpacked v1.19 dir> <figs dir> <add_slide.py>
import os, re, shutil, subprocess, sys
from xml.sax.saxutils import escape as esc
from PIL import Image

D, FIG, ADD = sys.argv[1], sys.argv[2], sys.argv[3]
P = D + "/ppt/"
rd = lambda f: open(P + f, encoding="utf-8").read()
def wr(f, x): open(P + f, "w", encoding="utf-8").write(x)

def seq_sub(f, pairs):
    """依序替換整段 <a:t> 文字；每個 old 從上一個替換位置之後找第一個。"""
    x = rd(f); pos = 0
    for old, new in pairs:
        o = "<a:t>" + esc(old) + "</a:t>"
        i = x.find(o, pos)
        assert i >= 0, (f, old[:60])
        n = "<a:t>" + esc(new) + "</a:t>"
        x = x[:i] + n + x[i + len(o):]; pos = i + len(n)
    wr(f, x)

def notes_of(slide):
    r = rd("slides/_rels/" + slide + ".rels")
    m = re.search(r'Target="../notesSlides/([^"]+)"', r)
    return "notesSlides/" + m.group(1) if m else None

def para(t):
    return "<a:p><a:endParaRPr/></a:p>" if t == "" else "<a:p><a:r><a:t>" + esc(t) + "</a:t></a:r></a:p>"

def set_notes(nf, en, zh):
    x = rd(nf)
    body = "".join(para(t) for t in ["【English】"] + en + ["", "【中文】"] + zh)
    x2 = re.sub(r'(<p:ph type="body"[^>]*/></p:nvPr></p:nvSpPr><p:spPr/><p:txBody><a:bodyPr/><a:lstStyle/>).*?(</p:txBody>)',
                lambda m: m.group(1) + body + m.group(2), x, count=1, flags=re.S)
    assert x2 != x, nf
    wr(nf, x2)

# ---------- 1. 結構：複製第 58 頁（slide55.xml）為 4 頁新頁，插在 slide101.xml（第 55 頁）之後 ----------
new = []
after = "slide101.xml"
for _ in range(4):
    out = subprocess.run([sys.executable, ADD, D, "slide55.xml", "--after", after], capture_output=True, text=True, check=True).stdout
    name = re.search(r"(slide\d+\.xml)", out.split("Created")[-1]).group(1)
    new.append(name); after = name
print("new slides", new)

# 為新頁建立 notes（複製 notesSlide 骨架）
ct = open(D + "/[Content_Types].xml", encoding="utf-8").read()
nums = [int(m) for m in re.findall(r"notesSlide(\d+)\.xml", " ".join(os.listdir(P + "notesSlides")))]
for s in new:
    k = max(nums) + 1; nums.append(k)
    nf = f"notesSlide{k}.xml"
    shutil.copy(P + "notesSlides/notesSlide54.xml", P + "notesSlides/" + nf)
    open(P + "notesSlides/_rels/" + nf + ".rels", "w", encoding="utf-8").write(
        rd("notesSlides/_rels/notesSlide54.xml.rels").replace("slides/slide55.xml", "slides/" + s))
    ct = ct.replace("</Types>", f'<Override PartName="/ppt/notesSlides/{nf}" ContentType="application/vnd.openxmlformats-officedocument.presentationml.notesSlide+xml"/></Types>')
    r = rd("slides/_rels/" + s + ".rels")
    assert "notesSlide" not in r
    wr("slides/_rels/" + s + ".rels", r.replace("</Relationships>",
       f'<Relationship Id="rId90" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/notesSlide" Target="../notesSlides/{nf}"/></Relationships>'))
open(D + "/[Content_Types].xml", "w", encoding="utf-8").write(ct)

# ---------- 2. 新頁內容 ----------
RUN = ('<a:r><a:rPr lang="en-US" sz="{sz}" b="{b}" dirty="0"><a:solidFill><a:srgbClr val="{c}"/></a:solidFill>'
       '<a:latin typeface="Calibri" pitchFamily="34" charset="0"/><a:ea typeface="Calibri" pitchFamily="34" charset="-122"/>'
       '<a:cs typeface="Calibri" pitchFamily="34" charset="-120"/></a:rPr><a:t>{t}</a:t></a:r>')
PPR = ('<a:pPr marL="285750" indent="-285750" algn="l"><a:spcBef><a:spcPts val="0"/></a:spcBef><a:spcAft><a:spcPts val="300"/></a:spcAft>'
       '<a:buClr><a:srgbClr val="0FB5AE"/></a:buClr><a:buSzPct val="80000"/><a:buFont typeface="Wingdings" pitchFamily="2" charset="2"/><a:buChar char="l"/></a:pPr>')

def bullets(items, sz):
    """items: list of list of (text, style)；style: n=一般, r=紅, R=紅粗, i=灰斜（說明）"""
    out = []
    for runs in items:
        rr = []
        for t, st in runs:
            c = {"n": "16202E", "r": "C62828", "R": "C62828", "i": "5B6676"}[st]
            b = "1" if st == "R" else "0"
            x = RUN.format(sz=sz, b=b, c=c, t=esc(t))
            if st == "i":
                x = x.replace('dirty="0">', 'i="1" dirty="0">', 1)
            rr.append(x)
        out.append("<a:p>" + PPR + "".join(rr) + f'<a:endParaRPr lang="en-US" sz="{sz}" dirty="0"/></a:p>')
    return "".join(out)

def media_add(png):
    names = os.listdir(P + "media")
    k = max(int(m) for m in re.findall(r"image(\d+)\.", " ".join(names))) + 1
    dst = f"image{k}.png"; shutil.copy(png, P + "media/" + dst); return dst

def fill(slide, title, left, right, items, en, zh, sz=1250):
    x = rd("slides/" + slide)
    x = x.replace("<a:t>Peer Check: Same-Window Reference vs Self-Reference</a:t>", "<a:t>" + esc(title) + "</a:t>", 1)
    # 圖：高度固定，寬依比例；總寬不得超過 11,091,672 EMU
    X0, Y0, WMAX, GAP = 548640, 1371600, 11091672, 182880
    (w1, h1), (w2, h2) = Image.open(FIG + left).size, Image.open(FIG + right).size
    H = 2596164
    W1, W2 = int(H * w1 / h1), int(H * w2 / h2)
    if W1 + W2 + GAP > WMAX:
        s = (WMAX - GAP) / (W1 + W2); W1, W2, H = int(W1 * s), int(W2 * s), int(H * s)
    x1 = X0 + (WMAX - (W1 + W2 + GAP)) // 2
    x = x.replace('<a:off x="548640" y="1371600"/><a:ext cx="4326941" cy="2596164"/>', f'<a:off x="{x1}" y="{Y0}"/><a:ext cx="{W1}" cy="{H}"/>', 1)
    x = x.replace('<a:off x="5149901" y="1371600"/><a:ext cx="6490411" cy="2596164"/>', f'<a:off x="{x1 + W1 + GAP}" y="{Y0}"/><a:ext cx="{W2}" cy="{H}"/>', 1)
    x = x.replace('descr="fig_Si_reference_ablation_rt.png"', f'descr="{left}"').replace('descr="fig_E9_operating_regime_rt.png"', f'descr="{right}"')
    # 卡片：位置隨圖高；內文整段換掉
    top = Y0 + H + 182880
    x = x.replace('<a:off x="548640" y="4150644"/><a:ext cx="11091672" cy="2049356"/>', f'<a:off x="548640" y="{top}"/><a:ext cx="11091672" cy="{6217920 - top}"/>', 1)
    i = x.index('<p:cNvPr id="3031" name="Card 3031"/>'); j = x.index("<a:lstStyle/>", i) + len("<a:lstStyle/>"); k = x.index("</p:txBody>", j)
    x = x[:j] + bullets(items, sz) + x[k:]
    wr("slides/" + slide, x)
    r = rd("slides/_rels/" + slide + ".rels")
    r = r.replace("../media/image14.png", "../media/" + media_add(FIG + left)).replace("../media/image15.png", "../media/" + media_add(FIG + right))
    wr("slides/_rels/" + slide + ".rels", r)
    set_notes(notes_of(slide), en, zh)

A, B, C, E = new
fill(A, "D-50PH: 50 UEs with Handovers — Clean Baseline", "f1a_handovers.png", "f1b_clean_fusion.png", [
    [("8 runs × 300 s, 50 UEs at 3–10 m/s, handover on (FixedTtt): ", "n"), ("6,521–8,493 paired handover events per run", "R")],
    [("Clean data, fusion v1, frozen thresholds: ", "n"), ("trusted 92.5 %", "R"), (" (15,532 / 16,799 node-windows); low-trust 7.5 %, all from the peer check alone; ", "n"), ("rejected 0, abstain 0", "r")],
    [("Mobility D1 has almost no baseline at 50 UEs (0–1 UE per run) → ", "n"), ("not evaluable", "r"), (", kept as a limitation", "n")],
    [("Known deviation (K4): a few events exactly at a window end land in the closing window — observable lower bound 18–24 rows per run; accepted, not re-collected; no concentration of verdicts near those windows in 6 runs checked", "n")],
    [("Development results on seeds 4200–4207; seeds 4208–4211 are held back until the design is frozen", "i")],
], [
    "From here on, the main data is D-50PH: fifty UEs with handover switched on. Eight runs of 300 seconds; on the left, each run has between 6,500 and 8,500 paired handover events, so cell membership changes all the time.",
    "On the right is the clean baseline from the fusion rules, with the thresholds that were frozen before this dataset. 92.5 percent of node-windows are trusted. The other 7.5 percent are low-trust, and every one of them comes from the peer check alone. Nothing is rejected, and nothing is abstained.",
    "Two honest notes. First, the mobility check D1 needs a per-UE dwell baseline, and at fifty UEs almost no UE has one, so D1 is not evaluable here; I keep that as a limitation. Second, a known deviation: a few events that happen exactly at a window boundary are counted in the closing window. What I can observe is a lower bound of 18 to 24 rows per run. We decided to keep the data, and a boundary check on six runs showed no concentration of verdicts there.",
    "All of these are development results on the first eight seeds. Four more seeds are held back for the final check after the design is frozen.",
], [
    "從這頁開始，主資料改為 D-50PH：50 個 UE、開啟換手。8 次、每次 300 秒；左圖是每次的換手事件數，約 6,500 到 8,500 次，所以每個 cell 的成員每秒都在變。",
    "右圖是乾淨資料經融合規則的結果，門檻用的是在這組資料之前就凍結的值。92.5% 的 (節點, 窗) 為 trusted；其餘 7.5% 為 low-trust，全部只來自同儕檢查單獨觸發；沒有 rejected，也沒有 abstain。",
    "兩點要說清楚。第一，D1 需要每個 UE 的停留基線，在 50 UE 下幾乎沒有 UE 能建立基線，所以 D1 在這裡不可評估，列為限制。第二，已知偏離 K4：剛好落在窗末的少數事件被算進結束中的那一窗；目前可觀察到的下限是每次 18 到 24 列。我們決定保留資料、不重收，6 次的邊界窗檢查沒有看到判定集中的情形。",
    "以上都是前 8 個 seed 的開發結果；另外 4 個 seed 保留到設計凍結後做最後確認。",
])
fill(B, "Peer Check on D-50PH: Lowering Raises No Alarm", "f2a_si_lift.png", "f2b_drift_up.png", [
    [("Clean alarm rate 0.079 (seed range 0.062–0.102); τ_S = 4 unchanged, scale estimated leaving the test seed out", "n")],
    [("Lowering the delay (the steering lure): ", "n"), ("lift −0.016 to −0.051", "R"), (" — fewer alarms than on clean data (×0.6–0.9, drift↓ 1 %/s)", "n")],
    [("Raising: steps ×1.2–1.5 lift +0.03 to +0.08; upward drift at 2 %/s: peer lift 0.35 vs own-history lift 0.01", "n")],
    [("A negative result under the current settings", "r"), (" (τ_S = 4, cell value = median over UEs, D-50PH). No cause is claimed, and no general statement about peer references", "n")],
    [("lift = attack-window alarm rate − clean alarm rate; it is not a detection rate", "i")],
], [
    "This is the peer check on the new data, exactly as frozen — I did not touch the threshold.",
    "On clean data it alarms on 7.9 percent of cell-windows. Now the key result, on the left: when the attacker lowers its delay — which is the lure that pulls traffic in — the alarm rate goes down, not up. The lift is negative, minus 0.016 to minus 0.051. So for lowering, the peer check in its current form gives nothing.",
    "Raising is different. Steps of 1.2 to 1.5 add 0.03 to 0.08, and on the right, an upward drift is where the same-second peers clearly separate from the node's own history: at 2 percent per second, 0.35 versus 0.01.",
    "I report this as a negative result under these settings. I don't claim to know the cause, and I don't generalise it to peer references in general. Note that lift is the extra alarm rate over clean, not a detection rate.",
], [
    "這頁是同儕檢查在新資料上的結果，完全照凍結設定，沒有調門檻。",
    "乾淨資料的告警率是 7.9%。重點在左圖：攻擊者把延遲調低，也就是把流量引過來的那種攻擊，告警率反而下降，lift 是負的，−0.016 到 −0.051。所以以目前的形式，同儕檢查對調低方向沒有作用。",
    "調高不一樣：1.2 到 1.5 倍的階躍多出 0.03 到 0.08；右圖的向上漂移，同窗同儕和自身歷史明顯分開，每秒 2% 時是 0.35 對 0.01。",
    "我把它寫成「目前設定下的負面結果」，不宣稱已知原因，也不推論到所有同儕參照。另外 lift 是比乾淨多出的告警率，不是偵測率。",
])
fill(C, "Same False-Alarm Comparison (C3) on D-50PH", "f3a_c3_lift.png", "f3b_c3_clean.png", [
    [("10 detectors, leave-one-seed-out: thresholds, scales and LSTM training never see the test seed; ranked only inside the ", "n"), ("0.5–2 % clean-alarm band", "R"), (" (6 methods)", "n")],
    [("Lowering: the supervised model trained on these attack types has the highest lift — ×0.6: ", "n"), ("+0.56 over the peer check", "R"), (" (seed-paired; 8 / 8 seeds; bootstrap 0.52–0.60)", "n")],
    [("Raising: the prior-work-style LSTM (raise-trained) is highest — ×1.5: +0.08 over the peer check (8 / 8 seeds)", "n")],
    [("Among the in-band checks that learn nothing, only the lower-side peer check has a positive lift on lowering: 0.08 (×0.6), 0.11 (drift↓)", "n")],
    [("The supervised model is a known-attack-type comparison, not an upper bound. S_i as frozen (7.9 %), range check and CUSUM are outside the band and not ranked", "i")],
], [
    "Same data, same attacks, and — the condition the committee will check — the same false-alarm level.",
    "All ten detectors are run leave-one-seed-out; nothing about the test seed enters any threshold, scale or training. On the right are the clean alarm rates: only the six methods inside the 0.5 to 2 percent band are compared. The frozen peer check, at 7.9 percent, and the range and CUSUM checks are outside, so I report their numbers but do not rank them.",
    "On the left: for lowering, the supervised model trained on these attack types is far ahead — at times 0.6, 0.56 more lift than the peer check, positive in all eight seeds. For raising, the LSTM trained the prior-work way, on raised delays, is highest.",
    "Among the in-band checks that learn nothing, only the lower-side peer check has a positive lift on lowering.",
    "How I read it: the supervised model shows that exploitable cues exist in the data. It is not an upper bound, and it does not show that our learning detector will find them.",
], [
    "同資料、同攻擊，而且是口試委員一定會檢查的條件：相同誤報水準。",
    "10 個偵測方法都用留一 seed 交叉驗證，測試 seed 不進入任何門檻、尺度或訓練。右圖是乾淨告警率，只有落在 0.5% 到 2% 區間的 6 個方法互相比較；凍結的同儕檢查（7.9%）、範圍檢查與 CUSUM 在區間外，只報數字，不排名。",
    "左圖：調低方向，用這些攻擊型態訓練的監督式模型遠高於其他方法，×0.6 時比同儕檢查多 0.56 的 lift，8 個 seed 全部為正。調高方向，以前作方式（只用調高訓練）的 LSTM 最高。",
    "在可比區間內、不學習的檢查中，只有「只看下方」的同儕檢查對調低有正的 lift。",
    "解讀：監督式對照說明資料中存在可利用的線索；它不是上限，也不代表我們的學習型偵測端一定學得到。",
])
fill(E, "Fusion v2: Locate List Edits Instead of Vetoing the Field", "f4a_collateral_v1v2.png", "f4b_deletion_targets.png", [
    [("v1: one node's list edit trips the population veto for the whole field → ", "n"), ("100 % of the other nodes' clean-admitted reports lost", "R"), ("; the attacked node is never admitted (v1 or v2)", "n")],
    [("v2 locates the edit from handover records and holds what it cannot locate (a delayed reject). Fabrication: collateral ", "n"), ("0 %", "R")],
    [("Deletion of 1 UE, persistent: 12.2 % with the fixed script; ", "n"), ("37.2 %", "R"), (" when targets are chosen from field-wide handover history (a stronger information condition); the own-history attacker (main case) is being computed", "n")],
    [("Open gap: UEs with no handover yet have no trusted attribution → all nodes held. v2.1 adds the initial attribution from the anchor (development comparison, running)", "n")],
    [("Assumes handover control records are not tampered (attacker = E2 KPM assembly point). v2 was designed after seeing v1 results", "i")],
], [
    "The population check has a side effect I had to fix. In v1, if one node edits its UE list, the whole field fails the count, so every other node's report is thrown away as well — 100 percent collateral loss, as the grey bars show. The attacker itself is never admitted, in v1 or v2.",
    "v2 uses the handover records to locate which node broke the count. If it can locate it, only that node is rejected; if not, the candidates are held, which in practice is a reject one window later. For fabricated UEs the collateral drops to zero.",
    "Deletion is harder. With a fixed victim script, the loss is 12 percent. But an attacker that picks its victims well does better: using the handover history of the whole field, 37 percent. That is a stronger information condition than our main attacker, who only knows its own node's history; that case is being computed now.",
    "Part of the remaining loss comes from UEs that have not handed over yet, so they have no trusted attribution. v2.1 adds the initial attachment recorded at the anchor; that comparison is running.",
    "Two caveats on this page: it assumes the handover records themselves are not tampered, which matches our threat scope — the attacker edits KPM reports at the E2 assembly point. And v2 was designed after seeing v1, which I disclose.",
], [
    "人口檢查有一個副作用必須處理。v1 中只要一個節點改了自己的 UE 名單，整個場域的計數就不符，其他節點的回報也一併不採用，灰色長條就是 100% 的連帶損失。被攻擊的節點本身在 v1、v2 都不會被准入。",
    "v2 用換手紀錄找出是哪個節點造成不符。找得到就只拒絕那個節點；找不到就把候選節點暫停（hold），實際上等於晚一窗拒絕。捏造 UE 時連帶損失降到 0%。",
    "刪除比較難。用固定的受害者腳本，連帶損失 12%；但會挑目標的攻擊者效果更好：用全場的換手歷史挑，連帶損失 37%。這是比主攻擊者更強的資訊條件，主攻擊者只知道自己節點的歷史，這個情況正在計算。",
    "剩下的損失一部分來自還沒換手過的 UE，它們沒有可信歸屬。v2.1 補上錨點記錄的初次連線，這個比較正在跑。",
    "這頁有兩個前提：假設換手紀錄本身沒有被竄改，這和威脅範圍一致，攻擊者是在 E2 KPM 報表組裝點竄改回報；另外 v2 是看過 v1 結果後才設計的，須揭露。",
])

# ---------- 3. 既有頁更新 ----------
seq_sub("slides/slide45.xml", [("Clean baselines, injected attacks and admission policies on one 30-UE dataset",
                                 "First results on D-50PH: 50 UEs with handovers (30-UE pages kept for reference)")])
set_notes(notes_of("slide45.xml"), [
    "Now the evidence. The main dataset is now D-50PH: fifty UEs with handover switched on. The first pages show where the rebuild stands and the first results on it; the 30-UE pages after them are kept only for reference and are marked as archived.",
], [
    "第四部分是分析。主資料現在是 D-50PH：50 個 UE、開啟換手。前幾頁是重建進度與第一批結果；後面 30 UE 的頁面只留作參考，已標為 archived。",
])

seq_sub("slides/slide53.xml", [
    ("D-30 (results so far)", "D-50PH (main)"), ("D-30P / D-30P1 (phase 2)", "D-S12 (12-UE control)"), ("Earlier (appendix)", "30-UE sets"),
    ("8", "8 (+4 held back)"), ("8 (same seeds)", "8 (same seeds)"), ("10 and 4", "archived"),
    ("2,400 (0–299 s)", "2,400 (0–299 s)"), ("2,400 (0–299 s)", "2,400 (0–299 s)"), ("600 and 1,200", "—"),
    ("no", "yes"), ("yes", "yes"), ("no", "—"),
    ("pre-correction where labelled", "collected · K4 known deviation accepted"),
    ("collected · D-30P1 delay tail under check", "collected Nov 28 · 8 / 8 acceptance passed"),
    ("7 UEs · superseded", "not cited in the thesis"),
    ("7 gNBs + 1 LTE anchor (the node the attacker cannot control) · MR-DC · 3.5 GHz / 20 MHz · ISD 1000 m · 30 UEs at 3–10 m/s · 1 s windows",
     "7 gNBs + 1 LTE anchor (the node the attacker cannot control) · MR-DC · 3.5 GHz / 20 MHz · ISD 1000 m · 50 UEs at 3–10 m/s · handover on (FixedTtt) · 1 s windows"),
    ("Why a single dataset", "Why one main dataset"),
    ("All checks, the fusion rules and the resource evaluation use ", "All checks, the fusion rules, the attacks and the game use "),
    ("the same 30-UE trajectories", "the same 50-UE trajectories"),
    ("Thresholds were fixed on the earlier 7-UE data; ", "Thresholds stay as frozen before this dataset; "),
    ("this dataset chose no threshold", "only the scale is re-estimated, leaving the test seed out"),
    ("D-30P re-runs the same command line with per-cell counters (old fields bit-identical to D-30); ", "D-S12 is a low-density control: "),
    ("D-30P1 changes the delay field by design", "train on 50 UEs, frozen test on 12 UEs"),
    ("Cost: ", "Held back: "),
    ("Population Check runs drop from 10 to 8 (windows rise from 600 to 2,400)", "seeds 4208–4211 are collected only after the design is frozen, for one final check"),
])
set_notes(notes_of("slide53.xml"), [
    "One design decision shapes everything after this slide: one main dataset. D-50PH is eight runs of 300 seconds with fifty UEs and handover on, plus per-cell counters. Every check, the fusion rules, the attacks and the game run on the same trajectories, so their results compare directly.",
    "Thresholds stay as they were frozen before this dataset; only the delay scale is re-estimated, always leaving the test seed out.",
    "D-S12, with twelve UEs, is a low-density control: we train on fifty UEs and test, frozen, on twelve. Its eight runs finished on 28 November and passed acceptance.",
    "Four more seeds of D-50PH are collected only after the design is frozen, for one final check. The earlier 30-UE sets are archived and not cited.",
], [
    "這一頁的決定影響後面所有內容：只用一組主資料。D-50PH 是 8 次、每次 300 秒、50 個 UE、開啟換手，並有逐 cell 計數。所有檢查、融合規則、攻擊與賽局都用同一組軌跡，所以結果可以直接比較。",
    "門檻維持這組資料之前就凍結的值；只有延遲尺度重新估計，而且一律排除測試 seed。",
    "D-S12（12 個 UE）是低密度對照：用 50 UE 訓練、凍結後在 12 UE 測試。8 次已於 11 月 28 日跑完並通過驗收。",
    "D-50PH 另外 4 個 seed 要等設計凍結後才收，只做一次最終確認。先前 30 UE 的資料只封存、不引用。",
])

seq_sub("slides/slide101.xml", [
    ("Phase 2: Rebuilding the Data, Then Every Number", "Where the Rebuild Stands (Nov 29)"),
    ("D-30P data", "D-50PH data"),
    ("re-collect D-30 with per-cell counters (r9): 8 seeds × 301 s, same command line", "50 UEs, handover on (r11): 8 seeds × 301 s, per-cell counters, effective delay samples"),
    ("done · gate passed", "done · K4 known deviation accepted"),
    ("D-30P1 data", "Fusion with handovers"),
    ("re-collect (r11): a retransmitted packet keeps its first-send time; effective delay samples", "peer value per cell = median over its UEs; membership and D2 from handover events"),
    ("done · 8 / 8 acceptance", "done (v1) · clean 92.5 % trusted"),
    ("Input layer", "Attacks + C3"),
    ("per-cell interval delay, zero-delay samples, RRC lists, serving cell", "population and peer attacks; 10 detectors at the same false-alarm level"),
    ("3 checks pass · 8 / 8 diagnostic seeds", "done · peer check: negative for lowering"),
    ("Population rule", "Fusion v2 / v2.1"),
    ("LTE anchor lists all 30 UEs → anchor is the reference set; mmWave union must equal it", "locate list edits, hold instead of a field-wide veto; v2.1 adds initial attribution"),
    ("decided Nov 19", "v2 done · v2.1 comparison running"),
    ("Steps 1–5", "Game on D-50PH"),
    ("population, peer, mobility, fusion, admission, resource evaluation on D-30P1", "E30 port, new observation bundle T⁺ / TL⁺, delay-only training pool"),
    ("stopped · cause under check", "checks pass (3 fusion versions) · trial runs"),
    ("Step 7", "Training"),
    ("full PSRO + symmetric best responses (8 rule detectors, 384) → Rule + DRL, Chart 2", "full PSRO, two waves (O-full, then O-outcome) → Rule vs Rule + DRL"),
    ("after the data is settled", "after the fusion version is chosen"),
    ("Peer check on D-30P1: too many clean false alarms, from a long delay tail; a small run now tests whether it is a simulator gap.",
     "D-S12 (12 UEs, 8 runs) finished Nov 28 and passed acceptance; its analysis follows the D-50PH design freeze."),
    ("Until the data is settled, phase-1 numbers appear only where labelled, and no dates are given.",
     "All D-50PH numbers are development results on seeds 4200–4207; no dates are given for training."),
])
set_notes(notes_of("slide101.xml"), [
    "This page shows where the rebuild stands. D-50PH — fifty UEs with handover — is collected; it has one known deviation at window boundaries, which we accepted. The fusion rules were extended for handovers, and on clean data 92.5 percent of node-windows are trusted.",
    "The attack suite and the same-false-alarm comparison are done; the main finding is that the peer check, as frozen, does not react to lowering. Fusion v2 removes most of the collateral loss from list edits; v2.1, which adds the initial attribution, is being compared now.",
    "The game has been ported to the new data with the new observation bundle; all checks pass for the three fusion versions, and short trial runs are going. Full training starts after we choose the fusion version. The 12-UE control finished and passed acceptance.",
], [
    "這頁是目前進度。D-50PH（50 UE、換手）已收齊，有一個窗邊界的已知偏離，已決定接受。融合規則已擴充支援換手，乾淨資料上 92.5% 為 trusted。",
    "攻擊實驗與同誤報比較已完成，主要發現是凍結設定的同儕檢查對調低方向沒有反應。融合 v2 消除了名單攻擊大部分的連帶損失；v2.1 補上初始歸屬，正在比較。",
    "賽局已接到新資料並換上新觀測組，三個融合版本的檢查全部通過，短試訓進行中；選定融合版本後才開始正式訓練。12 UE 對照組已跑完並通過驗收。",
])

# ---------- 4. 30 UE 結果頁之標籤 ----------
TAG = ('<p:sp><p:nvSpPr><p:cNvPr id="{id}" name="Archived tag"/><p:cNvSpPr txBox="1"/><p:nvPr/></p:nvSpPr>'
       '<p:spPr><a:xfrm><a:off x="8412480" y="164592"/><a:ext cx="3227832" cy="301752"/></a:xfrm><a:prstGeom prst="roundRect"><a:avLst/></a:prstGeom>'
       '<a:solidFill><a:srgbClr val="FDECEA"/></a:solidFill><a:ln w="9525"><a:solidFill><a:srgbClr val="C62828"/></a:solidFill></a:ln></p:spPr>'
       '<p:txBody><a:bodyPr wrap="none" lIns="91440" tIns="18288" rIns="91440" bIns="18288" anchor="ctr"/><a:lstStyle/>'
       '<a:p><a:pPr algn="ctr"/><a:r><a:rPr lang="en-US" sz="1000" b="1" dirty="0"><a:solidFill><a:srgbClr val="C62828"/></a:solidFill>'
       '<a:latin typeface="Calibri"/></a:rPr><a:t>{t}</a:t></a:r></a:p></p:txBody></p:sp>')
ARCH = ["slide46.xml", "slide100.xml", "slide48.xml", "slide54.xml", "slide55.xml", "slide56.xml", "slide57.xml", "slide58.xml",
        "slide59.xml", "slide60.xml", "slide61.xml", "slide62.xml", "slide63.xml", "slide64.xml"]
for s in ARCH:
    x = rd("slides/" + s)
    nid = max(int(v) for v in re.findall(r'<p:cNvPr id="(\d+)"', x)) + 1
    t = "30-UE setup · D-50PH now runs on Machine B" if s == "slide46.xml" else "30-UE result · archived, not in the thesis"
    x = x.replace("</p:spTree>", TAG.format(id=nid, t=esc(t)) + "</p:spTree>", 1)
    wr("slides/" + s, x)
print("done")

# ---------- 5. 第 52 頁示意圖之說明列（圖內寫死 30 devices）：以同樣式之文字框覆蓋 ----------
X, Y, W, H = 548640, 1463040, 4114800, 3203666
cap = ('<p:sp><p:nvSpPr><p:cNvPr id="{id}" name="Caption 50 UE"/><p:cNvSpPr txBox="1"/><p:nvPr/></p:nvSpPr>'
       '<p:spPr><a:xfrm><a:off x="{x}" y="{y}"/><a:ext cx="{w}" cy="{h}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom>'
       '<a:solidFill><a:srgbClr val="FFFFFF"/></a:solidFill><a:ln w="6350"><a:solidFill><a:srgbClr val="555555"/></a:solidFill></a:ln></p:spPr>'
       '<p:txBody><a:bodyPr wrap="square" lIns="18288" tIns="0" rIns="18288" bIns="0" anchor="ctr"><a:normAutofit/></a:bodyPr><a:lstStyle/>'
       '<a:p><a:pPr algn="ctr"/><a:r><a:rPr lang="en-US" sz="650" dirty="0"><a:solidFill><a:srgbClr val="333333"/></a:solidFill></a:rPr>'
       '<a:t>registered population = 50 UEs (N_known)</a:t></a:r></a:p>'
       '<a:p><a:pPr algn="ctr"/><a:r><a:rPr lang="en-US" sz="650" dirty="0"><a:solidFill><a:srgbClr val="333333"/></a:solidFill></a:rPr>'
       '<a:t>icons are illustrative; 7 gNBs + 1 LTE anchor</a:t></a:r></a:p></p:txBody></p:sp>')
x = rd("slides/slide53.xml")
assert '<a:off x="548640" y="1463040"/><a:ext cx="4114800" cy="3203666"/>' in x
nid = max(int(v) for v in re.findall(r'<p:cNvPr id="(\d+)"', x)) + 1
x = x.replace("</p:spTree>", cap.format(id=nid, x=X + int(W * 0.215), y=Y + int(H * 0.88), w=int(W * 0.57), h=int(H * 0.10)) + "</p:spTree>", 1)
wr("slides/slide53.xml", x)
print("caption done")
