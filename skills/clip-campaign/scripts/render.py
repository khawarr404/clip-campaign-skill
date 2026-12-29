#!/usr/bin/env python3
"""Render vertical clips from a campaign spec. Every clip shares "pattern", so clip 2..n match the approved clip 1.
usage: render.py spec.json outdir [--only id]
Spec fields are explained in references/style.md."""
import _env, sys, json, subprocess, re, os, time, argparse, shutil
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
from captions import Captions, STYLES
import faces
FONTS = _env.FONTS
W, H, FPS, SR = 1080, 1920, 30, 48000
PRESETS = {"title-bar": {"bars": [384, 150], "caption": "pop", "caption_y": 1215}, "full": {"bars": [0, 0], "caption": "pop", "caption_y": 1230}}
SHOTS = {"wide": .13, "medium": .21, "close": .34}      # face height as a share of the picture height

# ---------- source ----------
def probe(src):
    j = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height:stream_side_data=rotation", "-of", "json", src]))["streams"][0]
    w, h = j["width"], j["height"]; rot = next((abs(int(d["rotation"])) for d in j.get("side_data_list", []) if "rotation" in d), 0)
    if rot in (90, 270): w, h = h, w
    if h > 1440: w, h = int(round(w * 1440 / h / 2) * 2), 1440
    return w, h
def frames(src, s, n, w, h):
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-ss", f"{max(0, s):.4f}", "-i", src, "-an", "-vf", f"fps={FPS},scale={w}:{h}:flags=bicubic", "-frames:v", str(n), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE, bufsize=w * h * 3)
    last = None
    for _ in range(n):
        b = p.stdout.read(w * h * 3)
        if len(b) == w * h * 3: last = np.frombuffer(b, np.uint8).reshape(h, w, 3)
        if last is None: raise SystemExit(f"no picture at {s:.2f}s in {src}: check the timestamps")
        yield last
    p.stdout.close(); p.wait()

# ---------- cuts ----------
def cutlist(words, segs, S):
    """each segment -> pieces with the dead air removed; the segment's own framing choices travel with its pieces"""
    out = []; gap, pre, post = S.get("gap", .45), S.get("pre", .10), S.get("post", .16)
    for g in segs:
        g = {"s": g[0], "e": g[1]} if isinstance(g, (list, tuple)) else dict(g); s, e = g["s"], g["e"]; gp = g.get("gap", gap)
        ws = [w for w in words if s < (w["s"] + w["e"]) / 2 < e]; pcs = []
        if not ws or gp is None: pcs = [(s, e)]
        else:
            a = max(s, ws[0]["s"] - pre)
            for x, y in zip(ws, ws[1:]):
                if y["s"] - x["e"] > gp: pcs.append((a, min(x["e"] + post, y["s"] - .02))); a = max(a, y["s"] - pre)
            pcs.append((a, e if g.get("hold") else min(e, ws[-1]["e"] + max(post, .2))))
        out += [{**g, "s": a, "e": b, "last": k == len(pcs) - 1} for k, (a, b) in enumerate(pcs)]
    return out
