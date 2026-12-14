#!/usr/bin/env python3
"""arch_formal.py — 正文圖 3-1（C-ZT 系統架構，書面版）。架構同簡報 v1.31 第 28 頁，另標出可信輸入之來源與送入方式（同第 29 頁）。
同一份幾何 → docs/thesis/figs/fig3-1_architecture.drawio（可於 draw.io 編輯）與 .png（matplotlib 繪製）。示意圖，不讀結果。
用法：python3 scripts/thesis_figs/arch_formal.py"""
import os
from xml.sax.saxutils import escape
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, FancyArrowPatch

OUT = "docs/thesis/figs"
W, H = 1100, 690
K, GREY, FILL = "#000000", "#555555", "#E6E6E6"

# ---------------------------------------------------------------- 幾何（draw.io 座標，px）
# kind：frame（大框、標題靠上）、box、proposed（本研究提出之 xApp）、dashed（提出、只做單元測試）、
#       root（信任根，雙框）、tamper（可竄改 KPM 之節點，粗框）、note（說明文字框）、text（純文字）
B = [
    ("npn", "frame", 15, 15, 1070, 660, "5G Closed Non-Public Network (NPN)", 13, "left"),
    ("ric", "frame", 35, 50, 810, 345, "Near-RT RIC", 13, "center"),
    ("p1", "proposed", 55, 90, 140, 62, "P1 Detection\nxApp", 11, "center"),
    ("p2", "proposed", 215, 90, 140, 62, "P2 Trust\nAssessment xApp", 11, "center"),
    ("p3", "proposed", 375, 90, 140, 62, "P3 Policy\nEnforcement xApp", 11, "center"),
    ("rc", "box", 535, 90, 120, 62, "RC xApp\n(consumer)", 11, "center"),
    ("ar", "proposed", 675, 90, 153, 62, "Available-resource\nevaluation xApp", 11, "center"),
    ("db", "box", 385, 190, 270, 42, "DB (policy-admitted KPM)", 11, "center"),
    ("rt", "proposed", 675, 190, 153, 42, "Resource\nTermination", 11, "center"),
    ("e2t", "box", 55, 310, 140, 48, "E2 Termination", 11, "center"),
    ("sub", "box", 210, 310, 140, 48, "Subscription\nManagement", 11, "center"),
    ("feed", "box", 368, 300, 178, 70, "Trusted-input feed\n(anchor UE list, handover\nevents, initial attachment)", 10.5, "center"),
    ("note", "note", 562, 300, 266, 70, "Solid boxes run in the trace-replay prototype\nas logical modules in one process; DB and\nResource Termination are in-process.\nDashed box: proposed, unit-tested only.", 9.5, "left"),
    ("oauth", "dashed", 870, 280, 195, 64, "Authorization Server\nOAuth 2.0 (RFC 6749)", 11, "center"),
    ("ran", "frame", 35, 440, 810, 150, "RAN (E2 nodes)", 13, "center"),
    ("lte", "root", 55, 482, 170, 78, "LTE eNB (cell 1)\nanchor = trust root\nUE list, initial attachment", 10, "center"),
    ("g1", "box", 245, 492, 100, 52, "gNB 1", 11, "center"),
    ("g2", "box", 360, 492, 100, 52, "gNB 2", 11, "center"),
    ("dots", "text", 465, 492, 50, 52, "· · ·", 14, "center"),
    ("gk", "tamper", 525, 486, 300, 64, "gNB k\nnode that can tamper with its KPM reports\n(valid credentials; values in range)", 10, "center"),
    ("ue", "box", 35, 610, 810, 40, "UEs (closed, known population)", 11, "center"),
]
# 邊：(id, 樣式, [點…], 標籤, 標籤位置 (x, y), 標籤對齊)；樣式 solid／dotted（假設可信之輸入）／line（無箭頭）
E = [
    ("e_p12", "solid", [(195, 121), (215, 121)], None, None, None),
    ("e_p23", "solid", [(355, 121), (375, 121)], None, None, None),
    ("e_p3db", "solid", [(445, 152), (445, 190)], None, None, None),
    ("e_dbrc", "solid", [(595, 190), (595, 152)], None, None, None),
    ("e_dbrt", "solid", [(655, 211), (675, 211)], None, None, None),
    ("e_rtar", "solid", [(751, 190), (751, 152)], None, None, None),
    ("e_e2p1", "solid", [(95, 310), (95, 152)], None, None, None),
    ("e_sub", "line", [(195, 334), (210, 334)], None, None, None),
    ("e_feed", "dotted", [(457, 300), (457, 268), (160, 268), (160, 152)], None, None, None),
    ("e_ranE2", "solid", [(95, 440), (95, 358)], "E2: KPM reports (verified;\nattack injection point)", (101, 418), "left"),
    ("e_ranFeed", "dotted", [(457, 440), (457, 370)], "assumed trusted; not delivered over\nE2 today; replayed from ns-3 traces", (464, 418), "left"),
    ("e_oauthRic", "solid", [(870, 312), (845, 312)], None, None, None),
    ("e_oauthRan", "line", [(882, 344), (882, 515), (845, 515)], "tokens", (849, 503), "left"),
    ("e_ue", "line", [(440, 590), (440, 610)], None, None, None),
]
LEG = [("proposed", "Proposed in this work"), ("root", "Trust root (LTE anchor)"), ("tamper", "Can tamper with its KPM"),
       ("dashed", "Proposed, unit-tested only"), ("solid", "E2: KPM reports (verified)"),
       ("dotted", "Trusted input (assumed)")]
