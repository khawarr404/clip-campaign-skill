#!/usr/bin/env python3
"""Check finished clips and make a contact sheet for each.
usage: check.py outdir [--spec campaign.json] [--max 60] [--min 0] [--focus 70] [--lang en] [--fast]
With --spec it also measures how long the main person is seen. It reads the finished clip back and lists words lost at a cut (--fast skips that)."""
import _env, sys, os, re, json, glob, subprocess, argparse, difflib
import numpy as np
p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); p.add_argument("outdir"); p.add_argument("--spec"); p.add_argument("--max", type=float, default=60); p.add_argument("--min", type=float, default=0); p.add_argument("--focus", type=float, default=70); p.add_argument("--lang", default="en"); p.add_argument("--fast", action="store_true"); p.add_argument("--only"); o = p.parse_args(); bad = 0
SPEC = json.load(open(o.spec)) if o.spec else {}; CL = {c["id"]: {**SPEC.get("pattern", {}), **c} for c in SPEC.get("clips", [])}; PP = {}
norm = lambda w: re.sub(r"[^\w]", "", w.lower())

def focus(f, note, person):
    """share of the clip where the main person can be seen, judged shot by shot (a turned head inside his shot still counts)"""
    import faces, cv2
    B0, B1 = note.get("bars", [0, 0]); S = []; prev = None; who = faces.Follow(person)
    for t, im in faces.stream(f, 3, 1080):
        k = im.shape[0] / 1920; im = im[int(B0 * k):im.shape[0] - int(B1 * k)]; g = cv2.resize(im, (48, 48), interpolation=cv2.INTER_AREA).astype(np.int16); pc = next((i for i, q in enumerate(note["pieces"]) if q["at"] <= t + .02 < q["to"]), -1)
        if prev is None or pc != S[-1]["pc"] or np.abs(g - prev).mean() > 38: S.append({"pc": pc, "t": t, "n": 0, "m": 0, "o": 0})
        prev = g; small = cv2.resize(im, None, fx=.6, fy=.6, interpolation=cv2.INTER_AREA); r = faces.detect(small, .9); m = who.pick(small, r); s = S[-1]; s["n"] += 1; s["m"] += m is not None; s["o"] += bool(r) and m is None
    n = sum(s["n"] for s in S) or 1; seen = [s for s in S if s["m"]]; miss = []
    for i, q in enumerate(note["pieces"]):
        G = [s for s in S if s["pc"] == i]
        if q.get("who") == "main" and G and sum(s["n"] for s in G if s["m"]) < .5 * sum(s["n"] for s in G): miss.append(q["at"])
    return 100 * sum(s["n"] for s in seen) / n, seen[0]["t"] if seen else None, 100 * sum(s["n"] for s in S if s["o"] > s["n"] / 2 and not s["m"]) / n, miss

def lost(f, note):
    """words next to a cut that can no longer be heard in the finished clip"""
    import transcribe as T
    if o.lang not in ("en", "eu"): return []
    H = [norm(w["w"]) for w in T.words(T.audio(f), o.lang)]; bl = {norm(b) for b in note.get("bleep", [])}; E = [w for w in note["words"] if norm(w["w"])]; X = [norm(w["w"]) for w in E]; ok = set()
    for a, i, j, k, l in difflib.SequenceMatcher(None, X, H, autojunk=False).get_opcodes():
        if a == "equal": ok |= set(range(i, j))
        else:
            for q in range(i, j):       # a word heard slightly differently is still there
                if any(difflib.SequenceMatcher(None, X[q], h).ratio() >= .5 for h in H[max(0, k - 1):l + 1]): ok.add(q)
            if a == "replace" and j - i == l - k: ok |= set(range(i, j))
    out = []
    for q in note["pieces"]:
        I = [i for i, w in enumerate(E) if q["at"] - .02 <= w["s"] < q["to"] - .02]
        for i, loud in ((I[0], q["loud"][0]), (I[-1], q["loud"][1])) if I else ():
            if loud and i not in ok and X[i] not in bl: out.append((E[i]["s"], f"'{E[i]['w']}' at {E[i]['s']:.1f}s"))
    return [x for _, x in sorted(set(out))]

