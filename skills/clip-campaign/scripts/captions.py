"""Animated captions, drawn word by word on every frame. Styles are explained in references/style.md."""
import _env, os, re, unicodedata
from bisect import bisect_right
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter
W = 1080
#           font        size caps  text       active     outline words letters  movement
STYLES = {
    "pop":    ("ClipBlack", 88, True, "#FFFFFF", "#FFE100", 9, 3, 15, "pop"),        # the spoken word jumps and lights up
    "bounce": ("ClipTTWide", 78, True, "#FFFFFF", "#FFFFFF", 9, 3, 15, "bounce"),     # words land one after another
    "box":    ("ClipExtra", 80, False, "#FFFFFF", "#7C3AED", 5, 3, 17, "box"),        # a coloured box slides from word to word
    "fill":   ("ClipBlack", 84, True, "#FFFFFF", "#22E06B", 9, 3, 16, "fill"),       # colour runs through the word as it is said
    "slam":   ("ClipTall", 128, True, "#FFFFFF", "#FF3B30", 8, 2, 13, "slam"),       # big words drop in from large to normal
    "clean":  ("ClipExtra", 68, False, "#FFFFFF", "#FFFFFF", 4, 5, 24, "rise"),       # small, soft fade up
    "oneword": ("ClipTTWide", 96, True, "#FFFF00", "#FFFF00", 9, 1, 40, "tilt")}      # one word at a time
STYLES["bold"] = STYLES["pop"]
SCRIPT = [("\u0600", "\u08ff", "ClipArabic"), ("\u0900", "\u097f", "ClipHindi")]
back = lambda t, k=1.9: 1 + (k + 1) * (t - 1) ** 3 + k * (t - 1) ** 2      # ease with a small overshoot
clamp = lambda t: 0. if t < 0 else 1. if t > 1 else t
soft = lambda t: 1 - (1 - clamp(t)) ** 3

def show_word(w, S, up):
    bare = lambda x: x.strip(".,;:?!\"'\u06d4\u060c\u061f").lower(); fix = {k.lower(): v for k, v in S.get("fix", {}).items()}; bl = {b.lower() for b in S.get("bleep", [])}
    x = fix.get(bare(w), w); x = x[0] + "*" * (len(bare(x)) - 1) if bare(w) in bl else x
    x = re.sub(r"[.,;:\u06d4\u060c]+$", "", x); return x.upper() if up else x
def groups(ws, mw, mc):
    G = []; cur = []
    for w in ws:
        if cur and (len(cur) >= mw or sum(len(x["w"]) + 1 for x in cur) + len(w["w"]) > mc or w["s"] - cur[-1]["e"] > .35 or w.get("new") or re.search(r"[.?!,;:\u06d4\u061f\u060c]$", cur[-1]["w"])): G.append(cur); cur = []
        cur.append(w)
    return G + ([cur] if cur else [])

