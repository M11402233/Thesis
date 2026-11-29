#!/usr/bin/env python3
"""v1.22 = v1.21 ＋ 舊數字頁之更正（未在 D-50PH 上做者標 pending）、第 58 頁補 +0.47、隱藏範本頁、新增「結果時程」頁（第 55 頁之後）。
usage: build_v122.py v1.21.pptx out.pptx add_slide.py   （out 已存在即拒絕）"""
import os, re, shutil, subprocess, sys, tempfile, zipfile
from xml.sax.saxutils import escape as esc
src, out, ADD = sys.argv[1:4]
if os.path.exists(out):
    sys.exit(f"拒絕覆寫 {out}")
D = tempfile.mkdtemp(); P = D + "/ppt/"
zin = zipfile.ZipFile(src); zin.extractall(D); order = zin.namelist()
rd = lambda f: open(P + f, encoding="utf-8").read()
wr = lambda f, x: open(P + f, "w", encoding="utf-8").write(x)

def T(f, pairs):
    """<a:t> 之整段文字替換；每個 old 須恰好出現 n 次（預設 1）"""
    x = rd(f)
    for p in pairs:
        old, new, n = (p + (1,))[:3]
        o = "<a:t>" + esc(old) + "</a:t>"
        assert x.count(o) == n, (f, old[:70], x.count(o))
        x = x.replace(o, "<a:t>" + esc(new) + "</a:t>")
    wr(f, x)

def badge(f, text, fill, line):
    """含 text 之 <p:sp> 改底色與框線"""
    x = rd(f); o = "<a:t>" + esc(text) + "</a:t>"; i = x.index(o); a = x.rindex("<p:sp>", 0, i)
    seg = x[a:i]
    seg2 = re.sub(r'(<p:spPr>.*?<a:solidFill><a:srgbClr val=")\w+(")', lambda m: m.group(1) + fill + m.group(2), seg, count=1, flags=re.S)
    seg2 = re.sub(r'(<a:ln[^>]*><a:solidFill><a:srgbClr val=")\w+(")', lambda m: m.group(1) + line + m.group(2), seg2, count=1)
    assert seg2 != seg, (f, text)
    wr(f, x[:a] + seg2 + x[i:])

def notes_of(slide):
    m = re.search(r'Target="../notesSlides/([^"]+)"', rd("slides/_rels/" + slide + ".rels"))
    return "notesSlides/" + m.group(1)

GREEN, BLUE = ("EAF5EA", "2E7D32"), ("DAE8FC", "6C8EBF")

# ---------- 1. 新頁：複製第 55 頁（slide101）於其後 ----------
o = subprocess.run([sys.executable, ADD, D, "slide101.xml", "--after", "slide101.xml"], capture_output=True, text=True, check=True).stdout
NEW = re.search(r"(slide\d+\.xml)", o.split("Created")[-1]).group(1)
ct = open(D + "/[Content_Types].xml", encoding="utf-8").read()
k = max(int(m) for m in re.findall(r"notesSlide(\d+)\.xml", " ".join(os.listdir(P + "notesSlides")))) + 1
NF = f"notesSlide{k}.xml"
shutil.copy(P + "notesSlides/notesSlide102.xml", P + "notesSlides/" + NF)
wr("notesSlides/_rels/" + NF + ".rels", rd("notesSlides/_rels/notesSlide102.xml.rels").replace("slides/slide101.xml", "slides/" + NEW))
ct = ct.replace("</Types>", f'<Override PartName="/ppt/notesSlides/{NF}" ContentType="application/vnd.openxmlformats-officedocument.presentationml.notesSlide+xml"/></Types>')
open(D + "/[Content_Types].xml", "w", encoding="utf-8").write(ct)
r = rd("slides/_rels/" + NEW + ".rels")
r = re.sub(r'<Relationship Id="(\w+)" Type="[^"]*notesSlide" Target="[^"]+"/>', "", r)
wr("slides/_rels/" + NEW + ".rels", r.replace("</Relationships>",
   f'<Relationship Id="rId90" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/notesSlide" Target="../notesSlides/{NF}"/></Relationships>'))
new_files = ["ppt/slides/" + NEW, "ppt/slides/_rels/" + NEW + ".rels", "ppt/notesSlides/" + NF, "ppt/notesSlides/_rels/" + NF + ".rels"]

