#!/usr/bin/env python3
"""Speech -> words with start/end times.
usage: transcribe.py in.(mp4|mov|m4a|wav) words.json [--lang en|eu|<code like ur, hi, ar>]
en/eu give true word times. Other languages use Whisper: phrase times are real, word times inside a phrase are estimated."""
import _env, sys, os, json, subprocess, time, argparse, re
import numpy as np, sherpa_onnx
M = _env.K + "/models/"; SR = 16000; TH = max(1, os.cpu_count() or 2)

def audio(path):
    p = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vn", "-ac", "1", "-ar", str(SR), "-f", "s16le", "-"], stdout=subprocess.PIPE, check=True)
    return np.frombuffer(p.stdout, np.int16).astype(np.float32) / 32768

def chunks(a, maxlen=28.0, look=6.0):
    """split at the quietest point near each chunk end so no word is cut in half"""
    n = len(a); i = 0; win = int(.05 * SR)
    while i < n:
        e = min(n, i + int(maxlen * SR))
        if e < n:
            s = e - int(look * SR); k = (e - s) // win; rms = np.sqrt((a[s:s + k * win].reshape(k, win) ** 2).mean(1) + 1e-9)
            e = s + int((np.convolve(rms, np.ones(5) / 5, "same").argmin() + .5) * win)
        yield i, a[i:e]; i = e

def parakeet(a, ver):
    d = f"{M}sherpa-onnx-nemo-parakeet-tdt-0.6b-{ver}-int8"
    r = sherpa_onnx.OfflineRecognizer.from_transducer(encoder=d + "/encoder.int8.onnx", decoder=d + "/decoder.int8.onnx", joiner=d + "/joiner.int8.onnx",
        tokens=d + "/tokens.txt", num_threads=TH, model_type="nemo_transducer")
    W = []
    for off, c in chunks(a):
        st = r.create_stream(); st.accept_waveform(SR, c); r.decode_stream(st); res = st.result; T = list(res.timestamps); D = list(getattr(res, "durations", []) or []); b = off / SR; new = True
        for k, (tok, t) in enumerate(zip(res.tokens, T)):
            end = t + (D[k] if k < len(D) and D[k] > 0 else .08)
            if new or tok.startswith((" ", "\u2581")): W.append({"w": tok.strip(" \u2581"), "s": b + t, "e": b + end}); new = False
            else: W[-1]["w"] += tok; W[-1]["e"] = b + end
    return W

def whisper(a, lang):
    d = M + "sherpa-onnx-whisper-turbo/turbo-"
    r = sherpa_onnx.OfflineRecognizer.from_whisper(encoder=d + "encoder.int8.onnx", decoder=d + "decoder.int8.onnx", tokens=d + "tokens.txt", language=lang, num_threads=TH)
    c = sherpa_onnx.VadModelConfig(); c.silero_vad.model = M + "silero_vad.onnx"; c.silero_vad.min_silence_duration = .25; c.silero_vad.max_speech_duration = 9; c.sample_rate = SR
    v = sherpa_onnx.VoiceActivityDetector(c, buffer_size_in_seconds=120); W = []; n = c.silero_vad.window_size
    def read(x, deep=0):
        """text of one phrase. Fast speech needs more room than the default, and a phrase that gets stuck repeating is read again in two halves"""
        st = r.create_stream()
        try: st.set_option("max_tokens_per_second", "22"); st.set_option("max_context_tokens", "440")
        except Exception: pass
        st.accept_waveform(SR, x); r.decode_stream(st); s = st.result.text.strip()
        if re.search(r"(.{1,30}?)\1{5,}", s):
            if deep < 2 and len(x) > 2 * SR:
                m = len(x) // 2; k = SR // 2; e = (x[m - k:m + k].reshape(-1, 400) ** 2).mean(1); m += int(e.argmin()) * 400 - k; return read(x[:m], deep + 1) + " " + read(x[m:], deep + 1)
            s = re.sub(r"(.{1,30}?)\1{5,}", r"\1", s)
        return s
    def drain():
        while not v.empty():
            s = v.front; x = np.array(s.samples, np.float32); t = s.start / SR; v.pop(); ws = read(x).split(); dur = len(x) / SR; tot = sum(len(w) + 1 for w in ws) or 1
            for w in ws: q = dur * (len(w) + 1) / tot; W.append({"w": w, "s": t, "e": t + q * .95}); t += q
    for i in range(0, len(a), n): v.accept_waveform(np.pad(a[i:i + n], (0, max(0, n - len(a[i:i + n]))))); drain()
    v.flush(); drain(); return W

def words(a, lang): return parakeet(a, {"en": "v2", "eu": "v3"}[lang]) if lang in ("en", "eu") else whisper(a, lang)
if __name__ == "__main__":
    p = argparse.ArgumentParser(); p.add_argument("src"); p.add_argument("out"); p.add_argument("--lang", default="en"); o = p.parse_args()
    a = audio(o.src); t0 = time.time()
    if len(a) < SR // 4: raise SystemExit(f"{o.src} has no sound to read")
    W = words(a, o.lang)
    W = [{"w": w["w"], "s": round(w["s"], 3), "e": round(max(w["e"], w["s"] + .06), 3)} for w in W if w["w"]]
    json.dump({"duration": len(a) / SR, "lang": o.lang, "words": W}, open(o.out, "w"), ensure_ascii=False, indent=0)
    print(f"{len(a) / SR:.1f}s of audio, {len(W)} words, took {time.time() - t0:.1f}s")
