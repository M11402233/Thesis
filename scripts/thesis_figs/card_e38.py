"""E38 小卡（中文一頁摘要）。數字只讀 data/results/phase2/e38_wide/report.json 與 E33 之輸出（同 fig_e38.py），並以斷言對照。
用法：python3 scripts/thesis_figs/card_e38.py <NotoSansCJK-Regular.ttc> <NotoSansCJK-Bold.ttc> <輸出.png>"""
import json, sys, statistics as st, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
REG, BOLD, OUT = sys.argv[1:4]
fm.fontManager.addfont(REG); fm.fontManager.addfont(BOLD)
plt.rcParams["font.family"] = fm.FontProperties(fname=REG).get_name()
P = "data/results/phase2/"
W = json.load(open(P + "e38_wide/report.json"))
C = json.load(open(P + "e33s2_capability/capability_report.json"))["per_seed"]
N = json.load(open(P + "e33s2_newseed/newseed_report.json"))["main"]["per_seed"]
A = ("D0", "L", "R")
wide = {k: {a: W[k]["arms"][a]["E_own_mean"] * 100 for a in A} for k in ("dev", "new")}
nar = {"dev": {a: st.mean(v["lure"] for v in C[a]["drl_exploiter"].values()) * 100 for a in A},
       "new": {a: st.mean(N[s][a]["E"] for s in N) * 100 for a in A}}
assert [round(wide["dev"][a], 2) for a in A] == [83.33, 20.94, 15.68]
assert [round(wide["new"][a], 2) for a in A] == [81.81, 15.22, 15.60]
assert [round(nar["dev"][a], 2) for a in A] == [22.17, 13.89, 13.65]
assert [round(nar["new"][a], 2) for a in A] == [20.52, 12.44, 12.87]
dLR = {k: W[k]["diffs"]["L-R"] for k in ("dev", "new")}
INK, MUTE, CN, CW = "#16202E", "#5B6676", "#8C96A3", "#C8432F"
fig = plt.figure(figsize=(7.2, 9.6)); fig.patch.set_facecolor("white")
def T(y, s, size=12, color=INK, bold=False, x=.06):
    fig.text(x, y, s, fontsize=size, color=color, va="top", fontproperties=fm.FontProperties(fname=BOLD if bold else REG, size=size))
T(.965, "E38｜攻擊者可改的範圍放寬之後", 18, bold=True)
T(.925, "2026-12-10 完成・檢查 W-1～W-4 通過・開發 seed＋新 seed 4208–4215（讀一次）", 9.5, MUTE)
T(.885, "攻擊者能把延遲報成真值的 0.05～2.5 倍（原本 0.5～1.5 倍），重新訓練；", 11.5)
T(.858, "防禦端維持 E33 凍結版本，沒有重訓。", 11.5)
ax = fig.add_axes([.10, .50, .84, .32])
x = range(3); w = .36
for k, off, hatch in (("dev", 0, None),):
    pass
labels = ["D0\n規則・未更新", "L\n學習型・已更新", "R\n簡單規則・已更新"]
for j, (k, ttl) in enumerate((("dev", "開發"), ("new", "新 seed"))):
    pass
xs = [0, 1, 2]
for i, a in enumerate(A):
    for j, (k, sh) in enumerate((("dev", -.2), ("new", .2))):
        ax.bar(i + sh - .085, nar[k][a], .16, color=CN)
        ax.bar(i + sh + .085, wide[k][a], .16, color=CW)
        ax.text(i + sh + .085, wide[k][a] + 1.5, f"{wide[k][a]:.0f}", ha="center", fontsize=9.5, color=INK)
        ax.text(i + sh - .085, nar[k][a] + 1.5, f"{nar[k][a]:.0f}", ha="center", fontsize=9.5, color=MUTE)
        ax.text(i + sh, -9, "開發" if k == "dev" else "新", ha="center", fontsize=9, color=MUTE)
ax.set_xticks(xs); ax.set_xticklabels(labels, fontsize=10.5); ax.tick_params(axis="x", pad=18)
ax.set_ylim(0, 95); ax.set_ylabel("被誘導的比例（%）", fontsize=10.5)
for sp in ("top", "right"): ax.spines[sp].set_visible(False)
ax.grid(axis="y", color="#E3E8EF"); ax.set_axisbelow(True)
ax.bar(0, 0, color=CN, label="原範圍 0.5～1.5（E33）"); ax.bar(0, 0, color=CW, label="放寬 0.05～2.5（E38）")
ax.legend(loc="upper right", frameon=False, fontsize=10)
T(.405, "結果", 13, bold=True)
T(.375, f"・未更新的規則版 D0：{nar['dev']['D0']:.0f}% → {wide['dev']['D0']:.0f}%（新 seed {nar['new']['D0']:.0f}% → {wide['new']['D0']:.0f}%），", 11)
T(.350, "　比不限範圍的腳本攻擊（51%）還高；攻擊者 94% 的時間把延遲報成一半以下。", 11)
T(.322, f"・更新過的 L、R 只升到 {min(wide['new']['L'], wide['new']['R']):.0f}～{max(wide['dev']['L'], wide['dev']['R']):.0f}%，8 個 seed 全部比 D0 低約 62～68 個百分點。", 11)
T(.294, f"・L 和 R 沒有差別（L−R：開發 {dLR['dev']['mean_pp']:+.1f}、新 seed {dLR['new']['mean_pp']:+.1f} 個百分點，區間都含 0）。", 11)
T(.250, "代表什麼", 13, bold=True)
T(.222, "・之前「學習型攻擊者對 D0 比較弱」是範圍設太窄造成的", 11)
T(.199, "　（事先寫定的解讀：≥ 40% → 範圍是主因）。", 11)
T(.174, "・「有沒有更新防禦」差很多；「用學習還是簡單規則更新」沒差。", 11)
T(.138, "限制", 13, bold=True, color=CW)
T(.110, "・防禦沒對寬範圍重訓；×0.05 屬極端幅度，實務上可不可行未評估。", 10.5, MUTE)
T(.087, "・攻擊者另外知道上一秒的 peer 中位數（同 E33），超出「只知自身歷史」的威脅範圍。", 10.5, MUTE)
T(.064, "・開發 L 的平均被 seed 4207（60%）拉高，其餘 7 個 seed 9～24%。", 10.5, MUTE)
T(.030, "資料：data/results/phase2/e38_wide/report.json｜正文 5.8b、圖 5-1", 8.5, MUTE)
fig.savefig(OUT, dpi=200, facecolor="white"); print("ok", OUT)