ROWS = [("D-50PH data", "PSRO group 1", "50 UEs, handover on (r11): 8 seeds × 301 s, per-cell counters, effective delay samples",
         "TL, O-full, train seed 0, fusion v2.1; running since Nov 29 18:40; round 1 took 24 min",
         "done · K4 known deviation accepted", "Nov 30, early morning (24 h cap: 18:40)"),
        ("Fusion with handovers", "Main PSRO set", "peer value per cell = median over its UEs; membership and D2 from handover events",
         "F / T / TL × O-full / O-outcome × 3 training seeds = 18 groups; each batch starts after my go-ahead",
         "done (v1) · clean 92.5 % trusted", "≈ 5–8 days of compute after go-ahead"),
        ("Attacks + C3", "Observation bundle", "population and peer attacks; 10 detectors at the same false-alarm level",
         "T⁺ / TL⁺ groups on top (30 groups in total)", "done · peer check: negative for lowering", "≈ 8–13 days in total"),
        ("Fusion v2 / v2.1", "Rule vs Rule + DRL", "locate list edits, hold instead of a field-wide veto; v2.1 adds initial attribution",
         "criteria J1–J7 from the trained pools; unseen-attack test (J5), J6 and the exploration check are not coded yet",
         "v2.1 (Δ_A = 0) chosen and frozen · own-history loss 36.2 → 24.5 %", "pending"),
        ("Game on D-50PH", "D-S12 transfer", "E30 port, new observation bundle T⁺ / TL⁺, delay-only training pool",
         "train on 50 UEs → frozen test on 12 UEs (data collected and accepted)",
         "checks pass on v2.1 · speed-up bit-identical · 4 trial runs pass", "pending · after design freeze"),
        ("Training", "Final check", "full PSRO, two waves (O-full, then O-outcome) → Rule vs Rule + DRL",
         "collect held-back seeds 4208–4211 (≈ 3 days), then one run of the frozen design",
         "group 1 (TL, O-full, seed 0) running since Nov 29 · 24 h cap", "pending · after freeze (+ ≈ 3 days)")]
pairs = [("Where the Rebuild Stands (Nov 29)", "Expected Results Timeline (estimates, Nov 29)"),
         ("Step", "Result"), ("What", "What it needs"), ("Status", "Expected"),
         ("D-S12 (12 UEs, 8 runs) finished Nov 28 and passed acceptance; its analysis follows the D-50PH design freeze.",
          "Estimates come from group 1's first round (≈ 6–10 h per group) and assume later groups run as fast; analysis and writing time not included."),
         ("All D-50PH numbers are development results on seeds 4200–4207; no completion dates are given for training.",
          "No Rule vs Rule + DRL result exists yet; the D-50PH numbers on pp. 57–60 are development results on seeds 4200–4207.")]
for a, b, c, d_, e, f in ROWS:
    pairs += [(a, b), (c, d_), (e, f)]
T("slides/" + NEW, pairs)
x = rd("slides/" + NEW)
HOT = 'sz="1050" b="1" dirty="0"><a:solidFill><a:srgbClr val="C0392B"/>'
PLAIN = 'sz="1050" dirty="0"><a:solidFill><a:srgbClr val="16202E"/>'
pos = 0
for i, (*_, f) in enumerate(ROWS):
    o = "<a:t>" + esc(f) + "</a:t>"; j = x.index(o, pos); pos = j + len(o); a = x.rindex("<a:tc>", 0, j); b = x.index("</a:tc>", j) + 7
    c = x[a:b].replace(HOT, PLAIN)
    c = re.sub(r'<a:srgbClr val="\w+"/></a:solidFill></a:tcPr>', '<a:srgbClr val="FFFFFF"/></a:solidFill></a:tcPr>', c)
    if i == 0:
        c = c.replace(PLAIN, HOT).replace('<a:srgbClr val="FFFFFF"/></a:solidFill></a:tcPr>', '<a:srgbClr val="FFF6DA"/></a:solidFill></a:tcPr>')
    x = x[:a] + c + x[b:]
wr("slides/" + NEW, x)

