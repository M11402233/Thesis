"""v1.38 → v1.39（2026-12-13）：驗證 LTE anchor 已拿掉後之殘留（v1.37 漏掉者）並潤稿。原檔不改。
- 第 13 頁講稿：三樣單一節點改不了之參照，名冊改稱核心網記錄之名單
- 第 31 頁講稿：中文「信任錨」殘留；v1.11 修訂註記內「LTE 錨點回報之集合」之舊理由改寫
- 第 33 頁講稿：「須經錨點窗」→「須經 LTE 過渡窗」
- 第 34 頁講稿：「信任錨」→「可信參照」
- 第 51 頁場域圖（圖內文字）：「LTE anchor coverage (entire field)」→「LTE eNB coverage (EN-DC)」（圖檔 deck_figs_v139/f51_field.png）
- 隱藏備用頁 79、80、81、95、102：anchor 說法改為 core / CU-CP 名單或 LTE eNB；102 標題加 superseded"""
import os
from pptx import Presentation
from PIL import Image

D = os.path.expanduser("~/Downloads/")
SRC, DST = D + "Cindy_Thesis_v1.38.pptx", D + "Cindy_Thesis_v1.39.pptx"
assert not os.path.exists(DST), "拒絕覆寫 " + DST
FIG = os.path.expanduser("~/oran-zt-kpm-verification/data/results/phase2/deck_figs_v139/f51_field.png")
p = Presentation(SRC)
S = lambda i: p.slides[i - 1]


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


def note_set(i, startswith, new):
    hit = [q for q in S(i).notes_slide.notes_text_frame.paragraphs if "".join(r.text for r in q.runs).startswith(startswith)]
    assert len(hit) == 1, (i, startswith, len(hit))
    q = hit[0]
    for r in q.runs[1:]:
        r._r.getparent().remove(r._r)
    q.runs[0].text = new


# ---- 講稿
note(13, "已登記的裝置總數、同一秒鄰近 cell 的觀測", "核心網記錄的已登記裝置名單、同一秒鄰近 cell 的觀測")
note(31, "第一個是人數檢查 C_i。參照是 N_known，也就是這個封閉場域登記的 UE 母體，啟動時從唯讀的信任錨載入，被攻陷的節點改不了。",
     "第一個是身分檢查 C_i。參照是核心網記錄的連線 UE 名單，也就是這個封閉場域登記的 UE 母體 N_known；它是唯讀的，被攻陷的節點改不了。")
note_set(31, "【v1.11 修訂】",
         "【v1.11 修訂，v1.39 更新】只比人數會漏掉 k-for-k 替換（刪真 ID、加假 ID 後人數不變），所以改比身分集合。"
         "v1 之 C_i 違反施加於當窗所有節點；v2.1 改為定位後處置，剩餘之連帶損失已於 D-50PH 量化（融合 v2.1 頁）。"
         "舊版以 LTE 錨點回報之集合為參照之說明已移除：錨點不再作信任根（v1.37）。")
note(33, "舊版「須經錨點窗」", "舊版「須經 LTE 過渡窗」")
note(34, "從 DB 讀一次信任錨", "從 DB 讀一次可信參照")

# ---- 第 51 頁：場域圖（圖內文字）
pic = [x for x in S(51).shapes if x.shape_type == 13]
assert len(pic) == 1
pic = pic[0]
L, T, W, H = pic.left, pic.top, pic.width, pic.height
w0, h0 = Image.open(FIG).size
assert abs(w0 / h0 - W / H) < 0.01, "新圖比例與原圖不同"
new = S(51).shapes.add_picture(FIG, L, T, W, H)
pic._element.addprevious(new._element)
pic._element.getparent().remove(pic._element)

# ---- 隱藏備用頁（原則：只改會與 C1 矛盾之字；30 UE 歸檔頁內之歷史敘述保留）
for i in (79, 80):
    rep(i, "+ LTE anchor", "+ core / CU-CP list")
rep(81, "load trust anchors from DB", "load trusted references from DB")
rep(81, "|union of UE IDs, all cells + LTE anchor| != N_known", "union of mmWave UE IDs != connected-UE list")
rep(95, "1 LTE anchor", "1 LTE eNB")
rep(102, "Threat Model & Trust Root", "Threat Model & Trust Root (superseded: LTE anchor removed, v1.37)")

# ---- 檢查：可見頁（文字、講稿）不得殘留
import re
bad = []
for i, s in enumerate(p.slides, 1):
    if s._element.get("show") == "0":
        continue
    texts = ["".join(r.text for r in q.runs) for q in paras(s)]
    if s.has_notes_slide:
        texts += ["".join(r.text for r in q.runs) for q in s.notes_slide.notes_text_frame.paragraphs]
    for t in texts:
        t2 = t.replace("硬體信任根", "")                      # 第 11 頁：硬體 root of trust，與本案無關
        if re.search(r"(?i)anchor|錨|信任根|trust root|TrustAnchor", t2) and not t2.startswith("【v1.37】") and "v1.39 更新" not in t2 and "【v1.23】" not in t2:
            bad.append((i, t[:90]))
print("可見頁殘留：", bad)
p.save(DST)
print("wrote", DST)