class Captions:
    def __init__(self, ws, S):
        st = STYLES.get(S["caption"])
        if not st: raise SystemExit(f"unknown caption style '{S['caption']}'. Use one of: {', '.join(STYLES)}, none")
        self.font, self.size, self.up, self.c0, self.c1, self.ol, mw, mc, self.move = st; self.font = S.get("caption_font", self.font); self.size = S.get("caption_size", self.size); self.c1 = S.get("caption_color", self.c1)
        if S["caption"] == "oneword": self.c0 = self.c1
        if S["caption"] == "bounce" and "caption_color" not in S: self.c1 = "#FFFFFF"
        self.y = S["caption_y"]; em = {e.lower() for e in S.get("emphasis", [])}; self.cache = {}; self.G = []
        for g in groups(ws, S.get("caption_words", mw), S.get("caption_letters", mc)):
            tx = [show_word(w["w"], S, self.up) for w in g]; E = [w["w"].strip(".,;:?!\"'").lower() in em for w in g]; f = self.face(" ".join(tx)); sp = self.size * (.40 if self.move == "pop" else .27) + (10 if self.move == "box" else 0)
            wd = [f.getlength(t) * (1.12 if e else 1) for t, e in zip(tx, E)]; tot = sum(wd) + sp * (len(wd) - 1); k = min(1, 930 / max(1, tot)); x = (W - tot * k) / 2; pos = []
            rtl = any(unicodedata.bidirectional(c) in ("R", "AL") for c in "".join(tx)); order = range(len(tx) - 1, -1, -1) if rtl else range(len(tx)); P = {}
            for i in order: P[i] = (x + wd[i] * k / 2, wd[i] * k); x += (wd[i] + sp) * k
            self.G.append({"t": tx, "em": E, "s": [w["s"] for w in g], "e": g[-1]["e"], "x": [P[i][0] for i in range(len(tx))], "w": [P[i][1] for i in range(len(tx))], "k": k, "rtl": rtl})
        for i, g in enumerate(self.G): g["end"] = min(g["e"] + .25, self.G[i + 1]["s"][0] if i + 1 < len(self.G) else 1e9)
        self.starts = [g["s"][0] for g in self.G]
    def face(self, text):
        n = next((f for a, b, f in SCRIPT if any(a <= c <= b for c in text)), self.font); s = int(self.size * (1.05 if n != self.font else 1))
        if (n, s) not in self.cache: self.cache[n, s] = ImageFont.truetype(f"{_env.FONTS}/{n}.ttf", s)
        return self.cache[n, s]
    def sprite(self, text, col, outline=True):
        """one word as a premultiplied RGBA picture with outline and soft shadow"""
        q = (text, col, outline)
        if q not in self.cache:
            f = self.face(text); o = self.ol if outline else 0; m = o + 16; l, t, r, b = f.getbbox(text, anchor="ls", stroke_width=o); a, d = f.getmetrics(); w = int(max(r, f.getlength(text)) - min(0, l)) + 2 * m; h = a + d + 2 * m; at = (m - min(0, l), m + a); im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            if o: sh = Image.new("L", (w, h), 0); ImageDraw.Draw(sh).text((at[0], at[1] + 5), text, font=f, fill=150, anchor="ls", stroke_width=o); im.putalpha(sh.filter(ImageFilter.GaussianBlur(6)))
            top = Image.new("RGBA", (w, h), (0, 0, 0, 0)); ImageDraw.Draw(top).text(at, text, font=f, fill=col, anchor="ls", stroke_width=o, stroke_fill="black"); p = np.asarray(Image.alpha_composite(im, top)).astype(np.float32) / 255; p = p.copy(); p[..., :3] *= p[..., 3:]
            # the middle of a capital letter sits in the middle of the picture, so scaling and rows line up
            cap = f.getbbox("H" if text.isascii() else text, anchor="ls"); my = at[1] + (cap[1] + cap[3]) / 2; self.cache[q] = (p, at[0] + f.getlength(text) / 2, my)
        return self.cache[q]
    def put(self, fr, spr, x, y, k=1., al=1., rot=0., left=1., rtl=False):
        if al <= .01 or k <= .02: return
        p, mx, my = spr
        if left < 1:                                        # only the left part of the word (colour running through)
            p = p.copy(); m = 16 + self.ol; q = int(m + (p.shape[1] - 2 * m) * left)
            if rtl: p[:, :p.shape[1] - q] = 0
            else: p[:, q:] = 0
        c, s = np.cos(np.radians(rot)) * k, np.sin(np.radians(rot)) * k; R = np.array([[c, s], [-s, c]]); h, w = p.shape[:2]
        co = (np.array([[0, 0], [w, 0], [0, h], [w, h]]) - (mx, my)) @ R.T + (x, y); x0, y0 = np.floor(co.min(0)).astype(int); x1, y1 = np.ceil(co.max(0)).astype(int); X0, Y0, X1, Y1 = max(0, x0), max(0, y0), min(fr.shape[1], x1), min(fr.shape[0], y1)
        if X1 <= X0 or Y1 <= Y0: return
        M = np.float32(np.hstack([R, (np.array([x - X0, y - Y0]) - R @ (mx, my))[:, None]])); q = cv2.warpAffine(p, M, (X1 - X0, Y1 - Y0), flags=cv2.INTER_LINEAR) * al
        r = fr[Y0:Y1, X0:X1]; r[:] = np.clip(r * (1 - q[..., 3:]) + q[..., :3] * 255, 0, 255).astype(np.uint8)
    def draw(self, fr, t):
        gi = bisect_right(self.starts, t + 1e-6) - 1
        if gi < 0 or t >= self.G[gi]["end"]: return fr
        g = self.G[gi]; k = g["k"]; y = self.y; t0 = t - g["s"][0]; now = max(0, bisect_right(g["s"], t + 1e-6) - 1); since = t - g["s"][now]; mv = self.move
        if mv == "box":
            ex = lambda i: (g["x"][i], g["w"][i]); a, b = ex(max(0, now - 1)), ex(now); q = soft(since / .11) if now else 1; cx = a[0] + (b[0] - a[0]) * q; bw = a[1] + (b[1] - a[1]) * q; hh = self.size * .68 * k; gr = clamp(.7 + .3 * back(clamp(t0 / .16)))
            ov = Image.new("L", (int((bw + 44) * 2), int(hh * 4)), 0); ImageDraw.Draw(ov).rounded_rectangle([0, 0, ov.width - 1, ov.height - 1], 44, fill=255); m = np.asarray(ov.resize((max(2, int((bw + 44) * gr)), max(2, int(hh * 2 * gr))), Image.LANCZOS)).astype(np.float32)[..., None] / 255
            X, Y = int(cx - m.shape[1] / 2), int(y - m.shape[0] / 2); X0, X1 = max(0, X), min(W, X + m.shape[1]); r = fr[Y:Y + m.shape[0], X0:X1]; mm = m[:, X0 - X:X1 - X]; col = np.array([int(self.c1[i:i + 2], 16) for i in (1, 3, 5)], np.float32); r[:] = (r * (1 - mm) + col * mm).astype(np.uint8)
        for i, w in enumerate(g["t"]):
            on = i == now; z = k * (1.12 if g["em"][i] else 1); col = self.c1 if g["em"][i] and mv != "box" else self.c0; x = g["x"][i]; d = t - g["s"][i]
            if mv == "pop":
                en = .72 + .28 * back(clamp(t0 / .16)); up = 1 + .10 * np.sin(np.pi * clamp(since / .2)) + .04 if on else 1; self.put(fr, self.sprite(w, self.c1 if on else col), x, y, z * en * up)
            elif mv == "bounce":
                if d >= 0: q = clamp(d / .2); self.put(fr, self.sprite(w, col), x, y - 46 * (1 - back(q, 2.6)), z * (.8 + .2 * q), clamp(d / .07), rot=0)
            elif mv == "box": self.put(fr, self.sprite(w, col, not on), x, y, z, clamp(t0 / .08))
            elif mv == "fill":
                nxt = g["s"][i + 1] if i + 1 < len(g["s"]) else g["e"]; self.put(fr, self.sprite(w, col), x, y, z, clamp(t0 / .08))
                if d >= 0: self.put(fr, self.sprite(w, self.c1), x, y, z, 1, left=clamp(d / max(.08, min(nxt - g["s"][i], .5))), rtl=g["rtl"])
            elif mv == "slam":
                if d >= 0: q = soft(d / .13); self.put(fr, self.sprite(w, col), x, y, z * (1.45 - .45 * q), clamp(d / .06))
            elif mv == "rise": q = soft(t0 / .18); self.put(fr, self.sprite(w, col), x, y + 16 * (1 - q), z, q)
            else: self.put(fr, self.sprite(w, col), x, y, z * (.7 + .3 * back(clamp(t0 / .15), 2.6)), 1, rot=(2.2 if gi % 2 else -2.2) * (1 - clamp(t0 / .15) * .6))
        return fr
