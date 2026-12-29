#!/usr/bin/env python3
"""Checks an installation without any footage: makes a small test video, renders every caption style, and tries things that must fail.
usage: python3 tests/selftest.py"""
import os, sys, json, subprocess, tempfile
S = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"); T = tempfile.mkdtemp(); os.chdir(T); P = sys.executable; N = [0, 0]
def run(*a): return subprocess.run([P, *a], capture_output=True, text=True)
def test(name, ok, more=""): N[not ok] += 1; print(("  ok    " if ok else "  FAIL  ") + name + ("" if ok else "\n" + more[-900:]), flush=True)
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "gradients=s=1280x720:c0=0x1f2937:c1=0x7c3aed:d=12:speed=.02:r=30", "-f", "lavfi", "-i", "sine=f=220:d=12",
    "-af", "volume='if(lt(mod(t,1),.62),1,.001)':eval=frame", "-pix_fmt", "yuv420p", "-c:a", "aac", "v.mp4"], check=True)
words = "this is a test of every caption style in one go".split()
json.dump({"duration": 12, "lang": "en", "words": [{"w": w, "s": i + .02, "e": i + .6} for i, w in enumerate(words)]}, open("w.json", "w"))
ur = "یہ ایک چھوٹا سا ٹیسٹ ہے".split(); json.dump({"words": [{"w": w, "s": i * .5, "e": i * .5 + .4} for i, w in enumerate(ur)]}, open("ur.json", "w"))
def spec(clips, **p): json.dump({"pattern": {"src": "v.mp4", "words": "w.json", "layout": "fit", **p}, "clips": clips}, open("c.json", "w"))
sty = ["pop", "bounce", "box", "fill", "slam", "clean", "oneword"]
spec([{"id": s, "title": "One line|and another 😭", "caption": s, "segments": [{"s": 0, "e": 4.0, "layout": "fit"}]} for s in sty]); r = run(S + "/render.py", "c.json", "a"); test("all 7 caption styles", r.returncode == 0 and all(os.path.exists(f"a/{s}.mp4") for s in sty), r.stderr)
r = run(S + "/check.py", "a", "--fast"); test("checker passes good clips", r.returncode == 0, r.stdout + r.stderr); r = run(S + "/check.py", "a", "--fast", "--max", "2"); test("checker stops clips that are too long", r.returncode == 1 and "too long" in r.stdout, r.stdout)
spec([{"id": "u", "caption": "pop", "words": "ur.json", "segments": [{"s": 0, "e": 3, "layout": "fit"}]}]); r = run(S + "/render.py", "c.json", "b"); test("Urdu captions", r.returncode == 0, r.stderr)
spec([{"id": "s", "preset": "full", "snap": .3, "gap": None, "segments": [{"s": 1.3, "e": 3.4, "layout": "fit"}]}]); r = run(S + "/render.py", "c.json", "d"); n = json.load(open("d/s.json")) if r.returncode == 0 else {}; test("cuts move off a word", bool(n) and not any(n["pieces"][0]["loud"]) and n["pieces"][0]["to"] != 2.1, str(n) + r.stderr)
for name, c in {"unknown caption style is refused": {"id": "x", "caption": "zzz", "segments": [[0, 2]]}, "a piece that ends before it starts is refused": {"id": "x", "segments": [[3, 1]]}, "a time after the end is refused": {"id": "x", "segments": [[50, 53]]}, "a missing file is refused": {"id": "x", "src": "no.mp4", "segments": [[0, 2]]}, "an unknown camera is refused": {"id": "x", "segments": [{"s": 0, "e": 2, "cam": "q"}]}}.items():
    spec([c]); r = run(S + "/render.py", "c.json", "e"); test(name, r.returncode != 0 and "Traceback" not in r.stderr, r.stderr)
print(f"\n{N[0]} passed, {N[1]} failed  (test files: {T})"); sys.exit(bool(N[1]))
