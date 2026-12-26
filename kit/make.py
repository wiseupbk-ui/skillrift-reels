"""Reel builder. Usage (from the repo root):
  python3 kit/make.py times  DIR          -> phrase timings from DIR/vo.mp3 (for the L list in page.html)
  python3 kit/make.py stills DIR 2 9 20   -> DIR/sheet.jpg, stills at those seconds
  python3 kit/make.py cover  DIR          -> DIR/cover.jpg from DIR/cover.html
  python3 kit/make.py render DIR          -> DIR/video.mp4 (voice + soft music bed, -14 LUFS)
Needs: ffmpeg, Poppins font, pip: playwright pillow numpy faster-whisper"""
import sys, os, re, subprocess as sp, wave
import numpy as np
ROOT = os.getcwd()
cmd, d = sys.argv[1], os.path.abspath(sys.argv[2]); os.chdir(d)
def ff(*a): sp.run(["ffmpeg", "-v", "error", "-y", *a], check=True)
def dur(f): return float(sp.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f]))
def page(p, f="page.html"):
    g = p.chromium.launch().new_page(viewport={"width": 1080, "height": 1920})
    g.goto("file://" + os.path.join(d, f)); g.evaluate("document.fonts.ready.then(()=>1)"); return g
def bed(T, cuts):
    r = 44100; n = int(T * r); t = np.arange(n) / r; x = np.zeros(n); rng = np.random.default_rng(1)
    chords = [(220, 261.6, 329.6), (174.6, 220, 261.6), (261.6, 329.6, 392), (196, 246.9, 293.7)]; bar = 60 / 96 * 4
    for k in range(int(T / bar) + 1):
        a, b = int(k * bar * r), min(n, int((k + 1) * bar * r))
        if a >= b: break
        q = t[a:b] - k * bar; env = np.minimum(q / .3, 1) * np.minimum((bar - q) / .3, 1).clip(0)
        for f in chords[k % 4]: x[a:b] += .05 * env * (np.sin(2*np.pi*f*q) + .3*np.sin(4*np.pi*f*q))
    for k in range(int(T / (60 / 96)) + 1):
        a = int(k * 60 / 96 * r); m = min(n - a, int(.22 * r))
        if m <= 0: break
        q = np.arange(m) / r; x[a:a+m] += (.22 if k % 2 == 0 else .07) * np.sin(2*np.pi*(48*q + 5*(1-np.exp(-q*30)))) * np.exp(-q*18)
    for c in cuts:
        a = max(0, int((c - .22) * r)); m = min(n - a, int(.44 * r)); q = np.arange(m) / m
        w = np.convolve(rng.standard_normal(m), np.ones(12) / 12, "same"); x[a:a+m] += .35 * w * np.sin(np.pi * q) ** 2
    x *= np.minimum(1, (T - t) / 1.2).clip(0)
    with wave.open("bed.wav", "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(r); w.writeframes((x.clip(-1, 1) * 32000).astype("<i2").tobytes())
if cmd == "times":
    raw = sp.check_output(["ffmpeg", "-v", "error", "-i", "vo.mp3", "-ac", "1", "-ar", "16000", "-f", "f32le", "-"])
    log = sp.run(["ffmpeg", "-i", "vo.mp3", "-af", "silencedetect=n=-35dB:d=0.18", "-f", "null", "-"], capture_output=True, text=True).stderr
    T = dur("vo.mp3"); s = [float(v) for v in re.findall(r"silence_start: (-?[\d.]+)", log)]; e = [float(v) for v in re.findall(r"silence_end: ([\d.]+)", log)]
    if len(e) < len(s): e.append(T)
    print("length", round(T, 2)); a = 0
    for u, v in zip(s, e):
        if u - a > .15: print(f"phrase {a:6.2f} {u:6.2f}")
        a = v
    if T - a > .15: print(f"phrase {a:6.2f} {T:6.2f}")
    from faster_whisper import WhisperModel
    for g in WhisperModel("small", compute_type="int8").transcribe(np.frombuffer(raw, np.float32), language="hi", word_timestamps=True)[0]:
        print(f"{g.start:6.2f} {g.end:6.2f} {g.text}")
elif cmd == "stills":
    from playwright.sync_api import sync_playwright; from PIL import Image; import io
    ts = [float(v) for v in sys.argv[3:]]
    with sync_playwright() as p:
        g = page(p); im = []
        for t in ts: g.evaluate(f"R({t})"); im.append(Image.open(io.BytesIO(g.screenshot(type="jpeg", quality=88))).resize((432, 768)))
    c = min(4, len(im)); S = Image.new("RGB", (442 * c, 778 * -(-len(im) // c)), "#888")
    for i, m in enumerate(im): S.paste(m, (442 * (i % c), 778 * (i // c)))
    S.save("sheet.jpg", quality=88)
elif cmd == "cover":
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p: page(p, "cover.html").screenshot(path="cover.jpg", type="jpeg", quality=92)
elif cmd == "part":
    from playwright.sync_api import sync_playwright
    a, b, o = int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
    f = sp.Popen(["ffmpeg","-v","error","-y","-f","image2pipe","-c:v","mjpeg","-framerate","30","-i","-","-vf","scale=in_range=pc:out_range=tv:out_color_matrix=bt709,format=yuv420p","-c:v","libx264","-crf","18","-preset","veryfast","-colorspace","bt709","-color_primaries","bt709","-color_trc","bt709","-threads","1","tmp_"+o], stdin=sp.PIPE)
    with sync_playwright() as p:
        g = page(p)
        for i in range(a, b): g.evaluate(f"R({i/30})"); f.stdin.write(g.screenshot(type="jpeg", quality=92))
    f.stdin.close(); assert f.wait() == 0; os.rename("tmp_" + o, o)
elif cmd == "render":
    N = int((dur("vo.mp3") + .7) * 30); T = N / 30; me = os.path.abspath(__file__) if os.path.isabs(__file__) else os.path.join(ROOT, __file__)
    ps = [sp.Popen([sys.executable, me, "part", d, str(a), str(b), o]) for a, b, o in ((0, N // 2, "p1.mp4"), (N // 2, N, "p2.mp4"))]
    assert all([p.wait() == 0 for p in ps])
    open("l.txt", "w").write("file p1.mp4\nfile p2.mp4\n")
    bed(T, [float(v) for v in re.findall(r'data-t="([\d.]+)"', open("page.html").read()) if float(v) > 0])
    ff("-i", "vo.mp3", "-i", "bed.wav", "-filter_complex", f"[0:a]aresample=44100,apad,atrim=0:{T}[v];[1:a]volume=0.5[b];[v][b]amix=2:duration=first:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=11,aresample=44100", "-ac", "2", "-c:a", "aac", "-b:a", "192k", "mix.m4a")
    ff("-f", "concat", "-i", "l.txt", "-i", "mix.m4a", "-map", "0:v", "-map", "1:a", "-c", "copy", "-movflags", "+faststart", "video.mp4")
    print("video.mp4", round(dur("video.mp4"), 2), "s")