def set_notes(nf, en, zh):
    x = rd(nf)
    para = lambda t: "<a:p><a:endParaRPr/></a:p>" if t == "" else "<a:p><a:r><a:t>" + esc(t) + "</a:t></a:r></a:p>"
    body = "".join(para(t) for t in ["【English】"] + en + ["", "【中文】"] + zh)
    x2 = re.sub(r'(<p:ph type="body"[^>]*/></p:nvPr></p:nvSpPr><p:spPr/><p:txBody><a:bodyPr/><a:lstStyle/>).*?(</p:txBody>)',
                lambda m: m.group(1) + body + m.group(2), x, count=1, flags=re.S)
    assert x2 != x, nf
    wr(nf, x2)
set_notes("notesSlides/" + NF,
  ["This page is the expected timeline for the results that are still missing. Nothing on it is a result yet.",
   "The first PSRO group started on 29 November at 18:40. Its first round took about 24 minutes, so if the remaining rounds are similar it should finish early on 30 November, well inside its 24-hour cap.",
   "The main comparison needs 18 groups: the rule-floor detector, threshold-only and threshold plus learned labels, for two attacker views and three training seeds. One after another that is roughly five to eight days of compute; with the new observation bundle on top, about eight to thirteen days. Each batch starts only after I decide to run it.",
   "Three things are not computing yet. The Rule versus Rule plus DRL table still needs part of the evaluation code. The 12-UE transfer test and the four held-back seeds both wait for the design freeze; collecting those seeds takes about three days.",
   "These are estimates from one round of one group, and they leave out analysis and writing."],
  ["這頁是還沒出來的結果的預計時程，上面沒有任何結果。",
   "第一組 PSRO 於 11 月 29 日 18:40 開始，第 1 輪約 24 分鐘；後面幾輪若差不多，11 月 30 日清晨會跑完，在 24 小時上限內。",
   "主比較需要 18 組：規則下限的偵測端、只調門檻、調門檻加學判定，兩種攻擊者視角，三個訓練 seed。一組接一組大約需要 5–8 天運算；再加新觀測組，總共約 8–13 天。每一批都要我決定後才開始。",
   "有三件事還沒開始算：Rule 對 Rule + DRL 的比較表還有部分評估程式沒寫；12 UE 轉移測試和 4 個保留的新 seed 都要等設計凍結，新 seed 收集約需 3 天。",
   "以上是用一組的第一輪推估，不含分析與寫作時間。"])

# ---------- 2. 舊數字／狀態之頁 ----------
S = {k: v for k, v in (("p8", "slide8.xml"), ("p14", "slide14.xml"), ("p16", "slide16.xml"), ("p17", "slide95.xml"), ("p33", "slide33.xml"),
     ("p38", "slide37.xml"), ("p43", "slide42.xml"), ("p44", "slide43.xml"), ("p45", "slide44.xml"), ("p54", "slide96.xml"), ("p58", "slide105.xml"))}
T("slides/" + S["p8"], [("93.8–99.2%", "[pending]"), (" of opportunities (pre-correction; being re-measured)",
   " of opportunities — to be measured on D-50PH")])
T("slides/" + S["p14"], [("one 1 s window; replay P99 1.16–1.42 ms for P1–P3 (≈ 0.14 %)", "one 1 s window; replay P99 1.16–1.42 ms (30-UE runs; D-50PH pending)"),
                         ("≤ 1.42 ms used", "≤ 1.42 ms (30 UE)")])
x = rd("slides/" + S["p16"]); o = "<a:t>D-30 · phase-2 re-run pending</a:t>"; assert x.count(o) == 2
x = x.replace(o, "<a:t>D-50PH · first results pp. 57–60</a:t>", 1).replace(o, "<a:t>D-50PH · pending</a:t>", 1); wr("slides/" + S["p16"], x)
T("slides/" + S["p16"], [("evaluated · primary criterion not met", "D-50PH · PSRO running · pending")])
badge("slides/" + S["p16"], "D-50PH · pending", *BLUE); badge("slides/" + S["p16"], "D-50PH · PSRO running · pending", *BLUE)
p17 = "slides/" + S["p17"]
T(p17, [("running", "pending")])                      # 服務時間列（原值）先改，免與下方新填之 running 混淆
x = rd(p17); o = "<a:t>redo</a:t>"; assert x.count(o) == 3
for new in ("done · dev.", "pending", "running"):
    x = x.replace(o, "<a:t>" + new + "</a:t>", 1)
