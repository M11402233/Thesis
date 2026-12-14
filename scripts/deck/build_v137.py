"""v1.36 → v1.37（2026-12-13）：拿掉 LTE 錨點作信任根（E42 C1；使用者「依 C1 改寫…並先修正簡報」）。原檔不改。
只改可見頁之文字、講稿與第 28 頁之圖；隱藏之備用頁（Thank You 之後）不動。不新增頁。
參照改稱「核心網（split gNB 下為 CU-CP）記錄之連線 UE 名單」；LTE eNB 只描述為模擬之 EN-DC 拓樸、驗證器不用。
數字來源：data/results/phase2/e42_anchor_free/judge_E42.txt（24 seed 每窗連線名單 = 已登記母體）。"""
import os
from pptx import Presentation
from PIL import Image

D = os.path.expanduser("~/Downloads/")
SRC, DST = D + "Cindy_Thesis_v1.36.pptx", D + "Cindy_Thesis_v1.37.pptx"
assert not os.path.exists(DST), "拒絕覆寫 " + DST
p = Presentation(SRC)
S = lambda i: p.slides[i - 1]
FIG = os.path.expanduser("~/oran-zt-kpm-verification/data/results/phase2/deck_figs_v137/trust_inputs.png")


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
    if len(q.runs) == 1 or any(old in r.text for r in q.runs):
        r = [r for r in q.runs if old in r.text][0]
        r.text = r.text.replace(old, new)
        return
    txt = "".join(r.text for r in q.runs).replace(old, new)           # 跨 run：整段併入第一個 run（沿用其格式）
    for r in q.runs[1:]:
        r._r.getparent().remove(r._r)
    q.runs[0].text = txt


def rep(i, old, new):
    _rep(list(paras(S(i))), i, old, new)


def note(i, old, new):
    _rep(list(S(i).notes_slide.notes_text_frame.paragraphs), f"note {i}", old, new)


def note_prepend(i, txt):
    tf = S(i).notes_slide.notes_text_frame
    q0 = tf.paragraphs[0]
    newp = q0._p.__class__.__new__(q0._p.__class__)
    import copy
    newp = copy.deepcopy(q0._p)
    q0._p.addprevious(newp)
    q = tf.paragraphs[0]
    for r in q.runs[1:]:
        r._r.getparent().remove(r._r)
    q.runs[0].text = txt


NOTE37 = "【v1.37】拿掉 LTE 錨點作信任根（E42 C1）：身分檢查之參照改為核心網（split gNB 下為 CU-CP）記錄之連線 UE 名單；24 個 seed 每一窗此名單都等於已登記母體，故所有計數不變。LTE eNB 只是模擬之 EN-DC 拓樸，驗證器不用。"

# ---- 13 問題陳述
rep(13, "LTE anchor (CellId 1) · trust root", "LTE eNB (CellId 1) · simulated EN-DC, not a reference")
# ---- 23 相關研究對照
rep(23, "✓ UE IDs vs anchor list (count only = ablation)", "✓ UE IDs vs core connected-UE list (count only = ablation)")
note(23, "compares UE identities with the anchor's list,", "compares UE identities with the core network's connected-UE list,")
note(23, "以換手事件與錨點初始歸屬定位", "以換手事件與初始接取紀錄定位")
# ---- 27 架構
rep(27, "Trust root", "Trusted (core)")
note(27, "the LTE eNB is the anchor and trust root, the gNBs report over E2,",
     "the gNBs report over E2 (the simulated LTE eNB is not used as a reference; the trusted list of connected UEs comes from the core network),")
note(27, "LTE eNB 是錨點、也是信任根；gNB 透過 E2 上報，", "gNB 透過 E2 上報（模擬中的 LTE eNB 不當參照；可信的連線 UE 名單來自核心網），")
note_prepend(27, NOTE37)
# ---- 28 可信輸入來源
rep(28, "the anchor list, handover events and initial attachment are trusted inputs",
    "the connected-UE list (core / CU-CP), handover events and initial attachment are trusted inputs")
