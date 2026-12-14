"""v1.25 → v1.26：規則版結果頁（第 59 頁）之後加 3 張開發結果圖（figs_v126.py）。原檔不改。"""
import copy, os
from pptx import Presentation
D = os.path.expanduser("~/Downloads/"); F = "data/results/phase2/deck_figs_v126/"
p = Presentation(D + "Cindy_Thesis_v1.25.pptx"); base = p.slides[56]
PAGES = [
 ("RQ3: The Rule Barely Lowers the Lure Rate", "r1_D0_lure.png",
  "Result: with the rule D0, the lure rate stays about the same — drift 1 %/s: 50.4 → 50.1 %. Condition: 8 development seeds, offline replay, scripted delay attacks, same-window comparison. Limit: only D0; not every verification method.",
  "Does the rule protect the decision? Hardly. The two markers almost coincide in all four attacks. This covers the rule only.", "規則版有保護決策嗎？幾乎沒有，四種攻擊下兩個符號幾乎重疊。這只代表規則版。"),
 ("Under Drift, More Falsified Reports Can Be Flagged", "r2_drift_flags.png",
  "Result: extra inputs flag far more falsified reports; simple rules do so too, so an extra benefit of RL is not confirmed. Condition: development seeds, downward drift, designed after earlier results. Limit: hollow = over a clean limit; drift ends at ×0.05 (extreme).",
  "Both the learned detector and simple rules flag more. Hollow markers broke a clean limit and do not count as success. R-two is not the primary rule; R-down is.", "學習型和簡單規則都多抓到。空心點超出乾淨上限，不算成功。R-two 不是主要規則，主要規則是 R-down。"),
 ("More Flags: Large Gain Under Drift, Not Elsewhere", "r3_regret_vs_D0.png",
  "Result: under drift most seeds have much lower decision loss; without a strong attack medians are near zero and one seed is much worse. Condition: relative regret after injection, development seeds. Limit: that seed (4200) also broke a limit for TL⁺ and R-down.",
  "Decision loss relative to the rule, one dot per seed. These relative values are not the milliseconds used in the replay of page one, so do not compare them directly.", "和規則版相比的決策損失，一點一個 seed。這是比例，和第一張圖的算法不同，不要直接比大小。")]
new = []
for title, fig, text, en, zh in PAGES:
    s = p.slides.add_slide(base.slide_layout)
    for ph in list(s.placeholders): ph._element.getparent().remove(ph._element)
    for sh in base.shapes:
        if sh.shape_type != 13: s.shapes._spTree.append(copy.deepcopy(sh._element))
    by = {sh.shape_id: sh for sh in s.shapes}
    for sid, t in ((3, title), (3031, text)):
        q = by[sid].text_frame.paragraphs[0]; q.runs[0].text = t
        for r in q.runs[1:]: r._r.getparent().remove(r._r)
        for extra in by[sid].text_frame.paragraphs[1:]: extra._p.getparent().remove(extra._p)
        if sid == 3031: q.runs[0].font.bold = False; q.runs[0].font.size = 177800
    from PIL import Image
    w, h = Image.open(F + fig).size
    H = 3474720; W = int(H * w / h)
    if W > 11091672: W = 11091672; H = int(W * h / w)
    s.shapes.add_picture(F + fig, (p.slide_width - W) // 2, 1325880 + (3474720 - H) // 2, W, H)
    s.notes_slide.notes_text_frame.text = "【English】\n" + en + "\n\n【中文】\n" + zh
    new.append(s)
ids = p.slides._sldIdLst; els = list(ids)[-3:]
for i, e in enumerate(els): ids.remove(e); ids.insert(59 + i, e)
out = D + "Cindy_Thesis_v1.26.pptx"; assert not os.path.exists(out); p.save(out); print(out)
