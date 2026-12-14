"""v1.34 → v1.35（2026-12-09）：架構頁（第 28 頁）拿掉 Implementation 說明、改為一行 DB 註記。原檔不改。"""
import os
from pptx import Presentation
D = os.path.expanduser("~/Downloads/"); p = Presentation(D + "Cindy_Thesis_v1.34.pptx")
s = p.slides[27]
sh = [x for x in s.shapes if x.shape_id == 51]; assert len(sh) == 1 and sh[0].text_frame.text.startswith("Implementation level")
x = sh[0]
tf = x.text_frame
ps = tf.paragraphs
for q in ps[1:]: q._p.getparent().remove(q._p)
rs = ps[0].runs
for r in rs[1:]: r._r.getparent().remove(r._r)
rs[0].text = "DB and Resource Termination: in-process abstraction in the prototype, no database software"
x.height = 320040
tt = s.notes_slide.notes_text_frame
tt.text = tt.text + "\n\n【DB】\nThe DB box is a logical shared data layer. In the prototype it is an in-memory structure passed by callback inside one process; no database product is used. 中文：DB 方塊是邏輯上的共享資料層，原型中是同一行程內的記憶體資料結構，沒有使用任何資料庫軟體。"
out = D + "Cindy_Thesis_v1.35.pptx"; assert not os.path.exists(out); p.save(out); print(out)