note(28, "the anchor's UE list, the handover events", "the connected-UE list held by the core network, the handover events")
note(28, "the anchor receiving an event is not the same as the xApp receiving it.", "the core receiving an event is not the same as the xApp receiving it.")
note(28, "錨點的 UE 名單、換手事件", "核心網記錄的連線 UE 名單、換手事件")
note(28, "錨點收到事件，不等於 xApp 收到事件", "核心網收到事件，不等於 xApp 收到事件")
note_prepend(28, NOTE37)
pic = [x for x in S(28).shapes if x.shape_type == 13][0]
w0, h0 = Image.open(FIG).size
left, top, W_, H_ = pic.left, pic.top, pic.width, pic.height
sc = min(W_ / w0, H_ / h0)
nw, nh = int(w0 * sc), int(h0 * sc)
new = S(28).shapes.add_picture(FIG, left + (W_ - nw) // 2, top + (H_ - nh) // 2, nw, nh)
pic._element.addprevious(new._element)
pic._element.getparent().remove(pic._element)
# ---- 31 P1 之身分檢查
rep(31, "the LTE anchor's UE list (read-only trust anchor)", "the core network's connected-UE list (read-only, trusted)")
rep(31, "union U of the mmWave cells' UE IDs vs the anchor list (count only = ablation)",
    "union U of the mmWave cells' UE IDs vs the connected-UE list (count only = ablation)")
rep(31, "LTE anchor", "cell C")                                # 原圖錨點方塊連向聯集；C1 下改為第三個 mmWave cell
rep(31, "compare U with the anchor list", "compare U with the core / CU-CP list")
note(31, "做法看右圖：把每個 cell、包含 LTE 錨點，在這個窗回報的 UE ID 取聯集，算出 |U|，再跟 N_known 比。一定要含錨點，否則 UE 正常回落到 LTE 時，看起來會像少了一台。",
     "做法看右圖：把各 mmWave cell 在這個窗回報的 UE ID 取聯集 U，跟核心網記錄的連線 UE 名單比對身分，不只比人數。在我們的資料裡，這份名單每一窗都等於已登記的 50 台 UE。")
note(31, "用換手事件和錨點的初始歸屬", "用換手事件和初始接取紀錄")
note(31, "Check one is the population check, C_i. The reference is N_known, the registered UE population, loaded at start-up from a read-only trust anchor the node can't change.",
     "Check one is the identity check, C_i. The reference is the core network's list of connected registered UEs, which no reporting node can change; in our data it always equals the registered population N_known.")
note(31, "Every window, I take the union of UE IDs from all cells — anchor included — and compare its size with N_known. The anchor matters: without it, a UE that normally falls back to LTE would look like a missing device.",
     "Every window, I take the union of UE IDs from the mmWave cells and compare the identities, not only the count, with that list.")
note(31, "the anchor's initial attribution", "the initial-attachment record")
note_prepend(31, NOTE37)
# ---- 33 H_i
rep(33, "is this UE’s anchor-only stay (mmWave link degraded) unusually long?", "is this UE’s last-event-LTE stay (mmWave link degraded) unusually long?")
note(33, "所以我不再用「有沒有經過錨點窗」", "所以我不再用「有沒有經過 LTE 窗」")
note(33, "UE 並沒有消失，錨點還在回報它，只是太久沒回來。", "UE 並沒有消失，名單上還有它，只是 mmWave 上太久沒有收到資料。")
note(33, "whether the change passed through the anchor.", "whether the change passed through LTE.")
note(33, "The UE hasn't vanished — the anchor still reports it.", "The UE hasn't vanished — it is still listed; it just receives nothing over mmWave.")
# ---- 34 P1 序列圖
rep(34, "+ LTE anchor", "+ core / CU-CP list")
rep(34, "load trust anchors once", "load trusted references once")
note(34, "loads the trust anchors from the DB once.", "loads the trusted references (registered UE IDs, frozen baselines) once.")
# ---- 35 P1 流程
rep(35, "C_i: mmWave UE-ID union = anchor list ?", "C_i: mmWave UE-ID union = connected-UE list ?")
note(35, "At start-up P1 loads the trust anchors once.", "At start-up P1 loads the trusted references once.")
note(35, "the union of UE IDs from all cells and the LTE anchor must equal the known population.",
     "the union of UE IDs from the mmWave cells must equal the core network's connected-UE list.")
note(35, "啟動時 P1 只載入一次信任錨點。", "啟動時 P1 只載入一次可信參照。")
note(35, "所有 cell 加上 LTE 錨點的 UE ID 聯集要等於已知人數；", "各 mmWave cell 的 UE ID 聯集要等於核心網的連線 UE 名單；")
# ---- 38、39 學習
rep(38, "LTE-anchor trust root", "core connected-UE list")
note(38, "the evidence, the anchor, the four xApps", "the evidence, the trusted references, the four xApps")
note(38, "證據、錨點、四個 xApp", "證據、可信參照、四個 xApp")
rep(39, "LTE anchor = trust root", "core connection list = trusted reference")
# ---- 50、51 環境
rep(50, "CellId 1 · anchor", "CellId 1 · EN-DC, not a reference")
rep(50, "TrustAnchor (read-only)", "Trusted references (read-only)")
note(50, "with seven gNBs and one LTE anchor", "with seven gNBs and one LTE eNB")
note(50, "七個 gNB 和一個 LTE 錨點", "七個 gNB 和一個 LTE eNB")
rep(51, "7 gNBs + 1 LTE anchor (the node the attacker cannot control)", "7 gNBs + 1 LTE eNB (EN-DC; not used as a reference)")
rep(51, "icons are illustrative; 7 gNBs + 1 LTE anchor", "icons are illustrative; 7 gNBs + 1 LTE eNB")
# ---- 57 v2.1
rep(57, "the anchor's initial attribution (Δ_A = 0, frozen)", "the initial-attachment record (core / CU-CP; Δ_A = 0, frozen)")
note(57, "the initial attachment recorded at the anchor.", "the initial-attachment record from the core network.")
note(57, "錨點記錄的初次連線。", "核心網記錄的初次連線。")

# ---- 檢查：可見頁不再出現 anchor／錨點（講稿中之歷史修訂註記除外，另列）
import re
left_ = []
for i, s in enumerate(p.slides, 1):
    if s._element.get("show") == "0":
        continue
    for q in paras(s):
        t = "".join(r.text for r in q.runs)
        if re.search(r"(?i)anchor|錨點|trust root", t):
            left_.append((i, t[:80]))
print("可見頁殘留：", left_)
p.save(DST)
print("wrote", DST)
