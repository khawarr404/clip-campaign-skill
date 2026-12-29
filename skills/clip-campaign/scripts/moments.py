#!/usr/bin/env python3
"""Readable transcript with crowd/energy reactions marked, to choose moments from.
usage: moments.py media words.json out.md
Marks:  <<REACTION 2.4s ***>> = loud sound with no words (laugh, cheer, gasp, music hit); more stars = louder.
        [LOUD] = the line is spoken much louder than normal.   (pause 1.8s) = quiet gap."""
import _env, sys, os, json
import numpy as np
from transcribe import audio, SR

def main(media, wj, out):
    a = audio(media); W = json.load(open(wj))["words"]; h = int(.1 * SR); n = len(a) // h
    db = 20 * np.log10(np.sqrt((a[:n * h].reshape(n, h) ** 2).mean(1)) + 1e-6); lvl = lambda s, e: float(np.mean(db[int(s * 10):max(int(s * 10) + 1, int(e * 10))])) if int(s * 10) < n else -90
    sp = np.array([lvl(w["s"], w["e"]) for w in W]) if W else np.array([-30.]); med, sd = float(np.median(sp)), float(np.std(sp)) + 1e-6
    ts = lambda t: f"{int(t // 60):02d}:{t % 60:04.1f}"; L = []; R = []; cur = []; prev = 0.0
    def flush():
        if not cur: return
        v = np.mean([lvl(w["s"], w["e"]) for w in cur]); L.append(f"[{ts(cur[0]['s'])}-{ts(cur[-1]['e'])}] {' '.join(w['w'] for w in cur)}{'  [LOUD]' if v > med + max(4, 1.2 * sd) else ''}"); cur.clear()
    def gap(s, e):
        if e - s < .7: return
        i0 = int((s + .15) * 10); seg = db[i0:int((e - .1) * 10)]; on = np.convolve(seg > med - 16, np.ones(3) / 3, "same") > .5 if len(seg) else np.array([]); run = best = st = bs = 0
        for k, q in enumerate(on):                       # longest loud stretch inside the gap
            run = run + 1 if q else 0; st = k - run + 1
            if run > best: best, bs = run, st
        if best >= 5:
            v = float(np.mean(seg[bs:bs + best])); k = 1 + (v > med - 9) + (v > med - 3); t = (i0 + bs) / 10; R.append((t, t + best / 10, k)); flush(); L.append(f"    <<REACTION {best / 10:.1f}s {'*' * k}>> at {ts(t)}")
            if e - t - best / 10 > 1.5: L.append(f"    (pause {e - t - best / 10:.1f}s)")
        elif e - s > 1.2: flush(); L.append(f"    (pause {e - s:.1f}s)")
    for i, w in enumerate(W):
        if w["s"] - prev >= .7: gap(prev, w["s"])
        cur.append(w); prev = w["e"]
        if w["w"][-1:] in ".?!\u06d4\u0964\u061f" or len(cur) >= 28: flush()
    flush(); gap(prev, len(a) / SR)
    top = sorted(R, key=lambda r: -(r[1] - r[0]) * r[2])[:25]
    head = [f"# Transcript: {len(a) / SR / 60:.1f} min, {len(W)} words", "", "## Biggest reactions (a strong moment usually ends just before these)", ""] + [f"- {ts(s)}  {e - s:.1f}s {'*' * k}" for s, e, k in top] + ["", "## Full transcript", ""]
    open(out, "w").write("\n".join(head + L) + "\n"); print(f"{len(L)} lines, {len(R)} reactions -> {out}")
if __name__ == "__main__": main(*sys.argv[1:4])
