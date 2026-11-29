"""簡報建置共用函式（v1.24 起）。Deck(src, add_slide) 解壓 src；各函式皆對整段文字作精確比對，找不到即 AssertionError。"""
import html, os, re, shutil, subprocess, sys, tempfile, zipfile
from xml.sax.saxutils import escape as esc


def forms(s):
    a = esc(s)
    return [a, a.replace("'", "&apos;"), a.replace('"', "&quot;"), a.replace("'", "&apos;").replace('"', "&quot;")]


class Deck:
    def __init__(self, src, add_slide):
        self.D = tempfile.mkdtemp(); self.P = self.D + "/ppt/"; self.ADD = add_slide
        z = zipfile.ZipFile(src); z.extractall(self.D); self.order = z.namelist()

    rd = lambda self, f: open(self.P + f, encoding="utf-8").read()
    def wr(self, f, x): open(self.P + f, "w", encoding="utf-8").write(x)

    # ---- 文字 ----
    def T(self, s, pairs):
        f = f"slides/{s}.xml"; x = self.rd(f)
        for p in pairs:
            old, new, n = (tuple(p) + (1,))[:3]
            for o in forms(old):
                if x.count("<a:t>" + o + "</a:t>") == n:
                    x = x.replace("<a:t>" + o + "</a:t>", "<a:t>" + esc(new) + "</a:t>"); break
            else:
                raise AssertionError((f, old[:70]))
        self.wr(f, x)

    def notes_of(self, s):
        return "notesSlides/" + re.search(r'Target="../notesSlides/([^"]+)"', self.rd(f"slides/_rels/{s}.xml.rels")).group(1)

    def N(self, s, pairs):
        f = self.notes_of(s); x = self.rd(f)
        for old, new in pairs:
            for o in forms(old):
                if x.count(o) == 1:
                    x = x.replace(o, esc(new)); break
            else:
                hit = []
                for m in re.finditer(r"<a:p>.*?</a:p>", x, re.S):
                    txt = "".join(html.unescape(t) for t in re.findall(r"<a:t>([^<]*)</a:t>", m.group(0)))
                    if txt.count(old) == 1:
                        hit.append((m, txt))
                assert len(hit) == 1, (f, old[:70], len(hit))
                m, txt = hit[0]; seg = m.group(0)
                ppr = re.search(r"<a:pPr.*?(?:/>|</a:pPr>)", seg, re.S)
                rpr = re.search(r"<a:rPr[^>]*/>|<a:rPr[^>]*>.*?</a:rPr>", seg, re.S)
                x = x[:m.start()] + "<a:p>" + (ppr.group(0) if ppr else "") + "<a:r>" + (rpr.group(0) if rpr else "") \
                    + "<a:t>" + esc(txt.replace(old, new)) + "</a:t></a:r></a:p>" + x[m.end():]
        self.wr(f, x)

    def set_notes(self, s, en, zh):
        f = self.notes_of(s); x = self.rd(f)
        para = lambda t: "<a:p><a:endParaRPr/></a:p>" if t == "" else "<a:p><a:r><a:t>" + esc(t) + "</a:t></a:r></a:p>"
        body = "".join(para(t) for t in ["【English】"] + en + ["", "【中文】"] + zh)
        i = x.index('<p:ph type="body"'); a = x.index("<p:txBody>", i); b = x.index("</p:txBody>", a)
        k = a + re.search(r"<a:lstStyle/>|</a:lstStyle>", x[a:b]).end()
        self.wr(f, x[:k] + body + x[b:])

    # ---- 圖形 ----
    def shapes(self, s, kind="sp"):
        x = self.rd(f"slides/{s}.xml")
        return x, [m for m in re.finditer(rf"<p:{kind}>.*?</p:{kind}>", x, re.S)]

    def del_shape_with_text(self, s, text):
        x, ms = self.shapes(s)
        hit = [m for m in ms if "<a:t>" + esc(text) + "</a:t>" in m.group(0)]
        assert len(hit) == 1, (s, text, len(hit))
        m = hit[0]; self.wr(f"slides/{s}.xml", x[:m.start()] + x[m.end():])

    def del_pics(self, s, keep):
        """保留第 keep（0 起算）張圖，其餘刪除"""
        x, ms = self.shapes(s, "pic")
        for i, m in reversed(list(enumerate(ms))):
            if i not in keep:
                x = x[:m.start()] + x[m.end():]
        self.wr(f"slides/{s}.xml", x)

    def layout_pics(self, s, y, h, x0=548640, width=11091672, gap=182880):
        """所有圖片等高 h、置中排成一列（不超過 width）"""
        x, ms = self.shapes(s, "pic")
        dims = [tuple(int(v) for v in re.search(r'<a:ext cx="(\d+)" cy="(\d+)"/>', m.group(0)).groups()) for m in ms]
        sc = min(h / d[1] for d in dims)
        tot = sum(d[0] * sc for d in dims) + gap * (len(dims) - 1)
        if tot > width:
            sc *= (width - gap * (len(dims) - 1)) / (tot - gap * (len(dims) - 1)); tot = width
        cx = x0 + (width - tot) / 2; out = x; shift = 0
        for m, (w0, h0) in zip(ms, dims):
            seg = m.group(0); w1, h1 = int(w0 * sc), int(h0 * sc)
            seg2 = re.sub(r'<a:off x="\d+" y="\d+"/><a:ext cx="\d+" cy="\d+"/>',
                          f'<a:off x="{int(cx)}" y="{y}"/><a:ext cx="{w1}" cy="{h1}"/>', seg, count=1)
            out = out[:m.start() + shift] + seg2 + out[m.end() + shift:]; shift += len(seg2) - len(seg); cx += w1 + gap
        self.wr(f"slides/{s}.xml", out)

    def move_box(self, s, old_y, y, h):
        """所有 y = old_y 之圖形移至 y、高 h"""
        x = self.rd(f"slides/{s}.xml"); n = 0
        def f(m):
            nonlocal n; n += 1
            return f'<a:off x="{m.group(1)}" y="{y}"/><a:ext cx="{m.group(2)}" cy="{h}"/>'
        x = re.sub(rf'<a:off x="(\d+)" y="{old_y}"/><a:ext cx="(\d+)" cy="\d+"/>', f, x)
        assert n >= 1, (s, old_y); self.wr(f"slides/{s}.xml", x)

    def set_bullets(self, s, key, items, sz=1400):
        """含 key 之文字框改為 items 段：每段 [(text, style)]，style ∈ '', 'b', 'r'（紅粗）"""
        x, ms = self.shapes(s)
        m = [m for m in ms if key in html.unescape(m.group(0))][0]; seg = m.group(0)
        p0 = re.search(r"<a:p>.*?</a:p>", seg, re.S).group(0)
        ppr = re.search(r"<a:pPr.*?</a:pPr>|<a:pPr[^>]*/>", p0, re.S).group(0)
        rpr = re.search(r"<a:rPr[^>]*>.*?</a:rPr>", p0, re.S).group(0)
        rpr = re.sub(r' sz="\d+"', f' sz="{sz}"', rpr)
        def run(t, st):
            r = re.sub(r' b="\d"', ' b="1"' if st else ' b="0"', rpr)
            if st == "r":
                r = re.sub(r'(<a:solidFill><a:srgbClr val=")\w+', r"\1C62828", r, count=1)
            return "<a:r>" + r + "<a:t>" + esc(t) + "</a:t></a:r>"
        body = "".join("<a:p>" + ppr + "".join(run(t, st) for t, st in it) + "</a:p>" for it in items)
        a = seg.index("<a:lstStyle/>") + len("<a:lstStyle/>"); b = seg.index("</p:txBody>")
        seg2 = seg[:a] + body + seg[b:]
        self.wr(f"slides/{s}.xml", x[:m.start()] + seg2 + x[m.end():])

    def fill_table(self, s, header, rows):
        """表頭與資料列重建：以第 2 列為資料列樣板，每格恰一個 <a:t>"""
        x = self.rd(f"slides/{s}.xml"); t0, t1 = x.index("<a:tbl>"), x.index("</a:tbl>")
        tb = x[t0:t1]; trs = re.findall(r"<a:tr .*?</a:tr>", tb, re.S)
        def put(tr, vals):
            parts = re.split(r"(<a:t>[^<]*</a:t>)", tr); cells = [i for i, p in enumerate(parts) if p.startswith("<a:t>")]
            assert len(cells) == len(vals), (s, len(cells), vals)
            for i, v in zip(cells, vals):
                parts[i] = "<a:t>" + esc(v) + "</a:t>"
            return "".join(parts)
        new = put(trs[0], header) + "".join(put(trs[1], r) for r in rows)
        a = tb.index(trs[0]); b = tb.index(trs[-1]) + len(trs[-1])
        self.wr(f"slides/{s}.xml", x[:t0] + tb[:a] + new + tb[b:] + x[t1:])

    # ---- 頁 ----
    def clone(self, src):
        src_notes = self.notes_of(src).split("/")[1]
        o = subprocess.run([sys.executable, self.ADD, self.D, src + ".xml", "--after", src + ".xml"],
                           capture_output=True, text=True, check=True).stdout
        new = re.search(r"(slide\d+)\.xml", o.split("Created")[-1]).group(1)
        k = max(int(m) for m in re.findall(r"notesSlide(\d+)\.xml", " ".join(os.listdir(self.P + "notesSlides")))) + 1
        nf = f"notesSlide{k}.xml"
        shutil.copy(self.P + "notesSlides/" + src_notes, self.P + "notesSlides/" + nf)
        self.wr("notesSlides/_rels/" + nf + ".rels", self.rd("notesSlides/_rels/" + src_notes + ".rels").replace(f"slides/{src}.xml", f"slides/{new}.xml"))
        ct = open(self.D + "/[Content_Types].xml", encoding="utf-8").read().replace("</Types>",
             f'<Override PartName="/ppt/notesSlides/{nf}" ContentType="application/vnd.openxmlformats-officedocument.presentationml.notesSlide+xml"/></Types>')
        open(self.D + "/[Content_Types].xml", "w", encoding="utf-8").write(ct)
        r = re.sub(r'<Relationship Id="\w+" Type="[^"]*notesSlide" Target="[^"]+"/>', "", self.rd(f"slides/_rels/{new}.xml.rels"))
        self.wr(f"slides/_rels/{new}.xml.rels", r.replace("</Relationships>",
           f'<Relationship Id="rId990" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/notesSlide" Target="../notesSlides/{nf}"/></Relationships>'))
        return new

    def current_order(self):
        pres = self.rd("presentation.xml"); rels = self.rd("_rels/presentation.xml.rels")
        rid2f = {re.search(r'Id="(\w+)"', r).group(1): re.search(r'Target="([^"]+)"', r).group(1).split("/")[-1][:-4]
                 for r in re.findall(r"<Relationship [^>]*/>", rels) if "slides/slide" in r}
        lst = re.search(r"<p:sldIdLst>(.*?)</p:sldIdLst>", pres, re.S).group(1)
        els = re.findall(r"<p:sldId [^>]*/>", lst)
        return pres, lst, {rid2f[re.search(r'r:id="(\w+)"', e).group(1)]: e for e in els}, \
            [rid2f[re.search(r'r:id="(\w+)"', e).group(1)] for e in els]

    def reorder(self, new, hide=()):
        pres, lst, f2el, cur = self.current_order()
        assert sorted(new) == sorted(cur), set(cur) ^ set(new)
        self.wr("presentation.xml", pres.replace(lst, "".join(f2el[f] for f in new)))
        for f in hide:
            x = self.rd(f"slides/{f}.xml")
            if not re.search(r'<p:sld [^>]*show="0"', x):
                self.wr(f"slides/{f}.xml", x.replace("<p:sld ", '<p:sld show="0" ', 1))

    def save(self, out):
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
            seen = set()
            for n in self.order + [os.path.relpath(os.path.join(r, f), self.D) for r, _, fs in os.walk(self.D) for f in fs]:
                if n in seen or not os.path.exists(os.path.join(self.D, n)):
                    continue
                seen.add(n); z.write(os.path.join(self.D, n), n)