def snap(cuts, WD, S):
    """move every real cut to the quietest spot between the two words around it, so no word loses its start or end"""
    A = {}
    for f in {c["src"] for c in cuts}:
        a0 = max(0, min(c["s"] for c in cuts if c["src"] == f) - 1); a1 = max(c["e"] for c in cuts if c["src"] == f) + 1
        raw = subprocess.check_output(["ffmpeg", "-v", "error", "-ss", f"{a0:.4f}", "-i", f, "-t", f"{a1 - a0:.4f}", "-vn", "-ac", "1", "-ar", "16000", "-af", "highpass=f=120,lowpass=f=5000", "-f", "s16le", "-"]); x = np.frombuffer(raw, np.int16).astype(np.float32); n = len(x) // 160
        e = (x[:n * 160].reshape(n, 160) ** 2).mean(1) if n else np.zeros(1); A[f] = (a0, 10 * np.log10(np.convolve(e, np.ones(4) / 4, "same") + 1))
    def best(f, t, r):
        a0, L = A[f]; mid = lambda w: (w["s"] + w["e"]) / 2; lo = max([mid(w) for w in WD[f] if mid(w) <= t] or [t - r]); hi = min([mid(w) for w in WD[f] if mid(w) > t] or [t + r])
        i, j = int((max(lo, t - r) - a0) * 100), int((min(hi, t + r) - a0) * 100) + 1; i, j = max(0, i), min(len(L), j)
        if j - i < 2: return t
        T = a0 + (np.arange(i, j) + .5) / 100; q = L[i:j] + 6 * np.abs(T - t)          # near the wanted time wins when two spots are equally quiet
        return float(T[q.argmin()]) if L[i:j].min() < L[min(len(L) - 1, max(0, int((t - a0) * 100)))] - 3 else t
    r = S.get("snap", .28); old = [(c["src"], c["s"], c["e"]) for c in cuts]; joined = lambda p, q: p[0] == q[0] and abs(p[2] - q[1]) < .06
    for k, c in enumerate(cuts):
        q = c.get("snap", r)
        if not q: continue
        if not (k and joined(old[k - 1], old[k])): c["s"] = best(c["src"], c["s"], q)
        if not (k + 1 < len(cuts) and joined(old[k], old[k + 1])) and not (c.get("hold") and c["last"]): c["e"] = max(c["s"] + .2, best(c["src"], c["e"], q))
    for k, c in enumerate(cuts):        # still loud at the cut: the checker listens to these
        a0, L = A[c["src"]]; lev = lambda t: L[min(len(L) - 1, max(0, int((t - a0) * 100)))]; sp = np.percentile(L[max(0, int((c["s"] - a0) * 100)):int((c["e"] - a0) * 100) + 1], 75) - 9
        c["loud"] = [bool(not (k and joined(old[k - 1], old[k])) and lev(c["s"]) > sp), bool(not (k + 1 < len(cuts) and joined(old[k], old[k + 1])) and lev(c["e"]) > sp)]
    t = 0
    for c in cuts: c["n"] = max(2, round((c["e"] - c["s"]) * FPS)); c["o"] = t / FPS; t += c["n"]
    return t

# ---------- where to point the camera ----------
def analyse(cuts, dims, person=None):
    shots = []
    for ci, c in enumerate(cuts):
        sw, sh = dims[c["vsrc"]]; w = 960 if person else 640; h = int(round(w * sh / sw / 2) * 2); k = sw / w; prev = None; D = []; new = lambda i: {"cut": ci, "a": i, "f": [], "seen": 0, "looked": 0}; cur = new(0)
        for i, f in enumerate(frames(c["vsrc"], c["vs"], c["n"], w, h)):
            g = cv2.resize(f, (64, 36), interpolation=cv2.INTER_AREA).astype(np.int16)
            D.append(np.abs(g - prev).mean() if prev is not None else 0)       # a new shot is one sudden jump, not a fast-moving camera
            if D[-1] > 26 and D[-1] > 2.2 * np.median(D[-7:-1] or [0]) and i - cur["a"] > 6: cur["b"] = i; shots.append(cur); cur = new(i)
            prev = g; auto = c.get("layout") not in ("fit", "split") and "cx" not in c
            if (i - cur["a"]) % 8 == 0 and auto:
                r = faces.detect(f); main = person.pick(f, r) if person and r and "x" not in c else None
                if r and "x" in c: r = sorted(r, key=lambda d: abs(d["cx"] / w - c["x"]))[:1]     # speaker nearest the chosen side
                if r: d = main or r[0]; cur["f"].append((i, d["cx"] * k, d["cy"] * k, d["h"] * k, bool(main)))
        cur["b"] = c["n"]; shots.append(cur)
    for s in shots:         # the main person wins the framing of a shot he is in, even if someone else is nearer to the camera
        if any(q[4] for q in s["f"]): s["f"] = [q for q in s["f"] if q[4]]
    return shots
def path(shot, c, cw, sw, sh):
    """still camera when the speaker is still, eased pan when they move"""
    n = shot["b"] - shot["a"]; f = shot["f"]
    if "cx" in c: return np.linspace(c["cx"], c.get("cx2", c["cx"]), n) * sw, c.get("cy", .4) * sh, None      # framing set by hand
    if not f: return (np.full(n, c["x"] * sw), sh * .4, None) if "x" in c else None
    t = np.array([q[0] - shot["a"] for q in f], float); x = np.array([q[1] for q in f]); fy, fh = float(np.median([q[2] for q in f])), float(np.median([q[3] for q in f]))
    if len(x) >= 5: x = np.array([np.median(x[max(0, i - 2):i + 3]) for i in range(len(x))])
    if x.max() - x.min() < .16 * cw: return np.full(n, np.median(x)), fy, fh
    s = 14; k = np.exp(-.5 * (np.arange(-3 * s, 3 * s + 1) / s) ** 2); k /= k.sum(); p = np.interp(np.arange(n), t, x)
    return np.convolve(np.pad(p, 3 * s, mode="reflect", reflect_type="odd") if n > 10 else np.pad(p, 3 * s, mode="edge"), k, "valid"), fy, fh