LX, LY = 897, 420


# ---------------------------------------------------------------- draw.io
def style(kind, size, align):
    base = f"whiteSpace=wrap;html=1;fontSize={size};fontFamily=Helvetica;align={align};verticalAlign=middle;strokeColor={K};"
    return {
        "frame": base.replace("verticalAlign=middle", "verticalAlign=top") + f"fillColor=none;fontStyle=1;strokeColor={GREY};spacingLeft=8;",
        "box": base + "fillColor=#FFFFFF;",
        "proposed": base + f"fillColor={FILL};fontStyle=1;",
        "dashed": base + f"fillColor={FILL};fontStyle=1;dashed=1;dashPattern=6 4;",
        "root": base + "fillColor=#FFFFFF;shape=ext;double=1;",
        "tamper": base + "fillColor=#FFFFFF;strokeWidth=3;",
        "note": base + f"fillColor=#FFFFFF;strokeColor={GREY};fontColor=#333333;spacingLeft=6;",
        "text": base + "fillColor=none;strokeColor=none;",
    }[kind]


def edge_style(kind):
    s = f"html=1;rounded=0;strokeColor={K};strokeWidth=1.3;fontSize=10;"
    return s + {"solid": "endArrow=block;endFill=1;", "line": "endArrow=none;",
                "dotted": "endArrow=open;endFill=0;dashed=1;dashPattern=2 3;strokeWidth=1.6;"}[kind]


def html(t):
    return "<br>".join(escape(x) for x in t.split("\n"))


def drawio():
    cells = ['<mxCell id="0"/>', '<mxCell id="1" parent="0"/>']
    for i, kind, x, y, w, h, t, size, align in B:
        cells.append(f'<mxCell id="{i}" value="{escape(html(t))}" style="{style(kind, size, align)}" vertex="1" parent="1">'
                     f'<mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry"/></mxCell>')
    for i, kind, pts, lab, lpos, lal in E:
        (sx, sy), (tx, ty) = pts[0], pts[-1]
        mid = "".join(f'<mxPoint x="{x}" y="{y}"/>' for x, y in pts[1:-1])
        cells.append(f'<mxCell id="{i}" value="" style="{edge_style(kind)}" edge="1" parent="1"><mxGeometry relative="1" as="geometry">'
                     f'<mxPoint x="{sx}" y="{sy}" as="sourcePoint"/><mxPoint x="{tx}" y="{ty}" as="targetPoint"/>'
                     + (f'<Array as="points">{mid}</Array>' if mid else "") + '</mxGeometry></mxCell>')
        if lab:
            n = lab.count("\n") + 1
            cells.append(f'<mxCell id="{i}_lab" value="{escape(html(lab))}" style="text;html=1;fontSize=10;fontFamily=Helvetica;align={lal};'
                         f'verticalAlign=middle;fontStyle=2;" vertex="1" parent="1"><mxGeometry x="{lpos[0]}" y="{lpos[1] - 7 * n}" width="230" height="{14 * n}" as="geometry"/></mxCell>')
    for n, (kind, lab) in enumerate(LEG):
        y = LY + 26 * n
        if kind in ("solid", "dotted"):
            cells.append(f'<mxCell id="leg{n}" value="" style="{edge_style(kind)}" edge="1" parent="1"><mxGeometry relative="1" as="geometry">'
                         f'<mxPoint x="{LX}" y="{y + 9}" as="sourcePoint"/><mxPoint x="{LX + 30}" y="{y + 9}" as="targetPoint"/></mxGeometry></mxCell>')
        else:
            cells.append(f'<mxCell id="leg{n}" value="" style="{style(kind, 10, "center")}" vertex="1" parent="1">'
                         f'<mxGeometry x="{LX}" y="{y}" width="30" height="18" as="geometry"/></mxCell>')
        cells.append(f'<mxCell id="leg{n}t" value="{escape(lab)}" style="text;html=1;fontSize=9.5;fontFamily=Helvetica;align=left;verticalAlign=middle;" '
                     f'vertex="1" parent="1"><mxGeometry x="{LX + 38}" y="{y}" width="170" height="18" as="geometry"/></mxCell>')
    return ('<mxfile host="arch_formal.py"><diagram id="fig3-1" name="Fig 3-1 C-ZT architecture">'
            f'<mxGraphModel dx="{W}" dy="{H}" grid="1" gridSize="5" page="1" pageWidth="{W}" pageHeight="{H}" background="#FFFFFF"><root>'
            + "".join(cells) + "</root></mxGraphModel></diagram></mxfile>\n")