for f in sorted(glob.glob(o.outdir + "/*.mp4")):
    name = os.path.basename(f)[:-4]
    if o.only and name != o.only: continue
    j = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height:format=duration,size", "-of", "json", f])); v = next(s for s in j["streams"] if s["codec_type"] == "video"); d = float(j["format"]["duration"])
    e = subprocess.run(["ffmpeg", "-hide_banner", "-i", f, "-vf", "crop=iw:ih*0.6:0:ih*0.25,blackdetect=d=0.25:pix_th=0.06", "-af", "ebur128", "-f", "null", "-"], capture_output=True, text=True).stderr
    lu = float((re.findall(r"I:\s+(-?[\d.]+) LUFS", e) or ["-99"])[-1]); blk = re.findall(r"black_start:([\d.]+)", e); w = []; tip = []; note = json.load(open(f[:-4] + ".json")) if os.path.exists(f[:-4] + ".json") else None
    if (v["width"], v["height"]) != (1080, 1920): w.append(f"size {v['width']}x{v['height']}")
    if not any(s["codec_type"] == "audio" for s in j["streams"]): w.append("no sound")
    if d > o.max: w.append(f"too long: {d:.1f}s > {o.max:g}s")
    if d < o.min: w.append(f"too short: {d:.1f}s < {o.min:g}s")
    if not -18 < lu < -11: w.append(f"loudness {lu}")
    if blk: w.append("black picture at " + ", ".join(blk) + "s")
    if note:
        ps = CL.get(name, {}).get("person"); long = max(q["to"] - q["at"] for q in note["pieces"])
        if ps:
            import faces
            if faces.available():
                key = json.dumps(ps); PP[key] = PP.get(key) or faces.Person(ps); a, first, oth, miss = focus(f, note, PP[key]); n = PP[key].name; tip.append(f"{n} on screen {a:.0f}% of the clip" + (f", first at {first:.1f}s" if first is not None else ""))
                if a < o.focus: w.append(f"{n} is on screen only {a:.0f}% of the time (needs {o.focus:g}%); other people alone {oth:.0f}%. A turned back is not counted, so look at the sheet too")
                if first is None or first > 2: w.append(f"{n} is not seen in the first 2 seconds")
                if miss: w.append(f"{n} is speaking but hardly seen in the piece at " + ", ".join(f"{t:.1f}s" for t in miss))
            else: tip.append("main person not measured: face matcher missing, run setup.sh again")
        if long > 6: tip.append(f"longest piece {long:.1f}s: consider a change of picture")
        if not o.fast and note["words"]:
            L = lost(f, note)
            if L: tip.append("LISTEN, may be cut: " + ", ".join(L))
    T = [.1, 1, 2] + [2 + (d - 2.3) * i / 9 for i in range(1, 10)] if d > 4 else [d * i / 12 for i in range(12)]; png = f[:-4] + "_sheet.png"; a = []; fc = ""
    for i, t in enumerate(T): a += ["-ss", f"{max(0, t):.2f}", "-i", f]; fc += f"[{i}:v]trim=end_frame=1,scale=270:-1,setpts=PTS-STARTPTS[s{i}];"
    subprocess.run(["ffmpeg", "-v", "error", "-y", *a, "-filter_complex", fc + "".join(f"[s{i}]" for i in range(12)) + "xstack=inputs=12:layout=" + "|".join(f"{270 * (i % 6)}_{480 * (i // 6)}" for i in range(12)), "-frames:v", "1", png], check=True)
    bad += bool(w); print(f"{'PROBLEM' if w else 'OK     '} {name}.mp4  {d:.1f}s  {int(j['format']['size']) / 1e6:.1f}MB  {lu} LUFS\n" + "".join(f"        ! {x}\n" for x in w) + "".join(f"        - {x}\n" for x in tip) + f"        look at {png}", flush=True)
sys.exit(1 if bad else 0)