# ---------- words on screen ----------
EMO, EMS = next((p for p in [("/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf", 109), ("/usr/share/fonts/noto/NotoColorEmoji.ttf", 109), ("/usr/share/fonts/google-noto-color-emoji-fonts/NotoColorEmoji.ttf", 109), (_env.K + "/NotoColorEmoji.ttf", 109),
    ("/System/Library/Fonts/Apple Color Emoji.ttc", 160), ("C:/Windows/Fonts/seguiemj.ttf", 109)] if os.path.exists(p[0])), (None, 0))
def title_png(text, out, band, box, size=66):
    """title-bar: white text on the black bar. full: white rounded boxes with black text."""
    f = ImageFont.truetype(FONTS + "/ClipTTTitle.ttf", size); es = int(size * 1.08); isem = lambda c: ord(c) > 0x2190; text = text.replace("\ufe0f", "")
    if not EMO: text = "".join(c for c in text if not isem(c)).strip()
    wid = lambda t: sum(es + 4 for c in t if isem(c)) + f.getlength("".join(c for c in t if not isem(c)))
    ws = text.split(); lines = [text]; m = wid(text)
    if "|" in text: lines = [x.strip() for x in text.split("|")]; m = max(wid(x) for x in lines)      # "|" sets the line break by hand
    elif m > 760:
        for k in range(1, len(ws)):
            a, b = " ".join(ws[:k]), " ".join(ws[k:]); q = max(wid(a), wid(b))
            if q < m: m, lines = q, [a, b]
    if m > (880 if box else 960) and size > 44: return title_png(text, out, band, box, size - 4)
    lh = int(size * (1.5 if box else 1.2)); hgt = lh * len(lines) + 30 if box else band; im = Image.new("RGBA", (W, hgt), (0, 0, 0, 0 if box else 255)); d = ImageDraw.Draw(im); y0 = 8 if box else band - 38 - lh * len(lines)
    if box:
        for i, l in enumerate(lines): d.rounded_rectangle([(W - wid(l)) / 2 - 28, y0 + i * lh, (W + wid(l)) / 2 + 28, y0 + (i + 1) * lh + 4], 20, fill="white")
    for i, l in enumerate(lines):
        x = (W - wid(l)) / 2; y = y0 + i * lh + lh / 2
        for part in re.findall(r"[^\u2190-\U0010ffff]+|[\u2190-\U0010ffff]", l):
            if isem(part[0]):
                t = Image.new("RGBA", (220, 220), (0, 0, 0, 0)); ImageDraw.Draw(t).text((4, 8), part, font=ImageFont.truetype(EMO, EMS), embedded_color=True); bb = t.getbbox()
                if bb: t = t.crop(bb).resize((es, es), Image.LANCZOS); im.paste(t, (int(x + 2), int(y - es / 2)), t)
                x += es + 4
            else: d.text((x, y), part, font=f, fill=(12, 12, 12) if box else "white", anchor="lm"); x += f.getlength(part)
    im.save(out)

# ---------- one clip ----------
def ready(S):
    """clear messages before any work starts"""
    J = lambda f: json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type:format=duration", "-of", "json", f], capture_output=True, text=True).stdout or "{}"); seen = {}; stop = lambda m: (_ for _ in ()).throw(SystemExit(f"{S.get('id', 'clip')}: {m}"))
    if not S.get("segments"): stop("no segments (pieces to keep) given")
    if S["caption"] != "none" and S["caption"] not in STYLES: stop(f"unknown caption style '{S['caption']}'. Use one of: {', '.join(STYLES)}, none")
    if S.get("shot", "medium") not in SHOTS: stop(f"unknown shot '{S['shot']}'. Use wide, medium or close")
    def look(f):
        if f not in seen:
            if not f or not os.path.exists(f): stop(f"file not found: {f}")
            j = J(f)
            if not any(s["codec_type"] == "video" for s in j.get("streams", [])): stop(f"{f} has no picture")
            seen[f] = (float(j["format"]["duration"]), any(s["codec_type"] == "audio" for s in j["streams"]))
        return seen[f]
    for g in S["segments"]:
        d = {"s": g[0], "e": g[1]} if isinstance(g, (list, tuple)) else g; f = d.get("src", S.get("src")); n, au = look(f); wf = d.get("words", S.get("words"))
        if wf and not os.path.exists(wf): stop(f"file not found: {wf}")
        if not au: stop(f"{f} has no sound")
        if not d["e"] > d["s"]: stop(f"a piece must end after it starts: {d['s']} -> {d['e']}")
        if d["s"] < 0 or d["e"] > n + .1: stop(f"piece {d['s']} -> {d['e']} is outside {f}, which is {n:.1f}s long")
        if d.get("shot", "medium") not in SHOTS: stop(f"unknown shot '{d['shot']}'. Use wide, medium or close")
        if "cam" in d:
            if d["cam"] not in S.get("cams", {}): stop(f"camera '{d['cam']}' is not listed in cams")
            cm = S["cams"][d["cam"]]; n, _ = look(cm["src"])
            if d["s"] + cm["offset"] < -.05 or d["e"] + cm["offset"] > n + .1: stop(f"camera '{d['cam']}' has no picture for {d['s']} -> {d['e']}")
