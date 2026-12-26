import sys,subprocess,os
from playwright.sync_api import sync_playwright
a,b,o=int(sys.argv[1]),int(sys.argv[2]),sys.argv[3]
f=subprocess.Popen(["ffmpeg","-v","error","-y","-f","image2pipe","-c:v","mjpeg","-framerate","30","-i","-","-vf","scale=in_range=pc:out_range=tv:out_color_matrix=bt709,format=yuv420p","-c:v","libx264","-crf","18","-preset","veryfast","-colorspace","bt709","-color_primaries","bt709","-color_trc","bt709","-threads","1","tmp_"+o],stdin=subprocess.PIPE)
with sync_playwright() as p:
    g=p.chromium.launch().new_page(viewport={"width":1080,"height":1920});g.goto("file:///home/claude/reel/page.html");g.evaluate("document.fonts.ready")
    for i in range(a,b):
        g.evaluate(f"R({i/30})");f.stdin.write(g.screenshot(type="jpeg",quality=92))
f.stdin.close();assert f.wait()==0;os.rename("tmp_"+o,o)