wr(p17, x)
T(p17, [("trace replay, D-30 (8 seeds × 300 s) — running-mean input; re-run on D-30P (phase 2)",
         "trace replay, D-50PH (8 seeds × 300 s, 50 UEs, handover on) — checks, C3 and fusion v1 / v2 / v2.1"),
        ("offline, open-loop replay — running-mean input; re-run on D-30P (phase 2)", "not yet run on D-50PH"),
        ("6 runs on D-30 (running-mean input), delay attacks only — full PSRO re-run on D-30P (9 detectors)",
         "D-50PH, fusion v2.1: first PSRO group running since Nov 29 (the 30-UE runs are archived)"),
        ("old runs lack per-cell attribution (not formal); re-collect with r9 after D-30P", "held-back seeds 4208–4211, collected after the design freeze"),
        ("redo = implemented and evaluated on the running-mean input; numbers are replaced from D-30P in phase 2",
         "dev. = development seeds 4200–4207 · pending = not yet run on D-50PH · service time: measured on 30-UE runs, D-50PH pending")])
badge(p17, "done · dev.", *GREEN); badge(p17, "pending", *BLUE)
T("slides/" + S["p33"], [("Reference: scenario rule (no legitimate skip in D-30); 1 s may miss a brief anchor visit",
                          "Reference: handover events (D-50PH); 1 s may miss an anchor visit")])
T("slides/" + S["p38"], [("C_i · S_i · H_i  ·  LTE-anchor trust root  ·  four xApps  ·  D-30 data  ·  ns-O-RAN",
                          "C_i · S_i · H_i  ·  LTE-anchor trust root  ·  four xApps  ·  D-50PH data  ·  ns-O-RAN")])
T("slides/" + S["p43"], [("D-30 traces · one gNB compromised", "D-50PH traces · one gNB compromised"), ("train on D-30 → test here", "train on D-50PH → test here"),
                         ("Stage 3: TM3 6/8 done on Machine A; the rest on Machine B after a bit-identity gate", "Stage 3: pending (the earlier 30-UE runs are archived)"),
                         ("S3-TM3 · users on / off · collecting", "S3-TM3 · users on / off · pending"), ("S3-U20 · fewer UEs · collecting on Machine B", "D-S12 · 12 UEs · collected Nov 28")])
T("slides/" + S["p44"], [("stop when NashConv ≤ 5 % of round 1, else at 6 rounds — 5/6 runs used the full budget",
                          "stop when NashConv ≤ 5 % of round 1, else at 12 rounds (E30) — D-50PH runs pending")])
T("slides/" + S["p45"], [("Results: primary criterion not met · non-trusted rate: not comparable (DRL clean cost outside baselines) · learned attackers stay below the S_i threshold · escalation-only cannot lower clean exclusion (49.7 %)",
                          "Results on D-50PH: pending — the first PSRO group started Nov 29. The earlier 30-UE run did not meet the primary criterion (archived)")])
T("slides/" + S["p54"], [("Not yet corrected: ", "Phase 2: "), ("population, mobility, fusion, admission, RQ3 and the game", "population, peer check and fusion re-run on D-50PH (pp. 57–60); admission, RQ3 and the game"),
                         (" — phase 2 re-collects data with per-cell attribution and re-runs them", " — pending")])
T("slides/" + S["p58"], [("+0.56 over the peer check", "+0.56 over the linear peer check, +0.47 over the lower-side one"),
                         (" (seed-paired; 8 / 8 seeds; bootstrap 0.52–0.60)", " (seed-paired; 8 / 8 seeds each)")])

# 講稿
def N(slide, pairs):
    f = notes_of(slide); x = rd(f)
    for old, new in pairs:
        assert x.count(old) == 1, (f, old[:60]); x = x.replace(old, esc(new) if "<" not in new else new)
    wr(f, x)
N(S["p8"], [("In our 30-UE ns-3 trace replay with delay falsification, a simple proxy rule picks the cell with the lowest reported delay; without verification, the attacker&apos;s cell is chosen in 93.8 to 99.2 percent of those opportunities; this number is from before the delay correction and is being re-measured.".replace("&apos;", "'"),
             "With delay falsification, a simple proxy rule picks the cell with the lowest reported delay. How often the attacker's cell wins without verification is still to be measured on D-50PH; the earlier 30-UE value was from before the delay correction and is withdrawn."),
            (" 93.8% 到 99.2%（修正前數字，重新量測中）", "（這個比例在 D-50PH 上尚未量測；30 UE 修正前的 93.8–99.2% 已撤回）")])