# ---------------------------------------------------------------- PNG（同一幾何）
def png(path):
    fig = plt.figure(figsize=(W / 100, H / 100), dpi=100)
    ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, W); ax.set_ylim(H, 0); ax.axis("off")
    pt = lambda px: px * 0.75

    def rect(kind, x, y, w, h):
        lw, ls, fc, ec = 1.0, "-", "white", K
        if kind == "frame":
            fc, ec = "none", GREY
        elif kind in ("proposed", "dashed"):
            fc = FILL
        if kind == "dashed":
            ls = (0, (6, 4))
        if kind == "tamper":
            lw = 2.6
        if kind == "note":
            ec = GREY
        if kind != "text":
            ax.add_patch(Rectangle((x, y), w, h, fc=fc, ec=ec, lw=lw, ls=ls, zorder=2))
        if kind == "root":
            ax.add_patch(Rectangle((x + 3, y + 3), w - 6, h - 6, fc="none", ec=K, lw=1.0, zorder=2))

    for i, kind, x, y, w, h, t, size, align in B:
        rect(kind, x, y, w, h)
        bold = kind in ("frame", "proposed", "dashed")
        if kind == "frame":
            tx = x + 8 if align == "left" else x + w / 2
            ax.text(tx, y + 6, t, ha=align, va="top", fontsize=pt(size), weight="bold", zorder=3)
        else:
            tx = x + 6 if align == "left" else x + w / 2
            ax.text(tx, y + h / 2, t, ha=align, va="center", fontsize=pt(size), weight="bold" if bold else "normal",
                    color="#333333" if kind == "note" else K, linespacing=1.25, zorder=3)
    for i, kind, pts, lab, lpos, lal in E:
        ls = (0, (2, 3)) if kind == "dotted" else "-"
        lw = 1.6 if kind == "dotted" else 1.3
        xs, ys = zip(*pts)
        ax.plot(xs[:-1] + (xs[-1],), ys, color=K, lw=lw, ls=ls, zorder=1, solid_capstyle="butt")
        if kind != "line":
            st = "-|>" if kind == "solid" else "->"
            (x0, y0), (x1, y1) = pts[-2], pts[-1]
            d = max(abs(x1 - x0), abs(y1 - y0))
            tail = (x1 - (x1 - x0) * 10 / d, y1 - (y1 - y0) * 10 / d)        # 只畫箭頭（最後 10 px），線本身保留點線
            ax.add_patch(FancyArrowPatch(tail, pts[-1], arrowstyle=st, mutation_scale=11, color=K, lw=1.3, ls="-", zorder=4,
                                         shrinkA=0, shrinkB=0))
        if lab:
            ax.text(lpos[0], lpos[1], lab, ha=lal, va="center", fontsize=pt(10), style="italic", linespacing=1.2, zorder=3,
                    bbox=dict(fc="white", ec="none", pad=0.5))
    for n, (kind, lab) in enumerate(LEG):
        y = LY + 26 * n
        if kind in ("solid", "dotted"):
            ls = (0, (2, 3)) if kind == "dotted" else "-"
            ax.plot([LX, LX + 30], [y + 9, y + 9], color=K, lw=1.4, ls=ls)
            ax.add_patch(FancyArrowPatch((LX + 22, y + 9), (LX + 30, y + 9), arrowstyle="-|>" if kind == "solid" else "->",
                                         mutation_scale=10, color=K, lw=1.3, shrinkA=0, shrinkB=0))
        else:
            rect(kind, LX, y, 30, 18)
        ax.text(LX + 38, y + 9, lab, ha="left", va="center", fontsize=pt(9.5))
    fig.savefig(path, dpi=200, facecolor="white")


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    open(os.path.join(OUT, "fig3-1_architecture.drawio"), "w").write(drawio())
    png(os.path.join(OUT, "fig3-1_architecture.png"))
    print("wrote", OUT)
