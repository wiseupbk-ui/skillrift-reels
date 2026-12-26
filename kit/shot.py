import sys,asyncio
from playwright.sync_api import sync_playwright
ts=[float(x) for x in sys.argv[1:]]
with sync_playwright() as p:
    b=p.chromium.launch();g=b.new_page(viewport={"width":1080,"height":1920});g.goto("file:///home/claude/reel/page.html");g.evaluate("document.fonts.ready")
    for i,t in enumerate(ts):
        g.evaluate(f"R({t})");g.screenshot(path=f"s{i:02d}.jpg",type="jpeg",quality=88)