N(S["p14"], [("in replay, the P99 per window is 1.16 to 1.42 milliseconds for P1 to P3, at most about 0.14 percent of the window. ",
              "in replay on the 30-UE runs, the P99 per window was 1.16 to 1.42 milliseconds for P1 to P3, at most about 0.14 percent of the window; the D-50PH measurement is pending. "),
             ("回放時 P1 到 P3 每窗的 P99 是 1.16 到 1.42 毫秒，最多約占一秒的 0.14%。", "30 UE 回放時 P1 到 P3 每窗的 P99 是 1.16 到 1.42 毫秒，最多約占一秒的 0.14%；D-50PH 尚未量測。")])
N(S["p16"], [("— shown on D-30. C2:", "— first results on D-50PH, pages 57 to 60. C2:"), ("— shown on D-30.", "— pending on D-50PH. C4, the game, is running and has no result yet."),
             ("——已在 D-30 上呈現。C2", "——D-50PH 第一批結果在第 57–60 頁。C2"), ("——已在 D-30 上呈現。", "——D-50PH 上尚未做。C4 賽局正在跑，還沒有結果。")])
N(S["p33"], [("D-30 無合法換手，偵測屬設計必然", "30 UE 資料無合法換手，偵測屬設計必然；D-50PH 改用換手事件")])
N(S["p45"], [("只能更嚴之設計無法降低乾淨資料之排除（E20：strict 下 49.7%）。", "只能更嚴之設計無法降低乾淨資料之排除（E20：strict 下 49.7%）。【v1.22】以上皆為 30 UE 舊結果（已封存）；D-50PH 之結果待第一組 PSRO 完成後再報。")])
N(S["p54"], [("Phase 2 re-collects the data with per-cell attribution and re-runs all of it.",
              "Phase 2 re-collected the data with per-cell counters as D-50PH: population, peer check and fusion are re-run on pages 57 to 60; admission, RQ3 and the game are pending.")])
N(S["p58"], [("0.56 more lift than the peer check, positive in all eight seeds.", "0.56 more lift than the linear peer check and 0.47 more than the lower-side peer check, positive in all eight seeds."),
             ("比同儕檢查多 0.56 的 lift，8 個 seed 全部為正。", "比線性同儕檢查多 0.56 的 lift、比只看下方的同儕檢查多 0.47，8 個 seed 全部為正。")])
N("slide42.xml", [("Stage one is the stable field from D-30:", "Stage one is the stable field from D-50PH:"),
                  ("We train on D-30 and test here, out of distribution. The runs are collecting in parallel and need about one more week; the largest variant was dropped because it was too slow to simulate.",
                   "We train on D-50PH and test here, out of distribution. This stage is pending; the earlier 30-UE runs are archived."),
                  ("第一階段是 D-30 的穩定場域", "第一階段是 D-50PH 的穩定場域"),
                  ("在 D-30 訓練、在這裡測，屬於分布外測試。目前平行收集中，約再一週完成；UE 最多的版本因為模擬太慢而放棄。", "在 D-50PH 訓練、在這裡測，屬於分布外測試。這一階段尚未開始，先前的 30 UE 模擬已封存。")])

# ---------- 3. 隱藏範本頁（原第 93–102 頁） ----------
for f in ("slide85.xml", "slide86.xml", "slide87.xml", "slide88.xml", "slide89.xml", "slide90.xml", "slide91.xml", "slide92.xml", "slide93.xml", "slide94.xml"):
    x = rd("slides/" + f); assert 'show="0"' not in x[:400]
    wr("slides/" + f, x.replace("<p:sld ", '<p:sld show="0" ', 1))

# ---------- 打包（原順序＋新檔） ----------
names = order + [n for n in new_files if n not in order]
for n in ("ppt/presentation.xml", "ppt/_rels/presentation.xml.rels", "[Content_Types].xml"):
    assert n in names
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    for n in names:
        z.write(os.path.join(D, n), n)
extra = [os.path.relpath(os.path.join(r, f), D) for r, _, fs in os.walk(D) for f in fs]
missing = sorted(set(extra) - set(names)); assert not missing, missing
print("wrote", out, "new slide", NEW, NF)
