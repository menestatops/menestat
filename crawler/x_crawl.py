#!/usr/bin/env python3
"""x_crawl.py — collect mens-este tweets via SocialData API."""
import json, os, sys, time, urllib.request, urllib.parse

KEY = None
for line in open("/media/keisub/BC88-CAAD/hacker-lab/.env"):
    if line.startswith("SOCIALDATA_API_KEY="):
        KEY = line.strip().split("=", 1)[1]
API = "https://api.socialdata.tools/twitter/search"

KEYWORDS = ["メンエス 体験", "メンエス 行ってきた", "メンエス レポ", "メンズエステ 体験談",
            "メンエス 最初", "回復系エステ 行ってきた", "メンエス 最高だった"]

def fetch(query, cursor=None, retries=5):
    q = urllib.parse.quote(query)
    url = f"{API}?query={q}&type=Latest"
    if cursor:
        url += "&cursor=" + urllib.parse.quote(cursor)
    req = urllib.request.Request(url, headers={"Authorization": "Bearer " + KEY})
    for i in range(retries):
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                d = json.load(r)
            if isinstance(d, dict) and d.get("tweets") is not None:
                return d
            time.sleep(20 * (i + 1))
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503):
                time.sleep(30 * (i + 1))
            else:
                raise
        except Exception:
            time.sleep(15)
    return None

def main():
    out_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "raw")
    collected, seen = [], set()
    for kw in KEYWORDS:
        d = fetch(kw)
        if not d:
            print(f"  {kw}: failed", file=sys.stderr); continue
        pages = 0
        while d and pages < 3:
            for t in d.get("tweets", []):
                tid = t.get("id")
                text = (t.get("full_text") or "").strip()
                if not tid or tid in seen or len(text) < 60:
                    continue
                seen.add(tid)
                collected.append({
                    "source": "x", "id": tid,
                    "url": "https://x.com/i/web/status/" + str(tid),
                    "keyword": kw, "title": text[:50],
                    "text": text[:4000],
                    "like_count": t.get("favorite_count", 0),
                    "publish_at": t.get("created_at"),
                    "author": (t.get("user") or {}).get("screen_name", ""),
                })
            pages += 1
            cur = d.get("next_cursor")
            if not cur or pages >= 3:
                break
            time.sleep(3)
            d = fetch(kw, cur) or {}
        print(f"  [{kw}] total so far: {len(collected)}", flush=True)
        time.sleep(3)
    out = os.path.join(out_dir, "x_batch1.json")
    json.dump(collected, open(out, "w"), ensure_ascii=False, indent=1)
    print(f"saved {len(collected)} tweets -> x_batch1.json")

if __name__ == "__main__":
    main()
