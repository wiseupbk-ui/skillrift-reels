"""Posts at most one approved, due reel per run via the Instagram API (Unified Login). Standard library only."""
import json, os, sys, time, datetime as dt, urllib.request, urllib.parse, urllib.error, pathlib
API = os.environ.get("IG_API", "https://graph.facebook.com/v27.0")
TOKEN = os.environ["IG_TOKEN"]
USERNAME = os.environ.get("IG_USERNAME", "skillrift.courses")
BASE = os.environ["MEDIA_BASE"].rstrip("/")
WAIT = float(os.environ.get("POLL_SECONDS", "15"))
ROOT = pathlib.Path(__file__).parent
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))

def call(method, path, **p):
    data = urllib.parse.urlencode(p).encode()
    url = f"{API}/{path}"
    if method == "GET":
        url, data = f"{url}?{data.decode()}", None
    r = urllib.request.Request(url, data=data, method=method, headers={"Authorization": f"Bearer {TOKEN}"})
    try:
        return json.load(urllib.request.urlopen(r, timeout=60))
    except urllib.error.HTTPError as e:
        sys.exit(f"Instagram refused {method} {path.split('?')[0]}: {e.read().decode()[:600]}")

def account_id():
    found = call("GET", "me/assigned_instagram_accounts", fields="id,username").get("data", [])
    return next((a["id"] for a in found if a["username"] == USERNAME), None) or sys.exit(
        f"This access key does not cover @{USERNAME}; it covers {[a['username'] for a in found]}")

def next_item(today):
    for f in sorted((ROOT / "queue").glob("*/meta.json")):
        m = json.loads(f.read_text())
        if m.get("approved") is True and not m.get("posted_id") and m["publish_on"] <= today:
            return f, m
    return None, None

def save(f, m):
    f.write_text(json.dumps(m, ensure_ascii=False, indent=2) + "\n")

def main():
    today = dt.datetime.now(IST).date().isoformat()
    f, m = next_item(today)
    if not f:
        return print("Nothing approved and due today.")
    folder = f.parent.name
    ig = account_id()
    # Never post twice: a crash after publishing would leave posted_id empty, so compare captions first.
    for x in call("GET", f"{ig}/media", fields="id,caption,timestamp", limit=25).get("data", []):
        if (x.get("caption") or "").strip() == m["caption"].strip():
            m.update(posted_id=x["id"], posted_at=x.get("timestamp"))
            save(f, m)
            return print(f"{folder} was already live; marked as posted.")
    c = call("POST", f"{ig}/media", media_type="REELS", video_url=f"{BASE}/queue/{folder}/video.mp4",
             cover_url=f"{BASE}/queue/{folder}/cover.jpg", caption=m["caption"], share_to_feed="true",
             is_ai_generated="true" if m.get("ai_label", True) else "false")["id"]
    for _ in range(40):
        s = call("GET", c, fields="status_code,status")
        if s["status_code"] == "FINISHED":
            break
        if s["status_code"] in ("ERROR", "EXPIRED"):
            sys.exit(f"Instagram could not process {folder}: {s}")
        time.sleep(WAIT)
    else:
        sys.exit(f"{folder} was still processing after the wait; the next run will retry.")
    m["posted_id"] = call("POST", f"{ig}/media_publish", creation_id=c)["id"]
    m["posted_at"] = dt.datetime.now(IST).isoformat(timespec="seconds")
    save(f, m)
    print(f"Posted {folder}: {m['posted_id']}")

if __name__ == "__main__":
    main()
