#!/usr/bin/env python3
"""Who is on screen, and when. Compares faces only with other faces in the same footage. It never looks anyone up.
faces.py cast VIDEO [VIDEO2 ...] --out cast        -> cast.png (each person numbered) + cast.json
faces.py find VIDEO --cast cast.json --id A [--start 60 --end 120]   -> the times where person A can be seen, with how large the face is"""
import _env, sys, os, json, argparse, subprocess
import numpy as np, cv2
SAME = .32      # likeness over this = same person (1 = identical)
_D = {}
def detector(minface=26):
    if ("d", minface) not in _D:
        from mtcnn_ort import MTCNN
        _D["d", minface] = MTCNN(min_face_size=minface)
    return _D["d", minface]
def detect(f, conf=.93, minface=26):
    """faces in an RGB picture, largest first: cx, cy, w, h in pixels"""
    try: r = detector(minface).detect_faces(f)
    except Exception: return []
    r = [{"cx": d["box"][0] + d["box"][2] / 2, "cy": d["box"][1] + d["box"][3] / 2, "w": d["box"][2], "h": d["box"][3], "k": [d["keypoints"][q] for q in ("left_eye", "right_eye", "nose", "mouth_left", "mouth_right")]} for d in r if d["confidence"] > conf]
    return sorted(r, key=lambda d: -d["w"] * d["h"])
MODEL = _env.K + "/models/face_match.onnx"
def available(): return os.path.exists(MODEL)
SPOT = np.float32([[38.2946, 51.6963], [73.5318, 51.5014], [56.0252, 71.7366], [41.5493, 92.3655], [70.7299, 92.2041]])      # where eyes, nose and mouth belong
def embed(f, d):
    """512 numbers that describe a face, so two pictures of one person come out alike"""
    if "e" not in _D: import onnxruntime as ort; q = ort.SessionOptions(); q.log_severity_level = 3; _D["e"] = ort.InferenceSession(MODEL, q, providers=["CPUExecutionProvider"])
    M, _ = cv2.estimateAffinePartial2D(np.float32(d["k"]), SPOT, method=cv2.LMEDS)
    if M is None: return np.zeros(512, np.float32)
    x = (cv2.warpAffine(f, M, (112, 112)).astype(np.float32) - 127.5) / 127.5; e = _D["e"].run(None, {_D["e"].get_inputs()[0].name: x.transpose(2, 0, 1)[None]})[0][0]
    return e / (np.linalg.norm(e) + 1e-9)
def grab(src, t, w=1280):
    b = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{max(0, t):.3f}", "-i", src, "-frames:v", "1", "-vf", f"scale='min({w},iw)':-2", "-f", "image2pipe", "-c:v", "png", "-"], capture_output=True).stdout
    return cv2.cvtColor(cv2.imdecode(np.frombuffer(b, np.uint8), 1), cv2.COLOR_BGR2RGB) if b else None
def stream(src, fps, w=960, a=0, b=None):
    j = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height:stream_side_data=rotation", "-of", "json", src]))["streams"][0]
    t0, t1 = a, b; a, b = j["width"], j["height"]
    if any(abs(int(d.get("rotation", 0))) in (90, 270) for d in j.get("side_data_list", [])): a, b = b, a
    w = min(w, a) // 2 * 2; h = int(round(b * w / a / 2) * 2)
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-ss", str(t0), "-i", src, *(["-t", str(t1 - t0)] if t1 else []), "-an", "-vf", f"fps={fps},scale={w}:{h}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE, bufsize=w * h * 3); i = 0
    while len(q := p.stdout.read(w * h * 3)) == w * h * 3: yield t0 + i / fps, np.frombuffer(q, np.uint8).reshape(h, w, 3); i += 1
    p.wait()

class Person:
    """the main person of the clip. spec: {"name": "KSI", "cast": "cast.json", "id": "A"}  or  {"name": .., "faces": [{"src": "v.mp4", "t": 12.5, "x": 0.4}]}"""
    def __init__(self, spec, base="."):
        self.name = spec.get("name", "main person"); E = []; at = lambda p: p if os.path.isabs(p) else os.path.join(base, p)
        if "cast" in spec:
            c = {p["id"]: p for p in json.load(open(at(spec["cast"])))["people"]}
            for i in ([spec["id"]] if isinstance(spec["id"], str) else spec["id"]): E += c[i]["faces"]
        for q in spec.get("faces", []):
            f = grab(at(q["src"]), q["t"]); r = detect(f) if f is not None else []
            if not r: raise SystemExit(f"no face found at {q['t']}s in {q['src']}: choose another moment for the main person")
            E.append(embed(f, min(r, key=lambda d: abs(d["cx"] / f.shape[1] - q.get("x", .5)))))
        self.E = np.array(E)
    def like(self, e): return float(np.sort(self.E @ e)[-3:].mean())
    def pick(self, f, faces):
        """the main person's face among these, or None"""
        r = [(self.like(embed(f, d)), i) for i, d in enumerate(faces[:4]) if d["w"] >= 24]
        return faces[max(r)[1]] if r and max(r)[0] > SAME else None