def clip(S, out, person=None):
    ready(S); t0 = time.time(); src = S.get("src"); tmp = out + ".tmp"; os.makedirs(tmp, exist_ok=True)
    # each piece may take sound+picture from another file (src, words) or only its picture from a second camera (cam)
    load = lambda f: json.load(open(f))["words"] if f else []; WD = {src: load(S.get("words"))}; cams = S.get("cams", {}); cuts = []
    for gi, g in enumerate(S["segments"]):
        gs = g.get("src", src) if isinstance(g, dict) else src
        if gs not in WD: WD[gs] = load(g.get("words"))
        for c in cutlist(WD[gs], [g], S): c["src"] = gs; c["seg"] = gi; cuts.append(c)
    total = snap(cuts, WD, S)
    for c in cuts: cm = cams.get(c.get("cam")); c["vsrc"], c["vs"] = (cm["src"], c["s"] + cm["offset"]) if cm else (c["src"], c["s"])
    dims = {f: probe(f) for f in {c["vsrc"] for c in cuts}}
    # sound: same cuts, soft joins, and the laugh or room sound rings on under the next piece instead of being chopped
    bl = {b.lower() for b in S.get("bleep", [])}; AU = {}; fd = int(.006 * SR); r = np.linspace(0, 1, fd)[:, None]; parts = []; tails = []; pos = 0
    for f in {c["src"] for c in cuts}:
        a0 = max(0, min(c["s"] for c in cuts if c["src"] == f)); a1 = max(c["s"] + c["n"] / FPS for c in cuts if c["src"] == f)
        raw = subprocess.check_output(["ffmpeg", "-v", "error", "-ss", f"{a0:.4f}", "-i", f, "-t", f"{a1 - a0 + 1.5:.4f}", "-vn", "-ac", "2", "-ar", str(SR), "-f", "s16le", "-"]); A = np.frombuffer(raw, np.int16).reshape(-1, 2).astype(np.float32).copy()
        for w in WD[f]:
            if w["w"].strip(".,;:?!\"'").lower() in bl and a0 <= w["s"] < a1: A[int((w["s"] - a0 + .03) * SR):int((w["e"] - a0) * SR)] = 0
        # several files in one clip: bring them to the same level
        if len({c["src"] for c in cuts}) > 1: A *= 3000 / max(300, np.sqrt((np.vstack([A[int((c["s"] - a0) * SR):int((c["s"] - a0 + c["n"] / FPS) * SR)] for c in cuts if c["src"] == f]) ** 2).mean()))
        AU[f] = (a0, A)
    for c in cuts:
        a0, A = AU[c["src"]]; words = WD[c["src"]]
        i = int((c["s"] - a0) * SR); m = round(c["n"] / FPS * SR); p = A[max(0, i):i + m].copy(); p = np.vstack([p, np.zeros((m - len(p), 2), np.float32)]) if len(p) < m else p
        p *= c.get("gain", 1); p[:fd] *= r; p[-fd:] *= r[::-1]; parts.append(p); pos += m; ce = c["s"] + c["n"] / FPS
        nx = min([w["s"] for w in words if w["s"] >= ce - .01] or [ce + 1]); L = int(min(c.get("laugh_tail", S.get("laugh_tail", .5)), max(0, nx - ce - .05)) * SR); q = A[i + m:i + m + L]
        if len(q) > 2000: tails.append((pos, q * np.linspace(.9, 0, len(q))[:, None] ** 1.5))
    F = np.vstack(parts)
    for a, q in tails: q = q[:max(0, len(F) - a)]; F[a:a + len(q)] += q
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "s16le", "-ar", str(SR), "-ac", "2", "-i", "-", tmp + "/a.wav"], input=np.clip(F, -32768, 32767).astype(np.int16).tobytes(), check=True)
    ws = []; said = []
    for k, c in enumerate(cuts):
        a, b = c["s"], c["s"] + c["n"] / FPS; new = not (k and cuts[k - 1]["src"] == c["src"] and abs(cuts[k - 1]["e"] - a) < .06)
        for w in WD[c["src"]]:
            if not (a < (w["s"] + w["e"]) / 2 < b) or not w["w"].strip(".,;:?!-\u06d4\u060c"): continue
            q = {"w": w["w"], "s": c["o"] + max(0, w["s"] - a), "e": c["o"] + min(b, w["e"]) - a, "new": new}; new = False; said.append(q)
            if c.get("caps", True): ws.append(q)
    cap = Captions(ws, S) if S["caption"] != "none" and ws else None
    B0, B1 = S["bars"]; VH = H - B0 - B1; crop0 = lambda f: (min(dims[f][1], dims[f][0] * VH / W), min(dims[f][1], dims[f][0] * VH / W) * W / VH); shots = analyse(cuts, dims, person); Z = S.get("zoom"); Z = [Z] if isinstance(Z, (int, float)) else Z
    for s in shots:
        c = cuts[s["cut"]]; ch0, cw0 = crop0(c["vsrc"]); s["p"] = None if c.get("layout") in ("fit", "split") else path(s, c, cw0, *dims[c["vsrc"]]); fh = s["p"][2] if s["p"] else None
        x0, y0, x1, y1 = S.get("safe", {}).get(c["vsrc"], (0, 0, 1, 1)); sw, sh = dims[c["vsrc"]]; s["safe"] = (x0 * sw, y0 * sh, x1 * sw, y1 * sh)      # the part of the picture without a burned-in logo
        # an exact zoom wins; otherwise the face is brought to the size of the chosen shot, with a small change from piece to piece
        if "zoom" in c: s["z"] = c["zoom"]
        elif Z and "shot" not in c: s["z"] = Z[s["cut"] % len(Z)]
        else: s["z"] = min(1.7, max(1, SHOTS[c.get("shot", S.get("shot", "medium"))] * ch0 / fh * (1, 1.12)[s["cut"] % 2])) if fh else 1
        s["z"] = max(s["z"], ch0 / ((y1 - y0) * sh), cw0 / ((x1 - x0) * sw))
    inp = ["-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", tmp + "/a.wav"]; fc = "[0:v]format=yuv420p[v0]"; n = 2; last = "v0"
    if S.get("title"):
        box = B0 < 250; title_png(S["title"], tmp + "/t.png", B0, box); inp += ["-i", tmp + "/t.png"]; en = f":enable='lt(t,{S.get('title_secs', 3)})'" if box else ""
        fc += f";[{last}][{n}:v]overlay=0:{S.get('title_y', 260) if box else 0}{en}[v{n}]"; last = f"v{n}"; n += 1
    if S.get("logo"):       # only a logo the brief REQUIRES
        inp += ["-i", S["logo"]]; at = {"tl": f"50:{B0 + 40}", "tr": f"W-w-50:{B0 + 40}", "bl": f"50:H-h-{B1 + 300}"}[S.get("logo_pos", "tl")]
        fc += f";[{n}:v]scale={S.get('logo_w', 200)}:-1[lg];[{last}][lg]overlay={at}[v{n}]"; last = f"v{n}"; n += 1
    fc += ";[1:a]highpass=f=70,loudnorm=I=-14:TP=-1.5:LRA=9,aresample=48000[a]"
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", *inp, "-filter_complex", fc, "-map", f"[{last}]", "-map", "[a]", "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", "-profile:v", "high",
        "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-t", f"{total / FPS:.4f}", out], stdin=subprocess.PIPE)
    by = {}
    for s in shots: by.setdefault(s["cut"], []).append(s)
    def box_crop(f, q, w, h):   # q = [x, y, w, h] as fractions of the source, filled without stretching
        x, y, bw, bh = q[0] * sw, q[1] * sh, q[2] * sw, q[3] * sh; k = max(w / bw, h / bh); cx, cy = x + bw / 2, y + bh / 2
        return cv2.warpAffine(f, np.float32([[k, 0, w / 2 - cx * k], [0, k, h / 2 - cy * k]]), (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    for ci, c in enumerate(cuts):
        q = iter(by[ci]); s = next(q); sw, sh = dims[c["vsrc"]]; ch0, cw0 = crop0(c["vsrc"])
        for i, f in enumerate(frames(c["vsrc"], c["vs"], c["n"], sw, sh)):
            while i >= s["b"]: s = next(q)
            if c.get("layout") == "split":
                sp = c.get("split") or S["split"]; th = int(VH * sp.get("share", .4)); o = np.vstack([box_crop(f, sp["top"], W, th), box_crop(f, sp["bottom"], W, VH - th)])
            elif s["p"] is None:        # wide content or no face: whole picture over a soft copy of itself
                o = cv2.convertScaleAbs(cv2.resize(cv2.GaussianBlur(cv2.resize(f, (54, max(2, VH // 20)), interpolation=cv2.INTER_AREA), (0, 0), 4), (W, VH), interpolation=cv2.INTER_CUBIC), alpha=.55)
                k = min(W / sw * S.get("fit_zoom", 1.25), VH / sh); fw, fh = int(sw * k), int(sh * k); g = cv2.resize(f, (fw, fh), interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_CUBIC); x = max(0, (fw - W) // 2); g = g[:, x:x + W]
                y, x = (VH - fh) // 2, (W - g.shape[1]) // 2; o[y:y + fh, x:x + g.shape[1]] = g
            else:
                px, fy, _ = s["p"]; z = s["z"] * (1 + (c.get("push", S.get("push", 1)) - 1) * (i - s["a"]) / max(1, s["b"] - s["a"])); ch, cw = ch0 / z, cw0 / z; X0, Y0, X1, Y1 = s["safe"]; x = min(max(px[min(i - s["a"], len(px) - 1)] - cw / 2, X0), X1 - cw); y = min(max(fy - .40 * ch, Y0), Y1 - ch); k = VH / ch
                o = cv2.warpAffine(f, np.float32([[k, 0, -x * k], [0, k, -y * k]]), (W, VH), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
            o = cv2.copyMakeBorder(o, B0, B1, 0, 0, cv2.BORDER_CONSTANT, value=(0, 0, 0)) if B0 or B1 else np.ascontiguousarray(o)
            enc.stdin.write((cap.draw(o, c["o"] + i / FPS) if cap else o).tobytes())
    enc.stdin.close(); assert enc.wait() == 0; shutil.rmtree(tmp)
    # notes for check.py: what was said, where the joins are, who should be seen
    json.dump({"bars": S["bars"], "caption": S["caption"], "bleep": S.get("bleep", []), "words": [{"w": w["w"], "s": round(w["s"], 2), "e": round(w["e"], 2)} for w in said],
        "pieces": [{"at": round(c["o"], 2), "to": round(c["o"] + c["n"] / FPS, 2), "seg": c["seg"], "who": c.get("who"), "loud": c["loud"]} for c in cuts], "zoom": [round(float(s["z"]), 2) for s in shots]}, open(out[:-4] + ".json", "w"), ensure_ascii=False)
    return {"file": out, "seconds": round(total / FPS, 1), "pieces": len(shots), "seconds_per_piece": round(total / FPS / len(shots), 1), "first_word_at": round(ws[0]["s"], 2) if ws else None, "took": round(time.time() - t0, 1)}

if __name__ == "__main__":
    p = argparse.ArgumentParser(); p.add_argument("spec"); p.add_argument("outdir"); p.add_argument("--only"); o = p.parse_args(); J = json.load(open(o.spec)); os.makedirs(o.outdir, exist_ok=True); ids = [c.get("id") for c in J.get("clips", [])]
    if len(set(ids)) < len(ids) or None in ids: raise SystemExit("every clip needs its own id")
    if o.only and o.only not in ids: raise SystemExit(f"no clip called '{o.only}'. There are: {', '.join(ids)}")
    pat = J.get("pattern", {}); PP = {}
    for c in J["clips"]:
        if o.only and c["id"] != o.only: continue
        S = {**PRESETS[{**pat, **c}.get("preset", "title-bar")], **pat, **c}; pj = json.dumps(S.get("person"))
        if pj not in PP: PP[pj] = faces.Person(S["person"]) if S.get("person") and faces.available() else None
        print(json.dumps(clip(S, os.path.join(o.outdir, c["id"] + ".mp4"), PP[pj]), ensure_ascii=False), flush=True)