def cast(videos, out, every):
    P = []
    for v in videos:
        for t, f in stream(v, 1 / every, 1280):
            for d in detect(f, .97, 40)[:5]:
                if d["w"] < 45: continue
                e = embed(f, d); q = [(float(np.sort(np.array(p["e"]) @ e)[-3:].mean()), i) for i, p in enumerate(P)]
                s = int(max(d["w"], d["h"]) * .85); x, y = int(d["cx"]), int(d["cy"]); c = f[max(0, y - s):y + s, max(0, x - s):x + s]
                if q and max(q)[0] > .38: p = P[max(q)[1]]
                else: p = {"e": [], "c": [], "t": []}; P.append(p)
                if len(p["e"]) < 60: p["e"].append(e.round(4).tolist())
                p["t"].append((os.path.basename(v), round(t, 1))); p["c"].append((d["w"], c.copy()))
    for i in range(len(P) - 1, 0, -1):       # the same person started twice (cap on, cap off): join them
        m = [(float(np.mean(np.array(P[i]["e"]) @ np.array(P[j]["e"]).T)), j) for j in range(i)]
        if max(m)[0] > .36: q = P[max(m)[1]]; [q[k].extend(P[i][k]) for k in ("e", "c", "t")]; del P[i]
    P = sorted([p for p in P if len(p["t"]) > 1] or P, key=lambda p: -len(p["t"]))[:12]; rows = []
    if not P: raise SystemExit("no faces found")
    for i, p in enumerate(P):
        p["id"] = chr(65 + i); best = [c for _, c in sorted(p["c"], key=lambda q: -q[0])]; pick = [best[int(k * (len(best) - 1) / 5)] for k in range(6)]; row = np.zeros((190, 1290, 3), np.uint8) + 24
        cv2.putText(row, p["id"], (20, 115), 0, 2.6, (255, 230, 0), 6, cv2.LINE_AA); cv2.putText(row, f"seen {len(p['t'])}x", (12, 165), 0, .6, (230, 230, 230), 1, cv2.LINE_AA)
        for k, c in enumerate(pick): row[5:185, 110 + k * 195:110 + k * 195 + 180] = cv2.resize(c, (180, 180))
        rows.append(row)
    cv2.imwrite(out + ".png", cv2.cvtColor(np.vstack(rows), cv2.COLOR_RGB2BGR))
    json.dump({"people": [{"id": p["id"], "seen": len(p["t"]), "first": p["t"][0], "faces": p["e"]} for p in P]}, open(out + ".json", "w"))
    print(f"{len(P)} people -> {out}.png (look at it), {out}.json")

class Follow:
    """asks the slow question 'who is this?' once per face, then follows the face while it stays in the same place"""
    def __init__(self, person): self.p, self.last, self.g = person, [], None
    def pick(self, f, r):
        g = cv2.resize(f, (32, 32), interpolation=cv2.INTER_AREA).astype(np.int16)
        if self.g is not None and np.abs(g - self.g).mean() > 30: self.last = []
        self.g = g; now = []
        for d in r[:4]:
            if d["w"] < 24: continue
            q = min(self.last, key=lambda q: abs(q[0]["cx"] - d["cx"]) + abs(q[0]["cy"] - d["cy"]), default=None)
            if q and abs(q[0]["cx"] - d["cx"]) + abs(q[0]["cy"] - d["cy"]) < .45 * d["w"] and .7 < q[0]["w"] / d["w"] < 1.4 and q[2] < (8 if q[1] > SAME else 3): now.append((d, q[1], q[2] + 1))
            else: now.append((d, self.p.like(embed(f, d)), 0))
        self.last = now; b = max(now, key=lambda q: q[1], default=None); return b[0] if b and b[1] > SAME else None
def find(video, person, fps=2, a=0, b=None):
    R = []; who = Follow(person)
    for t, f in stream(video, fps, a=a, b=b):
        r = detect(f, minface=36); m = who.pick(f, r)
        if m: R.append((t, m["h"] / f.shape[0], m["cx"] / f.shape[1], len(r)))
    out = []; 
    for q in R:
        if out and q[0] - out[-1][-1][0] <= 1.6 / fps * 1.5: out[-1].append(q)
        else: out.append([q])
    for g in out:
        if len(g) > 1 or len(out) < 12: print(f"{g[0][0]:8.1f} - {g[-1][0] + 1 / fps:8.1f}s  face {100 * np.median([q[1] for q in g]):3.0f}% of the height, at x={np.median([q[2] for q in g]):.2f}, {'alone' if np.median([q[3] for q in g]) <= 1 else 'with others'}")
    print(f"{person.name} seen for about {len(R) / fps:.0f}s")

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); p.add_argument("cmd", choices=["cast", "find"]); p.add_argument("video", nargs="+"); p.add_argument("--out", default="cast"); p.add_argument("--every", type=float, default=2); p.add_argument("--cast"); p.add_argument("--id", nargs="+"); p.add_argument("--start", type=float, default=0); p.add_argument("--end", type=float); o = p.parse_args()
    if not available(): sys.exit("face matcher missing: run setup.sh again")
    if o.cmd == "cast": cast(o.video, o.out, o.every)
    else: find(o.video[0], Person({"name": "/".join(o.id), "cast": o.cast, "id": o.id}), a=o.start, b=o.end)
